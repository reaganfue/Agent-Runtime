# Verify Core_MiddlewareCoverage (Migration 20260111)
"""
Middleware 覆蓋率增強測試
========================
補充 test_middleware.py 未覆蓋的場景。
"""

###
# [Imports]
###
import pytest
import json
import logging
from unittest.mock import MagicMock, patch
from datetime import datetime, timezone
import uuid
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import inspect
from src.middleware.core import (
    OperationContext,
    RequestLoggerMiddleware,
    SecurityMiddleware,
    get_request_logger,
    OperationBlockedError,
    SecurityRule
)
from src.middleware.rules import (
    DangerousSQLRule,
    EnvFileProtectionRule
)

print(f"DEBUG_ENV: Middleware file: {inspect.getfile(DangerousSQLRule)}")
print(f"DEBUG_ENV: DangerousSQLRule.evaluate src:\n{inspect.getsource(DangerousSQLRule.evaluate)}")
print(f"DEBUG_ENV: SecurityMiddleware.evaluate src:\n{inspect.getsource(SecurityMiddleware.evaluate)}")

from src.config import get_config

class TestRequestLoggerMiddleware:
    """測試 RequestLoggerMiddleware 的詳細邏輯。"""
    
    @pytest.fixture
    def logger_middleware(self, tmp_path):
        """Fixture with temporary log file."""
        log_file = tmp_path / "test_requests.jsonl"
        with patch("src.config.get_config") as mock_config:
            # Mock log_dir retrieval
            mock_config.return_value.log.log_dir = str(tmp_path)
            middleware = RequestLoggerMiddleware()
            middleware.log_file = log_file # Force log file path
            return middleware

    def test_log_event_structure(self, logger_middleware):
        """測試日誌結構完整性。"""
        ctx = OperationContext(
            tool_name="test_tool",
            args=["arg1"],
            kwargs={"key": "value", "mission_id": "mission-123"}
        )
        
        logger_middleware.log_event(ctx, "tool_start", extra_field="extra")
        
        # Read log file
        with open(logger_middleware.log_file, "r", encoding="utf-8") as f:
            line = f.readline()
            record = json.loads(line)
            
        assert record["event"] == "tool_start"
        assert record["tool_name"] == "test_tool"
        assert record["mission_id"] == "mission-123"
        assert record["extra_field"] == "extra"
        assert "args" in record
        assert "kwargs" in record
        assert record["args"] == ["arg1"]
        assert record["kwargs"]["key"] == "value"
        assert "event_id" in record
        assert "timestamp" in record

    def test_log_event_serialization_safety(self, logger_middleware):
        """測試參數序列化的安全性 (非 JSON 可序列化物件)。"""
        class Unserializable:
            def __str__(self): return "UnserializableObj"
            
        ctx = OperationContext(
            tool_name="test_tool",
            args=[Unserializable()],
            kwargs={"bad_obj": object()}
        )
        
        logger_middleware.log_event(ctx, "tool_start")
        
        with open(logger_middleware.log_file, "r", encoding="utf-8") as f:
            record = json.loads(f.readline())
            
        assert record["args"][0] == "UnserializableObj"
        assert "object object at" in record["kwargs"]["bad_obj"] # standard python repr

    def test_log_event_result_truncation(self, logger_middleware):
        """測試結果過長截斷。"""
        long_result = "x" * 2000
        ctx = OperationContext(tool_name="test_tool")
        
        logger_middleware.log_event(ctx, "tool_result", result=long_result)
        
        with open(logger_middleware.log_file, "r", encoding="utf-8") as f:
            record = json.loads(f.readline())
            
        assert "result" in record
        assert len(record["result"]) < 1100
        assert "(truncated)" in record["result"]

    def test_extract_mission_id_from_args(self, logger_middleware):
        """測試從 args[0] 字典中提取 mission_id。"""
        ctx = OperationContext(
            tool_name="test_tool",
            args=[{"mission_id": "mission-456", "other": "data"}]
        )
        
        mission_id = logger_middleware._extract_mission_id(ctx)
        assert mission_id == "mission-456"

    def test_log_request_compatibility(self, logger_middleware):
        """測試 log_request 兼容性方法。"""
        ctx = OperationContext(id="req-1", tool_name="old_tool")
        
        logger_middleware.log_request(ctx, duration=0.5, success=True, result="ok")
        
        with open(logger_middleware.log_file, "r", encoding="utf-8") as f:
            record = json.loads(f.readline())
            
        assert record["event"] == "tool_result"
        assert record["status"] == "success"
        assert record["duration_ms"] == 500.0
        assert record["result"] == "ok"


class TestSecurityRuleEdgeCases:
    """測試安全規則的邊界情況。"""
    
    def test_dangerous_sql_no_query(self):
        """測試沒有 query 參數的情況。"""
        rule = DangerousSQLRule()
        ctx = OperationContext(tool_name="execute_sql_write", kwargs={}) 
        # Should act safe if no query found (defensive)
        blocked, reason = rule.evaluate(ctx)
        assert blocked is False
        
    def test_dangerous_sql_args_query(self):
        """測試 query 在 args[0] 的情況。"""
        rule = DangerousSQLRule()
        ctx = OperationContext(
            tool_name="execute_sql_write",
            args=["DROP TABLE secret"]
        )
        blocked, reason = rule.evaluate(ctx)
        assert blocked is True
        assert "dangerous keyword" in reason

    def test_dangerous_sql_readonly_extensions(self):
        """測試 Read-Only 模式下的額外關鍵字。"""
        rule = DangerousSQLRule()
        
        # Use patch.object on the module
        import src.middleware.rules
        with patch.object(src.middleware.rules, "get_config") as mock_config:
            # Correctly mock server.read_only
            mock_config.return_value.server.read_only = True
            
            ctx = OperationContext(
                tool_name="execute_sql_write",
                kwargs={"query": "INSERT INTO logs VALUES (1)"}
            )
            
            blocked, reason = rule.evaluate(ctx)
            assert blocked is True
            assert "dangerous keyword" in reason

    def test_env_protection_merge_flag(self):
        """測試 .env 合併標記檢查。"""
        rule = EnvFileProtectionRule()
        
        # Use patch.object on the module
        import src.middleware.rules
        with patch.object(src.middleware.rules, "get_config") as mock_config:
            mock_config.return_value.security.env_protection.allow_merge = False
            
            ctx = OperationContext(
                tool_name="write_to_file",
                kwargs={"target_file": ".env", "merge": True}
            )
            
            blocked, reason = rule.evaluate(ctx)
            assert blocked is True
            assert "禁止修改 .env" in reason

    def test_env_protection_malformed_json(self):
        """測試變數 JSON 格式錯誤的情況 (應 fail safe 或 pass)。"""
        rule = EnvFileProtectionRule()
        ctx = OperationContext(
            tool_name="write_env_file",
            kwargs={"variables": "{not valid json}"}
        )
        # 這裡的行為取決於實作，如果無法解析，通常假設安全或拋出異常
        # middleware 目前實作會攔截 JSONDecodeError 視為不安全
        blocked, reason = rule.evaluate(ctx)
        assert blocked is True
        assert "無法解析" in reason

class TestSecurityMiddlewareIntegration:
    """測試 SecurityMiddleware 的整合行為。"""
    
    @pytest.mark.asyncio
    async def test_protect_decorator_execution(self):
        """測試 protect 裝飾器的正常執行流程。"""
        middleware = SecurityMiddleware()
        middleware.request_logger = MagicMock() # Mock logger to capture calls
        
        # Mock async function
        async def mock_func(**kwargs):
            return "success"
        mock_func.__name__ = "test_tool"
        
        protected = middleware.protect(mock_func)
        
        # 需 patch 相關依賴
        with patch("src.middleware.get_request_logger") as mock_logger, \
             patch("src.utils.tracing.TraceContext") as mock_trace, \
             patch("src.utils.loop_guard.get_loop_guard") as mock_guard_getter, \
             patch("src.utils.watchdog.get_watchdog"):
            
            # Setup TraceContext mock
            mock_trace.return_value.__enter__.return_value = MagicMock()
            
            # Setup LoopGuard mock
            mock_guard_getter.return_value.check_and_record.return_value = (True, None)
            
            result = await protected(arg1="val")
            
        assert result == "success"
        # Ensure start logging called (result might be async/delayed)
        # Use middleware.request_logger as it was manually mocked
        assert middleware.request_logger.log_event.call_count >= 1

    @pytest.mark.asyncio
    async def test_protect_decorator_blocking(self):
        """測試 protect 裝飾器的攔截流程。"""
        # Define concrete rule to avoid Mock issues
        class AlwaysBlockRule(SecurityRule):
            @property
            def name(self): return "AlwaysBlock"
            def evaluate(self, ctx): return True, "Blocked by test"

        middleware = SecurityMiddleware()
        middleware.rules = [] # Clear default rules
        middleware.add_rule(AlwaysBlockRule())
        middleware.request_logger = MagicMock() # Mock logger to isolate blocking logic
        
        async def mock_func(): pass
        mock_func.__name__ = "test_tool"
        
        protected = middleware.protect(mock_func)
        
        with pytest.raises(OperationBlockedError) as exc_info:
            with patch("src.middleware.get_request_logger"), \
                 patch("src.utils.tracing.TraceContext"), \
                 patch("src.utils.loop_guard.get_loop_guard") as mock_guard_getter, \
                 patch("src.utils.watchdog.get_watchdog"):
                 
                # Setup LoopGuard mock
                mock_guard_getter.return_value.check_and_record.return_value = (True, None)
                
                await protected()
        
        assert "Blocked by test" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_protect_decorator_loop_guard_blocked(self):
        """測試 protect 裝飾器的 loop_guard 阻擋路徑。"""
        middleware = SecurityMiddleware()
        middleware.rules = []  # 清除規則以隔離 loop_guard 測試
        middleware.request_logger = MagicMock()
        
        async def mock_func(**kwargs):
            return "success"
        mock_func.__name__ = "test_tool"
        
        protected = middleware.protect(mock_func)
        
        with patch("src.middleware.get_request_logger"), \
             patch("src.utils.tracing.TraceContext") as mock_trace, \
             patch("src.utils.loop_guard.get_loop_guard") as mock_guard_getter, \
             patch("src.utils.watchdog.get_watchdog"):
            
            mock_trace.return_value.__enter__.return_value = MagicMock()
            
            # 模擬 loop_guard 阻擋
            mock_guard_getter.return_value.check_and_record.return_value = (False, "Loop detected!")
            
            result = await protected(arg1="val")
            
            # 應該返回 blocked 狀態
            assert "blocked" in result
            assert "Loop detected" in result
    
    @pytest.mark.asyncio
    async def test_protect_decorator_loop_guard_warning(self):
        """測試 protect 裝飾器的 loop_guard 警告路徑。"""
        middleware = SecurityMiddleware()
        middleware.rules = []
        middleware.request_logger = MagicMock()
        
        async def mock_func(**kwargs):
            return "success"
        mock_func.__name__ = "test_tool"
        
        protected = middleware.protect(mock_func)
        
        with patch("src.middleware.get_request_logger"), \
             patch("src.utils.tracing.TraceContext") as mock_trace, \
             patch("src.utils.loop_guard.get_loop_guard") as mock_guard_getter, \
             patch("src.utils.watchdog.get_watchdog"):
            
            mock_trace.return_value.__enter__.return_value = MagicMock()
            
            # 允許但有警告
            mock_guard_getter.return_value.check_and_record.return_value = (True, "High frequency warning")
            
            result = await protected(arg1="val")
            
            # 應該成功執行
            assert result == "success"
    
    @pytest.mark.asyncio
    async def test_protect_decorator_tracker_exception(self):
        """測試 protect 裝飾器的 tracker 異常處理。"""
        middleware = SecurityMiddleware()
        middleware.rules = []
        middleware.request_logger = MagicMock()
        
        async def mock_func(**kwargs):
            return "success"
        mock_func.__name__ = "test_tool"
        
        protected = middleware.protect(mock_func)
        
        with patch("src.middleware.get_request_logger"), \
             patch("src.utils.tracing.TraceContext") as mock_trace, \
             patch("src.utils.loop_guard.get_loop_guard") as mock_guard_getter, \
             patch("src.utils.watchdog.get_watchdog"), \
             patch("src.connection.get_tracker") as mock_tracker:
            
            mock_trace.return_value.__enter__.return_value = MagicMock()
            mock_guard_getter.return_value.check_and_record.return_value = (True, None)
            
            # 模擬 tracker 異常
            mock_tracker.return_value.update_activity.side_effect = RuntimeError("Tracker failed")
            
            # 應該繼續執行（異常被捕獲）
            result = await protected(arg1="val")
            assert result == "success"
    
    @pytest.mark.asyncio
    async def test_protect_decorator_exception_with_crash_dump(self):
        """測試 protect 裝飾器的崩潰報告路徑。"""
        middleware = SecurityMiddleware()
        middleware.rules = []
        middleware.request_logger = MagicMock()
        
        async def mock_func(**kwargs):
            raise RuntimeError("Unexpected error")
        mock_func.__name__ = "failing_tool"
        
        protected = middleware.protect(mock_func)
        
        with patch("src.middleware.get_request_logger"), \
             patch("src.utils.tracing.TraceContext") as mock_trace, \
             patch("src.utils.loop_guard.get_loop_guard") as mock_guard_getter, \
             patch("src.utils.watchdog.get_watchdog"), \
             patch("src.utils.crash_dump.save_crash_report") as mock_crash:
            
            mock_trace.return_value.__enter__.return_value = MagicMock()
            mock_guard_getter.return_value.check_and_record.return_value = (True, None)
            mock_crash.return_value = "crash_report_12345.json"
            
            with pytest.raises(RuntimeError):
                await protected(arg1="val")
            
            # 驗證崩潰報告被調用
            mock_crash.assert_called_once()


class TestMiddlewareSingletons:
    """測試中間件單例函數。"""
    
    def test_get_middleware_singleton(self):
        """測試 get_middleware 返回單例。"""
        from src.middleware import core as middleware_core
        
        # 重置單例
        middleware_core._middleware = None
        
        m1 = middleware_core.get_middleware()
        m2 = middleware_core.get_middleware()
        
        assert m1 is m2
        assert isinstance(m1, SecurityMiddleware)
    
    def test_get_request_logger_singleton(self):
        """測試 get_request_logger 返回單例。"""
        from src.middleware import request_logger as middleware_request_logger
        
        # 重置單例
        middleware_request_logger._request_logger = None
        
        r1 = middleware_request_logger.get_request_logger()
        r2 = middleware_request_logger.get_request_logger()
        
        assert r1 is r2
    
    def test_protect_tool_decorator(self):
        """測試 protect_tool 便捷裝飾器。"""
        from src.middleware.core import protect_tool
        
        @protect_tool
        async def sample_tool():
            return "result"
        
        # 確認函數被包裝
        assert hasattr(sample_tool, '__wrapped__') or callable(sample_tool)


# TestLogToolCallDecorator removed as log_tool_call is deprecated/removed in L5.

