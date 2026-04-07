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

from mcp.server.fastmcp import FastMCP

from src import __version__
from src.config import get_config
from src.security import SecurityContext
from src.connection import register_connection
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
    from src.plugins.loader import PluginLoader
    
    config = get_config()
    stats = auto_register(mcp, config)
    
    # 載入 Plugins (Phase 5)
    loader = PluginLoader(mcp)
    
    # 暴露給 Policy Engine 使用
    from src.plugins import set_global_loader
    set_global_loader(loader)
    
    plugin_count = loader.load_all()
    if plugin_count > 0:
        stats["plugins"] = plugin_count
    
    total = sum(stats.values())
    logger.info("all_tools_registered", stats=stats, total=total)
    
    return total


###
# [Hello Handshake]
###
def _register_hello_tool(mcp_instance: FastMCP) -> None:
    """
    Phase 4 T4.3 — 註冊 Hello Handshake 工具。

    MCP 連接時客戶端可調用此工具取得 Server 完整能力 profile。
    """
    import json

    @mcp_instance.tool()
    async def hello() -> str:
        """Server 自我介紹 — 回傳完整能力 profile。

        MCP 連接後第一個調用的工具，提供 Server 名稱、版本、
        可用 Agent、Policy、Workflow、Primary Tools 和功能標記。
        """
        from src.tools import get_tool_tier_summary, ToolTier

        profile = {
            "name": "Agent Runtime MCP",
            "version": __version__,
            "runtime_version": "4.0",
            "capabilities": {
                "coaching_mode": True,
                "hot_reload": True,
                "audit_trail": True,
                "trc_vm_framework": True,
                "semantic_routing": True,
                "tiered_delivery": True,
            },
        }

        # Agent / Policy / Workflow 清單（從 runtime 載入）
        try:
            from src.runtime.parser import MarkdownBehaviorParser
            parser = MarkdownBehaviorParser()
            manifest = parser.scan_all()
            profile["agents"] = [
                {"name": a.name, "display_name": a.display_name or a.name}
                for a in manifest.agents.values()
            ]
            profile["policies"] = [
                {"name": p.name, "scope": p.scope}
                for p in manifest.policies.values()
            ]
            profile["workflows"] = [
                {"name": w.name, "steps": len(w.steps)}
                for w in manifest.workflows.values()
            ]
        except Exception:
            profile["agents"] = []
            profile["policies"] = []
            profile["workflows"] = []

        # 工具層級摘要
        try:
            tier_summary = get_tool_tier_summary()
            profile["tools"] = tier_summary
        except Exception:
            profile["tools"] = {}

        return json.dumps(
            {"status": "success", "action": "hello", "data": profile},
            ensure_ascii=False,
            indent=2,
            default=str,
        )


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

    # Phase 6: Zero-Config 自動引導
    try:
        from src.bootstrap import RuntimeInitializer
        boot_report = RuntimeInitializer().boot()
        if boot_report.healthy:
            logger.info(
                "bootstrap_complete",
                boot_time_ms=boot_report.boot_time_ms,
                checks_passed=boot_report.passed_checks,
                actions=len(boot_report.actions),
            )
        else:
            logger.warning(
                "bootstrap_degraded",
                errors=boot_report.errors,
                warnings=boot_report.warnings,
            )
    except Exception as e:
        logger.warning("bootstrap_skipped", error=str(e))

    tool_count = register_all_tools()

    # Phase 4: Hello Handshake — 註冊 Server Profile 工具
    _register_hello_tool(mcp)

    logger.info("server_ready", tools_registered=tool_count + 1)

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
        ("數據庫 (Database)", config.features.database, 1),
        ("瀏覽器 (Browser)", config.features.browser, 1),
        ("專案管理 (Project)", config.features.infrastructure, 1),
        ("日誌 (Log)", config.features.debugging, 1),
        ("品質 (Quality)", config.features.quality, 1),
        ("Git", config.features.git, 1),
        ("搜尋 (Search)", config.features.search, 1),
        ("智慧循環 (Smart Cycle)", config.features.iteration, 1),
        ("記憶 (Memory)", config.features.memory, 1),
        ("版本 (Version)", config.features.version_control, 1),
        ("診斷 (Inspector)", config.features.inspector, 1),
        ("認知 (Cognitive)", config.features.sequential_thinking, 1),
        ("優化 (Optimization)", True, 5),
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
    console.print("\n[bold]安全性狀態:[/bold]")
    console.print(f"  權限等級: {ctx.permission_level.name}")
    console.print(f"  已認證: {'✓' if ctx.is_authenticated else '✗'}")
    console.print(f"  專案範圍: {ctx.allowed_projects or '無限制'}")
    
    console.print("\n[bold green]✓ 測試完成[/bold green]")
    console.print(f"  共 {total_tools} 個工具已就緒")
    console.print("\n使用 [cyan]python -m src.server --stdio[/cyan] 啟動伺服器")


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
