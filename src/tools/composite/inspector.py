"""
Inspector 複合工具 (Inspector Composite Tool)
===========================================
整合診斷、健康檢查與系統檢測工具。
"""

###
# [Imports]
###
import json
from typing import Any, Dict
from src.tools.inspector import (
    mcp_ping_logic,
    diagnose_stdout_logic,
    test_response_format_logic,
    list_loaded_tools_logic,
    get_system_health_logic,
    check_request_logs_logic,
    detect_loop_pattern_logic,
    get_metrics_logic
)

async def inspector_tool(action: str, params: Dict[str, Any]) -> str:
    """
    [Inspector Tool] 系統診斷與檢測工具。
    
    Actions:
    - ping: 測試 MCP 連線
    - diagnose: 診斷 STDOUT 污染
    - format: 測試回傳格式 (params: {sample_data})
    - list_tools: 列出已載入工具
    - health: 系統健康檢查
    - logs: 檢查請求日誌 (params: {limit?, show_hanging?})
    - loop_guard: 檢測循環調用
    - metrics: 獲取系統指標
    """
    
    if action == "ping":
        return await mcp_ping_logic()
        
    elif action == "diagnose":
        return await diagnose_stdout_logic()
        
    elif action == "format":
        return await test_response_format_logic(
            sample_data=params.get("sample_data", "hello")
        )
        
    elif action == "list_tools":
        return await list_loaded_tools_logic()
        
    elif action == "health":
        return await get_system_health_logic()
        
    elif action == "logs":
        return await check_request_logs_logic(
            limit=params.get("limit", 10),
            show_hanging=params.get("show_hanging", True)
        )
        
    elif action == "loop_guard":
        return await detect_loop_pattern_logic()
        
    elif action == "metrics":
        return await get_metrics_logic()
        
    return json.dumps({
        "status": "error",
        "message": f"Unknown action: {action}"
    })

def register_inspector_tool(mcp_server: Any) -> int:
    """註冊 Inspector 複合工具。"""
    mcp_server.tool()(inspector_tool)
    return 1
