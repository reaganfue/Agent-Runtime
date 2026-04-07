"""
Policy Models v4.0
==================
教練式治理引擎的核心資料模型。

向下相容：保留 v3 的 PolicyAction, PolicyResult, PolicyRule, PolicySet。
新增：CoachingResponse, CoachingExample, AuditEntry — 教練式回應與審計。

設計原則：
- CoachingResponse 是 PolicyResult 的超集，既有消費者無需修改
- 從 runtime/policies/*.md 的 CoachingDetail 橋接到 CoachingResponse
- AuditEntry 記錄每次治理評估的完整軌跡
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ═══════════════════════════════════════════
# Enums（向下相容）
# ═══════════════════════════════════════════

class RiskLevel(str, Enum):
    """操作風險等級"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class PolicyAction(str, Enum):
    """政策執行動作"""
    ALLOW = "allow"
    DENY = "deny"
    REQUIRE_APPROVAL = "approve"


class CoachingMode(str, Enum):
    """治理模式"""
    COACHING = "coaching"     # 教練式：回傳完整建議（預設）
    STRICT = "strict"         # 嚴格式：deny 就中斷，不給建議
    PERMISSIVE = "permissive" # 寬鬆式：全部 allow，僅記錄審計


# ═══════════════════════════════════════════
# v3 Models（向下相容，保留原介面）
# ═══════════════════════════════════════════

class PolicyRule(BaseModel):
    """
    單一政策規則（v3 格式，用於 JSON 載入）。
    """
    id: str = Field(..., description="規則 ID")
    name: str = Field(default="", description="規則名稱")
    description: str = ""
    scope: str = Field(default="global", description="適用範圍")
    resource_pattern: str = Field(default="", description="資源匹配模式")
    tool_actions: List[str] = Field(default_factory=list, description="適用的工具操作")
    risk_level: RiskLevel = Field(default=RiskLevel.HIGH)
    enforcement: PolicyAction = Field(default=PolicyAction.REQUIRE_APPROVAL)


class PolicySet(BaseModel):
    """政策集合（v3 格式）"""
    version: str = "1.0"
    rules: List[PolicyRule] = []


class PolicyResult:
    """
    決策結果（v3 格式，向下相容）。
    CoachingResponse 可透過 to_legacy_result() 轉換為此格式。
    """
    def __init__(
        self,
        action: PolicyAction,
        rule: Optional[PolicyRule] = None,
        reason: str = "",
    ):
        self.action = action
        self.rule = rule
        self.reason = reason


# ═══════════════════════════════════════════
# v4 Models — 教練式治理
# ═══════════════════════════════════════════

class CoachingExample(BaseModel):
    """Before / After 範例"""
    before: str = Field(..., description="修改前（錯誤示範）")
    after: str = Field(..., description="修改後（正確示範）")
    explanation: str = Field(default="", description="說明")


class CoachingResponse(BaseModel):
    """
    教練式治理回應 — PolicyResult 的 v4 超集。

    不只告訴你「不行」，還教你怎麼通過。

    欄位說明：
    - action: 決策（allow / deny / approve）
    - score: 合規分數（0.0 = 完全不合規, 1.0 = 完全合規）
    - rule_id: 觸發的規則 ID（對應 .md 檔案中的 rules[].id）
    - reason: 為什麼不通過
    - standard: 對應的合規標準（來自 .md 的 coaching.standard）
    - suggestions: 修正建議列表
    - examples: Before / After 範例列表
    - reasoning_chain: 推理過程（每步一個字串）
    - next_steps: AI 接下來該做什麼
    - policy_name: 來源 policy 名稱
    - severity: 規則嚴重程度
    """
    action: PolicyAction = PolicyAction.ALLOW
    score: float = Field(default=1.0, ge=0.0, le=1.0)
    rule_id: str = Field(default="", description="觸發的規則 ID")
    reason: str = Field(default="", description="判定理由")
    standard: str = Field(default="", description="對應的合規標準")
    suggestions: List[str] = Field(default_factory=list, description="修正建議")
    examples: List[CoachingExample] = Field(default_factory=list, description="範例")
    reasoning_chain: List[str] = Field(default_factory=list, description="推理過程")
    next_steps: List[str] = Field(default_factory=list, description="建議的下一步")
    policy_name: str = Field(default="", description="來源 policy")
    severity: str = Field(default="warning", description="規則嚴重程度")

    @property
    def is_allowed(self) -> bool:
        """是否允許執行"""
        return self.action == PolicyAction.ALLOW

    @property
    def is_denied(self) -> bool:
        """是否被拒絕"""
        return self.action == PolicyAction.DENY

    @property
    def needs_approval(self) -> bool:
        """是否需要人工確認"""
        return self.action == PolicyAction.REQUIRE_APPROVAL

    def to_legacy_result(self) -> PolicyResult:
        """轉換為 v3 PolicyResult（向下相容）"""
        return PolicyResult(
            action=self.action,
            rule=None,
            reason=self.reason,
        )

    def to_compact(self) -> Dict[str, Any]:
        """
        Compact 輸出 — 僅保留決策與一句話理由。

        用於低優先級任務或 token 敏感路徑，省略 standard、
        suggestions、examples、reasoning_chain、next_steps。
        """
        return {
            "action": self.action.value,
            "reason": self.reason,
        }

    def to_summary(self) -> Dict[str, Any]:
        """精簡摘要（Tier 3 交付用）"""
        return {
            "action": self.action.value,
            "score": self.score,
            "rule_id": self.rule_id,
            "reason": self.reason,
        }

    def to_full(self) -> Dict[str, Any]:
        """完整輸出（Tier 1 交付用）"""
        return self.model_dump(mode="json")


class MergedCoachingResponse(BaseModel):
    """
    多規則合併後的教練式回應。

    當多條規則同時命中時，合併建議並取最嚴格的 action。
    """
    action: PolicyAction = PolicyAction.ALLOW
    overall_score: float = Field(default=1.0, ge=0.0, le=1.0)
    responses: List[CoachingResponse] = Field(default_factory=list)
    total_rules_checked: int = 0
    total_rules_triggered: int = 0

    @property
    def is_allowed(self) -> bool:
        return self.action == PolicyAction.ALLOW

    @property
    def all_suggestions(self) -> List[str]:
        """合併所有建議（去重）"""
        seen: set[str] = set()
        result: List[str] = []
        for r in self.responses:
            for s in r.suggestions:
                if s not in seen:
                    seen.add(s)
                    result.append(s)
        return result

    @property
    def all_reasons(self) -> List[str]:
        """合併所有理由"""
        return [r.reason for r in self.responses if r.reason]

    def to_legacy_result(self) -> PolicyResult:
        """轉換為 v3 PolicyResult"""
        reasons = self.all_reasons
        reason_text = "; ".join(reasons) if reasons else "通過所有規則"
        return PolicyResult(
            action=self.action,
            rule=None,
            reason=reason_text,
        )


class AuditEntry(BaseModel):
    """
    審計軌跡條目 — 記錄每次治理評估。
    """
    id: str = Field(default="", description="審計 ID（自動生成）")
    timestamp: datetime = Field(default_factory=datetime.now)
    tool_name: str = Field(..., description="被評估的工具名稱")
    action_name: str = Field(default="", description="操作名稱")
    request_params: Dict[str, Any] = Field(default_factory=dict, description="請求參數")
    response: CoachingResponse = Field(
        default_factory=CoachingResponse,
        description="治理回應",
    )
    session_id: Optional[str] = Field(default=None, description="會話 ID")
    coaching_mode: CoachingMode = Field(
        default=CoachingMode.COACHING,
        description="當時的治理模式",
    )

    def to_record(self) -> Dict[str, Any]:
        """轉為可持久化的 dict"""
        return {
            "id": self.id,
            "timestamp": self.timestamp.isoformat(),
            "tool_name": self.tool_name,
            "action_name": self.action_name,
            "request_params": self.request_params,
            "score": self.response.score,
            "action": self.response.action.value,
            "rule_id": self.response.rule_id,
            "reason": self.response.reason,
            "coaching_mode": self.coaching_mode.value,
            "session_id": self.session_id,
        }
