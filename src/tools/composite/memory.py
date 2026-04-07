"""
複合記憶工具 (Memory Composite Tool)
==================================
整合記憶操作 (讀取、寫入、搜尋)。
"""

###
# [Imports]
###
import json
from typing import Any, Dict
from src.tools.memory import get_memory_manager

async def memory_tool(action: str, params: Dict[str, Any]) -> str:
    """
    [Unified Memory Tool] 記憶系統工具。
    
    Actions:
    - read: 讀取記憶 (params: {key})
    - write: 寫入記憶 (params: {key, value, category?})
    - search: 搜尋記憶 (params: {query})
    """
    manager = get_memory_manager()
    
    if action == "read":
        key = params.get("key")
        if not key:
            return json.dumps({"status": "error", "message": "缺少鍵值 (Missing key)"})
        result = manager.get(key)
        return json.dumps({
            "status": "success",
            "key": key,
            "value": result
        }, ensure_ascii=False)
        
    elif action == "write":
        key = params.get("key")
        value = params.get("value")
        category = params.get("category", "general")
        
        if not key or value is None:
             return json.dumps({"status": "error", "message": "缺少鍵值或數值 (Missing key or value)"})
             
        manager.set(key, value, category)
        return json.dumps({
            "status": "success",
            "action": "write",
            "key": key
        }, ensure_ascii=False)
        
    elif action == "search":
        query = params.get("query")
        if not query:
             return json.dumps({"status": "error", "message": "缺少查詢字串 (Missing query)"})
             
        results = manager.search(query)
        return json.dumps({
            "status": "success",
            "count": len(results),
            "results": results
        }, ensure_ascii=False)
        
    return json.dumps({
        "status": "error",
        "message": f"Unknown action: {action}"
    })

def register_memory_tool(mcp_server: Any) -> int:
    """註冊 Memory 複合工具。"""
    mcp_server.tool()(memory_tool)
    return 1
