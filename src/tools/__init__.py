"""
工具模組統一管理。
"""

from typing import Callable, Any
from functools import wraps

# 工具模組註冊表
# 格式：(功能名稱, 模組路徑, 註冊函數名)
TOOL_REGISTRY = [
    ("database", "src.tools.database", "register_database_tools"),
    ("browser", "src.tools.browser", "register_browser_tools"),  # 已重構為子模組
    ("infrastructure", "src.tools.infrastructure", "register_infrastructure_tools"),
    ("debugging", "src.tools.debugging", "register_debugging_tools"),
    ("quality", "src.tools.quality", "register_quality_tools"),
    ("git", "src.tools.git_control", "register_git_tools"),
    ("search", "src.tools.search", "register_search_tools"),
    ("iteration", "src.tools.smart_cycle", "register_smart_cycle_tools"),
    ("memory", "src.tools.memory", "register_memory_tools"),
    # Phase B 新增模組
    ("advanced_analysis", "src.tools.advanced_analysis", "register_advanced_analysis_tools"),
    ("database_maintenance", "src.tools.database_maintenance", "register_database_maintenance_tools"),
]


class LoggingMCPWrapper:
    """
    MCP 實例包裝器，自動為註冊的工具添加請求日誌功能。
    
    此包裝器攔截 tool() 裝飾器調用，在每個工具函數外層
    添加日誌記錄邏輯，實現無侵入式的請求追蹤。
    """
    
    def __init__(self, mcp: Any):
        """
        初始化包裝器。
        
        Args:
            mcp: 原始 FastMCP 實例
        """
        self._mcp = mcp
        self._tool_count = 0
    
    def tool(self, *args: Any, **kwargs: Any) -> Callable:
        """
        包裝原始 tool() 裝飾器，自動添加日誌功能。
        """
        original_decorator = self._mcp.tool(*args, **kwargs)
        
        def logging_decorator(func: Callable) -> Callable:
            # 導入日誌相關模組
            from src.middleware import log_tool_call
            
            # 先用日誌裝飾器包裝，再用原始裝飾器註冊
            logged_func = log_tool_call(func)
            self._tool_count += 1
            return original_decorator(logged_func)
        
        return logging_decorator
    
    def __getattr__(self, name: str) -> Any:
        """代理其他屬性到原始 MCP 實例。"""
        return getattr(self._mcp, name)


def register_all_tools(mcp: Any, config: Any) -> dict[str, int]:
    """
    自動註冊所有啟用的工具模組。
    
    此函數會自動為所有工具添加請求日誌記錄功能。
    
    Args:
        mcp: FastMCP 實例
        config: 應用配置
    
    Returns:
        dict[str, int]: 各模組的工具數量統計
    """
    import importlib
    from src.utils import get_logger
    
    logger = get_logger(__name__)
    stats = {}
    
    # 使用包裝版 MCP 實例，自動添加日誌功能
    wrapped_mcp = LoggingMCPWrapper(mcp)
    
    for feature_name, module_path, register_func_name in TOOL_REGISTRY:
        # 檢查功能是否啟用
        # config.features 應該有對應的屬性，例如 config.features.database
        if not getattr(config.features, feature_name, False):
            continue
        
        try:
            # 動態導入模組
            module = importlib.import_module(module_path)
            register_func: Callable = getattr(module, register_func_name)
            
            # 使用包裝版 MCP 執行註冊
            tool_count = register_func(wrapped_mcp)
            
            # 相容性處理：如果舊版函數返回 None，暫時給 0
            if tool_count is None:
                tool_count = 0

            stats[feature_name] = tool_count
            
            logger.info(
                "tools_loaded",
                module=feature_name,
                tool_count=tool_count,
            )
            
        except Exception as e:
            logger.error(
                "tools_load_failed",
                module=feature_name,
                error=str(e),
            )
    
    logger.info("request_logging_enabled", total_tools=wrapped_mcp._tool_count)
    return stats

