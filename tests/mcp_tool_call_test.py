"""MCP 工具呼叫測試。"""
import asyncio
import sys
import json
from pathlib import Path
from contextlib import AsyncExitStack

sys.path.insert(0, str(Path(__file__).parent.parent))

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def test():
    es = AsyncExitStack()
    results = []
    
    try:
        t = await es.enter_async_context(stdio_client(StdioServerParameters(
            command=sys.executable,
            args=['-m', 'src.server', '--stdio'],
            cwd=str(Path(__file__).parent.parent)
        )))
        s = await es.enter_async_context(ClientSession(t[0], t[1]))
        await s.initialize()
        
        results.append("MCP_INIT: SUCCESS")
        
        # 測試 inspector_tool ping
        try:
            r = await asyncio.wait_for(
                s.call_tool("inspector_tool", arguments={"action": "ping", "params": {}}),
                timeout=15.0
            )
            data = json.loads(r.content[0].text)
            results.append(f"INSPECTOR_PING: {data.get('status', 'unknown')}")
        except Exception as e:
            results.append(f"INSPECTOR_PING: FAILED - {e}")
        
        # 測試 project_tool config
        try:
            r = await asyncio.wait_for(
                s.call_tool("project_tool", arguments={"action": "config", "params": {}}),
                timeout=15.0
            )
            data = json.loads(r.content[0].text)
            results.append(f"PROJECT_CONFIG: {data.get('status', 'unknown')}")
        except Exception as e:
            results.append(f"PROJECT_CONFIG: FAILED - {e}")
        
        # 測試 database_tool schema
        try:
            r = await asyncio.wait_for(
                s.call_tool("database_tool", arguments={"action": "schema", "params": {"format": "json"}}),
                timeout=15.0
            )
            data = json.loads(r.content[0].text)
            results.append(f"DATABASE_SCHEMA: {data.get('status', 'unknown')}")
        except Exception as e:
            results.append(f"DATABASE_SCHEMA: FAILED - {e}")
        
    finally:
        await es.aclose()
    
    # 寫入結果
    with open('mcp_tool_call_result.txt', 'w', encoding='utf-8') as f:
        for r in results:
            f.write(f"{r}\n")

if __name__ == "__main__":
    asyncio.run(test())
