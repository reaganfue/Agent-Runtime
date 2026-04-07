# Verify Feature_SequentialThinking (Migration 20260111)
###
# [Imports]
###
import pytest
import json
from unittest.mock import MagicMock, patch, AsyncMock
from src.tools.sequential_thinking.controller import SequentialThinkingController
from src.tools.composite.sequential_thinking import register_sequential_thinking_tool, _ok

@pytest.fixture
def mock_engine():
    with patch("src.tools.sequential_thinking.controller.get_engine", new_callable=AsyncMock) as mock:
        engine = AsyncMock()
        # Mock add_step response
        resp = MagicMock()
        resp.status = "success"
        resp.step_id = "step-123"
        resp.tool_hints = ["hint1"]
        engine.add_step.return_value = resp
        
        # Mock get_summary response
        engine.get_summary.return_value = {"summary": "test"}
        
        mock.return_value = engine
        yield mock

@pytest.mark.asyncio
async def test_controller_think(mock_engine):
    ctrl = SequentialThinkingController()
    res = await ctrl.think(
        thought="thinking...",
        next_step_tool_strategy={"intent": "test", "target_tool": "test"},
        next_thought_needed=True,
        thought_number=1
    )
    
    assert res["status"] == "success"
    assert res["thought_recorded"]["step_id"] == "step-123"
    assert res["tool_hints"] == ["hint1"]

@pytest.mark.asyncio
async def test_controller_blocked(mock_engine):
    # Setup blocked response
    mock_engine.return_value.add_step.return_value.status = "error"
    mock_engine.return_value.add_step.return_value.message = "Blocked description"

    ctrl = SequentialThinkingController()
    res = await ctrl.think(
        thought="blocked thought",
        next_step_tool_strategy={"intent": "test", "target_tool": "blocked"},
        thought_number=1
    )

    assert res["status"] == "blocked"
    assert res["details"] == "Blocked description"

@pytest.mark.asyncio
async def test_composite_tool(mock_engine):
    mock_server = MagicMock()
    tools = {}
    mock_server.tool = lambda: (lambda f: tools.update({f.__name__: f}) or f)
    
    register_sequential_thinking_tool(mock_server)
    tool = tools["sequential_thinking"]
    
    # Test execution
    res_str = await tool(
        thought="composite thought",
        next_step_tool_strategy={"intent": "composite"}
    )
    
    res = json.loads(res_str)
    assert res["status"] == "success"
    assert "data" in res
    assert res["data"]["thought_recorded"]["thought"] == "composite thought"

@pytest.mark.asyncio
async def test_get_summary(mock_engine):
    ctrl = SequentialThinkingController()
    summary = await ctrl.get_summary()
    assert summary == {"summary": "test"}
