"""
調試與監控工具模組
=================
提供日誌檢索與錯誤分析等 MCP 工具。
"""

import json
import re
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any

from src.config import get_config
from src.utils import get_logger

logger = get_logger(__name__)


class DebugManager:
    """
    調試管理器。
    
    提供日誌收集與錯誤分析功能。
    """
    
    def __init__(self, log_dir: Path | None = None):
        """
        初始化調試管理器。
        
        Args:
            log_dir: 日誌目錄 (預設為 ./logs)
        """
        self.log_dir = log_dir or Path("./logs")
        self._runtime_logs: list[dict[str, Any]] = []
        logger.info("debug_manager_initialized", log_dir=str(self.log_dir))
    
    def add_log(
        self, 
        level: str, 
        message: str, 
        context: dict[str, Any] | None = None
    ) -> None:
        """
        添加運行時日誌。
        
        Args:
            level: 日誌等級
            message: 日誌訊息
            context: 上下文資訊
        """
        self._runtime_logs.append({
            "timestamp": datetime.now().isoformat(),
            "level": level.upper(),
            "message": message,
            "context": context or {},
        })
        
        # 保持最近 1000 條
        if len(self._runtime_logs) > 1000:
            self._runtime_logs = self._runtime_logs[-1000:]
    
    def get_logs(
        self,
        level: str | None = None,
        limit: int = 100,
        search: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        獲取運行時日誌。
        
        Args:
            level: 篩選等級 (可選)
            limit: 返回數量限制
            search: 搜尋關鍵字 (可選)
        
        Returns:
            日誌列表
        """
        logs = self._runtime_logs.copy()
        
        # 按等級篩選
        if level:
            logs = [l for l in logs if l["level"] == level.upper()]
        
        # 關鍵字搜尋
        if search:
            pattern = re.compile(search, re.IGNORECASE)
            logs = [l for l in logs if pattern.search(l["message"])]
        
        # 返回最新的 N 條
        return logs[-limit:]
    
    def analyze_error(self, error_text: str) -> dict[str, Any]:
        """
        分析錯誤訊息。
        
        Args:
            error_text: 錯誤文字或堆疊追蹤
        
        Returns:
            錯誤分析結果
        """
        analysis: dict[str, Any] = {
            "original": error_text,
            "type": None,
            "message": None,
            "traceback": [],
            "suggestions": [],
        }
        
        lines = error_text.strip().split("\n")
        
        # 嘗試解析 Python 錯誤格式
        for i, line in enumerate(lines):
            # 錯誤類型和訊息
            if "Error:" in line or "Exception:" in line:
                parts = line.split(":", 1)
                analysis["type"] = parts[0].strip()
                if len(parts) > 1:
                    analysis["message"] = parts[1].strip()
            
            # 堆疊追蹤
            if line.strip().startswith("File "):
                match = re.match(
                    r'\s*File "(.+)", line (\d+), in (.+)',
                    line
                )
                if match:
                    analysis["traceback"].append({
                        "file": match.group(1),
                        "line": int(match.group(2)),
                        "function": match.group(3),
                    })
        
        # 根據錯誤類型提供建議
        error_type = analysis["type"] or ""
        
        suggestions_map = {
            "ModuleNotFoundError": [
                "確認模組已安裝: pip install <module_name>",
                "檢查 import 語句中的模組名稱是否正確",
                "確認 Python 環境是否正確啟用",
            ],
            "ImportError": [
                "確認模組路徑正確",
                "檢查循環引用問題",
                "確認 __init__.py 是否存在",
            ],
            "AttributeError": [
                "確認物件類型是否正確",
                "檢查是否有拼寫錯誤",
                "確認屬性或方法是否存在於該類別",
            ],
            "TypeError": [
                "檢查函數參數數量與類型",
                "確認操作的資料類型是否相容",
                "使用 type() 確認變數類型",
            ],
            "KeyError": [
                "確認字典中是否存在該鍵",
                "使用 dict.get(key, default) 安全存取",
                "檢查鍵的大小寫是否正確",
            ],
            "ValueError": [
                "確認輸入值的格式正確",
                "檢查數值範圍是否合理",
                "使用 try-except 處理轉換錯誤",
            ],
            "FileNotFoundError": [
                "確認檔案路徑是否正確",
                "使用絕對路徑而非相對路徑",
                "確認檔案是否存在",
            ],
            "ConnectionError": [
                "確認網路連線正常",
                "檢查目標服務是否在線",
                "確認防火牆設定",
            ],
        }
        
        for error_key, suggestions in suggestions_map.items():
            if error_key in error_type:
                analysis["suggestions"] = suggestions
                break
        
        if not analysis["suggestions"]:
            analysis["suggestions"] = [
                "檢查錯誤訊息中的具體描述",
                "搜尋官方文檔或 Stack Overflow",
                "使用調試器逐步追蹤問題",
            ]
        
        return analysis
    
    def read_log_file(
        self,
        filename: str,
        tail: int = 100,
    ) -> dict[str, Any]:
        """
        讀取日誌檔案。
        
        Args:
            filename: 日誌檔案名稱
            tail: 讀取最後 N 行
        
        Returns:
            日誌內容
        """
        log_path = self.log_dir / filename
        
        if not log_path.exists():
            return {"error": f"檔案不存在: {filename}"}
        
        with open(log_path, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()
        
        return {
            "filename": filename,
            "total_lines": len(lines),
            "showing_last": min(tail, len(lines)),
            "content": lines[-tail:],
        }


# 模組級別管理器實例
_manager: DebugManager | None = None


def get_manager() -> DebugManager:
    """獲取調試管理器單例。"""
    global _manager
    if _manager is None:
        _manager = DebugManager()
    return _manager


def register_debugging_tools(mcp_server: Any) -> int:
    """
    註冊調試與監控相關的 MCP 工具。
    
    Args:
        mcp_server: MCP 伺服器實例
    """
    manager = get_manager()
    
    @mcp_server.tool()
    async def get_logs(
        level: str | None = None,
        limit: int = 100,
        search: str | None = None,
    ) -> str:
        """
        獲取運行時日誌。
        
        Args:
            level: 篩選日誌等級 (DEBUG/INFO/WARNING/ERROR)
            limit: 返回數量限制 (預設 100)
            search: 搜尋關鍵字 (支援正規表達式)
        
        Returns:
            JSON 格式的日誌列表
        """
        logs = manager.get_logs(level, limit, search)
        return json.dumps(logs, ensure_ascii=False, indent=2)
    
    @mcp_server.tool()
    async def analyze_error(error_text: str) -> str:
        """
        分析錯誤訊息並提供建議。
        
        傳入錯誤文字或堆疊追蹤，獲得錯誤類型分析與修復建議。
        
        Args:
            error_text: 錯誤訊息或完整的堆疊追蹤
        
        Returns:
            JSON 格式的分析結果，包含錯誤類型、追蹤資訊與修復建議
        """
        analysis = manager.analyze_error(error_text)
        return json.dumps(analysis, ensure_ascii=False, indent=2)
    
    @mcp_server.tool()
    async def read_log_file(
        filename: str,
        tail: int = 100,
    ) -> str:
        """
        讀取日誌檔案內容。
        
        Args:
            filename: 日誌檔案名稱 (位於 logs 目錄下)
            tail: 讀取最後 N 行 (預設 100)
        
        Returns:
            JSON 格式的日誌內容
        """
        result = manager.read_log_file(filename, tail)
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @mcp_server.tool()
    async def add_log(
        level: str,
        message: str,
        context: str | None = None,
    ) -> str:
        """
        添加自定義日誌條目。
        
        Args:
            level: 日誌等級 (DEBUG/INFO/WARNING/ERROR)
            message: 日誌訊息
            context: JSON 格式的上下文資訊 (可選)
        
        Returns:
            操作確認
        """
        ctx = json.loads(context) if context else None
        manager.add_log(level, message, ctx)
        return json.dumps({
            "success": True,
            "message": "日誌已添加",
        }, ensure_ascii=False)
    
    @mcp_server.tool()
    async def profile_execution(code: str) -> str:
        """
        對 Python 代碼進行效能剖析 (cProfile)。
        
        Args:
            code: 要執行的 Python 代碼片段
        
        Returns:
            剖析報告 (按累積時間排序的前 20 個函數)
        """
        import cProfile
        import pstats
        import io
        import asyncio
        
        def _run_profile():
            pr = cProfile.Profile()
            pr.enable()
            try:
                exec(code, {"__name__": "__main__"})
            except Exception as e:
                return f"Execution Failed: {e}"
            finally:
                pr.disable()
                
            s = io.StringIO()
            ps = pstats.Stats(pr, stream=s).sort_stats('cumulative')
            ps.print_stats(20)
            return s.getvalue()

        # 在線程池中執行以避免阻塞
        return await asyncio.to_thread(_run_profile)

    logger.info("debugging_tools_registered", tool_count=5)
    return 5
