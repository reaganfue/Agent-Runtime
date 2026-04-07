"""
agent_hub_tool + think_tool 整合測試
====================================
Phase 3 T3.5.4 — 對外暴露工具的功能測試。
"""

from __future__ import annotations

import json
import pytest
from unittest.mock import MagicMock

from src.tools.composite.agent_hub import (
    register_agent_hub_tool,
    _handle_ask,
    _handle_plan,
    _handle_verify,
    _handle_route,
    _handle_list,
    _handle_info,
)
from src.tools.composite.think import (
    register_think_tool,
    _handle_think,
    _handle_assess,
    _handle_compare,
    _handle_decompose,
)
from src.agents.executor import reset_agent_executor, get_agent_executor
from src.agents.router import reset_agent_router, get_agent_router
from src.runtime.models import (
    AgentDefinition,
    DecisionRules,
    GovernanceConfig,
    RuntimeManifest,
    TriggerConfig,
)


# ═══════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════

def parse(result: str) -> dict:
    return json.loads(result)


@pytest.fixture(autouse=True)
def setup_agents():
    """為每個測試設定 Agent 環境"""
    reset_agent_router()
    reset_agent_executor()

    agents = {
        "architect": AgentDefinition(
            name="architect",
            display_name="架構師",
            triggers=TriggerConfig(keywords=["架構", "設計"]),
            decision_rules=DecisionRules(priority=80),
            governance=GovernanceConfig(checklist=["通過測試"]),
        ),
        "feature_dev": AgentDefinition(
            name="feature_dev",
            display_name="開發者",
            triggers=TriggerConfig(keywords=["feature", "新功能"]),
            decision_rules=DecisionRules(priority=60),
        ),
    }
    manifest = RuntimeManifest(agents=agents)
    get_agent_router(manifest)
    get_agent_executor(manifest)
    yield
    reset_agent_router()
    reset_agent_executor()


# ═══════════════════════════════════════════
# agent_hub_tool
# ═══════════════════════════════════════════

class TestAgentHubAsk:
    """agent_hub_tool ask action"""

    def test_ask_basic(self):
        result = parse(_handle_ask({"request": "設計一個 API"}))
        assert result["status"] == "success"
        assert result["action"] == "ask"
        assert "data" in result

    def test_ask_missing_request(self):
        result = parse(_handle_ask({}))
        assert result["status"] == "error"

    def test_ask_with_priority(self):
        result = parse(_handle_ask({"request": "task", "priority": "P1"}))
        assert result["status"] == "success"


class TestAgentHubPlan:
    """agent_hub_tool plan action"""

    def test_plan_basic(self):
        result = parse(_handle_plan({"request": "新增功能"}))
        assert result["status"] == "success"
        assert "data" in result
        assert "plan_id" in result["data"]

    def test_plan_missing_request(self):
        result = parse(_handle_plan({}))
        assert result["status"] == "error"


class TestAgentHubVerify:
    """agent_hub_tool verify action"""

    def test_verify_basic(self):
        result = parse(_handle_verify({
            "plan": {
                "objective": "test",
                "agent_name": "architect",
                "success_criteria": ["通過測試"],
            },
            "results": {"all_criteria_passed": True, "tests_passed": True},
        }))
        assert result["status"] == "success"

    def test_verify_missing_plan(self):
        result = parse(_handle_verify({}))
        assert result["status"] == "error"

    def test_verify_invalid_plan(self):
        result = parse(_handle_verify({"plan": "not_a_dict"}))
        assert result["status"] == "error"


class TestAgentHubRoute:
    """agent_hub_tool route action"""

    def test_route_basic(self):
        result = parse(_handle_route({"request": "架構設計"}))
        assert result["status"] == "success"
        assert "result" in result["data"]
        assert "candidates" in result["data"]

    def test_route_missing_request(self):
        result = parse(_handle_route({}))
        assert result["status"] == "error"


class TestAgentHubList:
    """agent_hub_tool list action"""

    def test_list(self):
        result = parse(_handle_list({}))
        assert result["status"] == "success"
        assert result["data"]["agents_count"] == 2


class TestAgentHubInfo:
    """agent_hub_tool info action"""

    def test_info(self):
        result = parse(_handle_info({}))
        assert result["status"] == "success"
        assert "agents_count" in result["data"]


class TestAgentHubRegistration:
    """工具註冊測試"""

    def test_register(self):
        mock_server = MagicMock()
        mock_server.tool.return_value = lambda f: f
        count = register_agent_hub_tool(mock_server)
        assert count == 1


# ═══════════════════════════════════════════
# think_tool
# ═══════════════════════════════════════════

class TestThinkToolThink:
    """think_tool think action"""

    def test_think_basic(self):
        result = parse(_handle_think({"thought": "設計快取策略"}))
        assert result["status"] == "success"
        assert "thought_recorded" in result["data"]
        assert "steps" in result["data"]
        assert "tool_hints" in result["data"]

    def test_think_with_request_alias(self):
        """向下相容：request 參數別名"""
        result = parse(_handle_think({"request": "分析需求"}))
        assert result["status"] == "success"

    def test_think_missing_param(self):
        result = parse(_handle_think({}))
        assert result["status"] == "error"


class TestThinkToolAssess:
    """think_tool assess action"""

    def test_assess_basic(self):
        result = parse(_handle_assess({"description": "重構 middleware"}))
        assert result["status"] == "success"
        assert "risk_score" in result["data"]

    def test_assess_with_files(self):
        result = parse(_handle_assess({
            "description": "修改",
            "affected_files": ["src/core/auth.py"],
        }))
        assert result["status"] == "success"


class TestThinkToolCompare:
    """think_tool compare action"""

    def test_compare_basic(self):
        result = parse(_handle_compare({
            "question": "A or B?",
            "options": [
                {"name": "A", "pros": ["good"], "cons": []},
                {"name": "B", "pros": [], "cons": ["bad"]},
            ],
        }))
        assert result["status"] == "success"
        assert result["data"]["recommended"] == "A"

    def test_compare_missing_params(self):
        result = parse(_handle_compare({}))
        assert result["status"] == "error"

    def test_compare_missing_options(self):
        result = parse(_handle_compare({"question": "?"}))
        assert result["status"] == "error"


class TestThinkToolDecompose:
    """think_tool decompose action"""

    def test_decompose_basic(self):
        result = parse(_handle_decompose({"objective": "新增 MCP 工具"}))
        assert result["status"] == "success"
        assert len(result["data"]["steps"]) == 5
        phases = [s["phase"] for s in result["data"]["steps"]]
        assert "T" in phases and "V" in phases and "M" in phases


class TestThinkToolRegistration:
    """工具註冊測試"""

    def test_register(self):
        mock_server = MagicMock()
        mock_server.tool.return_value = lambda f: f
        count = register_think_tool(mock_server)
        assert count == 1
