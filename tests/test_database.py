"""
數據庫工具測試
=============
"""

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
        results = await db_manager.execute_query("SELECT * FROM users")
        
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
        with pytest.raises(ValueError, match="潛在危險"):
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
