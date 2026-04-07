# Verify Core_Inspector (Migration 20260111)
"""
Inspector 模組單元測試 (Hardened)
================================
測試 MCP Inspector 工具註冊和各工具函數。
包含嚴格的斷言和文件系統模擬。
"""

###
# [Imports]
###
import pytest
import sys
import json
from pathlib import Path
from unittest.mock import patch, MagicMock
import tempfile
import os

# 確保可以導入專案模組
sys.path.insert(0, str(Path(__file__).parent.parent))


class TestRegisterInspectorTools:
    """測試工具註冊函數。"""
    
    def test_register_inspector_tools(self):
        """測試 register_inspector_tools 返回正確數量。"""
        registered_tools = {}
        
        class MockMCP:
            def tool(self, name=None):
                def decorator(func):
                    tool_name = name or func.__name__
                    registered_tools[tool_name] = func
                    return func
                return decorator
        
        from src.tools.inspector import register_inspector_tools
        
        # Patch logger to avoid side effects during test
        with patch("src.tools.inspector.logger"):
            count = register_inspector_tools(MockMCP())
        
        assert count == 7
        assert "mcp_ping" in registered_tools
        assert "check_request_logs" in registered_tools
        assert "detect_loop_pattern" in registered_tools



class TestInspectorToolsHardened:
    """測試 Inspector 工具函數 (使用嚴格斷言)。"""
    
    @pytest.fixture
    def tools(self):
        """註冊並返回工具字典。"""
        registered = {}
        class MockMCP:
            def tool(self, name=None):
                def decorator(func):
                    tool_name = name or func.__name__
                    registered[tool_name] = func
                    return func
                return decorator
        
        from src.tools.inspector import register_inspector_tools
        register_inspector_tools(MockMCP())
        return registered

    @pytest.mark.asyncio
    async def test_mcp_ping_content(self, tools):
        """測試 mcp_ping 返回內容的正確性。"""
        # Patch get_config 在 inspector 模組中的引用
        import src.tools.inspector as insp_module
        
        with patch.object(insp_module, "get_config") as mock_config:
            mock_config.return_value.server.name = "TestServer"
            
            result = await tools["mcp_ping"]()
            
            data = json.loads(result)
            assert data["status"] == "ok"
            assert data["server_name"] == "TestServer"
            assert "timestamp" in data
            assert data["protocol"] == "stdio"

    @pytest.mark.asyncio
    async def test_diagnose_stdout_clean(self, tools):
        """測試 diagnose_stdout 在無污染時的輸出。"""
        # Capture stdout? 這裡主要是測試邏輯返回的 JSON
        result = await tools["diagnose_stdout"]()
        
        data = json.loads(result)
        # 即使環境乾淨，應該也要有某些狀態欄位
        assert "status" in data
        # 如果測試環境沒有污染，stdout_redirected 可能是 False 或不出現
        # 我們檢查至少有一個預期鍵存在

    @pytest.mark.asyncio
    async def test_test_response_format_strict(self, tools):
        """測試 test_response_format 的完整欄位。"""
        sample = "strict_test"
        result = await tools["test_response_format"](sample)
        
        data = json.loads(result)
        assert data["status"] == "ok"
        assert data["echo"] == sample
        assert data["response_type"] == "json_string"
        assert data["length"] == len(sample)

    @pytest.mark.asyncio
    async def test_check_request_logs_with_data(self, tools, tmp_path):
        """測試 check_request_logs 正確解析日誌檔。"""
        # 1. 建立測試日誌目錄和檔案
        log_dir = tmp_path / "logs"
        req_dir = log_dir / "requests"
        req_dir.mkdir(parents=True)
        log_file = req_dir / "requests.jsonl"
        
        # 寫入模擬日誌
        logs = [
            json.dumps({"request_id": "r1", "event": "tool_start", "tool_name": "t1", "timestamp": "2026-01-01T10:00:00"}),
            json.dumps({"request_id": "r1", "event": "tool_result", "tool_name": "t1", "timestamp": "2026-01-01T10:00:01"}), # completed
            json.dumps({"request_id": "r2", "event": "tool_start", "tool_name": "t2", "timestamp": "2026-01-01T10:00:05"})  # hanging
        ]
        log_file.write_text("\n".join(logs), encoding="utf-8")
        
        # 2. Mock get_config 指向 temp dir
        import src.tools.inspector as insp_module
        with patch.object(insp_module, "get_config") as mock_config:
            mock_config.return_value.log.log_dir = str(log_dir)
            
            # 測試邏輯
            result = await tools["check_request_logs"](limit=10, show_hanging=True)
            
            data = json.loads(result)
            assert data["status"] == "ok"
            # 應該檢測到 1 個 hanging (r2)
            assert data["hanging_count"] == 1
            assert data["hanging_requests"][0]["request_id"] == "r2"
            # 應該有一個 completed
            assert len(data["recent_completed"]) >= 1

    @pytest.mark.asyncio
    async def test_detect_loop_pattern_with_loop(self, tools, tmp_path):
        """測試 detect_loop_pattern 能偵測重複調用。"""
        # 1. 建立測試日誌
        log_dir = tmp_path / "logs"
        req_dir = log_dir / "requests"
        req_dir.mkdir(parents=True)
        log_file = req_dir / "requests.jsonl"
        
        # 寫入重複模式 (tool_x 調用 5 次)
        logs = []
        for i in range(5):
            logs.append(json.dumps({"request_id": f"l{i}", "event": "tool_start", "tool_name": "tool_x", "timestamp": f"2026-01-01T10:0{i}:00"}))
        
        log_file.write_text("\n".join(logs), encoding="utf-8")
        
        # 2. Mock get_config
        import src.tools.inspector as insp_module
        with patch.object(insp_module, "get_config") as mock_config:
            mock_config.return_value.log.log_dir = str(log_dir)
            
            result = await tools["detect_loop_pattern"]()
            
            data = json.loads(result)
            # 驗證結構
            assert "frequency_patterns" in data
            
            # 檢查是否有 tool_x 的警告 (根據閾值 >= 5 是 warning)
            patterns = data["frequency_patterns"]
            found = False
            for p in patterns:
                if p["tool"] == "tool_x" and p["count"] == 5:
                    found = True
                    break
            assert found, "Should detect tool_x loop pattern"

    @pytest.mark.asyncio
    async def test_list_loaded_tools(self, tools):
        """測試 list_loaded_tools 邏輯。"""
        import src.tools.inspector as insp_module
        
        mock_registry = [
            ("feature_a", "path.to.a", None),
            ("feature_b", "path.to.b", None)
        ]
        
        # Patch at source for locally imported names
        with patch("src.tools.TOOL_REGISTRY", mock_registry), \
             patch.object(insp_module, "get_config") as mock_config:
            
            mock_config.return_value.features.feature_a = True
            mock_config.return_value.features.feature_b = False
            
            result = await tools["list_loaded_tools"]()
            data = json.loads(result)
            
            assert data["status"] == "ok"
            assert data["total_modules"] == 2
            assert data["enabled_modules"] == 1
            assert data["modules"][0]["feature"] == "feature_a"
            assert data["modules"][0]["enabled"] is True

    @pytest.mark.asyncio
    async def test_get_system_health(self, tools):
        """測試 get_system_health 邏輯。"""
        mock_psutil = MagicMock()
        mock_proc = mock_psutil.Process.return_value
        mock_proc.cpu_percent.return_value = 5.0
        mock_proc.memory_info.return_value.rss = 10485760 # 10MB
        mock_proc.create_time.return_value = 1600000000.0
        
        # Patch dependencies where they are defined
        with patch("src.utils.watchdog.get_watchdog") as mock_wd_getter, \
             patch.dict(sys.modules, {"psutil": mock_psutil}):
             
             mock_wd = MagicMock()
             mock_wd.get_stats.return_value = {
                 "running": True,
                 "max_lag_seconds": 0.05,
                 "current_lag_seconds": 0.001,
                 "loop_count": 100
             }
             mock_wd.threshold = 0.1
             mock_wd.is_alive.return_value = True
             mock_wd_getter.return_value = mock_wd
             
             result = await tools["get_system_health"]()
             data = json.loads(result)
             
             assert data["status"] == "ok"
             assert data["process"]["memory_mb"] == 10.0
             assert data["process"]["cpu_percent"] == 5.0
             assert data["event_loop"]["max_lag_seconds"] == 0.05

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
