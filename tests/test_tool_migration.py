# Verify Tool_Migration (Migration 20260111)
"""
資料庫遷移工具測試
=================
"""

###
# [Imports]
###
import pytest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.tools.migration import MigrationManager, get_migration_manager


class TestMigrationManager:
    """MigrationManager 單元測試。"""
    
    @pytest.fixture
    def temp_migrations_dir(self, tmp_path: Path) -> Path:
        """建立臨時遷移目錄。"""
        migrations_dir = tmp_path / "migrations"
        migrations_dir.mkdir()
        return migrations_dir
    
    @pytest.fixture
    def migration_manager(self, temp_migrations_dir: Path) -> MigrationManager:
        """建立測試用遷移管理器。"""
        return MigrationManager(migrations_dir=temp_migrations_dir)
    
    def test_discover_migrations_empty(self, migration_manager: MigrationManager):
        """測試空目錄回傳空列表。"""
        migrations = migration_manager.discover_migrations()
        assert migrations == []
    
    def test_discover_migrations_finds_valid_files(
        self, 
        migration_manager: MigrationManager,
        temp_migrations_dir: Path
    ):
        """測試發現有效的遷移檔案。"""
        # 建立測試遷移檔案
        (temp_migrations_dir / "001_create_users.sql").write_text(
            "CREATE TABLE users (id INTEGER);", 
            encoding="utf-8"
        )
        (temp_migrations_dir / "002_add_email.sql").write_text(
            "ALTER TABLE users ADD email TEXT;",
            encoding="utf-8"
        )
        # 無效檔案 (不符合命名規則)
        (temp_migrations_dir / "invalid.sql").write_text("SELECT 1;", encoding="utf-8")
        
        migrations = migration_manager.discover_migrations()
        
        assert len(migrations) == 2
        assert migrations[0]["id"] == "001_create_users"
        assert migrations[0]["sequence"] == 1
        assert migrations[1]["id"] == "002_add_email"
        assert migrations[1]["sequence"] == 2
    
    def test_discover_migrations_preserves_order(
        self,
        migration_manager: MigrationManager,
        temp_migrations_dir: Path
    ):
        """測試遷移按序號排序。"""
        (temp_migrations_dir / "003_third.sql").write_text("SELECT 3;", encoding="utf-8")
        (temp_migrations_dir / "001_first.sql").write_text("SELECT 1;", encoding="utf-8")
        (temp_migrations_dir / "002_second.sql").write_text("SELECT 2;", encoding="utf-8")
        
        migrations = migration_manager.discover_migrations()
        
        assert [m["sequence"] for m in migrations] == [1, 2, 3]
    
    def test_compute_checksum(self, migration_manager: MigrationManager):
        """測試校驗碼計算。"""
        content = "CREATE TABLE test (id INTEGER);"
        checksum = migration_manager._compute_checksum(content)
        
        assert isinstance(checksum, str)
        assert len(checksum) == 32  # MD5 hex digest
        
        # 相同內容產生相同校驗碼
        assert checksum == migration_manager._compute_checksum(content)
        
        # 不同內容產生不同校驗碼
        assert checksum != migration_manager._compute_checksum("SELECT 1;")
    
    @pytest.mark.asyncio
    async def test_get_applied_migrations_empty_history(
        self, 
        migration_manager: MigrationManager
    ):
        """測試歷史表不存在時回傳空列表。"""
        # Mock 資料庫管理器
        mock_db = AsyncMock()
        mock_db.execute_query.side_effect = Exception("no such table: _migration_history")
        migration_manager._db_manager = mock_db
        
        applied = await migration_manager.get_applied_migrations()
        
        assert applied == []
    
    @pytest.mark.asyncio
    async def test_get_pending_migrations(
        self,
        migration_manager: MigrationManager,
        temp_migrations_dir: Path
    ):
        """測試取得待處理遷移。"""
        # 建立遷移檔案
        (temp_migrations_dir / "001_done.sql").write_text("SELECT 1;", encoding="utf-8")
        (temp_migrations_dir / "002_pending.sql").write_text("SELECT 2;", encoding="utf-8")
        
        # Mock 已執行遷移
        mock_db = AsyncMock()
        mock_db.execute_query.return_value = [
            {"migration_id": "001_done", "applied_at": "2026-01-01", "checksum": "abc"}
        ]
        migration_manager._db_manager = mock_db
        
        pending = await migration_manager.get_pending_migrations()
        
        assert len(pending) == 1
        assert pending[0]["id"] == "002_pending"


class TestMigrationManagerIntegration:
    """遷移管理器整合測試 (需要實際資料庫)。"""
    
    @pytest.mark.asyncio
    async def test_apply_migration_success(self, tmp_path: Path):
        """測試執行遷移成功。"""
        # 建立臨時遷移目錄
        migrations_dir = tmp_path / "migrations"
        migrations_dir.mkdir()
        
        # 建立遷移檔案
        (migrations_dir / "001_test.sql").write_text(
            "CREATE TABLE test_table (id INTEGER PRIMARY KEY);",
            encoding="utf-8"
        )
        
        manager = MigrationManager(migrations_dir=migrations_dir)
        
        # Mock 資料庫管理器
        mock_db = AsyncMock()
        mock_db.execute_write = AsyncMock(return_value=0)
        manager._db_manager = mock_db
        
        result = await manager.apply_migration("001_test")
        
        assert result["success"] is True
        assert result["migration_id"] == "001_test"
        assert mock_db.execute_write.call_count >= 2  # SQL + 歷史記錄
    
    @pytest.mark.asyncio
    async def test_rollback_migration_success(self, tmp_path: Path):
        """測試回滾遷移成功。"""
        migrations_dir = tmp_path / "migrations"
        migrations_dir.mkdir()
        
        # 建立回滾檔案
        (migrations_dir / "001_test.down.sql").write_text(
            "DROP TABLE IF EXISTS test_table;",
            encoding="utf-8"
        )
        
        manager = MigrationManager(migrations_dir=migrations_dir)
        
        # Mock 資料庫管理器
        mock_db = AsyncMock()
        mock_db.execute_query = AsyncMock(return_value=[
            {"migration_id": "001_test", "applied_at": "2026-01-01", "checksum": "abc"}
        ])
        mock_db.execute_write = AsyncMock(return_value=0)
        manager._db_manager = mock_db
        
        result = await manager.rollback_migration("001_test")
        
        assert result["success"] is True
        assert result["migration_id"] == "001_test"
        assert "成功回滾" in result["message"]
    
    @pytest.mark.asyncio
    async def test_rollback_migration_not_applied(self, tmp_path: Path):
        """測試回滾未執行的遷移時拋出錯誤。"""
        migrations_dir = tmp_path / "migrations"
        migrations_dir.mkdir()
        
        manager = MigrationManager(migrations_dir=migrations_dir)
        
        # Mock 資料庫管理器，無已執行遷移
        mock_db = AsyncMock()
        mock_db.execute_query = AsyncMock(return_value=[])
        manager._db_manager = mock_db
        
        with pytest.raises(ValueError, match="尚未執行"):
            await manager.rollback_migration("001_not_applied")
    
    @pytest.mark.asyncio
    async def test_rollback_migration_no_down_file(self, tmp_path: Path):
        """測試回滾時缺少 .down.sql 檔案時拋出錯誤。"""
        migrations_dir = tmp_path / "migrations"
        migrations_dir.mkdir()
        
        manager = MigrationManager(migrations_dir=migrations_dir)
        
        # Mock 資料庫管理器
        mock_db = AsyncMock()
        mock_db.execute_query = AsyncMock(return_value=[
            {"migration_id": "001_test", "applied_at": "2026-01-01", "checksum": "abc"}
        ])
        manager._db_manager = mock_db
        
        with pytest.raises(FileNotFoundError, match="回滾檔案不存在"):
            await manager.rollback_migration("001_test")
