"""
結構化日誌模組
=============
使用 structlog 提供結構化日誌輸出。
並導出共用輔助函數。
"""

import sys
from typing import Any

import structlog
from structlog.types import Processor

from src.config import get_config
from src.utils.tracing import inject_tracing_info


def _add_app_context(
    logger: Any, method_name: str, event_dict: dict[str, Any]
) -> dict[str, Any]:
    """
    添加應用程式上下文到日誌事件。
    
    Args:
        logger: Logger 實例
        method_name: 日誌方法名稱
        event_dict: 事件字典
    
    Returns:
        更新後的事件字典
    """
    config = get_config()
    event_dict["server"] = config.server.name
    event_dict["mode"] = config.server.server_mode
    return event_dict


def configure_logging() -> None:
    """
    配置 structlog 日誌系統。
    
    根據配置選擇 JSON 或 Console 輸出格式。
    使用純 PrintLogger 兼容的處理器，避免 stdlib 處理器的相容性問題。
    """
    config = get_config()
    
    # 根據配置選擇渲染器
    if config.log.format == "json":
        renderer: Processor = structlog.processors.JSONRenderer(ensure_ascii=False)
    else:
        renderer = structlog.dev.ConsoleRenderer(colors=True)
    
    # 使用純 structlog 處理器（與 PrintLoggerFactory 完全兼容）
    structlog.configure(
        processors=[
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.UnicodeDecoder(),
            _add_app_context,
            inject_tracing_info,
            renderer,
        ],
        wrapper_class=structlog.BoundLogger,
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(file=sys.stderr),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str | None = None) -> structlog.BoundLogger:
    """
    獲取結構化 Logger 實例。
    
    Args:
        name: Logger 名稱，通常使用模組名 (__name__)
    
    Returns:
        BoundLogger: 結構化 Logger 實例
    
    Example:
        >>> logger = get_logger(__name__)
        >>> logger.info("operation_completed", user_id=123, duration_ms=45)
    """
    return structlog.get_logger(name)
