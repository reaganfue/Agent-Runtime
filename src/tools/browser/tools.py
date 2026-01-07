"""
瀏覽器工具註冊模組
=================
將瀏覽器操作註冊為 MCP 工具。
"""

import json
from typing import Any

from src.security import require_write_permission
from src.utils import get_logger
from .core import get_page, get_page_manager
from .controller import get_controller

logger = get_logger(__name__)


def register_browser_tools(mcp_server: Any) -> int:
    """
    註冊瀏覽器自動化相關的 MCP 工具。
    
    Args:
        mcp_server: MCP 伺服器實例
        
    Returns:
        int: 註冊的工具數量
    """
    controller = get_controller()
    
    # ==================== 導航工具 ====================
    
    @mcp_server.tool()
    async def navigate_page(url: str, wait_until: str = "domcontentloaded") -> str:
        """
        導航至指定網址。
        
        Args:
            url: 目標網址 (必須包含 http:// 或 https://)
            wait_until: 等待條件，可選值: load, domcontentloaded, networkidle
        
        Returns:
            JSON 格式的導航結果
        """
        result = await controller.navigate(url, wait_until)
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @mcp_server.tool()
    async def take_screenshot(
        full_page: bool = False,
        selector: str | None = None,
    ) -> str:
        """
        擷取頁面截圖。
        
        Args:
            full_page: 是否擷取整個頁面 (包含捲動區域)
            selector: 特定元素的 CSS 選擇器 (可選)
        
        Returns:
            JSON 格式的截圖資訊，包含 base64 編碼的圖片
        """
        result = await controller.take_screenshot(full_page, selector)
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @mcp_server.tool()
    async def get_dom_tree(
        selector: str = "body",
        max_depth: int = 5,
    ) -> str:
        """
        獲取頁面 DOM 結構樹。
        
        用於分析頁面結構或進行網頁抓取。
        
        Args:
            selector: 根元素 CSS 選擇器
            max_depth: 最大遍歷深度 (預設 5)
        
        Returns:
            JSON 格式的 DOM 樹結構
        """
        result = await controller.get_dom_tree(selector, max_depth)
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ==================== 互動工具 ====================
    
    @mcp_server.tool()
    @require_write_permission
    async def click(selector: str) -> str:
        """
        點擊頁面元素。
        
        Args:
            selector: 目標元素的 CSS 選擇器
        
        Returns:
            操作結果
        """
        result = await controller.click(selector)
        return json.dumps(result, ensure_ascii=False)
    
    @mcp_server.tool()
    @require_write_permission
    async def fill_form(selector: str, value: str) -> str:
        """
        填寫表單欄位。
        
        Args:
            selector: 輸入欄位的 CSS 選擇器
            value: 要填入的值
        
        Returns:
            操作結果
        """
        result = await controller.fill_form(selector, value)
        return json.dumps(result, ensure_ascii=False)
    
    @mcp_server.tool()
    @require_write_permission
    async def press_key(key: str) -> str:
        """
        按下鍵盤按鍵。
        
        Args:
            key: 按鍵名稱，如 Enter, Tab, Escape, ArrowDown 等
        
        Returns:
            操作結果
        """
        result = await controller.press_key(key)
        return json.dumps(result, ensure_ascii=False)
    
    @mcp_server.tool()
    @require_write_permission
    async def hover(selector: str) -> str:
        """
        滑鼠懸停在元素上。
        
        Args:
            selector: 目標元素的 CSS 選擇器
        
        Returns:
            操作結果
        """
        result = await controller.hover(selector)
        return json.dumps(result, ensure_ascii=False)
    
    @mcp_server.tool()
    @require_write_permission
    async def drag(
        source_selector: str,
        target_selector: str,
    ) -> str:
        """
        拖放操作：將元素從來源拖至目標。
        
        Args:
            source_selector: 來源元素的 CSS 選擇器
            target_selector: 目標元素的 CSS 選擇器
        
        Returns:
            操作結果
        """
        result = await controller.drag(source_selector, target_selector)
        return json.dumps(result, ensure_ascii=False)
    
    @mcp_server.tool()
    @require_write_permission
    async def upload_file(selector: str, file_path: str) -> str:
        """
        上傳檔案至 file input 元素。
        
        Args:
            selector: file input 元素的 CSS 選擇器
            file_path: 要上傳的檔案路徑
        
        Returns:
            操作結果
        """
        result = await controller.upload_file(selector, file_path)
        return json.dumps(result, ensure_ascii=False)
    
    # ==================== 監控工具 ====================
    
    @mcp_server.tool()
    async def get_console_logs() -> str:
        """
        獲取瀏覽器控制台日誌。
        
        包含 console.log、console.error 等輸出。
        
        Returns:
            JSON 格式的控制台訊息列表
        """
        logs = await controller.get_console_logs()
        return json.dumps(logs, ensure_ascii=False, indent=2)
    
    @mcp_server.tool()
    async def monitor_network() -> str:
        """
        獲取網路請求記錄。
        
        監控頁面所有網路請求，包含 API 調用、資源載入等。
        
        Returns:
            JSON 格式的網路請求列表
        """
        requests = await controller.monitor_network()
        return json.dumps(requests, ensure_ascii=False, indent=2)
    
    @mcp_server.tool()
    async def performance_audit() -> str:
        """
        執行頁面效能審計。
        
        返回關鍵效能指標：FCP, LCP, TTFB 等。
        
        Returns:
            JSON 格式的效能指標報告
        """
        result = await controller.performance_audit()
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    # ==================== 分頁管理工具 ====================
    
    @mcp_server.tool()
    async def new_page(url: str | None = None) -> str:
        """
        建立新分頁。
        
        Args:
            url: 可選，新分頁要載入的網址
        
        Returns:
            JSON 格式的分頁資訊
        """
        pm = await get_page_manager()
        result = await pm.new_page(url)
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @mcp_server.tool()
    async def list_pages() -> str:
        """
        列出所有開啟的分頁。
        
        Returns:
            JSON 格式的分頁列表，包含索引、URL、標題
        """
        pm = await get_page_manager()
        result = await pm.list_pages()
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @mcp_server.tool()
    async def select_page(index: int) -> str:
        """
        切換至指定分頁。
        
        Args:
            index: 分頁索引 (從 0 開始)
        
        Returns:
            JSON 格式的切換結果
        """
        pm = await get_page_manager()
        result = await pm.select_page(index)
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @mcp_server.tool()
    async def close_page(index: int | None = None) -> str:
        """
        關閉分頁。
        
        Args:
            index: 要關閉的分頁索引，預設為當前分頁
        
        Returns:
            JSON 格式的關閉結果
        """
        pm = await get_page_manager()
        result = await pm.close_page(index)
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    logger.info("browser_tools_registered", tool_count=16)
    return 16
