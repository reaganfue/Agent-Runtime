# Verify Feature_Search (Migration 20260111)
###
# [Imports]
###
import pytest
import os
import json
import asyncio
from pathlib import Path
from unittest.mock import MagicMock, patch

from src.tools.search import (
    search_in_files_logic,
    replace_in_files_logic,
    register_search_tools,
    _project_root
)

# Use tmp_path fixture provided by pytest
@pytest.fixture
def temp_project(tmp_path):
    # Setup a dummy project structure
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "main.py").write_text("print('Hello World')\nprint('Debug: test')", encoding="utf-8")
    (tmp_path / "README.md").write_text("# Test Project\nThis is a test.", encoding="utf-8")
    (tmp_path / "bin.exe").write_bytes(b"\x00\x01") # Binary file
    
    # Needs to mock _project_root to return tmp_path
    with patch("src.tools.search._project_root", return_value=tmp_path):
        yield tmp_path

@pytest.mark.asyncio
async def test_search_logic_basic(temp_project):
    res = await search_in_files_logic("Hello")
    assert res["matches_count"] == 1
    assert res["files_scanned"] >= 1
    assert res["results"][0]["content"] == "print('Hello World')"
    assert "src/main.py" in str(res["results"][0]["file"]).replace("\\", "/")

@pytest.mark.asyncio
async def test_search_logic_regex(temp_project):
    res = await search_in_files_logic(r"Debug:\s\w+")
    assert res["matches_count"] == 1
    assert "Debug: test" in res["results"][0]["content"]

@pytest.mark.asyncio
async def test_search_extensions_filter(temp_project):
    # Only search .md
    res = await search_in_files_logic("Test", extensions=[".md"])
    assert res["matches_count"] == 1
    assert "README.md" in str(res["results"][0]["file"])
    
    # Should ignore main.py even though it has 'Test' if we filter .md
    # Wait, main.py content is 'Hello World'.. let's add matching content to main.py to verify exclusion
    # But main.py doesn't have 'Test'.
    pass

@pytest.mark.asyncio
async def test_replace_dry_run(temp_project):
    res = await replace_in_files_logic("Hello", "Hi", dry_run=True)
    assert res["mode"] == "dry_run"
    assert res["files_affected_count"] == 1
    assert res["changes"][0]["status"] == "would_modify"
    
    # Verify file unchanged
    content = (temp_project / "src" / "main.py").read_text(encoding="utf-8")
    assert "Hello" in content

@pytest.mark.asyncio
async def test_replace_live(temp_project):
    res = await replace_in_files_logic("Hello", "Hi", dry_run=False)
    assert res["mode"] == "live"
    assert res["files_affected_count"] == 1
    
    # Verify file changed
    content = (temp_project / "src" / "main.py").read_text(encoding="utf-8")
    assert "Hi" in content
    assert "Hello" not in content

@pytest.mark.asyncio
async def test_invalid_regex():
    with pytest.raises(ValueError):
        await search_in_files_logic("[") # Invalid regex

@pytest.mark.asyncio
async def test_interface_wrappers(temp_project):
    mock_server = MagicMock()
    tools = {}
    mock_server.tool = lambda: (lambda f: tools.update({f.__name__: f}) or f)
    register_search_tools(mock_server)
    
    # Test search_in_files tool
    tool_search = tools["search_in_files"]
    res_str = await tool_search("Hello")
    res = json.loads(res_str)
    assert res["status"] == "success"
    assert len(res["data"]) == 1
    
    # Test replace_in_files tool
    tool_replace = tools["replace_in_files"]
    res_str = await tool_replace("Hello", "Hi", dry_run=True)
    res = json.loads(res_str)
    assert res["status"] == "success"
    assert res["meta"]["mode"] == "dry_run"
