"""
瀏覽器控制器模組
===============
封裝 Playwright 操作，提供高階瀏覽器控制 API。
"""

import base64
import json
from datetime import datetime
from typing import Any

from src.utils import get_logger
from .core import get_page

logger = get_logger(__name__)


class BrowserController:
    """
    瀏覽器控制器。
    
    封裝 Playwright 操作，提供高階瀏覽器控制 API。
    
    Attributes:
        _console_logs: 控制台日誌列表
        _network_requests: 網路請求列表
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
    
    async def hover(self, selector: str) -> dict[str, Any]:
        """
        滑鼠懸停在元素上。
        
        Args:
            selector: CSS 選擇器
        
        Returns:
            操作結果
        """
        page = await get_page()
        await page.hover(selector)
        
        logger.info("element_hovered", selector=selector)
        return {"success": True, "selector": selector, "action": "hover"}
    
    async def drag(self, source_selector: str, target_selector: str) -> dict[str, Any]:
        """
        拖放操作。
        
        Args:
            source_selector: 來源元素選擇器
            target_selector: 目標元素選擇器
        
        Returns:
            操作結果
        """
        page = await get_page()
        await page.drag_and_drop(source_selector, target_selector)
        
        logger.info("drag_completed", source=source_selector, target=target_selector)
        return {
            "success": True,
            "source": source_selector,
            "target": target_selector,
            "action": "drag",
        }
    
    async def upload_file(self, selector: str, file_path: str) -> dict[str, Any]:
        """
        上傳檔案至 file input 元素。
        
        Args:
            selector: file input 選擇器
            file_path: 檔案路徑
        
        Returns:
            操作結果
        """
        page = await get_page()
        await page.set_input_files(selector, file_path)
        
        logger.info("file_uploaded", selector=selector, file_path=file_path)
        return {
            "success": True,
            "selector": selector,
            "file_path": file_path,
            "action": "upload_file",
        }
    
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
