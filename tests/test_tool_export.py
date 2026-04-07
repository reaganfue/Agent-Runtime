# Verify Tool_Export (Migration 20260111)
"""
資料匯出工具測試
===============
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

from src.tools.export import (
    export_table_csv,
    export_table_json,
    export_query_result,
    get_export_directory,
)


class TestExportFunctions:
    """匯出功能單元測試。"""
    
    @pytest.fixture
    def mock_db_results(self):
        """模擬資料庫查詢結果。"""
        return [
            {"id": 1, "name": "Alice", "email": "alice@example.com"},
            {"id": 2, "name": "Bob", "email": "bob@example.com"},
            {"id": 3, "name": "Charlie", "email": "charlie@example.com"},
        ]
    
    @pytest.mark.asyncio
    async def test_export_table_csv(self, tmp_path: Path, mock_db_results):
        """測試匯出資料表為 CSV。"""
        output_path = tmp_path / "test_export.csv"
        
        with patch("src.tools.database.get_db_manager") as mock_get_db:
            mock_db = AsyncMock()
            mock_db.execute_query = AsyncMock(return_value=mock_db_results)
            mock_get_db.return_value = mock_db
            
            result = await export_table_csv("users", output_path)
        
        assert result["success"] is True
        assert result["format"] == "csv"
        assert result["row_count"] == 3
        assert output_path.exists()
        
        # 驗證 CSV 內容
        content = output_path.read_text(encoding="utf-8-sig")
        assert "id,name,email" in content
        assert "Alice" in content
        assert "Bob" in content
    
    @pytest.mark.asyncio
    async def test_export_table_json(self, tmp_path: Path, mock_db_results):
        """測試匯出資料表為 JSON。"""
        output_path = tmp_path / "test_export.json"
        
        with patch("src.tools.database.get_db_manager") as mock_get_db:
            mock_db = AsyncMock()
            mock_db.execute_query = AsyncMock(return_value=mock_db_results)
            mock_get_db.return_value = mock_db
            
            result = await export_table_json("users", output_path)
        
        assert result["success"] is True
        assert result["format"] == "json"
        assert result["row_count"] == 3
        assert output_path.exists()
        
        # 驗證 JSON 內容
        with open(output_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        assert len(data) == 3
        assert data[0]["name"] == "Alice"
    
    @pytest.mark.asyncio
    async def test_export_empty_table(self, tmp_path: Path):
        """測試匯出空資料表。"""
        with patch("src.tools.database.get_db_manager") as mock_get_db:
            mock_db = AsyncMock()
            mock_db.execute_query = AsyncMock(return_value=[])
            mock_get_db.return_value = mock_db
            
            result = await export_table_csv("empty_table")
        
        assert result["success"] is True
        assert result["row_count"] == 0
        assert "為空" in result["message"]
    
    @pytest.mark.asyncio
    async def test_export_query_result_csv(self, tmp_path: Path, mock_db_results):
        """測試匯出查詢結果為 CSV。"""
        output_path = tmp_path / "query_result.csv"
        
        with patch("src.tools.database.get_db_manager") as mock_get_db:
            mock_db = AsyncMock()
            mock_db.execute_query = AsyncMock(return_value=mock_db_results)
            mock_get_db.return_value = mock_db
            
            result = await export_query_result(
                "SELECT * FROM users WHERE id > 1",
                format="csv",
                output_path=output_path
            )
        
        assert result["success"] is True
        assert result["format"] == "csv"
        assert output_path.exists()
    
    @pytest.mark.asyncio
    async def test_export_query_result_json(self, tmp_path: Path, mock_db_results):
        """測試匯出查詢結果為 JSON。"""
        output_path = tmp_path / "query_result.json"
        
        with patch("src.tools.database.get_db_manager") as mock_get_db:
            mock_db = AsyncMock()
            mock_db.execute_query = AsyncMock(return_value=mock_db_results)
            mock_get_db.return_value = mock_db
            
            result = await export_query_result(
                "SELECT * FROM users",
                format="json",
                output_path=output_path
            )
        
        assert result["success"] is True
        assert result["format"] == "json"
        assert output_path.exists()
    
    def test_get_export_directory(self, tmp_path: Path):
        """測試匯出目錄建立。"""
        with patch("src.tools.export.get_data_dir", return_value=tmp_path):
            export_dir = get_export_directory()
        
        assert export_dir.exists()
        assert export_dir.name == "exports"


class TestExportToolValidation:
    """匯出 MCP 工具參數驗證測試。"""
    
    @pytest.mark.asyncio
    async def test_export_data_requires_table_or_query(self):
        """測試必須指定 table_name 或 query。"""
        from src.tools.export import register_export_tools
        
        # 模擬 MCP 伺服器
        mock_mcp = AsyncMock()
        registered_tools = {}
        
        def capture_tool():
            def decorator(func):
                registered_tools[func.__name__] = func
                return func
            return decorator
        
        mock_mcp.tool = capture_tool
        register_export_tools(mock_mcp)
        
        # 呼叫工具，不傳任何參數
        result = await registered_tools["export_data"]()
        result_data = json.loads(result)
        
        assert result_data["success"] is False
        assert "必須指定" in result_data["error"]
