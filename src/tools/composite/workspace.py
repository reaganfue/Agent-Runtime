"""
workspace_tool — 統一工作區工具
================================
Phase 4 T4.2 — 合併 project + search + git 為單一 L0 入口。

Actions:
- search  → 搜尋程式碼（委派 search_tool）
- read    → 讀取檔案/目錄（委派 project_tool）
- write   → 寫入/修改檔案（委派 project_tool）
- git     → Git 操作（委派 git_tool）
- env     → 環境資訊（project info）
"""

from __future__ import annotations

import json
from typing import Any, Dict, Optional


# ═══════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════

def _dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2, default=str)


def _ok(action: str, data: Any) -> str:
    return _dumps({"status": "success", "action": action, "data": data})


def _err(action: str, error: str) -> str:
    return _dumps({"status": "error", "action": action, "error": error})


# ═══════════════════════════════════════════
# Action Handlers
# ═══════════════════════════════════════════

async def _handle_search(params: Dict[str, Any]) -> str:
    """search — 搜尋程式碼，委派 search_tool"""
    try:
        from src.tools.composite.search import _handle_search_action
        query = params.get("query", params.get("pattern", ""))
        if not query:
            return _err("search", "缺少 'query' 參數")
        return await _handle_search_action(params)
    except ImportError:
        return _err("search", "search_tool 模組不可用")
    except Exception as e:
        return _err("search", str(e))


async def _handle_read(params: Dict[str, Any]) -> str:
    """read — 讀取檔案，委派 project_tool"""
    try:
        from src.tools.composite.project import _handle_read_file
        path = params.get("path", "")
        if not path:
            return _err("read", "缺少 'path' 參數")
        return await _handle_read_file(params)
    except ImportError:
        return _err("read", "project_tool 模組不可用")
    except Exception as e:
        return _err("read", str(e))


async def _handle_write(params: Dict[str, Any]) -> str:
    """write — 寫入檔案，委派 project_tool"""
    try:
        from src.tools.composite.project import _handle_write_file
        path = params.get("path", "")
        if not path:
            return _err("write", "缺少 'path' 參數")
        return await _handle_write_file(params)
    except ImportError:
        return _err("write", "project_tool 模組不可用")
    except Exception as e:
        return _err("write", str(e))


async def _handle_git(params: Dict[str, Any]) -> str:
    """git — Git 操作，委派 git_tool"""
    try:
        from src.tools.composite.git import _handle_git_action
        return await _handle_git_action(params)
    except ImportError:
        return _err("git", "git_tool 模組不可用")
    except Exception as e:
        return _err("git", str(e))


async def _handle_env(params: Dict[str, Any]) -> str:
    """env — 環境資訊"""
    import os
    from pathlib import Path

    try:
        project_root = os.getcwd()
        info: Dict[str, Any] = {
            "project_root": project_root,
            "python_version": os.sys.version,
            "cwd": project_root,
        }

        # 嘗試取得 git info
        try:
            import subprocess
            branch = subprocess.check_output(
                ["git", "rev-parse", "--abbrev-ref", "HEAD"],
                cwd=project_root,
                stderr=subprocess.DEVNULL,
                timeout=5,
            ).decode().strip()
            info["git_branch"] = branch
        except Exception:
            info["git_branch"] = None

        # 嘗試取得 pyproject.toml info
        pyproject = Path(project_root) / "pyproject.toml"
        if pyproject.exists():
            info["has_pyproject"] = True
        else:
            info["has_pyproject"] = False

        return _ok("env", info)

    except Exception as e:
        return _err("env", str(e))


# ═══════════════════════════════════════════
# Action Dispatch
# ═══════════════════════════════════════════

_ACTION_MAP = {
    "search": _handle_search,
    "read": _handle_read,
    "write": _handle_write,
    "git": _handle_git,
    "env": _handle_env,
}


# ═══════════════════════════════════════════
# MCP Registration
# ═══════════════════════════════════════════

def register_workspace_tool(mcp_server: Any) -> int:
    """
    註冊 workspace_tool。

    Returns:
        註冊的工具數量（1）
    """

    @mcp_server.tool()
    async def workspace_tool(action: str, params: Optional[Dict[str, Any]] = None) -> str:
        """統一工作區工具 — 合併 project + search + git。

        Actions:
        - search: 搜尋程式碼 {query, path?, type?}
        - read: 讀取檔案 {path}
        - write: 寫入檔案 {path, content}
        - git: Git 操作 {command, args?}
        - env: 環境資訊
        """
        handler = _ACTION_MAP.get(action)
        if not handler:
            return _err(
                action,
                f"未知的 action '{action}'，可用：{', '.join(_ACTION_MAP.keys())}",
            )
        return await handler(params or {})

    return 1
