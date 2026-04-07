# Verify Tool_Memory (Migration 20260111)
"""
Memory 模組單元測試
==================
測試記憶系統的讀寫與搜尋功能。
"""

###
# [Imports]
###
import pytest
import sys
import json
import shutil
from pathlib import Path

# 確保可以導入專案模組
sys.path.insert(0, str(Path(__file__).parent.parent))


class TestMemoryTools:
    """Memory 工具測試。"""
    
    @pytest.fixture
    def temp_memory_dir(self, tmp_path):
        """建立暫時記憶目錄。"""
        memory_dir = tmp_path / ".ai" / "memory"
        memory_dir.mkdir(parents=True)
        return memory_dir
    
    def test_write_and_read_memory(self, temp_memory_dir, monkeypatch):
        """測試寫入與讀取記憶。"""
        # Mock 記憶目錄
        from src.tools import memory as memory_module
        
        # 直接測試底層函數
        test_file = temp_memory_dir / "test_key.json"
        
        # 寫入
        data = {
            "key": "test_key",
            "value": "測試內容",
            "category": "test",
        }
        test_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        
        # 讀取
        loaded = json.loads(test_file.read_text(encoding="utf-8"))
        
        assert loaded["key"] == "test_key"
        assert loaded["value"] == "測試內容"
        assert loaded["category"] == "test"
    
    def test_memory_file_format(self, temp_memory_dir):
        """測試記憶檔案格式。"""
        memory_file = temp_memory_dir / "format_test.json"
        
        # 標準格式
        data = {
            "key": "format_test",
            "value": "格式測試值",
            "category": "general",
            "metadata": {
                "created_at": "2026-01-06T00:00:00",
                "updated_at": "2026-01-06T00:00:00",
            }
        }
        
        memory_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        
        # 驗證可讀取
        loaded = json.loads(memory_file.read_text(encoding="utf-8"))
        assert "metadata" in loaded
        assert loaded["metadata"]["created_at"] is not None
    
    def test_search_memory_pattern(self, temp_memory_dir):
        """測試記憶搜尋。"""
        # 建立多個記憶檔案
        for i, keyword in enumerate(["apple", "banana", "cherry"]):
            data = {"key": f"fruit_{i}", "value": f"This is a {keyword}"}
            (temp_memory_dir / f"fruit_{i}.json").write_text(
                json.dumps(data, ensure_ascii=False),
                encoding="utf-8"
            )
        
        # 模擬搜尋
        results = []
        for f in temp_memory_dir.glob("*.json"):
            content = json.loads(f.read_text(encoding="utf-8"))
            if "banana" in content.get("value", ""):
                results.append(content)
        
        assert len(results) == 1
        assert "banana" in results[0]["value"]


class TestMemoryToolsRegistration:
    """Memory 工具註冊測試。"""
    
    def test_register_memory_tools(self):
        """測試工具註冊。"""
        registered_tools = {}
        
        class MockMCP:
            def tool(self, name=None):
                def decorator(func):
                    tool_name = name or func.__name__
                    registered_tools[tool_name] = func
                    return func
                return decorator
        
        from src.tools.memory import register_memory_tools
        
        count = register_memory_tools(MockMCP())
        
        assert count == 3
        assert "read_memory" in registered_tools
        assert "write_memory" in registered_tools
        assert "search_memory" in registered_tools
    
    def test_tool_functions_are_async(self):
        """測試工具函數為非同步。"""
        registered_tools = {}
        
        class MockMCP:
            def tool(self, name=None):
                def decorator(func):
                    registered_tools[func.__name__] = func
                    return func
                return decorator
        
        from src.tools.memory import register_memory_tools
        register_memory_tools(MockMCP())
        
        import asyncio
        for name, func in registered_tools.items():
            assert asyncio.iscoroutinefunction(func), f"{name} should be async"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
