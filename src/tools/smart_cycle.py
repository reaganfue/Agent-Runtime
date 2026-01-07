"""
智慧循環工具 (Interface Layer)
============================
統合開發、專案和重構工作流程。作為 MCP 介面層，將請求轉發給 MissionManager (Domain Layer)。
"""

import json
from datetime import datetime
from typing import Any, Dict, List, Optional

from src.config import get_config
from src.utils import get_logger
from src.tools.git_control import run_git_command
from src.tools.quality import run_tests_logic
from src.mission import mission_manager, Mission, MissionStatus

logger = get_logger(__name__)


async def _internal_run_tests(target: str = "tests") -> Dict[str, Any]:
    """內部測試執行輔助函數。"""
    return run_tests_logic(target)


async def manage_mission(
    action: str,
    type: Optional[str] = None,
    mission_id: Optional[str] = None,
    parent_id: Optional[str] = None,
    config: Optional[Dict[str, Any]] = None,
    name: Optional[str] = None
) -> str:
    """
    全能型任務管理工具 (Life-cycle Management)。
    """
    if action == "create":
        if not type: return "Error: 'type' is required for creation."
        
        mission = Mission.create(
            name=name or f"Untitled {type}",
            type=type,
            parent_id=parent_id,
            config=config
        )
        mission_manager.save_mission(mission)
        
        return json.dumps({
            "status": "created",
            "mission_id": mission.id,
            "details": mission.to_dict()
        }, indent=2, ensure_ascii=False)
        
    elif action in ["update", "complete", "stop", "start"]:
        if not mission_id: return "Error: 'mission_id' required."
        mission = mission_manager.load_mission(mission_id)
        if not mission: return "Error: Mission not found."
        
        if action == "update":
            if config: mission.config.update(config)
            if name: mission.name = name
            mission.update()
            
        elif action == "complete":
            mission.status = MissionStatus.COMPLETED
            mission.update()
            
        elif action == "stop":
            mission.status = MissionStatus.STOPPED
            mission.update()

        elif action == "start":
            mission.status = MissionStatus.IN_PROGRESS
            mission.update()
        
        mission_manager.save_mission(mission)
            
        return json.dumps({
            "status": "updated",
            "action": action,
            "mission": mission.to_dict()
        }, indent=2, ensure_ascii=False)
        
    return "Error: Invalid action."


async def execute_cycle(
    mission_id: str,
    action: str,
    context: Optional[Dict[str, Any]] = None,
    auto_commit: Optional[bool] = None
) -> str:
    """
    執行迭代循環 (Execution Engine)。
    """
    mission = mission_manager.load_mission(mission_id)
    if not mission: return "Error: Mission not found."
    
    config = get_config()
    context = context or {}
    
    # 決定是否自動提交：參數 > Config
    should_commit = auto_commit if auto_commit is not None else config.smart_cycle.auto_commit
    
    result_details = {}
    cycle_success = False
    
    try:
        if action == "plan":
            # 更新任務 context 或 config
            mission.context.update(context)
            mission.add_event("plan_updated", "Context updated", context)
            cycle_success = True
            
        elif action == "implement":
            test_target = context.get("test_target", config.smart_cycle.default_test_target)
            
            # 執行測試
            test_res = await _internal_run_tests(test_target)
            result_details["test_result"] = test_res
            
            if test_res["success"]:
                cycle_success = True
                if should_commit:
                    prefix = config.smart_cycle.commit_prefix
                    msg = context.get("commit_message", f"{prefix} Implement: {mission.name} (Cycle {mission.meta.get('cycle_count', 0)+1})")
                    commit_res = run_git_command(["commit", "-a", "-m", msg])
                    result_details["commit_result"] = commit_res
                    mission.add_event("implementation_success", commit_res, context)
            else:
                cycle_success = False
                mission.add_event("implementation_failed", "Tests failed", context)
                
        elif action == "verify":
            target = context.get("target", "tests")
            test_res = await _internal_run_tests(target)
            result_details["verification_result"] = test_res
            cycle_success = test_res["success"]
            mission.status = MissionStatus.VERIFYING
            mission.add_event("verified", test_res, context)
            
        else:
            return "Error: Unknown action."

        # Update Cycle Count
        mission.touch()
        mission_manager.save_mission(mission)
        
        return json.dumps({
            "status": "success" if cycle_success else "failed",
            "mission_status": mission.status.value,
            "cycle_count": mission.meta.get("cycle_count", 0),
            "details": result_details
        }, indent=2, ensure_ascii=False)
        
    except Exception as e:
        return f"Execution Error: {str(e)}"


async def query_mission(
    query: str,
    filters: Optional[Dict[str, str]] = None,
    mission_id: Optional[str] = None
) -> str:
    """
    查詢任務資訊。
    """
    if query == "list":
        missions = mission_manager.list_missions(filters or {})
        summary = [m.to_dict() for m in missions]
        return json.dumps(summary, indent=2, ensure_ascii=False)
        
    elif query in ["status", "summary", "history"]:
        if not mission_id: return "Error: 'mission_id' required."
        mission = mission_manager.load_mission(mission_id)
        if not mission: return "Error: Not found."
        
        if query == "history":
            return json.dumps(mission.timeline, indent=2, ensure_ascii=False)
            
        return json.dumps(mission.to_dict(), indent=2, ensure_ascii=False)
        
    return "Error: Invalid query."



async def execute_mega_cycle(
    target: str = ".",
    focus: List[str] = ["quality", "style", "test"],
    auto_fix: bool = True
) -> str:
    """
    執行大型迭代循環 (Mega Cycle) - 一鍵式品質與迭代引擎。
    
    整合了程式碼品質檢查、風格驗證、自動修復、測試與提交的完整流水線。
    適用於對子系統或模組進行大規模重構與優化。
    
    Args:
        target: 目標目錄 (例如 "src/tools")
        focus: 關注點列表 (可選: quality, style, test, ui, git)
        auto_fix: 是否啟用自動修復 (例如自動格式化)
        
    Returns:
        JSON 格式的執行報告
    """
    from src.tools.quality import validate_code_style_logic
    # from src.tools.browser import performance_audit # TODO: If UI focus
    
    report = {
        "target": target,
        "timestamp": datetime.now().isoformat(),
        "steps": [],
        "summary": "completed"
    }
    
    # 1. Quality & Style Check
    if "quality" in focus or "style" in focus:
        # 模擬遍歷檔案並檢查 (這裡使用 validate_code_style)
        # 實際應用可擴展為遍歷目錄
        style_report = await validate_code_style_logic(target) # Assuming target is file or we iterate
        try:
            report["steps"].append({"name": "style_check", "result": json.loads(style_report)})
        except json.JSONDecodeError:
             report["steps"].append({"name": "style_check", "result": {"status": "skipped_or_error", "message": style_report}})
        
    # 2. Testing
    if "test" in focus:
        test_res = await _internal_run_tests(target if "tests" in target else "tests")
        report["steps"].append({"name": "testing", "result": test_res})
        
        # 3. Auto-Commit if Quality & Test pass
        if "git" in focus and test_res.get("status") == "passed":
            config = get_config()
            prefix = config.smart_cycle.commit_prefix
            msg = f"{prefix} Mega-Cycle: Optimized {target}"
            commit_res = run_git_command(["commit", "-a", "-m", msg])
            report["steps"].append({"name": "git_commit", "result": commit_res})
            
    return json.dumps(report, indent=2, ensure_ascii=False)


def register_smart_cycle_tools(mcp_server: Any) -> int:
    """
    註冊 Smart Cycle 相關工具。
    """
    mcp_server.tool()(manage_mission)
    mcp_server.tool()(execute_cycle)
    mcp_server.tool()(query_mission)
    mcp_server.tool()(execute_mega_cycle)

    logger.info("smart_cycle_tools_registered", tool_count=4)
    return 4
