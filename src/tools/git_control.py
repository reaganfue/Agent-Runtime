"""
Git Control Tools
================
Provides tools for Git version control operations using the subprocess module.
Industrial Grade: Includes error handling, output parsing, and safety checks.
"""

import json
import logging
import subprocess
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from src.utils import get_logger

logger = get_logger(__name__)
PROJECT_ROOT = Path(os.getcwd())

def run_git_command(args: List[str], cwd: Path = PROJECT_ROOT) -> Dict[str, Any]:
    """
    Execute a git command and return the result.
    
    Args:
        args: List of command arguments (e.g., ["status", "-s"])
        cwd: Working directory
        
    Returns:
        Dict with 'success', 'stdout', 'stderr', 'returncode'
    """
    try:
        # Check if git is installed
        # (Optimization: could cache this check)
        
        full_cmd = ["git"] + args
        logger.debug("executing_git_command", command=" ".join(full_cmd))
        
        result = subprocess.run(
            full_cmd,
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8", 
            errors="replace"
        )
        
        success = result.returncode == 0
        if not success:
            logger.warning("git_command_failed", command=args, stderr=result.stderr)
            
        return {
            "success": success,
            "stdout": result.stdout.strip(),
            "stderr": result.stderr.strip(),
            "returncode": result.returncode
        }
    except FileNotFoundError:
        return {
            "success": False,
            "stdout": "",
            "stderr": "Git executable not found in PATH",
            "returncode": -1
        }
    except Exception as e:
        logger.error("git_execution_error", error=str(e))
        return {
            "success": False,
            "stdout": "",
            "stderr": str(e),
            "returncode": -1
        }

def register_git_tools(mcp_server: Any) -> int:
    """
    Register Git Control tools.
    """
    
    @mcp_server.tool()
    async def commit_changes(message: str, files: Optional[List[str]] = None) -> str:
        """
        提交變更 (git commit)。
        
        Args:
            message: Commit 訊息
            files: 要提交的檔案列表 (可選，若未提供則提交所有 '已暫存' 的變更。若要提交未暫存的，需先自行 add 或此處需優化邏輯)
                   *注意：為簡化操作，此工具預設行為是先 git add 這些檔案，再 commit。*
                   *若未提供 files，則執行 `git commit -a -m message` (提交所有追蹤檔案的變更)*
            
        Returns:
            Commit 結果
        """
        try:
            # 1. Stage files
            if files:
                add_res = run_git_command(["add"] + files)
                if not add_res["success"]:
                    return f"Error staging files: {add_res['stderr']}"
                commit_args = ["commit", "-m", message]
            else:
                # auto-stage tracked files
                commit_args = ["commit", "-a", "-m", message]
                
            # 2. Commit
            res = run_git_command(commit_args)
            
            if res["success"]:
                return json.dumps({
                    "status": "success",
                    "output": res["stdout"]
                }, indent=2, ensure_ascii=False)
            else:
                return f"Commit failed: {res['stderr']}"
                
        except Exception as e:
            return f"Error: {str(e)}"

    @mcp_server.tool()
    async def view_diff(file_path: Optional[str] = None, staged: bool = False) -> str:
        """
        查看變更差異 (git diff)。
        
        Args:
            file_path: 指定檔案路徑 (可選)
            staged: 是否只看已暫存 (staged) 的變更 (git diff --staged)
            
        Returns:
            Diff 內容
        """
        args = ["diff"]
        if staged:
            args.append("--staged")
            
        if file_path:
            args.append(file_path)
            
        res = run_git_command(args)
        
        if res["success"]:
            # 如果沒有輸出，表示沒有變更
            output = res["stdout"] or "(No changes)"
            return output
        else:
            return f"Error viewing diff: {res['stderr']}"

    @mcp_server.tool()
    async def switch_branch(branch_name: str, create_if_not_exists: bool = False) -> str:
        """
        切換分支 (git checkout / switch)。
        
        Args:
            branch_name: 目標分支名稱
            create_if_not_exists: 若不存在是否自動建立 (-b)
            
        Returns:
            操作結果
        """
        # check if branch exists
        check_res = run_git_command(["rev-parse", "--verify", branch_name])
        exists = check_res["success"]
        
        if not exists and create_if_not_exists:
            res = run_git_command(["checkout", "-b", branch_name])
        else:
            res = run_git_command(["checkout", branch_name])
            
        if res["success"]:
            # 獲取當前狀態確認
            status_res = run_git_command(["status", "-sb"])
            return json.dumps({
                "status": "success",
                "message": res["stderr"] or res["stdout"], # git checkout usually outputs to stderr
                "current_state": status_res["stdout"]
            }, indent=2, ensure_ascii=False)
        else:
            return f"Error switching branch: {res['stderr']}"

    @mcp_server.tool()
    async def get_commit_history(limit: int = 10, branch: Optional[str] = None) -> str:
        """
        獲取 Commit 歷史記錄 (git log)。
        
        Args:
            limit: 返回筆數 (預設 10)
            branch: 指定分支 (可選)
            
        Returns:
            Commit 列表 (Hash, Author, Date, Message)
        """
        args = ["log", f"-n {limit}", "--pretty=format:%h|%an|%ad|%s", "--date=iso"]
        if branch:
            args.append(branch)
            
        res = run_git_command(args)
        
        if res["success"]:
            lines = res["stdout"].split('\n')
            history = []
            for line in lines:
                if not line: continue
                try:
                    parts = line.split('|', 3)
                    if len(parts) == 4:
                        history.append({
                            "hash": parts[0],
                            "author": parts[1],
                            "date": parts[2],
                            "message": parts[3]
                        })
                except:
                    continue
                    
            return json.dumps(history, indent=2, ensure_ascii=False)
        else:
            return f"Error getting history: {res['stderr']}"

    logger.info("git_tools_registered", tool_count=4)
    return 4
