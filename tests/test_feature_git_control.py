# Verify Feature_GitControl (Migration 20260111)
###
# [Imports]
###
import pytest
import json
import asyncio
import subprocess
from unittest.mock import MagicMock, patch, AsyncMock
from src.tools.git_control import (
    run_git_command,
    commit_changes_logic,
    view_diff_logic,
    switch_branch_logic,
    get_commit_history_logic,
    generate_changelog_data,
    register_git_tools
)

# --- Logic Layer Tests ---

@patch("src.tools.git_control.subprocess.run")
def test_run_git_command_success(mock_run):
    mock_run.return_value = MagicMock(returncode=0, stdout="git output\n", stderr="")
    res = run_git_command(["status"])
    assert res["success"] is True
    assert res["stdout"] == "git output"
    assert res["returncode"] == 0

@patch("src.tools.git_control.subprocess.run")
def test_run_git_command_failure(mock_run):
    mock_run.return_value = MagicMock(returncode=1, stdout="", stderr="error msg")
    res = run_git_command(["invalid"])
    assert res["success"] is False
    assert res["stderr"] == "error msg"

@patch("src.tools.git_control.subprocess.run", side_effect=subprocess.TimeoutExpired(cmd="git", timeout=30))
def test_run_git_command_timeout(mock_run):
    res = run_git_command(["hang"])
    assert res["success"] is False
    assert "timed out" in res["stderr"]

@patch("src.tools.git_control.subprocess.run", side_effect=FileNotFoundError)
def test_run_git_command_not_found(mock_run):
    res = run_git_command(["status"])
    assert res["success"] is False
    assert "not found" in res["stderr"]

@pytest.mark.asyncio
async def test_commit_changes_logic_fail_stage():
    with patch("src.tools.git_control.run_git_command") as mock_run:
        # Stage failed
        mock_run.return_value = {"success": False, "stdout": "", "stderr": "add failed", "returncode": 1}
        res = await commit_changes_logic("msg", ["bad.file"])
        assert res["success"] is False
        assert "Error staging" in res["error"]

@pytest.mark.asyncio
async def test_commit_changes_empty_msg():
    res = await commit_changes_logic("")
    assert res["success"] is False

@pytest.mark.asyncio
async def test_switch_branch_logic_failure():
    with patch("src.tools.git_control.run_git_command") as mock_run:
        # Check exists -> False, Create -> False (Fail)
        mock_run.side_effect = [
            {"success": False}, # check
            {"success": False, "stderr": "fatal error"} # create
        ]
        res = await switch_branch_logic("newconfig", create_if_not_exists=True)
        assert res["success"] is False
        assert res["error"] == "fatal error"

@pytest.mark.asyncio
async def test_get_commit_history_logic_fail():
    with patch("src.tools.git_control.run_git_command") as mock_run:
        mock_run.return_value = {"success": False, "stderr": "fatal"}
        with pytest.raises(RuntimeError) as exc:
            await get_commit_history_logic()
        assert "Git log failed" in str(exc.value)

@pytest.mark.asyncio
async def test_commit_changes_logic():
    with patch("src.tools.git_control.run_git_command") as mock_run:
        # Mock add success and commit success
        mock_run.side_effect = [
            {"success": True, "stdout": "", "stderr": "", "returncode": 0}, # add
            {"success": True, "stdout": "[master 123] msg", "stderr": "", "returncode": 0} # commit
        ]
        
        res = await commit_changes_logic("commit msg", ["file.txt"])
        assert res["success"] is True
        assert "[master 123]" in res["stdout"]

@pytest.mark.asyncio
async def test_view_diff_logic():
    with patch("src.tools.git_control.run_git_command") as mock_run:
        mock_run.return_value = {"success": True, "stdout": "diff content", "stderr": "", "returncode": 0}
        
        res = await view_diff_logic("file.py")
        assert res["success"] is True
        assert res["stdout"] == "diff content"

@pytest.mark.asyncio
async def test_get_commit_history_logic():
    with patch("src.tools.git_control.run_git_command") as mock_run:
        git_log_output = "hash1|author1|date1|msg1\nhash2|author2|date2|msg2"
        mock_run.return_value = {"success": True, "stdout": git_log_output, "stderr": "", "returncode": 0}
        
        history = await get_commit_history_logic()
        assert len(history) == 2
        assert history[0]["hash"] == "hash1"
        assert history[1]["message"] == "msg2"

@pytest.mark.asyncio
async def test_generate_changelog_data():
    with patch("src.tools.git_control.run_git_command") as mock_run:
        mock_run.return_value = {"success": True, "stdout": "feat: A\nfix: B", "stderr": "", "returncode": 0}
        
        commits = await generate_changelog_data()
        assert len(commits) == 2
        assert commits[0]["message"] == "feat: A"

# --- Interface Layer Tests (MCP Tools) ---

@pytest.mark.asyncio
async def test_git_tools_wrapper():
    # Mock all logic functions
    with patch("src.tools.git_control.commit_changes_logic", new_callable=AsyncMock) as mock_commit, \
         patch("src.tools.git_control.generate_changelog_data", new_callable=AsyncMock) as mock_changelog:
        
        # Setup Server
        mock_server = MagicMock()
        tools = {}
        mock_server.tool = lambda: (lambda f: tools.update({f.__name__: f}) or f)
        register_git_tools(mock_server)
        
        # Test Commit Tool (Success)
        mock_commit.return_value = {"success": True, "stdout": "ok"}
        commit_tool = tools["commit_changes"]
        res_str = await commit_tool("msg")
        res = json.loads(res_str)
        assert res["status"] == "success"
        assert res["data"]["output"] == "ok"
        
        # Test Test Changelog Tool (Rendering)
        mock_changelog.return_value = [{"message": "feat: new thing"}, {"message": "fix: bug"}]
        changelog_tool = tools["generate_changelog"]
        res_str = await changelog_tool()
        res = json.loads(res_str)
        
        assert res["status"] == "success"
        md = res["data"]["markdown"]
        assert "## Features" in md
        assert "- feat: new thing" in md
        assert "## Fixes" in md

@pytest.mark.asyncio
async def test_git_tools_generic_exception():
    with patch("src.tools.git_control.commit_changes_logic", new_callable=AsyncMock) as mock_commit:
        mock_commit.side_effect = Exception("Surprise bomb")
        
        mock_server = MagicMock()
        tools = {}
        mock_server.tool = lambda: (lambda f: tools.update({f.__name__: f}) or f)
        register_git_tools(mock_server)
        
        commit_tool = tools["commit_changes"]
        res_str = await commit_tool("msg")
        res = json.loads(res_str)
        
        assert res["status"] == "error"
        assert res["error"]["code"] == "internal_error"
        assert "Surprise bomb" in res["error"]["message"]
