"""
瀏覽器自動化工具模組
===================
提供截圖、DOM 操作、網路監控與用戶行為模擬等 MCP 工具。
使用 Playwright 進行瀏覽器控制。

此模組已重構為子模組結構：
- core.py: 核心基礎設施 (Playwright 實例管理、Session、PageManager)
- controller.py: 瀏覽器控制器 (高階操作 API)
- tools.py: MCP 工具註冊
"""

# 從子模組導出核心功能
from .core import (
    get_playwright,
    get_browser,
    get_page,
    cleanup_browser,
    get_page_manager,
    BrowserSession,
    PageManager,
)
from .controller import (
    BrowserController,
    get_controller,
)
from .tools import register_browser_tools

__all__ = [
    # Core
    "get_playwright",
    "get_browser",
    "get_page",
    "cleanup_browser",
    "get_page_manager",
    "BrowserSession",
    "PageManager",
    # Controller
    "BrowserController",
    "get_controller",
    # Registration
    "register_browser_tools",
]
