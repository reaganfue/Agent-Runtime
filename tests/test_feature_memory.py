# Verify Feature_Memory (Migration 20260111)
###
# [Imports]
###
import pytest
import json
from pathlib import Path
from unittest.mock import MagicMock, patch
from src.tools.memory import MemoryManager, register_memory_tools, _dumps

# --- Fixtures ---

@pytest.fixture
def mock_config(tmp_path):
    with patch("src.tools.memory.get_config") as mock:
        # Mock system root path to a temp dir
        mock.return_value.system.root_path = tmp_path
        yield mock

@pytest.fixture
def memory_manager(mock_config, tmp_path):
    # Initialize manager with temp path
    # We must patch get_config inside _project_root used by __init__
    # But effectively passing storage_dir bypasses usage of _project_root for the file location
    # However _project_root is still called.
    
    manager = MemoryManager(storage_dir=tmp_path / "data" / "memory")
    return manager

# --- Logic Layer Tests ---

def test_memory_manager_init(memory_manager, tmp_path):
    assert memory_manager.memory_file == tmp_path / "data" / "memory" / "project_memory.json"
    assert memory_manager.memory_file.exists()
    
    with open(memory_manager.memory_file, "r", encoding="utf-8") as f:
        data = json.load(f)
        assert "meta" in data
        assert "entries" in data

def test_memory_set_get(memory_manager):
    # Test Set
    entry = memory_manager.set("test_key", "test_value", "test_cat")
    assert entry["value"] == "test_value"
    assert entry["category"] == "test_cat"
    
    # Test Get
    retrieved = memory_manager.get("test_key")
    assert retrieved == entry
    assert retrieved["value"] == "test_value"
    
def test_memory_persistence(memory_manager, tmp_path):
    memory_manager.set("persist_key", "persist_value")
    
    # Re-instantiate manager
    new_manager = MemoryManager(storage_dir=tmp_path / "data" / "memory")
    retrieved = new_manager.get("persist_key")
    assert retrieved is not None
    assert retrieved["value"] == "persist_value"

def test_memory_search(memory_manager):
    memory_manager.set("apple", "red fruit")
    memory_manager.set("banana", "yellow fruit")
    memory_manager.set("cherry", "red berry")
    
    # Search "red"
    res = memory_manager.search("red")
    assert len(res) == 2
    assert "apple" in res
    assert "cherry" in res
    assert "banana" not in res
    
    # Search "banana" (key match)
    res2 = memory_manager.search("banana")
    assert len(res2) == 1
    assert "banana" in res2

# --- Interface Layer Tests (MCP Tools) ---

@pytest.mark.asyncio
async def test_read_memory_tool(memory_manager):
    # Setup global _manager singleton for the tool functions
    with patch("src.tools.memory._manager", memory_manager):
        
        # Mock MCP server to extract tool function
        mock_server = MagicMock()
        tools = {}
        def tool_decorator():
            def wrapper(func):
                tools[func.__name__] = func
                return func
            return wrapper
        mock_server.tool = tool_decorator
        
        register_memory_tools(mock_server)
        read_tool = tools["read_memory"]
        
        # 1. Test Not Found (Should be JSON error)
        res_str = await read_tool("missing_key")
        res = json.loads(res_str)
        assert res["status"] == "error"
        assert res["error"]["code"] == "not_found"
        
        # 2. Test Found (Should be JSON success)
        memory_manager.set("exists", "val")
        res_str = await read_tool("exists")
        res = json.loads(res_str)
        assert res["status"] == "success"
        assert res["data"]["value"] == "val"

@pytest.mark.asyncio
async def test_write_memory_tool(memory_manager):
    with patch("src.tools.memory._manager", memory_manager):
        mock_server = MagicMock()
        tools = {}
        mock_server.tool = lambda: (lambda f: tools.update({f.__name__: f}) or f)
        
        register_memory_tools(mock_server)
        write_tool = tools["write_memory"]
        
        res_str = await write_tool("tool_key", "tool_val")
        res = json.loads(res_str)
        
        assert res["status"] == "success"
        assert memory_manager.get("tool_key")["value"] == "tool_val"

@pytest.mark.asyncio
async def test_search_memory_tool(memory_manager):
    with patch("src.tools.memory._manager", memory_manager):
        mock_server = MagicMock()
        tools = {}
        mock_server.tool = lambda: (lambda f: tools.update({f.__name__: f}) or f)
        
        register_memory_tools(mock_server)
        search_tool = tools["search_memory"]
        
        memory_manager.set("s1", "abc")
        memory_manager.set("s2", "def")
        
        res_str = await search_tool("abc")
        res = json.loads(res_str)
        assert res["status"] == "success"
        assert len(res["data"]) == 1
        assert "s1" in res["data"]
