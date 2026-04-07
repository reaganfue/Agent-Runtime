"""
Tests for src/tools/composite/runtime_tool.py
=============================================
驗證 runtime_tool MCP 複合工具的正確性。
"""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.tools.composite.runtime_tool import register_runtime_tool


SAMPLE_AGENT_MD = """---
kind: agent
name: rt_test
display_name: RT Test Agent
description: Runtime tool test agent
version: "4.0"
tags: [test]
triggers:
  keywords: [test]
governance:
  invariants: ["must test"]
  checklist: ["did I test?"]
  risk_level: low
capabilities:
  tools_allowed: [search_tool]
  tools_denied: []
  max_iterations: 5
output:
  format: markdown
---
# RT Test Agent
Body here.
"""

SAMPLE_POLICY_MD = """---
kind: policy
name: rt_policy
display_name: RT Test Policy
description: Test policy
version: "4.0"
scope: global
enforcement: coaching
rules:
  - id: rule-1
    description: test rule
    severity: warning
---
# RT Policy
Body.
"""

SAMPLE_WORKFLOW_MD = """---
kind: workflow
name: rt_workflow
display_name: RT Test Workflow
description: Test workflow
version: "4.0"
steps:
  - id: step-1
    name: Step One
    actions: ["do thing"]
    gate: "done"
flow:
  max_retries: 1
---
# RT Workflow
Body.
"""


@pytest.fixture
def tmp_runtime(tmp_path):
    agents = tmp_path / "agents"
    policies = tmp_path / "policies"
    workflows = tmp_path / "workflows"
    agents.mkdir()
    policies.mkdir()
    workflows.mkdir()
    (agents / "rt_test.md").write_text(SAMPLE_AGENT_MD, encoding="utf-8")
    (policies / "rt_policy.md").write_text(SAMPLE_POLICY_MD, encoding="utf-8")
    (workflows / "rt_workflow.md").write_text(SAMPLE_WORKFLOW_MD, encoding="utf-8")
    return tmp_path


@pytest.fixture
def mock_server():
    server = MagicMock()
    tools = {}
    server.tool = lambda: (lambda f: tools.update({f.__name__: f}) or f)
    server.tools = tools
    return server


@pytest.fixture
def runtime_tool(mock_server, tmp_runtime):
    """Register and return the runtime_tool with patched runtime dir"""
    import src.tools.composite.runtime_tool as rt_module

    # Reset module-level singletons
    rt_module._parser = None
    rt_module._watcher = None

    with patch.object(rt_module, "_get_runtime_dir", return_value=tmp_runtime):
        register_runtime_tool(mock_server)
        tool = mock_server.tools["runtime_tool"]

        yield tool

        # Cleanup
        if rt_module._watcher:
            rt_module._watcher.stop()
        rt_module._parser = None
        rt_module._watcher = None


class TestRuntimeToolInfo:

    @pytest.mark.asyncio
    async def test_info(self, runtime_tool):
        result = json.loads(await runtime_tool(action="info", params={}))
        assert result["status"] == "success"
        data = result["data"]
        assert data["counts"]["agents"] == 1
        assert data["counts"]["policies"] == 1
        assert data["counts"]["workflows"] == 1
        assert data["counts"]["total"] == 3


class TestRuntimeToolListAgents:

    @pytest.mark.asyncio
    async def test_list_agents(self, runtime_tool):
        result = json.loads(await runtime_tool(action="list_agents", params={}))
        assert result["status"] == "success"
        agents = result["data"]["agents"]
        assert len(agents) == 1
        assert agents[0]["name"] == "rt_test"
        assert agents[0]["priority"] == 50


class TestRuntimeToolListPolicies:

    @pytest.mark.asyncio
    async def test_list_policies(self, runtime_tool):
        result = json.loads(await runtime_tool(action="list_policies", params={}))
        assert result["status"] == "success"
        policies = result["data"]["policies"]
        assert len(policies) == 1
        assert policies[0]["name"] == "rt_policy"


class TestRuntimeToolListWorkflows:

    @pytest.mark.asyncio
    async def test_list_workflows(self, runtime_tool):
        result = json.loads(await runtime_tool(action="list_workflows", params={}))
        assert result["status"] == "success"
        workflows = result["data"]["workflows"]
        assert len(workflows) == 1
        assert workflows[0]["name"] == "rt_workflow"


class TestRuntimeToolGetDefinition:

    @pytest.mark.asyncio
    async def test_get_agent(self, runtime_tool):
        result = json.loads(await runtime_tool(
            action="get_definition",
            params={"kind": "agent", "name": "rt_test"},
        ))
        assert result["status"] == "success"
        data = result["data"]
        assert data["name"] == "rt_test"
        assert data["body"].startswith("# RT Test Agent")

    @pytest.mark.asyncio
    async def test_get_nonexistent(self, runtime_tool):
        result = json.loads(await runtime_tool(
            action="get_definition",
            params={"kind": "agent", "name": "nope"},
        ))
        assert result["status"] == "error"


class TestRuntimeToolValidate:

    @pytest.mark.asyncio
    async def test_validate_by_name(self, runtime_tool):
        result = json.loads(await runtime_tool(
            action="validate",
            params={"kind": "agent", "name": "rt_test"},
        ))
        assert result["status"] == "success"
        assert result["data"]["valid"] is True

    @pytest.mark.asyncio
    async def test_validate_content(self, runtime_tool):
        result = json.loads(await runtime_tool(
            action="validate",
            params={"content": SAMPLE_AGENT_MD, "kind": "agent"},
        ))
        assert result["status"] == "success"
        assert result["data"]["valid"] is True

    @pytest.mark.asyncio
    async def test_validate_bad_content(self, runtime_tool):
        result = json.loads(await runtime_tool(
            action="validate",
            params={"content": "no frontmatter here"},
        ))
        assert result["status"] == "success"
        assert result["data"]["valid"] is False


class TestRuntimeToolCreateAgent:

    @pytest.mark.asyncio
    async def test_create_agent(self, runtime_tool, tmp_runtime):
        result = json.loads(await runtime_tool(
            action="create_agent",
            params={"name": "new_agent", "display_name": "New Agent", "description": "Fresh"},
        ))
        assert result["status"] == "success"
        assert result["data"]["created"] is True
        assert (tmp_runtime / "agents" / "new_agent.md").exists()

    @pytest.mark.asyncio
    async def test_create_duplicate(self, runtime_tool):
        result = json.loads(await runtime_tool(
            action="create_agent",
            params={"name": "rt_test"},  # Already exists
        ))
        assert result["status"] == "error"


class TestRuntimeToolUpdateDefinition:

    @pytest.mark.asyncio
    async def test_update_agent(self, runtime_tool, tmp_runtime):
        new_content = SAMPLE_AGENT_MD.replace("RT Test Agent", "Updated Agent")
        result = json.loads(await runtime_tool(
            action="update_definition",
            params={"kind": "agent", "name": "rt_test", "content": new_content},
        ))
        assert result["status"] == "success"
        assert result["data"]["updated"] is True

        # Verify file was written
        content = (tmp_runtime / "agents" / "rt_test.md").read_text()
        assert "Updated Agent" in content

    @pytest.mark.asyncio
    async def test_update_invalid_content(self, runtime_tool):
        result = json.loads(await runtime_tool(
            action="update_definition",
            params={"kind": "agent", "name": "rt_test", "content": "no frontmatter"},
        ))
        assert result["status"] == "success"
        assert result["data"]["updated"] is False


class TestRuntimeToolReload:

    @pytest.mark.asyncio
    async def test_reload(self, runtime_tool):
        result = json.loads(await runtime_tool(action="reload", params={}))
        assert result["status"] == "success"
        assert result["data"]["reloaded"] is True
        assert result["data"]["summary"]["counts"]["total"] == 3


class TestRuntimeToolUnknownAction:

    @pytest.mark.asyncio
    async def test_unknown_action(self, runtime_tool):
        result = json.loads(await runtime_tool(action="does_not_exist", params={}))
        assert result["status"] == "error"
