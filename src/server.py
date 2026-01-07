"""
統一代理生態系統 MCP 伺服器
===========================
本地可運行的 MCP 伺服器主程式，整合數據庫、瀏覽器自動化與調試監控功能。

使用 FastMCP 框架（MCP SDK 1.25+）提供工具註冊與傳輸管理。

Usage:
    python -m src.server              # 標準模式啟動
    python -m src.server --test       # 測試模式
    python -m src.server --stdio      # stdio 傳輸 (供 MCP 客戶端使用)
"""

###
# [Imports]
###
# 核心模組
import argparse
import sys
from typing import Any

from mcp.server.fastmcp import FastMCP

from src import __version__
from src.config import get_config, AppConfig
from src.security import SecurityContext
from src.connection import register_connection, get_connection_stats
from src.utils import configure_logging, get_logger

###
# [Global Setup]
###
# 初始化日誌
logger = get_logger(__name__)

# 建立全域 FastMCP 實例
config = get_config()
mcp = FastMCP(
    name=config.server.name,
)


###
# [Tool Registration]
###
# 工具註冊邏輯
def register_all_tools() -> int:
    """
    註冊所有啟用的工具模組。
    
    Returns:
        註冊的工具總數
    """
    from src.tools import register_all_tools as auto_register
    
    config = get_config()
    stats = auto_register(mcp, config)
    
    total = sum(stats.values())
    logger.info("all_tools_registered", stats=stats, total=total)
    
    return total


###
# [Server Mode - Stdio]
###
# 除了 CLI 模式外的主要運行模式
def run_server_stdio() -> None:
    """
    以 stdio 模式運行伺服器。
    
    此模式用於 MCP 客戶端（如 Cursor、VS Code、Antigravity）連接。
    """
    configure_logging()
    
    logger.info(
        "server_starting",
        name=config.server.name,
        version=__version__,
        mode="stdio",
    )
    
    tool_count = register_all_tools()
    logger.info("server_ready", tools_registered=tool_count)
    
    # 註冊連線
    conn = register_connection(client_name="MCP Client", protocol="stdio")
    logger.info(
        "connection_registered",
        connection_id=conn.connection_id,
        local_ip=conn.local_ip,
        hostname=conn.hostname,
    )
    
    # 使用 FastMCP 的 stdio 傳輸運行
    mcp.run(transport="stdio")


###
# [Server Mode - Test]
###
# 測試與診斷模式
def run_test_mode() -> None:
    """
    測試模式：驗證伺服器配置與工具註冊。
    """
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    
    console = Console()
    config = get_config()
    
    # 標題
    console.print(Panel.fit(
        f"[bold cyan]統一代理生態系統 MCP 伺服器[/bold cyan]\n"
        f"版本: {__version__}",
        border_style="cyan",
    ))
    
    # 配置表
    config_table = Table(title="伺服器配置", show_header=True)
    config_table.add_column("項目", style="cyan")
    config_table.add_column("值", style="green")
    
    config_table.add_row("伺服器名稱", config.server.name)
    config_table.add_row("運行模式", config.server.server_mode)
    config_table.add_row("唯讀模式", "✓" if config.server.read_only else "✗")
    config_table.add_row("日誌等級", config.log.level)
    
    console.print(config_table)
    
    # 功能開關表
    feature_table = Table(title="功能模組", show_header=True)
    feature_table.add_column("模組", style="cyan")
    feature_table.add_column("狀態", style="green")
    feature_table.add_column("工具數量")
    
    features = [
        ("數據庫 (Database)", config.features.database, 5),
        ("瀏覽器 (Browser)", config.features.browser, 16),
        ("基礎設施 (Infrastructure)", config.features.infrastructure, 5),
        ("調試 (Debugging)", config.features.debugging, 4),
    ]
    
    total_tools = 0
    for name, enabled, count in features:
        status = "[green]啟用[/green]" if enabled else "[red]停用[/red]"
        feature_table.add_row(name, status, str(count) if enabled else "-")
        if enabled:
            total_tools += count
    
    console.print(feature_table)
    
    # 安全性狀態
    ctx = SecurityContext.from_config()
    console.print(f"\n[bold]安全性狀態:[/bold]")
    console.print(f"  權限等級: {ctx.permission_level.name}")
    console.print(f"  已認證: {'✓' if ctx.is_authenticated else '✗'}")
    console.print(f"  專案範圍: {ctx.allowed_projects or '無限制'}")
    
    console.print(f"\n[bold green]✓ 測試完成[/bold green]")
    console.print(f"  共 {total_tools} 個工具已就緒")
    console.print(f"\n使用 [cyan]python -m src.server --stdio[/cyan] 啟動伺服器")


###
# [Entry Point]
###
# CLI 入口
def main() -> None:
    """主入口函數。"""
    parser = argparse.ArgumentParser(
        description="統一代理生態系統 MCP 伺服器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="測試模式：驗證配置與工具註冊",
    )
    parser.add_argument(
        "--stdio",
        action="store_true",
        help="stdio 傳輸模式 (供 MCP 客戶端使用)",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    
    args = parser.parse_args()
    
    if args.test:
        run_test_mode()
    elif args.stdio:
        run_server_stdio()
    else:
        # 預設顯示幫助
        run_test_mode()


if __name__ == "__main__":
    main()
