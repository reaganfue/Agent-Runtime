"""
Search 複合工具 (Search Composite Tool)
=====================================
整合搜尋與替換功能的單一工具。
"""

###
# [Imports]
###
import json
from typing import Any, Dict
from src.tools.search import search_in_files_logic, replace_in_files_logic

async def search_tool(action: str, params: Dict[str, Any]) -> str:
    """
    [Unified Search Tool] 搜尋與替換工具。
    
    Actions:
    - search: 搜尋字串 (params: {pattern, extensions?, exclude_dirs?})
    - replace: 批量替換 (params: {search, replace, file_pattern?, dry_run?})
    """
    if action == "search":
        result = await search_in_files_logic(
            pattern=params.get("pattern"),
            extensions=params.get("extensions"),
            exclude_dirs=params.get("exclude_dirs")
        )
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    elif action == "replace":
        result = await replace_in_files_logic(
            search=params.get("search"),
            replace=params.get("replace"),
            file_pattern=params.get("file_pattern", "**/*"),
            dry_run=params.get("dry_run", True)
        )
        return json.dumps(result, ensure_ascii=False, indent=2)
        
    return json.dumps({
        "status": "error",
        "message": f"Unknown action: {action}"
    })

def register_search_tool(mcp_server: Any) -> int:
    """註冊 Search 複合工具。"""
    mcp_server.tool()(search_tool)
    return 1
