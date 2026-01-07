"""
安全性與權限控制模組
===================
提供身份驗證、權限檢查與專案範圍限制功能。
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from functools import wraps
from typing import Any, Callable, TypeVar

from src.config import get_config
from src.utils import get_logger

logger = get_logger(__name__)

F = TypeVar("F", bound=Callable[..., Any])


class PermissionLevel(Enum):
    """
    權限等級枚舉。
    
    Attributes:
        NONE: 無權限
        READ: 唯讀權限
        WRITE: 讀寫權限
        ADMIN: 管理員權限
    """
    NONE = 0
    READ = 1
    WRITE = 2
    ADMIN = 3


class OperationRisk(Enum):
    """
    操作風險等級枚舉。
    """
    SAFE = 0
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4


@dataclass
class OperationContext:
    """
    操作上下文，封裝單次工具調用的資訊。
    """
    tool_name: str
    args: tuple[Any, ...] = field(default_factory=tuple)
    kwargs: dict[str, Any] = field(default_factory=dict)
    risk_level: OperationRisk = OperationRisk.SAFE
    timestamp: datetime = field(default_factory=datetime.now)
    blocked: bool = False
    block_reason: str | None = None


class OperationBlockedError(Exception):
    """
    操作被中間件攔截時拋出的異常。
    """
    
    def __init__(self, context: OperationContext, reason: str):
        self.context = context
        self.reason = reason
        super().__init__(f"操作被攔截: {reason}")


class SecurityRule(ABC):
    """
    安全規則抽象基類。
    """
    
    @property
    @abstractmethod
    def name(self) -> str:
        pass
    
    @abstractmethod
    def evaluate(self, ctx: OperationContext) -> tuple[bool, str | None]:
        pass


class ReadOnlyModeRule(SecurityRule):
    """
    唯讀模式強制規則。
    """
    
    # 寫入操作工具清單
    WRITE_TOOLS: set[str] = {
        "execute_sql_write",
        "create_table",
        "write_env_file",
        "click",
        "fill_form",
        "press_key",
        "hover",
        "drag",
        "upload_file",
    }
    
    @property
    def name(self) -> str:
        return "ReadOnlyModeRule"
    
    def evaluate(self, ctx: OperationContext) -> tuple[bool, str | None]:
        config = get_config()
        
        # 使用新的配置結構
        if not config.server.read_only and not config.security.enable_readonly_check:
             return False, None

        # 優先考量 server.read_only
        if not config.server.read_only:
             return False, None
        
        if ctx.tool_name in self.WRITE_TOOLS:
            return True, f"唯讀模式下禁止執行 {ctx.tool_name}"
        
        return False, None


@dataclass
class SecurityContext:
    """
    安全上下文，封裝當前請求的權限資訊。
    
    Attributes:
        user_token: 用戶訪問令牌
        permission_level: 權限等級
        allowed_projects: 允許存取的專案列表
        is_authenticated: 是否已驗證
    """
    user_token: str | None = None
    permission_level: PermissionLevel = PermissionLevel.NONE
    allowed_projects: list[str] | None = None
    is_authenticated: bool = False
    
    @classmethod
    def from_config(cls) -> "SecurityContext":
        """
        從配置建立安全上下文。
        
        Returns:
            SecurityContext: 基於當前配置的安全上下文
        """
        config = get_config()
        
        # 判斷權限等級
        if config.server.read_only:
            level = PermissionLevel.READ
        else:
            level = PermissionLevel.WRITE
        
        # 檢查是否有訪問令牌
        is_auth = config.server.access_token is not None
        
        return cls(
            user_token=config.server.access_token,
            permission_level=level,
            allowed_projects=config.server.allowed_projects or None,
            is_authenticated=is_auth,
        )


class SecurityError(Exception):
    """安全性相關錯誤基類。"""
    pass


class AuthenticationError(SecurityError):
    """身份驗證錯誤。"""
    pass


class AuthorizationError(SecurityError):
    """授權錯誤。"""
    pass


class ProjectScopeError(SecurityError):
    """專案範圍錯誤。"""
    pass


def authenticate_request(token: str | None) -> SecurityContext:
    """
    驗證請求的訪問令牌。
    
    Args:
        token: 訪問令牌，可為 None。若伺服器未配置令牌則允許匿名存取。
    
    Returns:
        SecurityContext: 驗證後的安全上下文，包含權限資訊
    
    Raises:
        AuthenticationError: 當提供的令牌與配置不符時拋出
    """
    config = get_config()
    
    # 如果伺服器沒設定令牌，允許所有請求
    if config.server.access_token is None:
        logger.warning("access_token_not_configured", 
                      message="伺服器未配置訪問令牌，允許匿名存取")
        return SecurityContext.from_config()
    
    # 驗證令牌
    if token != config.server.access_token:
        logger.error("authentication_failed", provided_token=token[:8] + "..." if token else None)
        raise AuthenticationError("訪問令牌無效")
    
    logger.info("authentication_success")
    ctx = SecurityContext.from_config()
    ctx.is_authenticated = True
    return ctx


def check_project_scope(ctx: SecurityContext, project_id: str) -> None:
    """
    檢查專案是否在允許範圍內。
    
    Args:
        ctx: 安全上下文，包含允許的專案列表
        project_id: 要檢查的專案識別碼
    
    Raises:
        ProjectScopeError: 當專案不在允許範圍內時拋出
    """
    # 如果沒有設定範圍限制，允許所有專案
    if ctx.allowed_projects is None:
        return
    
    if project_id not in ctx.allowed_projects:
        logger.error("project_scope_violation", 
                    project_id=project_id,
                    allowed=ctx.allowed_projects)
        raise ProjectScopeError(f"專案 '{project_id}' 不在允許的存取範圍內")


def check_permission(ctx: SecurityContext, required: PermissionLevel) -> None:
    """
    檢查權限是否足夠。
    
    Args:
        ctx: 安全上下文
        required: 所需權限等級
    
    Raises:
        AuthorizationError: 權限不足時
    """
    if ctx.permission_level.value < required.value:
        logger.error("authorization_failed",
                    current=ctx.permission_level.name,
                    required=required.name)
        raise AuthorizationError(
            f"權限不足：需要 {required.name}，目前為 {ctx.permission_level.name}"
        )


def require_permission(level: PermissionLevel) -> Callable[[F], F]:
    """
    權限檢查裝飾器。
    
    用於裝飾需要特定權限的 MCP 工具函數。
    
    Args:
        level: 所需權限等級
    
    Returns:
        裝飾器函數
    
    Example:
        >>> @require_permission(PermissionLevel.WRITE)
        ... async def delete_record(record_id: str) -> dict:
        ...     # 刪除操作
        ...     pass
    """
    def decorator(func: F) -> F:
        @wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            ctx = SecurityContext.from_config()
            check_permission(ctx, level)
            return await func(*args, **kwargs)
        return wrapper  # type: ignore
    return decorator


def require_write_permission(func: F) -> F:
    """
    寫入權限裝飾器 (快捷方式)。
    
    Example:
        >>> @require_write_permission
        ... async def update_config(key: str, value: str) -> dict:
        ...     pass
    """
    return require_permission(PermissionLevel.WRITE)(func)
