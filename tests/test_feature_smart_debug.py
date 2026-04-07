# Verify Feature_SmartDebug (Migration 20260111)
"""
Smart Debug Verification Tests
==============================
Verify the functionality of Phase 3.5 Smart Debug tools.
"""

import pytest
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch, AsyncMock

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.core.debug import DebugEngine, get_debug_engine
from src.tools.smart_debug import register_debug_tools

class TestDebugEngine:
    
    @pytest.fixture
    def engine(self, tmp_path):
        # Reset Singleton
        import src.core.debug
        src.core.debug._engine = None
        
        # Patch config to use tmp_path as root
        with patch("src.core.debug.get_config") as mock_cfg:
            mock_cfg.return_value.system.root_path = tmp_path
            engine = DebugEngine()
            yield engine

    def test_analyze_traceback_heuristics(self, engine):
        """測試 Traceback 分析啟發式算法。"""
        traceback_text = """
Traceback (most recent call last):
  File "src/main.py", line 10, in <module>
    run_app()
  File "src/app.py", line 50, in run_app
    process_data(data)
  File "src/utils/processor.py", line 25, in process_data
    return 1 / 0
ZeroDivisionError: division by zero
"""
        result = engine.analyze_traceback(traceback_text)
        
        assert result["error_type"] == "ZeroDivisionError"
        assert result["message"] == "division by zero"
        assert len(result["locations"]) == 3
        
        last_loc = result["locations"][-1]
        assert "src/utils/processor.py" in last_loc["file"]
        assert last_loc["line"] == 25
        assert last_loc["function"] == "process_data"

    def test_create_shadow_fix(self, engine, tmp_path):
        """測試 Shadow Fix 檔案建立。"""
        # Create a dummy target file
        target_file = tmp_path / "src" / "target.py"
        target_file.parent.mkdir(parents=True, exist_ok=True)
        target_file.write_text("original", encoding="utf-8")
        
        rel_target = "src/target.py"
        new_content = "fixed"
        
        proposal = engine.create_shadow_fix(rel_target, new_content)
        
        assert proposal["target_file"] == rel_target
        assert proposal["shadow_file"].startswith("src")
        assert "_fix_" in proposal["shadow_file"]
        
        # Verify shadow file exists and content matches
        shadow_path = tmp_path / proposal["shadow_file"]
        assert shadow_path.exists()
        assert shadow_path.read_text(encoding="utf-8") == "fixed"

    def test_create_shadow_fix_security_check(self, engine, tmp_path):
        """測試路徑安全檢查。"""
        with pytest.raises(ValueError, match="Security"):
             engine.create_shadow_fix("../outside.py", "content")

class TestSmartDebugTools:
    
    @pytest.mark.asyncio
    async def test_tool_calls(self, tmp_path):
        """測試 MCP 工具包裝器。"""
        # Setup Mocks
        mock_mcp = MagicMock()
        registered = {}
        def tool_decorator(name=None):
            def wrapper(func):
                registered[func.__name__] = func
                return func
            return wrapper
        mock_mcp.tool = tool_decorator
        
        # Patch dependencies for tool wrapper
        # Ensure engine uses tmp_path
        with patch("src.tools.smart_debug.get_debug_engine") as mock_get_engine:
             # Create a real engine but with patched root
             real_engine = DebugEngine()
             real_engine._root = tmp_path 
             mock_get_engine.return_value = real_engine
             
             register_debug_tools(mock_mcp)
             
             assert "debug_analyze_error" in registered
             assert "debug_create_fix" in registered
             
             # Test Analysis
             import json
             res_json = await registered["debug_analyze_error"]("Error: test")
             res = json.loads(res_json)
             assert res["status"] == "success"
             
             # Test Create Fix (Create dummy file first)
             (tmp_path / "test.py").write_text("orig")
             res_json = await registered["debug_create_fix"]("test.py", "fixed")
             res = json.loads(res_json)
             
             assert res["status"] == "success"
             assert "_fix_" in res["data"]["shadow_file"]
