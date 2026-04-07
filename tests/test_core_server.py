# Verify Core_Server (Migration 20260111)
"""
伺服器整合測試
=============
"""

###
# [Imports]
###
import pytest
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.config import get_config, AppConfig, ServerConfig, FeatureFlags
from src.security import (
    SecurityContext, 
    PermissionLevel, 
    authenticate_request,
    check_permission,
    AuthenticationError,
    AuthorizationError,
)


class TestServerConfig:
    """配置模組測試。"""
    
    def test_default_config(self):
        """測試預設配置值。"""
        config = AppConfig()
        
        assert config.server.name == "agent-runtime-mcp"
        assert config.server.server_mode == "development"
        assert config.server.read_only is False
        
    def test_feature_flags_default(self):
        """測試功能開關預設值。"""
        flags = FeatureFlags()
        
        assert flags.database is True
        assert flags.browser is True
        assert flags.infrastructure is True
        assert flags.debugging is True


class TestSecurity:
    """安全性模組測試。"""
    
    def test_security_context_from_config(self):
        """測試從配置建立安全上下文。"""
        ctx = SecurityContext.from_config()
        
        assert ctx.permission_level == PermissionLevel.WRITE
        assert isinstance(ctx.is_authenticated, bool)
    
    def test_permission_levels(self):
        """測試權限等級比較。"""
        assert PermissionLevel.NONE.value < PermissionLevel.READ.value
        assert PermissionLevel.READ.value < PermissionLevel.WRITE.value
        assert PermissionLevel.WRITE.value < PermissionLevel.ADMIN.value
    
    def test_check_permission_success(self):
        """測試權限檢查通過。"""
        ctx = SecurityContext(permission_level=PermissionLevel.WRITE)
        
        # 不應拋出異常
        check_permission(ctx, PermissionLevel.READ)
        check_permission(ctx, PermissionLevel.WRITE)
    
    def test_check_permission_failure(self):
        """測試權限不足。"""
        ctx = SecurityContext(permission_level=PermissionLevel.READ)
        
        with pytest.raises(AuthorizationError):
            check_permission(ctx, PermissionLevel.WRITE)


class TestValidators:
    """驗證器測試。"""
    
    def test_sql_query_validation(self):
        """測試 SQL 查詢驗證。"""
        from src.utils.validators import SQLQueryInput
        
        # 合法查詢
        valid = SQLQueryInput(query="SELECT * FROM users WHERE id = :id")
        assert valid.query == "SELECT * FROM users WHERE id = :id"
        
        # 危險查詢
        with pytest.raises(ValueError):
            SQLQueryInput(query="DROP DATABASE production")
    
    def test_file_path_validation(self):
        """測試檔案路徑驗證。"""
        from src.utils.validators import FilePathInput
        
        # 禁止路徑遍歷
        with pytest.raises(ValueError, match="目錄遍歷"):
            FilePathInput(path="../../../etc/passwd")
    
    def test_url_validation(self):
        """測試 URL 驗證。"""
        from src.utils.validators import URLInput
        
        valid = URLInput(url="https://example.com/api")
        assert valid.url == "https://example.com/api"
        
        with pytest.raises(ValueError):
            URLInput(url="not-a-url")
