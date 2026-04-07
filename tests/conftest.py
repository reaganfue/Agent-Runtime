# tests/conftest.py
"""
MCP 測試夾具 (Pytest Fixtures)
==============================
提供可重用的 MCP 客戶端連線夾具，用於端對端測試。

使用 MCP Python SDK 的 ClientSession 進行正確的協議初始化。
"""

###
# [Imports]
###
import pytest
import sys
import asyncio
import signal
import subprocess
from pathlib import Path

# 確保可以導入專案模組
sys.path.insert(0, str(Path(__file__).parent.parent))

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


###
# [Constants]
###
# 伺服器腳本路徑
SERVER_MODULE = "src.server"
PROJECT_ROOT = Path(__file__).parent.parent

# E2E 測試超時 (秒)
E2E_TIMEOUT = 20


###
# [Fixtures]
###
@pytest.fixture(scope="session")
async def mcp_client():
    """
    建立並初始化 MCP 客戶端連線。

    Yields:
        tuple: (session, tools_list)
            - session: 已初始化的 ClientSession
            - tools_list: 可用工具清單
    """
    # 設定伺服器參數
    server_params = StdioServerParameters(
        command=sys.executable,
        args=["-m", SERVER_MODULE, "--stdio"],
        cwd=str(PROJECT_ROOT),
        env=None,
    )

    # 使用 async with 管理 stdio client 生命週期
    async with stdio_client(server_params) as (stdio, write):
        async with ClientSession(stdio, write) as session:
            # 執行 MCP 初始化握手 (帶超時保護)
            await asyncio.wait_for(session.initialize(), timeout=E2E_TIMEOUT)

            # 獲取可用工具清單
            response = await asyncio.wait_for(session.list_tools(), timeout=E2E_TIMEOUT)
            tools = response.tools

            yield session, tools


@pytest.fixture(scope="session")
async def mcp_session(mcp_client):
    """
    提供已初始化的 MCP ClientSession。

    Returns:
        ClientSession: 已完成初始化握手的客戶端會話
    """
    session, _ = mcp_client
    return session


@pytest.fixture(scope="session")
async def mcp_tools(mcp_client):
    """
    提供 MCP 伺服器的工具清單。

    Returns:
        list: 可用工具物件清單
    """
    _, tools = mcp_client
    return tools


@pytest.fixture
def tool_names(mcp_tools):
    """
    提供工具名稱清單 (sync fixture)。

    Returns:
        list[str]: 工具名稱清單
    """
    return [tool.name for tool in mcp_tools]
