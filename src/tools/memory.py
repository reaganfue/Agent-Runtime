"""
記憶系統工具模組 (Memory System)
==============================
提供長期記憶儲存與檢索功能，支援專案決策記錄與上下文保存。
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.utils import get_logger
from src.config import get_config

logger = get_logger(__name__)

# 配置路徑
PROJECT_ROOT = Path("C:/Users/User/Desktop/mcp - 複製") # TODO: Dynamic
MEMORY_DIR = PROJECT_ROOT / "data" / "memory"
MEMORY_FILE = MEMORY_DIR / "project_memory.json"

MEMORY_DIR.mkdir(parents=True, exist_ok=True)

class MemoryManager:
    """記憶管理器 (JSON implementation)。"""
    
    def __init__(self):
        self._cache: Dict[str, Any] = {}
        self._load()
        
    def _load(self):
        if MEMORY_FILE.exists():
            try:
                with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                    self._cache = json.load(f)
            except Exception as e:
                logger.error("memory_load_failed", error=str(e))
                self._cache = {}
        else:
            self._cache = {
                "meta": {"created_at": datetime.now().isoformat()},
                "entries": {}
            }
            
    def _save(self):
        try:
            with open(MEMORY_FILE, "w", encoding="utf-8") as f:
                json.dump(self._cache, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error("memory_save_failed", error=str(e))

    def get(self, key: str) -> Optional[Any]:
        return self._cache["entries"].get(key)
        
    def set(self, key: str, value: Any, category: str = "general"):
        self._cache["entries"][key] = {
            "value": value,
            "category": category,
            "updated_at": datetime.now().isoformat()
        }
        self._save()
        
    def search(self, query: str) -> Dict[str, Any]:
        """簡單關鍵字搜尋。"""
        results = {}
        q = query.lower()
        for k, v in self._cache["entries"].items():
            if q in k.lower() or q in str(v["value"]).lower():
                results[k] = v
        return results

_manager = MemoryManager()

def register_memory_tools(mcp_server: Any) -> int:
    """
    註冊記憶系統工具。
    """
    
    @mcp_server.tool()
    async def read_memory(key: str) -> str:
        """
        讀取記憶項目。
        
        Args:
            key: 鍵值
            
        Returns:
            JSON 格式的值與元數據
        """
        val = _manager.get(key)
        if val:
            return json.dumps(val, indent=2, ensure_ascii=False)
        return "Not found."

    @mcp_server.tool()
    async def write_memory(key: str, value: str, category: str = "general") -> str:
        """
        寫入/更新記憶項目。
        
        Args:
            key: 鍵值
            value: 內容 (字串)
            category: 分類標籤
            
        Returns:
            操作確認
        """
        _manager.set(key, value, category)
        return json.dumps({"status": "saved", "key": key}, indent=2, ensure_ascii=False)

    @mcp_server.tool()
    async def search_memory(query: str) -> str:
        """
        搜尋記憶。
        
        Args:
            query: 關鍵字
            
        Returns:
            匹配的項目列表
        """
        res = _manager.search(query)
        return json.dumps(res, indent=2, ensure_ascii=False)

    logger.info("memory_tools_registered", tool_count=3)
    return 3
