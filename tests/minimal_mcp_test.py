"""最小化 MCP 連線測試。"""
import asyncio
import sys
from pathlib import Path
from contextlib import AsyncExitStack

sys.path.insert(0, str(Path(__file__).parent.parent))

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def test():
    es = AsyncExitStack()
    try:
        t = await es.enter_async_context(stdio_client(StdioServerParameters(
            command=sys.executable,
            args=['-m', 'src.server', '--stdio'],
            cwd=str(Path(__file__).parent.parent)
        )))
        s = await es.enter_async_context(ClientSession(t[0], t[1]))
        await s.initialize()
        r = await s.list_tools()
        # 寫入結果到檔案避免 stdout 混亂
        with open('mcp_verify_result.txt', 'w') as f:
            f.write(f"SUCCESS\n")
            f.write(f"TOOLS_COUNT: {len(r.tools)}\n")
            for tool in r.tools:
                f.write(f"TOOL: {tool.name}\n")
    finally:
        await es.aclose()

if __name__ == "__main__":
    asyncio.run(test())
