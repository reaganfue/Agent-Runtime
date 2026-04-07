"""
複合日誌工具 (Composite Log Tool)
================================
整合日誌檢索、錯誤分析與效能剖析的複合工具 (Router Pattern)。
"""

###
# [Imports]
###
import json
from typing import Any, Dict, Literal

from src.utils import get_logger
from src.tools.debugging import get_manager, profile_execution_logic

logger = get_logger(__name__)

LogAction = Literal[
    "get", 
    "add", 
    "read_file", 
    "analyze", 
    "profile"
]

async def _handle_get(params: Dict[str, Any]) -> Any:
    mgr = get_manager()
    return mgr.get_logs(
        level=params.get("level"),
        limit=params.get("limit", 100),
        search=params.get("search")
    )

async def _handle_add(params: Dict[str, Any]) -> Any:
    mgr = get_manager()
    level = params.get("level", "INFO")
    message = params.get("message", "")
    context_str = params.get("context")
    context = None
    if context_str:
        try:
            context = json.loads(context_str) if isinstance(context_str, str) else context_str
        except (json.JSONDecodeError, ValueError, TypeError):
            context = {"raw": str(context_str)}
            
    mgr.add_log(level, message, context)
    return {"status": "logged", "level": level}

async def _handle_read_file(params: Dict[str, Any]) -> Any:
    mgr = get_manager()
    filename = params.get("filename")
    if not filename:
        raise ValueError("動作 'read_file' 需要參數 'filename'")
        
    return mgr.read_log_file(
        filename=filename,
        tail=params.get("tail", 100)
    )

async def _handle_analyze(params: Dict[str, Any]) -> Any:
    mgr = get_manager()
    error_text = params.get("error_text")
    if not error_text:
        raise ValueError("動作 'analyze' 需要參數 'error_text'")
        
    return mgr.analyze_error(error_text)

async def _handle_profile(params: Dict[str, Any]) -> Any:
    code = params.get("code")
    if not code:
        raise ValueError("動作 'profile' 需要參數 'code'")
        
    return await profile_execution_logic(code)


def register_log_tool(mcp_server: Any) -> int:
    
    @mcp_server.tool()
    async def log_tool(
        action: LogAction,
        params: Dict[str, Any] = {}
    ) -> str:
        """
        [Composite Log Tool] 執行日誌檢索、錯誤分析與效能剖析。
        
        Args:
            action: 操作類型
                - get: 獲取日誌 (params: {level?, limit?, search?})
                - add: 添加日誌 (params: {level, message, context?})
                - read_file: 讀取日誌檔案 (params: {filename, tail?})
                - analyze: 分析錯誤 (params: {error_text})
                - profile: 效能剖析 (params: {code})
            params: 各操作所需的參數字典
            
        Returns:
            JSON 格式的操作結果
        """
        handlers = {
            "get": _handle_get,
            "add": _handle_add,
            "read_file": _handle_read_file,
            "analyze": _handle_analyze,
            "profile": _handle_profile
        }
        
        handler = handlers.get(action)
        if not handler:
            return json.dumps({
                "status": "error",
                "error": f"Unknown action: {action}"
            }, ensure_ascii=False)
            
        try:
            result = await handler(params)
             
            # unify return format
            # profile returns string report
            if isinstance(result, str) and action == "profile":
                 return json.dumps({
                    "status": "success",
                    "action": action,
                    "report": result
                }, ensure_ascii=False, indent=2)
                
            return json.dumps({
                "status": "success",
                "action": action,
                "data": result
            }, ensure_ascii=False, indent=2)
            
        except Exception as e:
            logger.error("log_tool_error", action=action, error=str(e))
            return json.dumps({
                "status": "error",
                "action": action,
                "error": str(e)
            }, ensure_ascii=False)

    return 1
