# Verify Feature_DatabaseCore (Migration 20260111)
###
# [Imports]
###
import pytest
import asyncio
import json
import sqlite3
from pathlib import Path
from unittest.mock import MagicMock, patch, AsyncMock
import aiosqlite

from src.tools.database import (
    DatabaseManager, 
    register_database_tools,
    _dumps
)

# Use in-memory DB for tests

###
# [Module Constants]
###
TEST_DB_URL = "sqlite:///:memory:"

@pytest.fixture
async def db_manager():
    manager = DatabaseManager(TEST_DB_URL)
    await manager.connect()
    # Init table
    await manager.execute_write("CREATE TABLE test (id INTEGER PRIMARY KEY, name TEXT)")
    yield manager
    await manager.disconnect()

@pytest.mark.asyncio
async def test_execute_query_logic(db_manager):
    # Use named parameters for dict binding
    await db_manager.execute_write("INSERT INTO test (name) VALUES (:name)", {"name": "Alice"})
    
    res = await db_manager.execute_query("SELECT * FROM test")
    assert isinstance(res, dict)
    assert len(res["results"]) == 1
    assert res["results"][0]["name"] == "Alice"
    assert res["metadata"]["row_count"] == 1

@pytest.mark.asyncio
async def test_execute_write_logic(db_manager):
    # Use positional parameters for list/tuple binding (but here we test dict support so use named)
    res = await db_manager.execute_write("INSERT INTO test (name) VALUES (:name)", {"name": "Bob"})
    assert res["affected_rows"] == 1
    assert res["metadata"]["mode"] == "live"
    
    # Verify
    check = await db_manager.execute_query("SELECT name FROM test WHERE name='Bob'")
    assert check["results"][0]["name"] == "Bob"

@pytest.mark.asyncio
async def test_dry_run_logic(db_manager):
    # Insert initial data
    await db_manager.execute_write("INSERT INTO test (name) VALUES (:name)", {"name": "Original"})

    # Dry Run Update
    res = await db_manager.execute_write(
        "UPDATE test SET name='Changed' WHERE name='Original'",
        dry_run=True
    )
    # In dry_run mode, affected_rows is 0 (nothing actually changed)
    # but simulated_rows shows what would be affected
    assert res["affected_rows"] == 0
    assert res["simulated_rows"] == 1
    assert res["metadata"]["mode"] == "dry_run"

    # Verify rollback
    check = await db_manager.execute_query("SELECT name FROM test")
    assert check["results"][0]["name"] == "Original"

@pytest.mark.asyncio
async def test_transaction_context(db_manager):
    try:
        async with db_manager.transaction():
            await db_manager.execute_write("INSERT INTO test (name) VALUES ('T1')")
            raise RuntimeError("Force Rollback")
    except RuntimeError:
        pass
        
    # Verify nothing inserted
    check = await db_manager.execute_query("SELECT * FROM test WHERE name='T1'")
    assert len(check["results"]) == 0

@pytest.mark.asyncio
async def test_schema_fetching(db_manager):
    schema = await db_manager.get_schema()
    assert isinstance(schema, list)
    assert len(schema) >= 1
    table_def = next(t for t in schema if t["table_name"] == "test")
    assert table_def["table_name"] == "test"
    assert len(table_def["columns"]) == 2 # id, name

# --- Interface Tests ---

@pytest.mark.asyncio
async def test_interface_wrappers():
    mock_server = MagicMock()
    tools = {}
    mock_server.tool = lambda: (lambda f: tools.update({f.__name__: f}) or f)
    register_database_tools(mock_server)
    
    # Mock get_db_manager to return our test db
    with patch("src.tools.database.get_db_manager", new_callable=AsyncMock) as mock_get:
        manager = DatabaseManager(TEST_DB_URL)
        await manager.connect()
        await manager.execute_write("CREATE TABLE users (id INT, name TEXT)")
        await manager.execute_write("INSERT INTO users VALUES (1, 'User')")
        mock_get.return_value = manager

        # Test execute_sql
        tool_query = tools["execute_sql"]
        res_str = await tool_query("SELECT * FROM users")
        res = json.loads(res_str)
        assert res["status"] == "success"
        assert res["data"][0]["name"] == "User"

        # Test create_table
        # Need to mock permission check
        with patch("src.security.check_permission") as mock_perm:
            tool_create = tools["create_table"]
            cols = json.dumps([{"name": "pid", "type": "INT", "primary_key": True}])
            res_str = await tool_create("products", cols)
            res = json.loads(res_str)
            assert res["status"] == "success"
            
            # Verify table created
            schema = await manager.get_schema()
            assert any(t["table_name"] == "products" for t in schema)
        
        await manager.disconnect()

@pytest.mark.asyncio
async def test_safety_guard_logic(db_manager):
    # Test High Risk Interception
    with pytest.raises(PermissionError) as exc:
        await db_manager.execute_write("DROP TABLE test")
    assert "Risk Guard" in str(exc.value)

    # Test Confirm Destructive
    # Note: actually dropping table in in-memory db is fine for test
    await db_manager.execute_write("DROP TABLE test", confirm_destructive=True)
    schema = await db_manager.get_schema()
    assert len(schema) == 0

@pytest.mark.asyncio
async def test_explain_plan(db_manager):
    res = await db_manager.execute_query("SELECT * FROM test", explain=True)
    assert res["plan"] is not None
    assert isinstance(res["plan"], list)
    assert len(res["plan"]) > 0

@pytest.mark.asyncio
async def test_transaction_errors(db_manager):
    # Test nested transaction error
    async with db_manager.transaction():
        with pytest.raises(RuntimeError):
            await db_manager.begin_transaction()
    
    # Test commit outside transaction
    with pytest.raises(RuntimeError):
        await db_manager.commit()

    # Test rollback outside transaction
    with pytest.raises(RuntimeError):
        await db_manager.rollback()

@pytest.mark.asyncio
async def test_connection_failure():
    # Mock connect failure
    with patch("aiosqlite.connect", side_effect=Exception("Conn Fail")):
        manager = DatabaseManager(TEST_DB_URL)
        with pytest.raises(IOError) as exc:
            await manager.connect()
        assert "無法連接資料庫" in str(exc.value)

@pytest.mark.asyncio
async def test_generate_types(db_manager):
    schema = await db_manager.get_schema()
    ts_code = db_manager.generate_typescript_types(schema)
    assert "export interface" in ts_code
    assert "number" in ts_code # id is int
    assert "string" in ts_code # name is nullable text

@pytest.mark.asyncio
async def test_interface_exceptions():
    mock_server = MagicMock()
    tools = {}
    mock_server.tool = lambda: (lambda f: tools.update({f.__name__: f}) or f)
    register_database_tools(mock_server)
    
    with patch("src.tools.database.get_db_manager", new_callable=AsyncMock) as mock_get:
        manager = MagicMock()
        manager.execute_query.side_effect = RuntimeError("Logic Boom")
        mock_get.return_value = manager
        
        tool = tools["execute_sql"]
        res_str = await tool("SELECT 1")
        res = json.loads(res_str)
        assert res["status"] == "error"
        assert res["error"]["code"] == "execution_error"
        assert "Logic Boom" in res["error"]["message"]
