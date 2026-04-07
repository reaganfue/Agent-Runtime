# Verify Feature_SmartCycle (Migration 20260111)
###
# [Imports]
###
import pytest
import json
from unittest.mock import MagicMock, patch, AsyncMock
from src.tools.smart_cycle.controller import SmartCycleController
from src.tools.composite.smart_cycle import register_smart_cycle_tool

@pytest.fixture
def mock_deps():
    with patch("src.tools.smart_cycle.controller.mission_manager") as mm, \
         patch("src.tools.smart_cycle.controller.get_config") as cfg, \
         patch("src.tools.smart_cycle.controller.run_tests_logic") as tests, \
         patch("src.tools.smart_cycle.controller.run_git_command") as git:
        
        # Setup Mission Manager
        mock_mission = MagicMock()
        mock_mission.id = "mission-123"
        mock_mission.status.value = "in_progress"
        mock_mission.to_dict.return_value = {"id": "mission-123", "status": "in_progress"}
        mock_mission.meta = {"cycle_count": 0}
        
        mm.load_mission.return_value = mock_mission
        mm.save_mission.return_value = None
        
        # Setup Config
        cfg.return_value.smart_cycle.auto_commit = False
        
        yield {
            "mm": mm,
            "mock_mission": mock_mission,
            "tests": tests,
            "git": git
        }

@pytest.mark.asyncio
async def test_controller_manage_mission_create(mock_deps):
    ctrl = SmartCycleController()
    with patch("src.tools.smart_cycle.controller.Mission") as MockMission:
        MockMission.create.return_value = mock_deps["mock_mission"]
        
        res = await ctrl.manage_mission(action="create", type="feature")
        
        assert res["status"] == "success"
        assert res["mission_id"] == "mission-123"

@pytest.mark.asyncio
async def test_controller_execute_cycle_plan(mock_deps):
    ctrl = SmartCycleController()
    res = await ctrl.execute_cycle(
        mission_id="mission-123",
        action="plan",
        context={"plan": "do this"}
    )
    
    assert res["status"] == "success"
    # Plan always continues
    assert res["should_continue"] is True

@pytest.mark.asyncio
async def test_controller_execute_cycle_implement_fail(mock_deps):
    ctrl = SmartCycleController()
    mock_deps["tests"].return_value = {"status": "failed"}
    
    res = await ctrl.execute_cycle(
        mission_id="mission-123",
        action="implement"
    )
    
    assert res["status"] == "success" # Tool execution success
    assert res["result"] == "failed"  # Logic result failed
    assert res["should_continue"] is False

@pytest.mark.asyncio
async def test_controller_execute_cycle_implement_pass(mock_deps):
    ctrl = SmartCycleController()
    mock_deps["tests"].return_value = {"status": "passed"}
    mock_deps["git"].return_value = {"hash": "abc"}
    
    res = await ctrl.execute_cycle(
        mission_id="mission-123",
        action="implement",
        auto_commit=True
    )
    
    assert res["status"] == "success"
    assert res["result"] == "success"
    assert res["details"]["commit_result"]["hash"] == "abc"

@pytest.mark.asyncio
async def test_mega_cycle(mock_deps):
    ctrl = SmartCycleController()
    
    # Mock sequence: Style Pass, Test Pass
    # execute_style_check mocks
    with patch("src.tools.quality.validate_code_style_logic", new_callable=AsyncMock) as style_mock, \
         patch("pathlib.Path.rglob") as glob_mock:
         
        style_mock.return_value = {"status": "passed", "file": "test.py"}
        glob_mock.return_value = [MagicMock()]
        mock_deps["tests"].return_value = {"status": "passed"}
        
        res = await ctrl.execute_mega_cycle(target=".", max_iterations=1, focus=["style", "test"])
        
        assert res["status"] == "completed"
        assert res["iterations_done"] == 1

@pytest.mark.asyncio
async def test_interface_wrapper(mock_deps):
    mock_server = MagicMock()
    tools = {}
    mock_server.tool = lambda: (lambda f: tools.update({f.__name__: f}) or f)
    
    register_smart_cycle_tool(mock_server)
    
    # Patch Mission to control create return value
    with patch("src.tools.smart_cycle.controller.Mission") as MockMission:
        MockMission.create.return_value = mock_deps["mock_mission"]
    
        # Test smart_cycle_tool wrapper
        res_str = await tools["smart_cycle_tool"](
            action="manage_mission", 
            params={"action": "create", "type": "test"}
        )
        res = json.loads(res_str)
        
        assert res["status"] == "success"
        assert "data" in res
        assert res["data"]["mission_id"] == "mission-123"
