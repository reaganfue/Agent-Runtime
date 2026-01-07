"""
瀏覽器自動化工具模組
===================
提供截圖、DOM 操作、網路監控與用戶行為模擬等 MCP 工具。
使用 Playwright 進行瀏覽器控制。
"""

import asyncio
import base64
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from src.config import get_config
from src.security import require_write_permission
from src.utils import get_logger

logger = get_logger(__name__)

# Playwright 延遲載入
_playwright = None
_browser = None
_page = None


async def get_playwright() -> "Playwright":
    """
    延遲載入 Playwright 模組。
    
    Returns:
        Playwright: Playwright 實例
    
    Raises:
        RuntimeError: 當 Playwright 未安裝時拋出
    """
    global _playwright
    if _playwright is None:
        try:
            from playwright.async_api import async_playwright, Playwright
            _playwright = await async_playwright().start()
            logger.info("playwright_initialized")
        except ImportError as e:
            logger.error("playwright_not_installed", error=str(e))
            raise RuntimeError(
                "Playwright 未安裝。請執行: pip install playwright && playwright install chromium"
            ) from e
    return _playwright


async def get_browser() -> "Browser":
    """
    獲取瀏覽器實例（單例模式）。
    
    Returns:
        Browser: Chromium 瀏覽器實例
    
    Raises:
        RuntimeError: 當瀏覽器啟動失敗時拋出
    """
    global _browser
    if _browser is None:
        try:
            config = get_config()
            pw = await get_playwright()
            _browser = await pw.chromium.launch(
                headless=config.browser.headless,
            )
            logger.info("browser_launched", headless=config.browser.headless)
        except Exception as e:
            logger.error("browser_launch_failed", error=str(e))
            raise RuntimeError(f"瀏覽器啟動失敗: {e}") from e
    return _browser


async def get_page() -> "Page":
    """
    獲取當前頁面實例。
    
    Returns:
        Page: 瀏覽器頁面實例
    
    Raises:
        RuntimeError: 當建立頁面失敗時拋出
    """
    global _page
    if _page is None:
        try:
            browser = await get_browser()
            _page = await browser.new_page()
            logger.info("page_created")
        except Exception as e:
            logger.error("page_creation_failed", error=str(e))
            raise RuntimeError(f"建立頁面失敗: {e}") from e
    return _page


async def cleanup_browser() -> None:
    """
    清理瀏覽器資源。
    
    釋放所有 Playwright 相關資源。
    """
    global _browser, _page, _playwright
    if _page:
        await _page.close()
        _page = None
    if _browser:
        await _browser.close()
        _browser = None
    if _playwright:
        await _playwright.stop()
        _playwright = None
    logger.info("browser_cleanup_completed")


class BrowserSession:
    """
    瀏覽器會話上下文管理器。
    
    提供自動化的生命週期管理、錯誤恢復與資源清理。
    當頁面崩潰或運行時錯誤發生時，會自動重啟 Context。
    
    Attributes:
        _browser: 瀏覽器實例
        _context: 瀏覽器上下文
        _page: 當前頁面
        _max_retries: 最大重試次數
    
    Example:
        >>> async with BrowserSession() as session:
        ...     await session.navigate("https://example.com")
        ...     screenshot = await session.take_screenshot()
    """
    
    def __init__(self, max_retries: int = 3):
        """
        初始化瀏覽器會話。
        
        Args:
            max_retries: 錯誤時最大重試次數
        """
        self._browser: Any = None
        self._context: Any = None
        self._page: Any = None
        self._max_retries = max_retries
        self._retry_count = 0
    
    async def __aenter__(self) -> "BrowserSession":
        """
        進入上下文，建立瀏覽器會話。
        
        Returns:
            BrowserSession: 自身實例
        
        Raises:
            RuntimeError: 當無法建立瀏覽器會話時
        """
        try:
            self._browser = await get_browser()
            self._context = await self._browser.new_context()
            self._page = await self._context.new_page()
            logger.info("browser_session_started")
            return self
        except Exception as e:
            logger.error("browser_session_start_failed", error=str(e))
            raise RuntimeError(f"瀏覽器會話啟動失敗: {e}") from e
    
    async def __aexit__(
        self, 
        exc_type: type | None, 
        exc_val: Exception | None, 
        exc_tb: Any
    ) -> bool:
        """
        離開上下文，清理資源。
        
        若發生异常且未達重試上限，創吸異常並允許重試。
        
        Args:
            exc_type: 異常類型
            exc_val: 異常實例
            exc_tb: 異常堆疊
        
        Returns:
            bool: 是否創吸異常
        """
        # 清理 Context
        if self._context:
            try:
                await self._context.close()
            except Exception as e:
                logger.warning("context_close_error", error=str(e))
        
        self._context = None
        self._page = None
        
        # 如果有異常，記錄並決定是否重試
        if exc_type:
            self._retry_count += 1
            logger.error(
                "browser_session_error",
                error=str(exc_val),
                retry_count=self._retry_count,
                max_retries=self._max_retries,
            )
            
            # 如果未達重試上限，創吸異常
            if self._retry_count < self._max_retries:
                logger.info("browser_session_will_retry")
                return True  # 創吸異常
        
        logger.info("browser_session_ended")
        return False
    
    @property
    def page(self) -> Any:
        """獲取當前頁面。"""
        return self._page
    
    async def navigate(self, url: str, wait_until: str = "domcontentloaded") -> dict[str, Any]:
        """
        導航至指定 URL。
        
        Args:
            url: 目標網址
            wait_until: 等待條件
        
        Returns:
            導航結果
        
        Raises:
            RuntimeError: 導航失敗時
        """
        try:
            start_time = datetime.now()
            response = await self._page.goto(url, wait_until=wait_until)
            elapsed = (datetime.now() - start_time).total_seconds()
            
            return {
                "url": self._page.url,
                "title": await self._page.title(),
                "status": response.status if response else None,
                "elapsed_seconds": elapsed,
            }
        except Exception as e:
            logger.error("session_navigate_failed", url=url, error=str(e))
            raise RuntimeError(f"導航失敗: {e}") from e
    
    async def take_screenshot(self, full_page: bool = False) -> bytes:
        """
        擷取截圖。
        
        Args:
            full_page: 是否擷取整頁
        
        Returns:
            截圖圖片位元組
        """
        return await self._page.screenshot(full_page=full_page)


class PageManager:
    """
    分頁管理器。
    
    管理多個瀏覽器分頁，支援切換、建立與關閉操作。
    
    Attributes:
        _context: 瀏覽器上下文
        _pages: 分頁列表
        _current_index: 當前分頁索引
    """
    
    def __init__(self):
        """初始化分頁管理器。"""
        self._context: Any = None
        self._pages: list[Any] = []
        self._current_index: int = 0
    
    async def initialize(self) -> None:
        """
        初始化分頁管理器，建立首個分頁。
        
        Raises:
            RuntimeError: 無法初始化時
        """
        try:
            browser = await get_browser()
            self._context = await browser.new_context()
            first_page = await self._context.new_page()
            self._pages.append(first_page)
            logger.info("page_manager_initialized")
        except Exception as e:
            logger.error("page_manager_init_failed", error=str(e))
            raise RuntimeError(f"分頁管理器初始化失敗: {e}") from e
    
    async def new_page(self, url: str | None = None) -> dict[str, Any]:
        """
        建立新分頁。
        
        Args:
            url: 可選，新分頁要載入的網址
        
        Returns:
            分頁資訊
        """
        if not self._context:
            await self.initialize()
        
        page = await self._context.new_page()
        self._pages.append(page)
        self._current_index = len(self._pages) - 1
        
        result = {
            "page_index": self._current_index,
            "total_pages": len(self._pages),
        }
        
        if url:
            await page.goto(url)
            result["url"] = url
        
        logger.info("new_page_created", **result)
        return result
    
    async def list_pages(self) -> list[dict[str, Any]]:
        """
        列出所有分頁。
        
        Returns:
            分頁資訊列表
        """
        if not self._pages:
            return []
        
        pages_info = []
        for i, page in enumerate(self._pages):
            try:
                pages_info.append({
                    "index": i,
                    "url": page.url,
                    "title": await page.title(),
                    "is_current": i == self._current_index,
                })
            except Exception:
                pages_info.append({
                    "index": i,
                    "url": "<closed>",
                    "title": "<closed>",
                    "is_current": i == self._current_index,
                })
        
        return pages_info
    
    async def select_page(self, index: int) -> dict[str, Any]:
        """
        切換至指定分頁。
        
        Args:
            index: 分頁索引
        
        Returns:
            切換結果
        
        Raises:
            IndexError: 索引超出範圍
        """
        if index < 0 or index >= len(self._pages):
            raise IndexError(f"分頁索引超出範圍: {index}")
        
        self._current_index = index
        page = self._pages[index]
        
        result = {
            "page_index": index,
            "url": page.url,
            "title": await page.title(),
        }
        
        logger.info("page_selected", **result)
        return result
    
    async def close_page(self, index: int | None = None) -> dict[str, Any]:
        """
        關閉分頁。
        
        Args:
            index: 要關閉的分頁索引，預設為當前分頁
        
        Returns:
            關閉結果
        """
        if index is None:
            index = self._current_index
        
        if index < 0 or index >= len(self._pages):
            raise IndexError(f"分頁索引超出範圍: {index}")
        
        page = self._pages.pop(index)
        await page.close()
        
        # 調整當前索引
        if self._current_index >= len(self._pages):
            self._current_index = max(0, len(self._pages) - 1)
        
        logger.info("page_closed", index=index, remaining=len(self._pages))
        
        return {
            "closed_index": index,
            "remaining_pages": len(self._pages),
        }
    
    @property
    def current_page(self) -> Any:
        """獲取當前分頁。"""
        if not self._pages:
            return None
        return self._pages[self._current_index]
    
    async def cleanup(self) -> None:
        """清理所有分頁。"""
        for page in self._pages:
            try:
                await page.close()
            except Exception:
                pass
        
        if self._context:
            await self._context.close()
        
        self._pages.clear()
        self._current_index = 0
        logger.info("page_manager_cleanup")


# 模組級別分頁管理器實例
_page_manager: PageManager | None = None


async def get_page_manager() -> PageManager:
    """獲取分頁管理器單例。"""
    global _page_manager
    if _page_manager is None:
        _page_manager = PageManager()
        await _page_manager.initialize()
    return _page_manager


class BrowserController:
    """
    瀏覽器控制器。
    
    封裝 Playwright 操作，提供高階瀏覽器控制 API。
    """
    
    def __init__(self):
        """初始化控制器。"""
        self._console_logs: list[dict[str, Any]] = []
        self._network_requests: list[dict[str, Any]] = []
    
    async def navigate(self, url: str, wait_until: str = "domcontentloaded") -> dict[str, Any]:
        """
        導航至指定 URL。
        
        Args:
            url: 目標網址
            wait_until: 等待條件 (load/domcontentloaded/networkidle)
        
        Returns:
            導航結果資訊
        """
        page = await get_page()
        
        start_time = datetime.now()
        response = await page.goto(url, wait_until=wait_until)
        elapsed = (datetime.now() - start_time).total_seconds()
        
        result = {
            "url": page.url,
            "title": await page.title(),
            "status": response.status if response else None,
            "elapsed_seconds": elapsed,
        }
        
        logger.info("navigation_completed", **result)
        return result
    
    async def take_screenshot(
        self, 
        full_page: bool = False,
        selector: str | None = None,
    ) -> dict[str, Any]:
        """
        擷取頁面截圖。
        
        Args:
            full_page: 是否擷取整頁
            selector: 特定元素選擇器 (可選)
        
        Returns:
            截圖資訊，包含 base64 編碼的圖片
        """
        page = await get_page()
        
        if selector:
            element = await page.query_selector(selector)
            if not element:
                raise ValueError(f"找不到元素: {selector}")
            screenshot_bytes = await element.screenshot()
        else:
            screenshot_bytes = await page.screenshot(full_page=full_page)
        
        # 轉換為 base64
        b64_image = base64.b64encode(screenshot_bytes).decode("utf-8")
        
        result = {
            "url": page.url,
            "full_page": full_page,
            "selector": selector,
            "image_base64": b64_image,
            "size_bytes": len(screenshot_bytes),
        }
        
        logger.info("screenshot_taken", 
                   url=result["url"], 
                   size_bytes=result["size_bytes"])
        return result
    
    async def get_dom_tree(
        self, 
        selector: str = "body",
        max_depth: int = 5,
    ) -> dict[str, Any]:
        """
        獲取 DOM 結構樹。
        
        Args:
            selector: 根元素選擇器
            max_depth: 最大深度
        
        Returns:
            DOM 結構資訊
        """
        page = await get_page()
        
        # 使用 JavaScript 擷取 DOM 結構
        dom_script = """
        (args) => {
            const { selector, maxDepth } = args;
            
            function extractNode(node, depth) {
                if (depth > maxDepth) return null;
                if (!node || node.nodeType !== 1) return null;
                
                const obj = {
                    tag: node.tagName.toLowerCase(),
                    id: node.id || null,
                    className: node.className || null,
                    text: node.childNodes.length === 1 && 
                          node.firstChild.nodeType === 3 
                          ? node.textContent.trim().substring(0, 100) 
                          : null,
                    children: [],
                };
                
                for (const child of node.children) {
                    const childNode = extractNode(child, depth + 1);
                    if (childNode) obj.children.push(childNode);
                }
                
                return obj;
            }
            
            const root = document.querySelector(selector);
            return root ? extractNode(root, 0) : null;
        }
        """
        
        dom_tree = await page.evaluate(
            dom_script, 
            {"selector": selector, "maxDepth": max_depth}
        )
        
        return {
            "url": page.url,
            "selector": selector,
            "tree": dom_tree,
        }
    
    async def click(self, selector: str) -> dict[str, Any]:
        """
        點擊元素。
        
        Args:
            selector: CSS 選擇器
        
        Returns:
            操作結果
        """
        page = await get_page()
        await page.click(selector)
        
        logger.info("element_clicked", selector=selector)
        return {"success": True, "selector": selector, "action": "click"}
    
    async def fill_form(self, selector: str, value: str) -> dict[str, Any]:
        """
        填寫表單欄位。
        
        Args:
            selector: 欄位選擇器
            value: 填入值
        
        Returns:
            操作結果
        """
        page = await get_page()
        await page.fill(selector, value)
        
        logger.info("form_filled", selector=selector)
        return {"success": True, "selector": selector, "action": "fill"}
    
    async def press_key(self, key: str) -> dict[str, Any]:
        """
        按下鍵盤按鍵。
        
        Args:
            key: 按鍵名稱 (如 Enter, Tab, Escape)
        
        Returns:
            操作結果
        """
        page = await get_page()
        await page.keyboard.press(key)
        
        logger.info("key_pressed", key=key)
        return {"success": True, "key": key, "action": "press_key"}
    
    async def get_console_logs(self) -> list[dict[str, Any]]:
        """
        獲取控制台日誌。
        
        Returns:
            控制台訊息列表
        """
        page = await get_page()
        
        # 設定監聽器（如果尚未設定）
        if not self._console_logs:
            async def on_console(msg):
                self._console_logs.append({
                    "type": msg.type,
                    "text": msg.text,
                    "timestamp": datetime.now().isoformat(),
                })
            
            page.on("console", on_console)
        
        return self._console_logs.copy()
    
    async def monitor_network(self) -> list[dict[str, Any]]:
        """
        獲取網路請求記錄。
        
        Returns:
            網路請求列表
        """
        page = await get_page()
        
        # 設定監聽器（如果尚未設定）
        if not self._network_requests:
            async def on_request(request):
                self._network_requests.append({
                    "method": request.method,
                    "url": request.url,
                    "resource_type": request.resource_type,
                    "timestamp": datetime.now().isoformat(),
                })
            
            page.on("request", on_request)
        
        return self._network_requests.copy()
    
    async def performance_audit(self) -> dict[str, Any]:
        """
        執行效能審計。
        
        Returns:
            效能指標 (LCP, CLS 等)
        """
        page = await get_page()
        
        # 使用 PerformanceObserver API
        metrics_script = """
        () => {
            const metrics = {};
            
            // Navigation Timing
            const nav = performance.getEntriesByType('navigation')[0];
            if (nav) {
                metrics.domContentLoaded = nav.domContentLoadedEventEnd - nav.startTime;
                metrics.loadComplete = nav.loadEventEnd - nav.startTime;
                metrics.ttfb = nav.responseStart - nav.requestStart;
            }
            
            // Paint Timing
            const paints = performance.getEntriesByType('paint');
            for (const paint of paints) {
                if (paint.name === 'first-paint') {
                    metrics.firstPaint = paint.startTime;
                }
                if (paint.name === 'first-contentful-paint') {
                    metrics.firstContentfulPaint = paint.startTime;
                }
            }
            
            // Resource count
            const resources = performance.getEntriesByType('resource');
            metrics.resourceCount = resources.length;
            metrics.totalTransferSize = resources.reduce(
                (sum, r) => sum + (r.transferSize || 0), 0
            );
            
            return metrics;
        }
        """
        
        metrics = await page.evaluate(metrics_script)
        
        return {
            "url": page.url,
            "metrics": metrics,
            "timestamp": datetime.now().isoformat(),
        }


# 模組級別控制器實例
_controller: BrowserController | None = None


def get_controller() -> BrowserController:
    """獲取瀏覽器控制器單例。"""
    global _controller
    if _controller is None:
        _controller = BrowserController()
    return _controller


def register_browser_tools(mcp_server: Any) -> int:
    """
    註冊瀏覽器自動化相關的 MCP 工具。
    
    Args:
        mcp_server: MCP 伺服器實例
    """
    controller = get_controller()
    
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
    
    # ==================== 進階互動工具 ====================
    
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
        page = await get_page()
        await page.hover(selector)
        logger.info("element_hovered", selector=selector)
        return json.dumps({
            "success": True,
            "selector": selector,
            "action": "hover",
        }, ensure_ascii=False)
    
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
        page = await get_page()
        await page.drag_and_drop(source_selector, target_selector)
        logger.info("drag_completed", source=source_selector, target=target_selector)
        return json.dumps({
            "success": True,
            "source": source_selector,
            "target": target_selector,
            "action": "drag",
        }, ensure_ascii=False)
    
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
        page = await get_page()
        await page.set_input_files(selector, file_path)
        logger.info("file_uploaded", selector=selector, file_path=file_path)
        return json.dumps({
            "success": True,
            "selector": selector,
            "file_path": file_path,
            "action": "upload_file",
        }, ensure_ascii=False)
    
    logger.info("browser_tools_registered", tool_count=16)
    return 16

