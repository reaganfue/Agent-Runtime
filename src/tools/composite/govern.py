"""
複合治理工具 (Composite Govern Tool) v4.0
========================================
教練式治理引擎的 MCP 工具入口。

Actions:
  - check:   預檢「我能做 X 嗎？」→ CoachingResponse
  - explain: 解釋某條規則的完整內容
  - audit:   查看審計記錄
  - score:   對一個操作進行合規評分
  - mode:    查看/切換治理模式（coaching / strict / permissive）
  - stats:   查看治理統計摘要
"""

from __future__ import annotations

import json
from typing import Any, Dict, Literal, Optional

from src.utils import get_logger
from src.policy.manager import get_policy_manager
from src.policy.models import CoachingMode

logger = get_logger(__name__)

GovernAction = Literal[
    "check",
    "explain",
    "audit",
    "score",
    "mode",
    "stats",
]


def _ok(action: str, data: Any) -> str:
    """統一成功回應信封。"""
    return json.dumps({
        "status": "success",
        "action": action,
        "data": data,
    }, ensure_ascii=False, indent=2, default=str)


def _err(action: str, error: str) -> str:
    """統一錯誤回應信封。"""
    return json.dumps({
        "status": "error",
        "action": action,
        "error": error,
    }, ensure_ascii=False, indent=2)


# ═══════════════════════════════════════════
# Action Handlers
# ═══════════════════════════════════════════

def _handle_check(params: Dict[str, Any]) -> str:
    """
    預檢：「我能做 X 嗎？」

    params:
      - tool: 工具名稱（必填）
      - action: 操作名稱（選填）
      - query: 查詢內容（選填，例如 SQL）
      - params: 其他參數（選填）
    """
    tool_name = params.get("tool", "")
    if not tool_name:
        return _err("check", "缺少必要參數 'tool'（工具名稱）")

    action_name = params.get("action", "")
    extra_params = params.get("params", {})

    # 如果有 query 參數，加入 extra_params
    if "query" in params:
        extra_params["query"] = params["query"]

    manager = get_policy_manager()
    response = manager.check(tool_name, action_name, extra_params)

    return _ok("check", {
        "tool": tool_name,
        "action": action_name,
        "result": response.to_full(),
        "allowed": response.is_allowed,
        "score": response.score,
        "summary": f"{'✅ 允許' if response.is_allowed else '❌ 拒絕'}: {response.reason}" if response.reason else "✅ 允許",
    })


def _handle_explain(params: Dict[str, Any]) -> str:
    """
    解釋某條規則。

    params:
      - rule_id: 規則 ID（必填）
    """
    rule_id = params.get("rule_id", "")
    if not rule_id:
        # 列出所有規則 ID
        manager = get_policy_manager()
        all_rules = []
        for policy_def in manager.loaded_policies.values():
            for rule in policy_def.rules:
                all_rules.append({
                    "rule_id": rule.id,
                    "description": rule.description,
                    "severity": rule.severity,
                    "policy": policy_def.name,
                })
        return _ok("explain", {
            "message": "請指定 rule_id。以下是所有可用規則：",
            "rules": all_rules,
        })

    manager = get_policy_manager()
    detail = manager.explain_rule(rule_id)

    if detail is None:
        return _err("explain", f"找不到規則 '{rule_id}'")

    return _ok("explain", detail)


def _handle_audit(params: Dict[str, Any]) -> str:
    """
    查看審計記錄。

    params:
      - limit: 數量限制（預設 20）
      - tool: 篩選工具名稱（選填）
      - action_filter: 篩選 action 結果（allow/deny/approve）
    """
    limit = params.get("limit", 20)
    tool_filter = params.get("tool", None)
    action_filter = params.get("action_filter", None)

    manager = get_policy_manager()
    records = manager.get_audit_log(
        limit=limit,
        tool_filter=tool_filter,
        action_filter=action_filter,
    )

    return _ok("audit", {
        "total_in_memory": manager.audit_count,
        "returned": len(records),
        "records": records,
    })


def _handle_score(params: Dict[str, Any]) -> str:
    """
    對一個操作進行合規評分。

    params:
      - tool: 工具名稱（必填）
      - params: 操作參數（選填）
    """
    tool_name = params.get("tool", "")
    if not tool_name:
        return _err("score", "缺少必要參數 'tool'（工具名稱）")

    extra_params = params.get("params", {})
    if "query" in params:
        extra_params["query"] = params["query"]

    manager = get_policy_manager()
    score_val = manager.score(tool_name, extra_params)

    return _ok("score", {
        "tool": tool_name,
        "score": score_val,
        "grade": _score_to_grade(score_val),
        "interpretation": _score_interpretation(score_val),
    })


def _handle_mode(params: Dict[str, Any]) -> str:
    """
    查看或切換治理模式。

    params:
      - set: 目標模式（選填：coaching / strict / permissive）
    """
    manager = get_policy_manager()
    target = params.get("set", "")

    if target:
        try:
            new_mode = CoachingMode(target.lower())
            old_mode = manager.coaching_mode
            manager.coaching_mode = new_mode
            return _ok("mode", {
                "previous": old_mode.value,
                "current": new_mode.value,
                "message": f"治理模式已從 {old_mode.value} 切換至 {new_mode.value}",
            })
        except ValueError:
            return _err("mode", f"無效的模式 '{target}'。可用模式: coaching, strict, permissive")

    return _ok("mode", {
        "current": manager.coaching_mode.value,
        "available": [m.value for m in CoachingMode],
        "description": {
            "coaching": "教練式：回傳完整建議（預設）",
            "strict": "嚴格式：deny 就中斷，不給建議",
            "permissive": "寬鬆式：全部 allow，僅記錄審計",
        },
    })


def _handle_stats(params: Dict[str, Any]) -> str:
    """查看治理統計摘要。"""
    manager = get_policy_manager()
    policies = manager.loaded_policies

    total_rules = sum(len(p.rules) for p in policies.values())
    scopes = list(set(p.scope for p in policies.values()))

    return _ok("stats", {
        "coaching_mode": manager.coaching_mode.value,
        "loaded_policies": len(policies),
        "total_rules": total_rules,
        "scopes": scopes,
        "audit_entries": manager.audit_count,
        "policies": [
            {
                "name": p.name,
                "display_name": p.display_name,
                "scope": p.scope,
                "enforcement": p.enforcement.value,
                "rules_count": len(p.rules),
            }
            for p in policies.values()
        ],
    })


# ═══════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════

def _score_to_grade(score: float) -> str:
    if score >= 0.9:
        return "A"
    elif score >= 0.7:
        return "B"
    elif score >= 0.5:
        return "C"
    elif score >= 0.3:
        return "D"
    return "F"


def _score_interpretation(score: float) -> str:
    if score >= 0.9:
        return "完全合規，可以放心執行"
    elif score >= 0.7:
        return "大致合規，建議檢查細節"
    elif score >= 0.5:
        return "部分合規，需要修正"
    elif score >= 0.3:
        return "嚴重違規，必須修正後重試"
    return "完全不合規，操作被拒絕"


# ═══════════════════════════════════════════
# Action Router
# ═══════════════════════════════════════════

_ACTION_MAP = {
    "check": _handle_check,
    "explain": _handle_explain,
    "audit": _handle_audit,
    "score": _handle_score,
    "mode": _handle_mode,
    "stats": _handle_stats,
}


# ═══════════════════════════════════════════
# Registration
# ═══════════════════════════════════════════

def register_govern_tool(mcp_server: Any) -> int:
    """
    註冊 govern_tool 到 MCP Server。

    Returns:
        註冊的工具數量
    """

    @mcp_server.tool()
    async def govern_tool(
        action: GovernAction,
        params: Dict[str, Any] = {},
    ) -> str:
        """
        [Composite Govern Tool] 教練式治理引擎。

        Args:
            action: 操作類型
                - check: 預檢「我能做 X 嗎？」→ 教練式回應（params: {tool, action?, query?, params?}）
                - explain: 解釋某條規則的完整內容（params: {rule_id}）
                - audit: 查看審計記錄（params: {limit?, tool?, action_filter?}）
                - score: 對一個操作進行合規評分（params: {tool, params?, query?}）
                - mode: 查看/切換治理模式（params: {set?: "coaching"|"strict"|"permissive"}）
                - stats: 查看治理統計摘要
            params: 操作參數（依 action 不同而異）

        Returns:
            JSON 格式的統一回應信封
        """
        handler = _ACTION_MAP.get(action)
        if not handler:
            return _err(action, f"未知的 action: {action}")

        try:
            return handler(params)
        except Exception as e:
            logger.error("govern_tool_error", action=action, error=str(e))
            return _err(action, f"執行失敗: {str(e)}")

    return 1  # 註冊了 1 個工具
