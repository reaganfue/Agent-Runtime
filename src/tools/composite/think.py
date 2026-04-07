"""
think_tool — 認知思考工具（sequential_thinking 升級版）
=====================================================
Phase 3 T3.4.2 — 保持向下相容，內部走 CognitiveAgent。

Actions:
- think    → 結構化思考（向下相容 sequential_thinking 參數）
- plan     → 快速規劃（T 階段）
- assess   → 風險評估
- compare  → 方案比較
- decompose → 任務拆解
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from src.agents.cognitive import CognitiveAgent
from src.agents.executor import get_agent_executor
from src.agents.models import DeliveryTier
from src.agents.router import get_agent_router
from src.runtime.models import AgentDefinition, GovernanceConfig


# ═══════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════

def _dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2, default=str)


def _ok(action: str, data: Any) -> str:
    return _dumps({"status": "success", "action": action, "data": data})


def _err(action: str, error: str) -> str:
    return _dumps({"status": "error", "action": action, "error": error})


def _get_cognitive_agent(agent_name: Optional[str] = None) -> CognitiveAgent:
    """取得 CognitiveAgent（如有指定 agent_name 則路由）"""
    router = get_agent_router()

    if agent_name:
        # 直接查找
        for name in router.indexed_agents:
            if name == agent_name:
                executor = get_agent_executor()
                agent_def = executor._agents.get(name)
                if agent_def:
                    return CognitiveAgent(agent_def)

    # 使用預設 Agent
    default_def = AgentDefinition(
        name="general",
        display_name="通用認知代理",
        description="通用思考輔助",
        governance=GovernanceConfig(),
    )
    return CognitiveAgent(default_def)


# ═══════════════════════════════════════════
# Action Handlers
# ═══════════════════════════════════════════

def _handle_think(params: Dict[str, Any]) -> str:
    """think — 結構化思考（向下相容 sequential_thinking）"""
    thought = params.get("thought", params.get("request", "")).strip()
    if not thought:
        return _err("think", "缺少 'thought' 或 'request' 參數")

    agent = _get_cognitive_agent(params.get("agent"))

    # 執行 plan 作為結構化思考
    plan = agent.plan(
        objective=thought,
        context=params.get("context"),
        priority=params.get("priority", "P3"),
        affected_files=params.get("affected_files", []),
    )

    return _ok("think", {
        "thought_recorded": {
            "objective": plan.objective,
            "agent": plan.agent_name,
            "plan_id": plan.plan_id,
        },
        "plan": plan.to_summary(),
        "risk": plan.risk_assessment.to_summary(),
        "steps": [
            {
                "phase": s.phase.value,
                "description": s.description,
                "gate": s.gate,
            }
            for s in plan.task_breakdown.steps
        ],
        "next_thought_needed": True,
        "tool_hints": plan.task_breakdown.steps[0].tools if plan.task_breakdown.steps else [],
    })


def _handle_plan(params: Dict[str, Any]) -> str:
    """plan — 快速規劃"""
    request = params.get("request", "").strip()
    if not request:
        return _err("plan", "缺少 'request' 參數")

    agent = _get_cognitive_agent(params.get("agent"))
    plan = agent.plan(
        objective=request,
        context=params.get("context"),
        priority=params.get("priority", "P3"),
        affected_files=params.get("affected_files", []),
    )

    return _ok("plan", plan.to_summary())


def _handle_assess(params: Dict[str, Any]) -> str:
    """assess — 風險評估"""
    description = params.get("description", params.get("request", "")).strip()
    if not description:
        return _err("assess", "缺少 'description' 參數")

    agent = _get_cognitive_agent(params.get("agent"))
    risk = agent.assess(
        description=description,
        affected_files=params.get("affected_files", []),
        affected_modules=params.get("affected_modules", []),
    )

    return _ok("assess", risk.to_summary())


def _handle_compare(params: Dict[str, Any]) -> str:
    """compare — 方案比較"""
    question = params.get("question", "").strip()
    if not question:
        return _err("compare", "缺少 'question' 參數")

    options = params.get("options", [])
    if not options or not isinstance(options, list):
        return _err("compare", "缺少 'options' 參數（需為 list）")

    agent = _get_cognitive_agent(params.get("agent"))
    result = agent.compare(question=question, options=options)

    return _ok("compare", {
        "question": result.question,
        "recommended": result.recommended,
        "reasoning": result.reasoning,
        "options": [
            {
                "name": o.name,
                "pros": o.pros,
                "cons": o.cons,
                "risk_score": o.risk_score,
                "recommendation_score": o.recommendation_score,
            }
            for o in result.options
        ],
    })


def _handle_decompose(params: Dict[str, Any]) -> str:
    """decompose — 任務拆解"""
    objective = params.get("objective", params.get("request", "")).strip()
    if not objective:
        return _err("decompose", "缺少 'objective' 參數")

    agent = _get_cognitive_agent(params.get("agent"))
    breakdown = agent.decompose(
        objective=objective,
        priority=params.get("priority", "P3"),
        affected_files=params.get("affected_files", []),
    )

    return _ok("decompose", {
        "objective": breakdown.objective,
        "priority": breakdown.priority,
        "tier": breakdown.delivery_tier.value,
        "total_effort": breakdown.total_estimated_effort,
        "steps": [
            {
                "phase": s.phase.value,
                "description": s.description,
                "tools": s.tools,
                "gate": s.gate,
                "effort": s.estimated_effort,
            }
            for s in breakdown.steps
        ],
    })


# ═══════════════════════════════════════════
# Action Dispatch
# ═══════════════════════════════════════════

_ACTION_MAP = {
    "think": _handle_think,
    "plan": _handle_plan,
    "assess": _handle_assess,
    "compare": _handle_compare,
    "decompose": _handle_decompose,
}


# ═══════════════════════════════════════════
# MCP Registration
# ═══════════════════════════════════════════

def register_think_tool(mcp_server: Any) -> int:
    """
    註冊 think_tool。

    Returns:
        註冊的工具數量（1）
    """

    @mcp_server.tool()
    async def think_tool(action: str, params: Optional[Dict[str, Any]] = None) -> str:
        """認知思考工具 — sequential_thinking 升級版。

        Actions:
        - think: 結構化思考（向下相容 sequential_thinking）
        - plan: 快速規劃（T 階段）
        - assess: 風險評估
        - compare: 方案比較（需要 question + options）
        - decompose: 任務拆解

        Params (by action):
        - think/plan: {request/thought, context?, priority?, agent?, affected_files?}
        - assess: {description, affected_files?, affected_modules?}
        - compare: {question, options: [{name, pros, cons, effort}]}
        - decompose: {objective, priority?, affected_files?}
        """
        handler = _ACTION_MAP.get(action)
        if not handler:
            return _err(
                action,
                f"未知的 action '{action}'，可用：{', '.join(_ACTION_MAP.keys())}",
            )
        return handler(params or {})

    return 1
