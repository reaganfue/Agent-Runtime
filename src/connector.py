"""
Connection Config Generator v4.0
=================================
自動產生 MCP 客戶端連接設定。

支援：
1. Claude Desktop（claude_desktop_config.json）
2. VS Code / Cursor MCP 設定（.vscode/mcp.json）
3. 啟動時打印連接資訊

Usage:
    from src.connector import ConnectionConfigGenerator
    gen = ConnectionConfigGenerator()
    gen.generate_claude_desktop_config()
    gen.generate_vscode_config()
    gen.print_connection_info()
"""

from __future__ import annotations

import json
import os
import platform
import sys
from pathlib import Path
from typing import Any, Dict, Optional

from src.storage import APP_ROOT


# ═══════════════════════════════════════════
# Constants
# ═══════════════════════════════════════════

SERVER_NAME = "agent-runtime-mcp"
SERVER_DISPLAY_NAME = "Agent Runtime MCP"


def _get_python_executable() -> str:
    """取得 Python 執行路徑"""
    if getattr(sys, "frozen", False):
        # PyInstaller 打包模式
        return str(Path(sys.executable))
    return sys.executable


def _get_server_command() -> list[str]:
    """取得 Server 啟動指令"""
    if getattr(sys, "frozen", False):
        # 打包模式：直接執行 .exe
        return [str(Path(sys.executable))]
    else:
        # 開發模式：python -m src.server
        return [_get_python_executable(), "-m", "src.server"]


def _get_server_args() -> list[str]:
    """取得 Server 啟動參數"""
    if getattr(sys, "frozen", False):
        return ["--stdio"]
    return ["--stdio"]


# ═══════════════════════════════════════════
# Claude Desktop Config
# ═══════════════════════════════════════════

def get_claude_desktop_config_path() -> Optional[Path]:
    """取得 Claude Desktop 設定檔路徑"""
    system = platform.system()
    if system == "Windows":
        appdata = os.environ.get("APPDATA", "")
        if appdata:
            return Path(appdata) / "Claude" / "claude_desktop_config.json"
    elif system == "Darwin":
        return Path.home() / "Library" / "Application Support" / "Claude" / "claude_desktop_config.json"
    elif system == "Linux":
        return Path.home() / ".config" / "Claude" / "claude_desktop_config.json"
    return None


def generate_claude_desktop_entry() -> Dict[str, Any]:
    """產生 Claude Desktop MCP Server 設定條目"""
    command = _get_server_command()
    args = _get_server_args()

    entry: Dict[str, Any] = {
        "command": command[0],
        "args": command[1:] + args,
        "env": {
            "MCP_SERVER_MODE": "production",
        },
    }
    return entry


def generate_claude_desktop_config(output_path: Optional[Path] = None) -> Dict[str, Any]:
    """
    產生完整的 Claude Desktop 設定檔。

    若指定 output_path 則寫入檔案，否則只回傳 dict。
    若設定檔已存在，會合併（不覆蓋其他 Server 設定）。
    """
    config: Dict[str, Any] = {"mcpServers": {}}

    # 如果已有設定檔，先讀取
    target = output_path or get_claude_desktop_config_path()
    if target and target.exists():
        try:
            existing = json.loads(target.read_text(encoding="utf-8"))
            config = existing
            if "mcpServers" not in config:
                config["mcpServers"] = {}
        except (json.JSONDecodeError, OSError):
            pass

    # 新增/更新本 Server 的條目
    config["mcpServers"][SERVER_NAME] = generate_claude_desktop_entry()

    # 寫入
    if target:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(config, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    return config


# ═══════════════════════════════════════════
# VS Code / Cursor Config
# ═══════════════════════════════════════════

def generate_vscode_mcp_entry() -> Dict[str, Any]:
    """產生 VS Code / Cursor MCP Server 設定條目"""
    command = _get_server_command()
    args = _get_server_args()

    return {
        "type": "stdio",
        "command": command[0],
        "args": command[1:] + args,
        "env": {
            "MCP_SERVER_MODE": "production",
        },
    }


def generate_vscode_config(output_path: Optional[Path] = None) -> Dict[str, Any]:
    """
    產生 .vscode/mcp.json 設定檔。

    若指定 output_path 則寫入，否則只回傳 dict。
    """
    config: Dict[str, Any] = {"servers": {}}

    target = output_path
    if target and target.exists():
        try:
            existing = json.loads(target.read_text(encoding="utf-8"))
            config = existing
            if "servers" not in config:
                config["servers"] = {}
        except (json.JSONDecodeError, OSError):
            pass

    config["servers"][SERVER_NAME] = generate_vscode_mcp_entry()

    if target:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(config, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    return config


# ═══════════════════════════════════════════
# Connection Info Printer
# ═══════════════════════════════════════════

def get_connection_info() -> Dict[str, Any]:
    """取得完整連接資訊"""
    from src import __version__

    command = _get_server_command()
    args = _get_server_args()

    return {
        "server": {
            "name": SERVER_DISPLAY_NAME,
            "version": __version__,
            "runtime_version": "4.0",
        },
        "command": {
            "executable": command[0],
            "args": command[1:] + args,
            "full": " ".join(command + args),
        },
        "platform": {
            "os": platform.system(),
            "python": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
            "arch": platform.machine(),
        },
        "paths": {
            "app_root": str(APP_ROOT),
            "runtime_dir": str(APP_ROOT / "runtime"),
            "data_dir": str(APP_ROOT / "data"),
        },
        "configs": {
            "claude_desktop": str(get_claude_desktop_config_path() or "N/A"),
        },
    }


def print_connection_info() -> None:
    """在終端打印連接資訊（rich 格式）"""
    try:
        from rich.console import Console
        from rich.panel import Panel
        from rich.table import Table

        console = Console()
        info = get_connection_info()

        # Title
        console.print()
        console.print(Panel.fit(
            f"[bold cyan]{info['server']['name']}[/bold cyan] v{info['server']['version']}\n"
            f"Runtime v{info['server']['runtime_version']}",
            border_style="cyan",
            title="🚀 Server Ready",
        ))

        # Connection table
        table = Table(title="連接資訊", show_header=True, header_style="bold")
        table.add_column("項目", style="cyan")
        table.add_column("值", style="green")

        table.add_row("啟動指令", info["command"]["full"])
        table.add_row("作業系統", f"{info['platform']['os']} ({info['platform']['arch']})")
        table.add_row("Python", info["platform"]["python"])
        table.add_row("Runtime 目錄", info["paths"]["runtime_dir"])
        table.add_row("Claude Desktop", info["configs"]["claude_desktop"])

        console.print(table)

        # Claude Desktop snippet
        entry = generate_claude_desktop_entry()
        snippet = json.dumps(
            {"mcpServers": {SERVER_NAME: entry}},
            indent=2,
            ensure_ascii=False,
        )
        console.print(Panel(
            f"[dim]{snippet}[/dim]",
            title="📋 Claude Desktop 設定片段",
            border_style="dim",
        ))
        console.print()

    except ImportError:
        # Fallback: plain text
        info = get_connection_info()
        print(f"\n{'='*50}")
        print(f"  {info['server']['name']} v{info['server']['version']}")
        print(f"{'='*50}")
        print(f"  啟動指令: {info['command']['full']}")
        print(f"  Python:   {info['platform']['python']}")
        print(f"  Runtime:  {info['paths']['runtime_dir']}")
        print(f"{'='*50}\n")


# ═══════════════════════════════════════════
# Unified Generator
# ═══════════════════════════════════════════

class ConnectionConfigGenerator:
    """
    統一連接設定生成器。

    用法：
        gen = ConnectionConfigGenerator()
        gen.generate_all()          # 同時產生 Claude Desktop + VS Code
        gen.print_connection_info() # 打印連接資訊
    """

    def __init__(self, project_root: Optional[Path] = None):
        self.project_root = project_root or APP_ROOT

    def generate_claude_desktop(self, output_path: Optional[Path] = None) -> Dict[str, Any]:
        """產生 Claude Desktop 設定"""
        return generate_claude_desktop_config(output_path)

    def generate_vscode(self, output_path: Optional[Path] = None) -> Dict[str, Any]:
        """產生 VS Code 設定"""
        target = output_path or (self.project_root / ".vscode" / "mcp.json")
        return generate_vscode_config(target)

    def generate_all(self) -> Dict[str, Any]:
        """同時產生所有設定"""
        results: Dict[str, Any] = {}

        # Claude Desktop
        try:
            results["claude_desktop"] = self.generate_claude_desktop()
            results["claude_desktop_status"] = "generated"
        except Exception as e:
            results["claude_desktop_status"] = f"error: {e}"

        # VS Code
        try:
            results["vscode"] = self.generate_vscode()
            results["vscode_status"] = "generated"
        except Exception as e:
            results["vscode_status"] = f"error: {e}"

        return results

    @staticmethod
    def print_info() -> None:
        """打印連接資訊"""
        print_connection_info()
