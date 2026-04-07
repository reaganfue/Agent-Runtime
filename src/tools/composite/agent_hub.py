"""
agent_hub_tool — Agent 認知引擎對外入口
=======================================
Phase 3 T3.4.1 — L0 Primary Tool。

Actions:
- ask   → 核心入口：路由 + TRC-V-M 全鏈路執行
- plan  → 僅規劃（T 階段）
- verify → 僅驗收（V 階段）
- route → 語意路由測試
- list  → 列出可用 Agent
- info  → Agent 路由表與狀態
"""

from __future__ import annotations

import json
from typing import Any, Dict, Optional

from src.agents.executor import AgentExecutor, get_agent_executor
from src.agents.models import CognitivePlan
from src.agents.router import AgentRouter, get_agent_router
from src.runtime.watcher import RuntimeWatcher


# ═══════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════

def _dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2, default=str)


def _ok(action: str, data: Any) -> str:
    return _dumps({"status": "success", "action": action, "data": data})


def _err(action: str, error: str) -> str:
    return _dumps({"status": "error", "action": action, "error": error})


# ═══════════════════════════════════════════
# Action Handlers
# ═══════════════════════════════════════════

def _handle_ask(params: Dict[str, Any]) -> str:
    """ask — 完整 TRC-V-M 執行"""
    request = params.get("request", "").strip()
    if not request:
        return _err("ask", "缺少 'request' 參數")

    executor = get_agent_executor()
    response = executor.execute(
        request=request,
        context=params.get("context"),
        priority=params.get("priority", "P3"),
        agent_name=params.get("agent"),
        affected_files=params.get("affected_files"),
    )

    return _ok("ask", response.to_full() if response.is_success else {
        "status": response.status.value,
        "error": response.error,
        "warnings": response.warnings,
        "evidence": response.evidence_chain,
    })


def _handle_plan(params: Dict[str, Any]) -> str:
    """plan — 僅 T 階段規劃"""
    request = params.get("request", "").strip()
    if not request:
        return _err("plan", "缺少 'request' 參數")

    executor = get_agent_executor()
    plan = executor.plan_only(
        request=request,
        context=params.get("context"),
        priority=params.get("priority", "P3"),
        agent_name=params.get("agent"),
        affected_files=params.get("affected_files"),
    )

    return _ok("plan", plan.to_summary())


def _handle_verify(params: Dict[str, Any]) -> str:
    """verify — V 階段驗收"""
    plan_data = params.get("plan")
    if not plan_data:
        return _err("verify", "缺少 'plan' 參數（需提供 CognitivePlan 或 plan_id）")

    # 如果傳入的是 dict，嘗試構建 CognitivePlan
    if isinstance(plan_data, dict):
        try:
            plan = CognitivePlan(**plan_data)
        except Exception as e:
            return _err("verify", f"plan 格式錯誤：{e}")
    else:
        return _err("verify", "plan 必須是 JSON 物件")

    results = params.get("results", {})
    executor = get_agent_executor()
    verification = executor.verify_only(
        plan=plan,
        results=results,
        agent_name=params.get("agent"),
    )

    return _ok("verify", verification)


def _handle_route(params: Dict[str, Any]) -> str:
    """route — 語意路由測試"""
    request = params.get("request", "").strip()
    if not request:
        return _err("route", "缺少 'request' 參數")

    router = get_agent_router()
    result = router.route(request, context=params.get("context"))

    return _ok("route", {
        "result": result.to_summary(),
        "candidates": [
            {
                "agent": c.agent_name,
                "confidence": c.confidence,
                "reason": c.match_reason.value,
                "detail": c.match_detail,
            }
            for c in result.candidates
        ],
    })


def _handle_list(params: Dict[str, Any]) -> str:
    """list — 列出可用 Agent"""
    router = get_agent_router()
    route_table = router.get_route_table()

    return _ok("list", {
        "agents_count": route_table["agents_count"],
        "agents": route_table["agents"],
        "fallback_agent": route_table["fallback_agent"],
    })


def _handle_info(params: Dict[str, Any]) -> str:
    """info — 路由表與狀態"""
    router = get_agent_router()
    route_table = router.get_route_table()

    return _ok("info", route_table)


# ═══════════════════════════════════════════
# Action Dispatch
# ═══════════════════════════════════════════

_ACTION_MAP = {
    "ask": _handle_ask,
    "plan": _handle_plan,
    "verify": _handle_verify,
    "route": _handle_route,
    "list": _handle_list,
    "info": _handle_info,
}


# ═══════════════════════════════════════════
# MCP Registration
# ═══════════════════════════════════════════

def register_agent_hub_tool(mcp_server: Any) -> int:
    """
    註冊 agent_hub_tool。

    Returns:
        註冊的工具數量（1）
    """

    @mcp_server.tool()
    async def agent_hub_tool(action: str, params: Optional[Dict[str, Any]] = None) -> str:
        """Agent 認知引擎入口。

        Actions:
        - ask: 完整 TRC-V-M 執行（需要 request）
        - plan: 僅規劃 T 階段（需要 request）
        - verify: V 階段驗收（需要 plan + results）
        - route: 語意路由測試（需要 request）
        - list: 列出可用 Agent
        - info: 路由表與狀態

        Params (by action):
        - ask/plan/route: {request, context?, priority?, agent?, affected_files?}
        - verify: {plan, results?, agent?}
        - list/info: 無需參數
        """
        handler = _ACTION_MAP.get(action)
        if not handler:
            return _err(
                action,
                f"未知的 action '{action}'，可用：{', '.join(_ACTION_MAP.keys())}",
            )
        return handler(params or {})

    return 1
