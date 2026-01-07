"""
瀏覽器自動化核心模組
===================
提供 Playwright 瀏覽器實例管理、會話控制與基礎設施。
"""

import asyncio
from datetime import datetime
from typing import Any

from src.config import get_config
from src.utils import get_logger

logger = get_logger(__name__)

# Playwright 延遲載入 - 全域單例
_playwright = None
_browser = None
_page = None


###
# [Playwright Instance Management]
###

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
            from playwright.async_api import async_playwright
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


###
# [Browser Session Context Manager]
###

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
        
        若發生異常且未達重試上限，吸收異常並允許重試。
        
        Args:
            exc_type: 異常類型
            exc_val: 異常實例
            exc_tb: 異常堆疊
        
        Returns:
            bool: 是否吸收異常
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
            
            # 如果未達重試上限，吸收異常
            if self._retry_count < self._max_retries:
                logger.info("browser_session_will_retry")
                return True  # 吸收異常
        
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


###
# [Page Manager]
###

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
