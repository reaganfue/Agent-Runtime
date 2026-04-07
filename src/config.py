"""
MCP 伺服器配置管理模組
=======================
使用 Pydantic Settings 管理環境變數與功能開關。
"""

###
# [Imports]
###
from functools import lru_cache
from typing import Literal
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ServerConfig(BaseSettings):
    """
    伺服器核心配置。
    
    所有配置項目可透過環境變數覆寫，環境變數名稱自動從欄位名轉換為大寫。
    
    Attributes:
        name: 伺服器名稱，用於 MCP 客戶端識別
        mode: 運行模式 (development/production)
        read_only: 唯讀模式，禁止寫入操作
        access_token: 個人訪問令牌，用於身份驗證
        allowed_projects: 允許存取的專案列表
    """
    
    model_config = SettingsConfigDict(
        env_prefix="MCP_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    
    name: str = Field(default="agent-runtime-mcp", description="伺服器名稱")
    server_mode: Literal["development", "production"] = Field(
        default="development", 
        alias="MCP_SERVER_MODE",
        description="運行模式"
    )
    read_only: bool = Field(default=False, description="唯讀模式開關")
    access_token: str | None = Field(default=None, description="訪問令牌")
    allowed_projects: list[str] = Field(default_factory=list, description="允許的專案範圍")


class FeatureFlags(BaseSettings):
    """
    功能模組開關配置。
    
    可透過環境變數選擇性啟用或禁用特定工具組，降低風險表面積。
    
    Attributes:
        database: 數據庫工具組
        browser: 瀏覽器自動化工具組
        infrastructure: 基礎設施管理工具組
        debugging: 調試監控工具組
    """
    
    model_config = SettingsConfigDict(
        env_prefix="FEATURE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    
    database: bool = Field(default=True, description="數據庫工具組開關")
    browser: bool = Field(default=True, description="瀏覽器自動化工具組開關")
    infrastructure: bool = Field(default=True, description="基礎設施工具組開關")
    debugging: bool = Field(default=True, description="調試工具組開關")
    quality: bool = Field(default=True, description="品質管控工具組開關")
    search: bool = Field(default=True, description="搜尋工具組開關") # Phase 7: 搜尋增強
    git: bool = Field(default=True, description="Git 工具組開關")
    iteration: bool = Field(default=True, description="迭代管理工具組開關") # Phase 8: 迭代管理
    memory: bool = Field(default=True, description="記憶體管理工具組開關")
    # Phase B 新增功能
    advanced_analysis: bool = Field(default=True, description="進階分析工具組開關")
    database_maintenance: bool = Field(default=True, description="資料庫維護工具組開關")
    migration: bool = Field(default=True, description="資料庫遷移工具組開關")
    export: bool = Field(default=True, description="資料匯出工具組開關")
    # Phase 17: 版本控制
    version_control: bool = Field(default=True, description="版本控制工具組開關")
    # Phase 19: 順序思考
    sequential_thinking: bool = Field(default=True, description="順序思考認知工具開關")
    
    # Phase 3.5: Smart Debug
    smart_debug: bool = Field(default=True, description="智慧除錯工具組開關")
    
    # Phase 8: Optimization Habits
    optimization: bool = Field(default=True, description="L5優化工具組開關")
    skills: bool = Field(default=True, description="Agent Skills 主動注入機制開關")
    
    # 診斷工具
    inspector: bool = Field(default=True, description="MCP Inspector 診斷工具開關")


class DatabaseConfig(BaseSettings):
    """
    數據庫連接配置。
    
    Attributes:
        url: 數據庫連接字串 (預設為本地 SQLite)
    """
    
    model_config = SettingsConfigDict(
        env_prefix="DATABASE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    
    url: str = Field(
        default_factory=lambda: f"sqlite:///{(get_data_dir() / 'local.db').as_posix()}",
        description="數據庫連接 URL"
    )


class BrowserConfig(BaseSettings):
    """
    瀏覽器自動化配置。
    
    Attributes:
        debug_port: Chrome 遠端調試埠
        headless: 無頭模式開關
    """
    
    model_config = SettingsConfigDict(
        env_prefix="BROWSER_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    
    debug_port: int = Field(
        default=9222,
        alias="CHROME_DEBUG_PORT",
        description="Chrome 遠端調試埠"
    )
    headless: bool = Field(default=True, description="無頭模式")


class LogConfig(BaseSettings):
    """
    日誌配置。
    
    Attributes:
        level: 日誌等級
        format: 輸出格式 (json/console)
    """
    
    model_config = SettingsConfigDict(
        env_prefix="LOG_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Field(
        default="INFO",
        description="日誌等級"
    )
    format: Literal["json", "console"] = Field(
        default="json",
        description="輸出格式"
    )
    log_dir: str = Field(
        default_factory=lambda: str(get_log_dir()),
        description="日誌存放目錄"
    )


class SecurityConfig(BaseSettings):
    """
    安全性配置。
    
    Attributes:
        enable_readonly_check: 是否啟用唯讀檢查
        enable_sql_injection_check: 是否啟用 SQL 注入檢查
        enable_env_protection: 是否啟用環境變數保護
        custom_rules: 自訂規則類名列表
    """
    
    model_config = SettingsConfigDict(
        env_prefix="SECURITY_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    
    enable_readonly_check: bool = Field(default=True, description="啟用唯讀模式檢查")
    enable_sql_injection_check: bool = Field(default=True, description="啟用 SQL 注入檢查")
    enable_env_protection: bool = Field(default=True, description="啟用環境變數保護")
    custom_rules: list[str] = Field(default_factory=list, description="自訂規則類名列表")


class SmartCycleConfig(BaseSettings):
    """
    Smart Cycle 智慧循環配置。
    
    Attributes:
        auto_commit: 是否預設啟用自動提交
        default_test_target: 預設測試目標
        commit_prefix: 提交訊息前綴
    """
    
    model_config = SettingsConfigDict(
        env_prefix="CYCLE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    
    auto_commit: bool = Field(default=True, description="預設啟用自動提交")
    default_test_target: str = Field(default="tests", description="預設測試目標")
    commit_prefix: str = Field(default="[AI-Cycle]", description="自動提交前綴")


from src.storage import get_app_root, get_log_dir, get_data_dir  # noqa: E402

class SystemConfig(BaseSettings):
    """
    系統基礎配置。
    """
    model_config = SettingsConfigDict(
        env_prefix="MCP_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )
    
    project_root: str = Field(
        default_factory=lambda: str(get_app_root()), 
        description="專案根目錄",
        validate_default=True
    )
    
    @property
    def root_path(self) -> "Path":
        return Path(self.project_root)


class AppConfig(BaseSettings):
    """
    應用程式統一配置入口。
    
    整合所有子配置模組，提供單一存取點。
    """
    
    system: SystemConfig = Field(default_factory=SystemConfig)
    server: ServerConfig = Field(default_factory=ServerConfig)
    features: FeatureFlags = Field(default_factory=FeatureFlags)
    database: DatabaseConfig = Field(default_factory=DatabaseConfig)
    browser: BrowserConfig = Field(default_factory=BrowserConfig)
    log: LogConfig = Field(default_factory=LogConfig)
    security: SecurityConfig = Field(default_factory=SecurityConfig)
    smart_cycle: SmartCycleConfig = Field(default_factory=SmartCycleConfig)
    
    def model_post_init(self, __context):
        """初始化後處理。"""
        # 路徑已透過 default_factory 動態設定，此處保留供未來擴充
        pass


@lru_cache
def get_config() -> AppConfig:
    """
    獲取應用程式配置（帶快取）。
    """
    return AppConfig()
