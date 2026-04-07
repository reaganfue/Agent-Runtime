"""
複合版本工具 (Composite Version Tool)
===================================
整合版本管理與 Changelog 生成的複合工具 (Router Pattern)。
"""

###
# [Imports]
###
import json
from typing import Any, Dict, Literal

from src.utils import get_logger
from src.tools.version_control import get_current_version_logic, bump_version_logic, generate_changelog_logic

logger = get_logger(__name__)

VersionAction = Literal[
    "current", 
    "bump", 
    "changelog"
]

async def _handle_current(params: Dict[str, Any]) -> str:
    return get_current_version_logic()

async def _handle_bump(params: Dict[str, Any]) -> str:
    part = params.get("part", "patch")
    result = bump_version_logic(part)
    return json.dumps(result, ensure_ascii=False, indent=2)

async def _handle_changelog(params: Dict[str, Any]) -> str:
    # Delegate to git_tool's logic if needed, but version_control.py has its own conventional commit parser which is better.
    # We exposed generate_changelog_logic in version_control.py?
    # Wait, in step 294 outline, generate_changelog_logic is defined (lines 111-191).
    # I should verify if it's exported. It is a top-level def.
    return generate_changelog_logic(params.get("since_tag"))


def register_version_tool(mcp_server: Any) -> int:
    
    @mcp_server.tool()
    async def version_tool(
        action: VersionAction,
        params: Dict[str, Any] = {}
    ) -> str:
        """
        [Composite Version Tool] 版本管理工具。
        
        Actions:
            - current: 獲取當前版本
            - bump: 升級版本 (params: {part: major/minor/patch})
            - changelog: 生成變更日誌 (params: {since_tag?})
        """
        handlers = {
            "current": _handle_current,
            "bump": _handle_bump,
            "changelog": _handle_changelog
        }
        
        handler = handlers.get(action)
        if not handler:
            return json.dumps({
                "status": "error",
                "error": f"Unknown action: {action}"
            }, ensure_ascii=False)
            
        try:
            result = await handler(params)
            
            # format consistency check?
            # bump returns JSON string, current returns version string, changelog returns MD string.
            # Helper to wrap non-json strings?
            
            try:
                json.loads(result)
                return result # Already JSON
            except (json.JSONDecodeError, ValueError):
                return json.dumps({
                    "status": "success",
                    "action": action,
                    "output": result
                }, ensure_ascii=False, indent=2)
            
        except Exception as e:
            logger.error("version_tool_error", action=action, error=str(e))
            return json.dumps({
                "status": "error",
                "action": action,
                "error": str(e)
            }, ensure_ascii=False)

    return 1
