# Verify Tool_Database (Migration 20260111)
"""
數據庫工具測試
=============
"""

###
# [Imports]
###
import json
import pytest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.tools.database import DatabaseManager, get_db_manager


class TestDatabaseManager:
    """DatabaseManager 單元測試。"""
    
    @pytest.fixture
    def db_manager(self, tmp_path: Path) -> DatabaseManager:
        """建立測試用資料庫管理器。"""
        # Patch logic: Force get_db_manager to align with our test instance if needed?
        # But TestDatabaseManager logic uses `db_manager` fixture DIRECTLY.
        # It does not call `get_db_manager()` inside the method logic usually.
        # But verify internal calls. internal calls like `begin_transaction` use `self`.
        
        # Reset Global Singleton just in case
        from src.tools.database import _db_manager
        import src.tools.database
        src.tools.database._db_manager = None
        
        db_url = f"sqlite:///{tmp_path}/test.db"
        return DatabaseManager(db_url)
    
    @pytest.mark.asyncio
    async def test_connect_creates_database(self, db_manager: DatabaseManager):
        """測試連接時自動建立資料庫檔案。"""
        await db_manager.connect()
        
        assert db_manager.db_path.exists()
        assert db_manager._connection is not None
        
        await db_manager.disconnect()
    
    @pytest.mark.asyncio
    async def test_execute_query_returns_results(self, db_manager: DatabaseManager):
        """測試 SQL 查詢結果。"""
        await db_manager.connect()
        
        # 建立測試表
        await db_manager.execute_write(
            "CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT)"
        )
        await db_manager.execute_write(
            "INSERT INTO users (name) VALUES ('Alice'), ('Bob')"
        )
        
        # 查詢
        response = await db_manager.execute_query("SELECT * FROM users")
        results = response["results"]
        
        assert len(results) == 2
        assert results[0]["name"] == "Alice"
        assert results[1]["name"] == "Bob"
        
        await db_manager.disconnect()
    
    @pytest.mark.asyncio
    async def test_get_schema(self, db_manager: DatabaseManager):
        """測試獲取資料庫結構。"""
        await db_manager.connect()
        
        await db_manager.execute_write(
            "CREATE TABLE products (id INTEGER PRIMARY KEY, title TEXT, price REAL)"
        )
        
        schema = await db_manager.get_schema()
        
        assert len(schema) == 1
        assert schema[0]["table_name"] == "products"
        assert len(schema[0]["columns"]) == 3
        
        await db_manager.disconnect()
    
    @pytest.mark.asyncio
    async def test_generate_typescript_types(self, db_manager: DatabaseManager):
        """測試 TypeScript 型別生成。"""
        await db_manager.connect()
        
        await db_manager.execute_write(
            "CREATE TABLE orders (id INTEGER PRIMARY KEY, amount REAL, note TEXT)"
        )
        
        schema = await db_manager.get_schema()
        ts_code = db_manager.generate_typescript_types(schema)
        
        assert "export interface Orders" in ts_code
        assert "id: number" in ts_code
        assert "amount: number" in ts_code
        assert "note: string" in ts_code
        
        await db_manager.disconnect()
    
    @pytest.mark.asyncio
    async def test_sql_injection_prevention(self, db_manager: DatabaseManager):
        """測試 SQL 注入防護。"""
        await db_manager.connect()
        
        # 嘗試危險查詢
        with pytest.raises(ValueError, match="Risk Guard"):
            await db_manager.execute_query("SELECT * FROM users; DROP TABLE users;--")
        
        await db_manager.disconnect()


class TestDatabaseTools:
    """數據庫 MCP 工具整合測試。"""
    
    @pytest.mark.asyncio
    async def test_execute_sql_tool(self):
        """測試 execute_sql 工具。"""
        # 此測試需要模擬 MCP 伺服器環境
        # 實際整合測試在 test_server.py 中進行
        pass


class TestTransactionManagement:
    """交易管理功能測試。"""
    
    @pytest.fixture
    def db_manager(self, tmp_path: Path) -> DatabaseManager:
        """建立測試用資料庫管理器。"""
        db_url = f"sqlite:///{tmp_path}/test.db"
        return DatabaseManager(db_url)
    
    @pytest.mark.asyncio
    async def test_transaction_commit(self, db_manager: DatabaseManager):
        """測試交易成功提交。"""
        await db_manager.connect()
        
        # 建立測試表
        await db_manager.execute_write("CREATE TABLE tx_test (id INTEGER, val TEXT)")
        
        # 使用交易上下文
        async with db_manager.transaction():
            await db_manager.execute_write("INSERT INTO tx_test (id, val) VALUES (1, 'a')")
            await db_manager.execute_write("INSERT INTO tx_test (id, val) VALUES (2, 'b')")
        
        # 驗證資料已提交
        response = await db_manager.execute_query("SELECT * FROM tx_test ORDER BY id")
        results = response["results"]
        assert len(results) == 2
        assert results[0]["val"] == "a"
        assert results[1]["val"] == "b"
        
        await db_manager.disconnect()
    
    @pytest.mark.asyncio
    async def test_transaction_rollback_on_error(self, db_manager: DatabaseManager):
        """測試交易發生錯誤時自動回滾。"""
        await db_manager.connect()
        
        # 建立測試表
        await db_manager.execute_write("CREATE TABLE tx_rollback_test (id INTEGER PRIMARY KEY)")
        
        # 預先插入一筆資料
        await db_manager.execute_write("INSERT INTO tx_rollback_test (id) VALUES (1)")
        
        # 嘗試在交易中執行會失敗的操作
        try:
            async with db_manager.transaction():
                await db_manager.execute_write("INSERT INTO tx_rollback_test (id) VALUES (2)")
                # 故意插入重複的主鍵，觸發錯誤
                await db_manager.execute_write("INSERT INTO tx_rollback_test (id) VALUES (1)")
        except Exception:
            pass  # 預期會拋出異常
        
        # 驗證交易已回滾，只有原本的 1 筆資料
        response = await db_manager.execute_query("SELECT * FROM tx_rollback_test")
        results = response["results"]
        assert len(results) == 1
        assert results[0]["id"] == 1
        
        await db_manager.disconnect()
    
    @pytest.mark.asyncio
    async def test_begin_transaction_error_when_already_in_transaction(self, db_manager: DatabaseManager):
        """測試重複開始交易時拋出錯誤。"""
        await db_manager.connect()
        
        await db_manager.begin_transaction()
        
        with pytest.raises(RuntimeError, match="Already in transaction"):
            await db_manager.begin_transaction()
        
        await db_manager.rollback()
        await db_manager.disconnect()
    
    @pytest.mark.asyncio
    async def test_commit_error_when_not_in_transaction(self, db_manager: DatabaseManager):
        """測試未在交易中提交時拋出錯誤。"""
        await db_manager.connect()
        
        with pytest.raises(RuntimeError, match="No transaction to commit"):
            await db_manager.commit()
        
        await db_manager.disconnect()
