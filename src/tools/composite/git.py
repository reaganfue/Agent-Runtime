"""
複合 Git 工具 (Composite Git Tool)
================================
整合所有 Git 版本控制操作的複合工具 (Router Pattern)。
"""

###
# [Imports]
###
import json
from typing import Any, Dict, Literal

from src.utils import get_logger
from src.tools.git_control import (
    commit_changes_logic,
    view_diff_logic,
    switch_branch_logic,
    get_commit_history_logic,
    generate_changelog_data,
    get_status_logic,
    run_git_command,  # noqa: F401 — used by test patches
    _run_git_async,
)

logger = get_logger(__name__)

GitAction = Literal[
    "commit", 
    "diff", 
    "branch", 
    "log", 
    "changelog",
    "smart_commit"
]

async def _handle_smart_commit(params: Dict[str, Any]) -> Any:
    message = params.get("message")
    if not message:
        raise ValueError("動作 'smart_commit' 需要參數 'message'")
        
    # 1. Check Status
    status = await get_status_logic(short=True)
    if not status["success"]:
         raise RuntimeError(f"Git status check failed: {status.get('error')}")
         
    if status.get("is_clean"):
        return {"status": "success", "message": "Nothing to commit, working tree clean."}
        
    # 2. Auto-Stage (if needed)
    # If explicit files are provided, skip auto-staging logic and trust the user
    files = params.get("files")
    if not files:
        # Check for untracked or modified files
        needs_stage = any(f["is_untracked"] or f["is_modified"] for f in status.get("files", []))
        
        if needs_stage:
            # Auto-stage all changes
            stage_res = await _run_git_async(["add", "."])
            if not stage_res["success"]:
                raise RuntimeError(f"Auto-stage failed: {stage_res.get('stderr')}")
                
    # 3. Commit
    return await commit_changes_logic(
        message=message,
        files=files 
    )

async def _handle_commit(params: Dict[str, Any]) -> Any:
    message = params.get("message")
    if not message:
        raise ValueError("動作 'commit' 需要參數 'message'")
    
    return await commit_changes_logic(
        message=message, 
        files=params.get("files")
    )

async def _handle_diff(params: Dict[str, Any]) -> Any:
    return await view_diff_logic(
        file_path=params.get("file_path"),
        staged=params.get("staged", False)
    )

async def _handle_branch(params: Dict[str, Any]) -> Any:
    branch_name = params.get("branch_name")
    if not branch_name:
        raise ValueError("動作 'branch' 需要參數 'branch_name'")
        
    return await switch_branch_logic(
        branch_name=branch_name,
        create_if_not_exists=params.get("create_if_not_exists", False)
    )

async def _handle_log(params: Dict[str, Any]) -> Any:
    return await get_commit_history_logic(
        limit=params.get("limit", 10),
        branch=params.get("branch")
    )

async def _handle_changelog(params: Dict[str, Any]) -> Any:
    # L5 Logic returns list of dicts (commits)
    commits = await generate_changelog_data(
        since_tag=params.get("since_tag")
    )
    
    # Format as Markdown for Composite Tool output
    lines = ["# Change Log", ""]
    for commit in commits:
        msg = commit.get("message", "").split("\n")[0] # First line
        lines.append(f"- {msg}")
    
    return {"markdown": "\n".join(lines), "commits": commits}


def register_git_tool(mcp_server: Any) -> int:
    
    @mcp_server.tool()
    async def git_tool(
        action: GitAction,
        params: Dict[str, Any] = {}
    ) -> str:
        """
        [Composite Git Tool] 執行 Git 版本控制操作。
        
        Args:
            action: 操作類型
                - commit: 提交變更 (params: {message, files?})
                - diff: 查看差異 (params: {file_path?, staged?})
                - branch: 切換/建立分支 (params: {branch_name, create_if_not_exists?})
                - log: 查看提交歷史 (params: {limit?, branch?})
                - changelog: 生成變更日誌 (params: {since_tag?})
            params: 各操作所需的參數字典
            
        Returns:
            JSON 格式的操作結果或字串輸出
        """
        handlers = {
            "commit": _handle_commit,
            "diff": _handle_diff,
            "branch": _handle_branch,
            "log": _handle_log,
            "changelog": _handle_changelog,
            "smart_commit": _handle_smart_commit
        }
        
        handler = handlers.get(action)
        if not handler:
            return json.dumps({
                "status": "error",
                "error": f"Unknown action: {action}"
            }, ensure_ascii=False)
            
        try:
            # L5 Update: Logic functions now return Dict/List directly
            result = await handler(params)
            
            # If result is already a dict/list, return it inside data
            if isinstance(result, (dict, list)):
                return json.dumps({
                    "status": "success",
                    "action": action,
                    "data": result
                }, ensure_ascii=False, indent=2)
            
            # Legacy handling for strings (just in case)
            try:
                data = json.loads(result)
                return json.dumps({
                    "status": "success",
                    "action": action,
                    "data": data
                }, ensure_ascii=False, indent=2)
            except (json.JSONDecodeError, ValueError, TypeError):
                return json.dumps({
                    "status": "success",
                    "action": action,
                    "output": str(result)
                }, ensure_ascii=False, indent=2)
            
        except Exception as e:
            logger.error("git_tool_error", action=action, error=str(e))
            return json.dumps({
                "status": "error",
                "action": action,
                "error": str(e)
            }, ensure_ascii=False)

    return 1
