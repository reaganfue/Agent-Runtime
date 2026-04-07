# Verify Core_Middleware (Migration 20260111)
"""
Middleware 安全中間件測試
========================
"""

###
# [Imports]
###
import pytest
from pathlib import Path
import os

import sys
from src.middleware.core import (
    SecurityMiddleware,
    OperationContext,
    get_middleware,
    protect_tool,
)
from src.middleware.rules import (
    DangerousSQLRule,
    EnvFileProtectionRule,
)
from src.security import (
    OperationBlockedError,
    OperationRisk,
    ReadOnlyModeRule,
)


class TestDangerousSQLRule:
    """危險 SQL 規則測試。"""
    
    def test_blocks_drop_table(self):
        """測試攔截 DROP TABLE。"""
        rule = DangerousSQLRule()
        ctx = OperationContext(
            tool_name="execute_sql_write",
            kwargs={"query": "DROP TABLE users"}
        )
        
        blocked, reason = rule.evaluate(ctx)
        
        assert blocked is True
        assert "dangerous keyword" in reason
    
    def test_blocks_truncate(self):
        """測試攔截 TRUNCATE。"""
        rule = DangerousSQLRule()
        ctx = OperationContext(
            tool_name="execute_sql_write",
            kwargs={"query": "TRUNCATE TABLE logs"}
        )
        
        blocked, reason = rule.evaluate(ctx)
        
        assert blocked is True
    
    def test_allows_safe_insert(self):
        """測試允許安全的 INSERT。"""
        rule = DangerousSQLRule()
        ctx = OperationContext(
            tool_name="execute_sql_write",
            kwargs={"query": "INSERT INTO users (name) VALUES ('Alice')"}
        )
        
        blocked, reason = rule.evaluate(ctx)
        
        assert blocked is False
        assert reason is None
    
    def test_blocks_sql_injection(self):
        """測試攔截 SQL 注入模式。"""
        rule = DangerousSQLRule()
        ctx = OperationContext(
            tool_name="execute_sql_write",
            kwargs={"query": "SELECT * FROM users; DROP TABLE users;--"}
        )
        
        blocked, reason = rule.evaluate(ctx)
        
        assert blocked is True
    
    def test_ignores_non_sql_tools(self):
        """測試忽略非 SQL 工具。"""
        rule = DangerousSQLRule()
        ctx = OperationContext(
            tool_name="take_screenshot",
            kwargs={}
        )
        
        blocked, reason = rule.evaluate(ctx)
        
        assert blocked is False


class TestReadOnlyModeRule:
    """唯讀模式規則測試。"""
    
    def test_blocks_write_in_readonly_mode(self, monkeypatch):
        """測試唯讀模式下攔截寫入。"""
        # 需模擬配置
        from src.config import get_config
        config = get_config()
        original_value = config.server.read_only
        
        # 模擬唯讀模式
        config.server.read_only = True
        
        rule = ReadOnlyModeRule()
        ctx = OperationContext(
            tool_name="execute_sql_write",
            kwargs={}
        )
        
        blocked, reason = rule.evaluate(ctx)
        
        # 還原
        config.server.read_only = original_value
        
        assert blocked is True
        assert "唯讀模式" in reason


class TestEnvFileProtectionRule:
    """環境變數保護規則測試。"""
    
    def test_blocks_protected_keys(self):
        """測試攔截受保護的環境變數。"""
        rule = EnvFileProtectionRule()
        ctx = OperationContext(
            tool_name="write_env_file",
            kwargs={"variables": '{"MCP_ACCESS_TOKEN": "hacked"}'}
        )
        
        blocked, reason = rule.evaluate(ctx)
        
        assert blocked is True
        assert "受保護" in reason
    
    def test_allows_normal_keys(self):
        """測試允許一般環境變數。"""
        rule = EnvFileProtectionRule()
        ctx = OperationContext(
            tool_name="write_env_file",
            kwargs={"variables": '{"API_URL": "https://example.com"}'}
        )
        
        blocked, reason = rule.evaluate(ctx)
        
        assert blocked is False


class TestSecurityMiddleware:
    """安全中間件測試。"""
    
    def test_middleware_chains_rules(self):
        """測試中間件依序執行規則。"""
        middleware = SecurityMiddleware()
        
        ctx = OperationContext(
            tool_name="execute_sql_write",
            kwargs={"query": "DROP TABLE production"}
        )
        
        with pytest.raises(OperationBlockedError) as exc_info:
            middleware.evaluate(ctx)
        
        assert "KEYWORD" in str(exc_info.value).upper() or "禁止" in str(exc_info.value)
    
    def test_audit_log_records_operations(self):
        """測試審計日誌記錄操作。"""
        middleware = SecurityMiddleware()
        middleware.clear_audit_log()
        
        ctx = OperationContext(
            tool_name="execute_sql",
            kwargs={"query": "SELECT * FROM users"}
        )
        
        middleware.evaluate(ctx)
        
        log = middleware.get_audit_log()
        assert len(log) == 1
        assert log[0]["tool_name"] == "execute_sql"
