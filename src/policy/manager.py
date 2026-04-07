"""
Policy Manager v4.0
===================
教練式治理引擎的核心管理器。

職責：
- 從 runtime/policies/*.md 載入治理規則（透過 MarkdownBehaviorParser）
- 訂閱 RuntimeWatcher 變更事件，規則即時更新
- evaluate() 回傳 CoachingResponse（非二元 allow/deny）
- 支援三種模式：coaching / strict / permissive
- 審計軌跡記錄

設計決策：
- 向下相容：保留 get_policy_manager() 單例介面
- evaluate() 同時支援回傳 CoachingResponse 和 legacy PolicyResult
- 多規則命中時合併建議，取最嚴格 action
"""

from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional

from src.utils import get_logger
from src.policy.models import (
    PolicyAction,
    PolicyResult,
    CoachingExample,
    CoachingMode,
    CoachingResponse,
    MergedCoachingResponse,
    AuditEntry,
)
from src.runtime.models import (
    PolicyDefinition,
    PolicyEnforcement,
    CoachingDetail,
)
from src.runtime.models import PolicyRule as MdPolicyRule

logger = get_logger(__name__)


# ═══════════════════════════════════════════
# Action Priority Map
# ═══════════════════════════════════════════

_ACTION_PRIORITY: Dict[PolicyAction, int] = {
    PolicyAction.ALLOW: 0,
    PolicyAction.REQUIRE_APPROVAL: 1,
    PolicyAction.DENY: 2,
}

_ENFORCEMENT_TO_ACTION: Dict[PolicyEnforcement, PolicyAction] = {
    PolicyEnforcement.allow: PolicyAction.ALLOW,
    PolicyEnforcement.coaching: PolicyAction.DENY,   # coaching 預設 deny + 教練回應
    PolicyEnforcement.deny: PolicyAction.DENY,        # deny 硬阻擋
}

_SEVERITY_SCORE: Dict[str, float] = {
    "info": 0.9,
    "warning": 0.6,
    "error": 0.3,
    "critical": 0.1,
}


class PolicyManager:
    """
    教練式治理引擎管理器 v4.0。

    從 runtime/policies/*.md 載入規則，evaluate() 回傳 CoachingResponse。
    """

    def __init__(
        self,
        coaching_mode: CoachingMode = CoachingMode.COACHING,
    ):
        self._policies: Dict[str, PolicyDefinition] = {}
        self._coaching_mode: CoachingMode = coaching_mode
        self._audit_log: List[AuditEntry] = []
        self._max_audit_entries: int = 500
        self._on_change_callbacks: List[Callable] = []

        # 嘗試從 runtime 載入
        self._load_from_runtime()

    # ═══════════════════════════════════════
    # 載入
    # ═══════════════════════════════════════

    def _load_from_runtime(self) -> None:
        """從 runtime/policies/*.md 載入所有規則。"""
        try:
            from src.runtime.parser import MarkdownBehaviorParser
            parser = MarkdownBehaviorParser()
            manifest = parser.scan_all()
            self._policies = dict(manifest.policies)
            logger.info(
                "policies_loaded_from_md",
                count=len(self._policies),
                names=list(self._policies.keys()),
            )
        except Exception as e:
            logger.warning("md_policy_load_failed", error=str(e))
            # Fallback: 保留空規則集（預設全部 allow）
            self._policies = {}

    def reload(self) -> int:
        """手動重新載入所有 .md 規則。"""
        self._policies.clear()
        self._load_from_runtime()
        return len(self._policies)

    def on_runtime_change(self, events: list, manifest: Any) -> None:
        """
        RuntimeWatcher callback：當 .md 變更時自動更新規則。

        Args:
            events: ChangeEvent 列表
            manifest: 新的 RuntimeManifest
        """
        policy_changed = any(
            getattr(e, "kind", "") == "policy"
            or "/policies/" in getattr(e, "path", "")
            for e in events
        )
        if policy_changed:
            self._policies = dict(manifest.policies)
            logger.info(
                "policies_hot_reloaded",
                count=len(self._policies),
                trigger_events=len(events),
            )

    @property
    def coaching_mode(self) -> CoachingMode:
        return self._coaching_mode

    @coaching_mode.setter
    def coaching_mode(self, mode: CoachingMode) -> None:
        old = self._coaching_mode
        self._coaching_mode = mode
        logger.info("coaching_mode_changed", old=old.value, new=mode.value)

    @property
    def loaded_policies(self) -> Dict[str, PolicyDefinition]:
        """取得已載入的 PolicyDefinition"""
        return dict(self._policies)

    # ═══════════════════════════════════════
    # 核心評估
    # ═══════════════════════════════════════

    def evaluate(
        self,
        tool_name: str,
        params: Optional[Dict[str, Any]] = None,
        action_name: str = "",
        session_id: Optional[str] = None,
        compact: bool = False,
    ) -> MergedCoachingResponse:
        """
        評估工具調用是否符合治理規則。

        Args:
            tool_name: 工具名稱
            params: 請求參數
            action_name: 操作名稱（用於更精確的匹配）
            session_id: 會話 ID
            compact: 若為 True，回傳結果中每個 CoachingResponse 只保留
                     action 與 reason，省略 standard、suggestions、
                     examples、reasoning_chain、next_steps，以節省 token。

        Returns:
            MergedCoachingResponse: 合併後的教練式回應
        """
        params = params or {}
        responses: List[CoachingResponse] = []
        total_checked = 0

        # Permissive 模式：全部 allow，僅記錄
        if self._coaching_mode == CoachingMode.PERMISSIVE:
            merged = MergedCoachingResponse(
                action=PolicyAction.ALLOW,
                overall_score=1.0,
                total_rules_checked=0,
                total_rules_triggered=0,
            )
            self._record_audit(tool_name, action_name, params, merged, session_id)
            return merged

        # 遍歷所有已載入的 PolicyDefinition
        for policy_def in self._policies.values():
            for rule in policy_def.rules:
                total_checked += 1
                matched = self._match_rule(rule, tool_name, action_name, params)
                if matched:
                    response = self._build_coaching_response(
                        policy_def, rule, tool_name, params
                    )

                    # Strict 模式下：deny 就不給建議
                    if self._coaching_mode == CoachingMode.STRICT:
                        if response.is_denied:
                            response.suggestions = []
                            response.examples = []
                            response.next_steps = []

                    # Compact 模式下：省略所有詳細指導欄位
                    if compact:
                        response = _strip_to_compact(response)

                    responses.append(response)

        # 合併結果
        merged = self._merge_responses(responses, total_checked)
        self._record_audit(tool_name, action_name, params, merged, session_id)
        return merged

    def evaluate_legacy(
        self,
        tool_name: str,
        params: Dict[str, Any],
    ) -> PolicyResult:
        """
        向下相容的評估介面（回傳 v3 PolicyResult）。
        """
        merged = self.evaluate(tool_name, params)
        return merged.to_legacy_result()

    def check(
        self,
        tool_name: str,
        action_name: str = "",
        params: Optional[Dict[str, Any]] = None,
        compact: bool = False,
    ) -> CoachingResponse:
        """
        預檢 API：「我能做 X 嗎？」

        回傳單一 CoachingResponse（取最嚴格的那個）。
        不記錄審計（預檢不是真正的執行）。

        Args:
            tool_name: 工具名稱
            action_name: 操作名稱（選填）
            params: 請求參數（選填）
            compact: 若為 True，回傳結果只保留 action 與 reason，
                     省略詳細指導欄位，以節省 token。
        """
        params = params or {}
        responses: List[CoachingResponse] = []

        for policy_def in self._policies.values():
            for rule in policy_def.rules:
                if self._match_rule(rule, tool_name, action_name, params):
                    responses.append(
                        self._build_coaching_response(
                            policy_def, rule, tool_name, params
                        )
                    )

        if not responses:
            return CoachingResponse(
                action=PolicyAction.ALLOW,
                score=1.0,
                reason="未匹配任何規則，預設允許",
            )

        # 取最嚴格的
        responses.sort(
            key=lambda r: _ACTION_PRIORITY.get(r.action, 0),
            reverse=True,
        )
        result = responses[0]
        return _strip_to_compact(result) if compact else result

    def explain_rule(self, rule_id: str) -> Optional[Dict[str, Any]]:
        """
        解釋某條規則的完整內容。

        Args:
            rule_id: 規則 ID

        Returns:
            規則詳情 dict，或 None（找不到）
        """
        for policy_def in self._policies.values():
            for rule in policy_def.rules:
                if rule.id == rule_id:
                    coaching = rule.coaching
                    return {
                        "rule_id": rule.id,
                        "description": rule.description,
                        "pattern": rule.pattern,
                        "condition": rule.condition,
                        "severity": rule.severity,
                        "policy_name": policy_def.name,
                        "policy_scope": policy_def.scope,
                        "enforcement": policy_def.enforcement.value,
                        "coaching": {
                            "reason": coaching.reason if coaching else "",
                            "standard": coaching.standard if coaching else "",
                            "suggestion": coaching.suggestion if coaching else "",
                            "example": coaching.example if coaching else "",
                        },
                    }
        return None

    def score(
        self,
        tool_name: str,
        params: Optional[Dict[str, Any]] = None,
    ) -> float:
        """
        對一個操作進行合規評分（0.0 ~ 1.0）。

        不記錄審計。
        """
        merged = self.evaluate(tool_name, params)
        return merged.overall_score

    # ═══════════════════════════════════════
    # 審計
    # ═══════════════════════════════════════

    def get_audit_log(
        self,
        limit: int = 100,
        tool_filter: Optional[str] = None,
        action_filter: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """查詢審計記錄。"""
        entries = self._audit_log[-limit:]

        if tool_filter:
            entries = [e for e in entries if tool_filter in e.tool_name]
        if action_filter:
            entries = [e for e in entries if e.response.action.value == action_filter]

        return [e.to_record() for e in entries]

    @property
    def audit_count(self) -> int:
        return len(self._audit_log)

    def clear_audit_log(self) -> None:
        self._audit_log.clear()

    # ═══════════════════════════════════════
    # 內部方法
    # ═══════════════════════════════════════

    def _match_rule(
        self,
        rule: MdPolicyRule,
        tool_name: str,
        action_name: str,
        params: Dict[str, Any],
    ) -> bool:
        """
        判斷一條規則是否匹配當前請求。

        匹配邏輯（任一成立即匹配）：
        1. rule.pattern 包含在 tool_name 或 action_name 中
        2. rule.condition 中的關鍵字出現在 params 的值中
        """
        pattern = rule.pattern.lower().strip()
        if not pattern:
            return False

        # Pattern 匹配：檢查工具名或 action 名
        target = f"{tool_name} {action_name}".lower()
        if pattern in target:
            return True

        # 檢查參數值中是否包含 pattern 相關的內容
        param_str = " ".join(str(v) for v in params.values()).lower()
        if pattern in param_str:
            return True

        # Condition 關鍵字匹配（更精確的語義匹配）
        condition = (rule.condition or "").lower()
        if condition and any(
            kw in param_str
            for kw in self._extract_keywords(condition)
        ):
            return True

        return False

    @staticmethod
    def _extract_keywords(condition: str) -> List[str]:
        """從 condition 文字中提取關鍵字。"""
        # 提取引號內的字串，或者大寫的 SQL 關鍵字
        keywords: List[str] = []

        # 提取 SQL 關鍵字
        sql_keywords = re.findall(
            r'\b(DROP|DELETE|TRUNCATE|UPDATE|INSERT|ALTER|CREATE|rm -rf|format|mkfs)\b',
            condition,
            re.IGNORECASE,
        )
        keywords.extend(kw.lower() for kw in sql_keywords)

        # 提取引號內的模式
        quoted = re.findall(r"['\"]([^'\"]+)['\"]", condition)
        keywords.extend(q.lower() for q in quoted)

        # 提取 glob patterns
        globs = re.findall(r'(\*?\.\w+|\.\w+)', condition)
        keywords.extend(g.lower() for g in globs)

        return keywords

    def _build_coaching_response(
        self,
        policy_def: PolicyDefinition,
        rule: MdPolicyRule,
        tool_name: str,
        params: Dict[str, Any],
    ) -> CoachingResponse:
        """從 .md 的 PolicyRule + CoachingDetail 構建 CoachingResponse。"""
        coaching: Optional[CoachingDetail] = rule.coaching

        # 決定 action
        action = _ENFORCEMENT_TO_ACTION.get(
            policy_def.enforcement, PolicyAction.ALLOW
        )

        # 計算 score
        score = _SEVERITY_SCORE.get(rule.severity, 0.5)

        # 構建建議列表
        suggestions: List[str] = []
        if coaching and coaching.suggestion:
            suggestions = [s.strip() for s in coaching.suggestion.split(";") if s.strip()]
            if not suggestions:
                suggestions = [coaching.suggestion]

        # 構建範例列表
        examples: List[CoachingExample] = []
        if coaching and coaching.example:
            # 嘗試解析 example（可能是 before/after 格式或純文字）
            example_text = coaching.example.strip()
            if "# 危險:" in example_text or "# 安全:" in example_text:
                parts = example_text.split("\n")
                before_parts = [p for p in parts if p.strip().startswith("# 危險")]
                after_parts = [p for p in parts if p.strip().startswith("# 安全")]
                if before_parts and after_parts:
                    examples.append(CoachingExample(
                        before=before_parts[0].replace("# 危險:", "").strip(),
                        after=after_parts[0].replace("# 安全:", "").strip(),
                    ))
                else:
                    examples.append(CoachingExample(
                        before="（參見規則描述）",
                        after=example_text,
                    ))
            else:
                examples.append(CoachingExample(
                    before="（違反此規則的操作）",
                    after=example_text,
                ))

        # 推理鏈
        reasoning: List[str] = [
            f"工具 '{tool_name}' 觸發了 policy '{policy_def.name}' 的規則 '{rule.id}'",
            f"規則嚴重程度: {rule.severity}",
            f"策略執行模式: {policy_def.enforcement.value}",
        ]
        if coaching and coaching.reason:
            reasoning.append(f"原因: {coaching.reason}")

        # 下一步
        next_steps: List[str] = []
        if action == PolicyAction.DENY:
            next_steps = ["修正操作後重試", "使用 govern_tool('explain') 了解規則詳情"]
        elif action == PolicyAction.REQUIRE_APPROVAL:
            next_steps = ["等待用戶確認後再執行"]

        return CoachingResponse(
            action=action,
            score=score,
            rule_id=rule.id,
            reason=coaching.reason if coaching else rule.description,
            standard=coaching.standard if coaching else "",
            suggestions=suggestions,
            examples=examples,
            reasoning_chain=reasoning,
            next_steps=next_steps,
            policy_name=policy_def.name,
            severity=rule.severity,
        )

    def _merge_responses(
        self,
        responses: List[CoachingResponse],
        total_checked: int,
    ) -> MergedCoachingResponse:
        """合併多個 CoachingResponse，取最嚴格的 action。"""
        if not responses:
            return MergedCoachingResponse(
                action=PolicyAction.ALLOW,
                overall_score=1.0,
                responses=[],
                total_rules_checked=total_checked,
                total_rules_triggered=0,
            )

        # 取最嚴格的 action
        strictest = max(
            responses,
            key=lambda r: _ACTION_PRIORITY.get(r.action, 0),
        )

        # 加權平均 score
        avg_score = sum(r.score for r in responses) / len(responses)

        return MergedCoachingResponse(
            action=strictest.action,
            overall_score=round(avg_score, 3),
            responses=responses,
            total_rules_checked=total_checked,
            total_rules_triggered=len(responses),
        )

    def _record_audit(
        self,
        tool_name: str,
        action_name: str,
        params: Dict[str, Any],
        merged: MergedCoachingResponse,
        session_id: Optional[str],
    ) -> None:
        """記錄審計條目。"""
        # 取最嚴格的單一回應作為代表
        primary = merged.responses[0] if merged.responses else CoachingResponse(
            action=merged.action,
            score=merged.overall_score,
        )

        entry = AuditEntry(
            id=str(uuid.uuid4())[:8],
            tool_name=tool_name,
            action_name=action_name,
            request_params=_sanitize_params(params),
            response=primary,
            session_id=session_id,
            coaching_mode=self._coaching_mode,
        )

        self._audit_log.append(entry)

        # 超過上限時移除最舊的
        if len(self._audit_log) > self._max_audit_entries:
            self._audit_log = self._audit_log[-self._max_audit_entries:]


def _sanitize_params(params: Dict[str, Any]) -> Dict[str, Any]:
    """移除參數中的敏感資訊。"""
    sensitive_keys = {"password", "token", "secret", "api_key", "credential"}
    return {
        k: "[REDACTED]" if any(s in k.lower() for s in sensitive_keys) else v
        for k, v in params.items()
    }


def _strip_to_compact(response: CoachingResponse) -> CoachingResponse:
    """
    回傳 CoachingResponse 的 compact 副本。

    Compact 模式只保留決策相關欄位（action、score、rule_id、reason、
    policy_name、severity），將所有詳細指導欄位清空，以節省 token。
    原始物件不被修改。
    """
    return CoachingResponse(
        action=response.action,
        score=response.score,
        rule_id=response.rule_id,
        reason=response.reason,
        policy_name=response.policy_name,
        severity=response.severity,
        standard="",
        suggestions=[],
        examples=[],
        reasoning_chain=[],
        next_steps=[],
    )


# ═══════════════════════════════════════════
# 單例
# ═══════════════════════════════════════════

_manager: Optional[PolicyManager] = None


def get_policy_manager() -> PolicyManager:
    """取得全域 PolicyManager 單例。"""
    global _manager
    if not _manager:
        _manager = PolicyManager()
    return _manager


def reset_policy_manager() -> None:
    """重置單例（用於測試）。"""
    global _manager
    _manager = None
