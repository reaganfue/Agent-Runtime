"""
基礎設施管理工具模組
===================
提供專案配置、環境變數與分支管理等 MCP 工具。
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from src.config import get_config
from src.security import require_write_permission
from src.utils import get_logger

logger = get_logger(__name__)


class InfrastructureManager:
    """
    基礎設施管理器。
    
    提供專案生命週期與配置管理功能。
    """
    
    def __init__(self, project_root: Path | None = None):
        """
        初始化管理器。
        
        Args:
            project_root: 專案根目錄 (預設為當前目錄)
        """
        self.project_root = project_root or Path.cwd()
        logger.info("infrastructure_manager_initialized", 
                   project_root=str(self.project_root))
    
    def get_project_config(self) -> dict[str, Any]:
        """
        獲取專案配置摘要。
        
        Returns:
            專案配置資訊
        """
        config = get_config()
        
        # 掃描專案結構
        files = list(self.project_root.rglob("*"))
        python_files = [f for f in files if f.suffix == ".py"]
        
        return {
            "server": {
                "name": config.server.name,
                "mode": config.server.server_mode,
                "read_only": config.server.read_only,
            },
            "features": {
                "database": config.features.database,
                "browser": config.features.browser,
                "infrastructure": config.features.infrastructure,
                "debugging": config.features.debugging,
            },
            "project": {
                "root": str(self.project_root),
                "total_files": len([f for f in files if f.is_file()]),
                "python_files": len(python_files),
            },
            "timestamp": datetime.now().isoformat(),
        }
    
    def read_env_file(self, env_file: str = ".env") -> dict[str, str]:
        """
        讀取環境變數檔案。
        
        Args:
            env_file: 環境變數檔案路徑
        
        Returns:
            環境變數字典
        """
        env_path = self.project_root / env_file
        env_vars: dict[str, str] = {}
        
        if env_path.exists():
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        key, _, value = line.partition("=")
                        env_vars[key.strip()] = value.strip()
        
        return env_vars
    
    def write_env_file(
        self, 
        variables: dict[str, str],
        env_file: str = ".env",
        merge: bool = True,
    ) -> dict[str, Any]:
        """
        寫入環境變數檔案。
        
        Args:
            variables: 要寫入的環境變數
            env_file: 目標檔案
            merge: 是否與現有變數合併
        
        Returns:
            操作結果
        """
        env_path = self.project_root / env_file
        
        # 如果需要合併，先讀取現有變數
        if merge and env_path.exists():
            existing = self.read_env_file(env_file)
            existing.update(variables)
            variables = existing
        
        # 寫入檔案
        with open(env_path, "w", encoding="utf-8") as f:
            f.write(f"# 自動生成於 {datetime.now().isoformat()}\n")
            f.write("# 由 MCP Infrastructure Manager 管理\n\n")
            
            for key, value in sorted(variables.items()):
                f.write(f"{key}={value}\n")
        
        logger.info("env_file_written", 
                   path=str(env_path), 
                   variables_count=len(variables))
        
        return {
            "success": True,
            "path": str(env_path),
            "variables_count": len(variables),
        }
    
    def get_environment_info(self) -> dict[str, Any]:
        """
        獲取執行環境資訊。
        
        Returns:
            環境資訊
        """
        import platform
        import sys
        
        return {
            "python_version": sys.version,
            "platform": platform.platform(),
            "architecture": platform.architecture()[0],
            "cwd": str(Path.cwd()),
            "env_vars": {
                k: v for k, v in os.environ.items()
                if k.startswith(("MCP_", "FEATURE_", "DATABASE_", "BROWSER_", "LOG_"))
            },
        }


# 模組級別管理器實例
_manager: InfrastructureManager | None = None


def get_manager() -> InfrastructureManager:
    """獲取基礎設施管理器單例。"""
    global _manager
    if _manager is None:
        _manager = InfrastructureManager()
    return _manager


def register_infrastructure_tools(mcp_server: Any) -> int:
    """
    註冊基礎設施管理相關的 MCP 工具。
    
    Args:
        mcp_server: MCP 伺服器實例
    """
    manager = get_manager()
    
    @mcp_server.tool()
    async def get_project_config() -> str:
        """
        獲取專案配置與狀態。
        
        返回伺服器配置、功能開關與專案統計資訊。
        
        Returns:
            JSON 格式的專案配置
        """
        result = manager.get_project_config()
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @mcp_server.tool()
    async def get_environment_info() -> str:
        """
        獲取執行環境資訊。
        
        返回 Python 版本、作業系統、相關環境變數等。
        
        Returns:
            JSON 格式的環境資訊
        """
        result = manager.get_environment_info()
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @mcp_server.tool()
    async def read_env_file(env_file: str = ".env") -> str:
        """
        讀取環境變數檔案。
        
        Args:
            env_file: 環境變數檔案名稱 (預設 .env)
        
        Returns:
            JSON 格式的環境變數
        """
        result = manager.read_env_file(env_file)
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @mcp_server.tool()
    @require_write_permission
    async def write_env_file(
        variables: str,
        env_file: str = ".env",
        merge: bool = True,
    ) -> str:
        """
        寫入環境變數至檔案。
        
        Args:
            variables: JSON 格式的環境變數，例如 {"API_KEY": "xxx", "DEBUG": "true"}
            env_file: 目標檔案名稱 (預設 .env)
            merge: 是否與現有變數合併 (預設 true)
        
        Returns:
            操作結果
        """
        parsed_vars = json.loads(variables)
        result = manager.write_env_file(parsed_vars, env_file, merge)
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @mcp_server.tool()
    async def list_project_files(
        pattern: str = "**/*",
        extensions: str | None = None,
    ) -> str:
        """
        列出專案檔案。
        
        Args:
            pattern: Glob 模式 (預設 **/* 匹配所有檔案)
            extensions: 限制的副檔名，逗號分隔 (如 ".py,.js")
        
        Returns:
            JSON 格式的檔案列表
        """
        files = list(manager.project_root.glob(pattern))
        
        if extensions:
            ext_list = [e.strip() for e in extensions.split(",")]
            files = [f for f in files if f.suffix in ext_list]
        
        # 只返回相對路徑與基本資訊
        result = []
        for f in files[:100]:  # 限制數量
            if f.is_file():
                result.append({
                    "path": str(f.relative_to(manager.project_root)),
                    "size_bytes": f.stat().st_size,
                    "modified": datetime.fromtimestamp(
                        f.stat().st_mtime
                    ).isoformat(),
                })
        
        return json.dumps({
            "total": len(files),
            "shown": len(result),
            "files": result,
        }, ensure_ascii=False, indent=2)
    
    logger.info("infrastructure_tools_registered", tool_count=5)
    return 5
