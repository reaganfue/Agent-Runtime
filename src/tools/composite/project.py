"""
複合專案工具 (Composite Project Tool)
===================================
整合專案配置與環境管理操作的複合工具 (Router Pattern)。
"""

###
# [Imports]
###
import json
from typing import Any, Dict, Literal

from src.utils import get_logger
from src.tools.infrastructure import get_manager

logger = get_logger(__name__)

ProjectAction = Literal[
    "config", 
    "env", 
    "read_env", 
    "write_env", 
    "list_files", 
    "set_working_dir"
]

async def _handle_config(params: Dict[str, Any]) -> Dict[str, Any]:
    mgr = get_manager()
    return mgr.get_project_config()

async def _handle_env(params: Dict[str, Any]) -> Dict[str, Any]:
    mgr = get_manager()
    return mgr.get_environment_info()

async def _handle_read_env(params: Dict[str, Any]) -> Dict[str, Any]:
    mgr = get_manager()
    return mgr.read_env_file(
        env_file=params.get("env_file", ".env")
    )

async def _handle_write_env(params: Dict[str, Any]) -> Dict[str, Any]:
    mgr = get_manager()
    variables_str = params.get("variables")
    if not variables_str:
        raise ValueError("動作 'write_env' 需要參數 'variables' (JSON 字串)")
    
    # 檢查 variables 是字串還是字典 (工具調用通常傳遞 JSON 字串)
    # 但此處 params 是一個字典。`variables` 預期為 Dict 或 JSON 字串
    import json
    if isinstance(variables_str, str):
        variables = json.loads(variables_str)
    else:
        variables = variables_str
        
    res = mgr.write_env_file(
        variables=variables,
        env_file=params.get("env_file", ".env"),
        merge=params.get("merge", True)
    )
    return {"result": res}

async def _handle_list_files(params: Dict[str, Any]) -> Any:
    # InfrastructureManager doesn't expose list_files directly?
    # Wait, check outline again. register_infrastructure_tools.list_project_files is a tool function.
    # But does InfrastructureManager have it?
    # I verified `src/tools/infrastructure.py`. It has `InfrastructureManager` but `list_project_files` 
    # was defined INSIDE `register_infrastructure_tools` in the outline?
    # Let me check my memory of step 290.
    # Lines 300-337: register_infrastructure_tools.list_project_files
    # It seems logic is INSIDE the register function?
    # If so, I need to refactor or implement list_files logic here using `src.utils.file_utils` or similar.
    # Usually `list_project_files` uses `fd` (find_by_name) which is a tool?
    # Or uses python glob.
    # Let's use `src.utils.file_ops` if available or `pathlib`.
    
    pattern = params.get("pattern", "**/*")
    extensions_str = params.get("extensions")
    extensions = extensions_str.split(",") if extensions_str else None
    
    # Re-implementing simplified list_files logic
    from src.config import get_config
    
    root = get_config().system.root_path
    
    matches = []
    # 簡易 GLOB (Simplified GLOB)
    try:
        # 警告：簡易實作
        for path in root.glob(pattern):
            if path.is_file():
                if extensions and path.suffix not in extensions:
                    continue
                matches.append(str(path.relative_to(root)))
    except Exception as e:
        return {"error": str(e)}
        
    return {"files": matches[:100]} # Limit

async def _handle_set_working_dir(params: Dict[str, Any]) -> Dict[str, Any]:
    path = params.get("path")
    if not path:
        raise ValueError("動作 'set_working_dir' 需要參數 'path'")
    
    from pathlib import Path as _Path
    from src.config import get_config
    get_config().system.root_path = _Path(path)
    return {"status": "updated", "path": path}


def register_project_tool(mcp_server: Any) -> int:
    
    @mcp_server.tool()
    async def project_tool(
        action: ProjectAction,
        params: Dict[str, Any] = {}
    ) -> str:
        """
        [Composite Project Tool] 執行專案配置與環境管理操作。
        
        Args:
            action: 操作類型
                - config: 獲取專案配置
                - env: 獲取環境資訊
                - read_env: 讀取 .env (params: {env_file?})
                - write_env: 寫入 .env (params: {variables(dict/json), env_file?, merge?})
                - list_files: 列出專案檔案 (params: {pattern?, extensions?})
                - set_working_dir: 設定工作目錄 (params: {path})
            params: 各操作所需的參數字典
            
        Returns:
            JSON 格式的操作結果
        """
        handlers = {
            "config": _handle_config,
            "env": _handle_env,
            "read_env": _handle_read_env,
            "write_env": _handle_write_env,
            "list_files": _handle_list_files,
            "set_working_dir": _handle_set_working_dir
        }
        
        handler = handlers.get(action)
        if not handler:
            return json.dumps({
                "status": "error",
                "error": f"Unknown action: {action}"
            }, ensure_ascii=False)
            
        try:
            result = await handler(params)
            return json.dumps({
                "status": "success",
                "action": action,
                "data": result
            }, ensure_ascii=False, indent=2)
            
        except Exception as e:
            logger.error("project_tool_error", action=action, error=str(e))
            return json.dumps({
                "status": "error",
                "action": action,
                "error": str(e)
            }, ensure_ascii=False)

    return 1
