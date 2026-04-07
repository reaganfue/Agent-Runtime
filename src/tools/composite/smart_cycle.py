"""
Smart Cycle Composite Tool
==========================
Interface Layer: Registers a single unified tool and handles JSON serialization/Error Formatting.
"""

###
# [Imports]
###
import json
from typing import Any, Dict, Optional
from src.utils import get_logger
from src.tools.smart_cycle.controller import SmartCycleController

logger = get_logger(__name__)

# --- Helper Functions (L5 Standard) ---

def _dumps(payload: Any) -> str:
    return json.dumps(payload, indent=2, ensure_ascii=False, default=str)

def _err(message: str, **extra: Any) -> str:
    return _dumps({"status": "error", "message": message, **extra})

def _ok(data: Optional[Any] = None, **meta: Any) -> str:
    payload = {"status": "success", **meta}
    if data is not None:
        payload["data"] = data
    return _dumps(payload)

# --- Tool Registration ---

def register_smart_cycle_tool(mcp_server: Any) -> int:
    
    controller = SmartCycleController()

    @mcp_server.tool()
    async def smart_cycle_tool(
        action: str,
        params: Dict[str, Any]
    ) -> str:
        """
        [Unified Smart Cycle Tool] 任務與迭代管理工具。
        
        Args:
            action: 操作類型 (manage_mission, execute_cycle, query_mission, mega_cycle, audit, plan)
            params: 各操作所需的參數字典
                - manage_mission: { action: "create"|"update"..., type, mission_id, ... }
                - execute_cycle: { mission_id, action: "plan"|"implement"..., context }
                - query_mission: { query: "list"|"status", filters, mission_id }
                - mega_cycle: { target, focus, ... }
                - audit: { project_root, level, profile_name }
                - plan: { run_id, objective }
        """
        try:
            if action == "manage_mission":
                res = await controller.manage_mission(
                    action=params.get("action"), 
                    type=params.get("type"),
                    mission_id=params.get("mission_id"),
                    parent_id=params.get("parent_id"),
                    config=params.get("config"),
                    name=params.get("name")
                )
            
            elif action == "execute_cycle":
                res = await controller.execute_cycle(
                    mission_id=params.get("mission_id"),
                    action=params.get("action"),
                    context=params.get("context"),
                    auto_commit=params.get("auto_commit")
                )
            
            elif action == "query_mission":
                res = await controller.query_mission(
                    query=params.get("query"),
                    filters=params.get("filters"),
                    mission_id=params.get("mission_id")
                )
                
            elif action == "mega_cycle":
                res = await controller.execute_mega_cycle(
                    target=params.get("target", "."),
                    focus=params.get("focus"),
                    auto_fix=params.get("auto_fix", True),
                    max_iterations=params.get("max_iterations", 5)
                )

            elif action == "audit":
                res = await controller.audit_project(
                    project_root=params.get("project_root"),
                    level=params.get("level", "l4"),
                    profile_name=params.get("profile_name", "Standard Audit")
                )

            elif action == "plan":
                res = await controller.create_iteration_plan(
                    run_id=params.get("run_id"),
                    objective=params.get("objective", "General Improvement")
                )

            elif action == "fix":
                res = await controller.apply_fix(
                    run_id=params.get("run_id"),
                    finding_id=params.get("finding_id")
                )
            
            else:
                return _err(f"Unknown action: {action}")

            # Check status logic
            if res.get("status") in ["terminated"]:
                return _dumps(res) # Return terminated as is
            
            if res.get("status") == "error":
                # Extract message
                msg = res.get("message", "Unknown error")
                details = {k:v for k,v in res.items() if k not in ["status", "message"]}
                return _err(msg, **details)

            # Success
            return _ok(data=res)

        except Exception as e:
            logger.exception("smart_cycle_tool_failed", error=str(e))
            return _err(str(e))

    logger.info("smart_cycle_tool_registered_l5", tool_count=1)
    return 1
