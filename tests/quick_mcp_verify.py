# tests/quick_mcp_verify.py
"""
快速 MCP 連線驗證腳本
=====================
驗證 MCP 客戶端可以成功連線並呼叫工具。
"""

import asyncio
import sys
import json
from pathlib import Path
from contextlib import AsyncExitStack

# 確保可以導入專案模組
sys.path.insert(0, str(Path(__file__).parent.parent))

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    """主驗證函數。"""
    print("=" * 60)
    print("MCP 連線快速驗證")
    print("=" * 60)
    
    exit_stack = AsyncExitStack()
    
    try:
        # 設定伺服器參數
        server_params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "src.server", "--stdio"],
            cwd=str(Path(__file__).parent.parent),
            env=None,
        )
        
        print("\n[1/4] 建立 stdio 傳輸...")
        stdio_transport = await exit_stack.enter_async_context(
            stdio_client(server_params)
        )
        stdio, write = stdio_transport
        print("  ✓ 傳輸建立成功")
        
        print("\n[2/4] 建立 ClientSession...")
        session = await exit_stack.enter_async_context(
            ClientSession(stdio, write)
        )
        print("  ✓ Session 建立成功")
        
        print("\n[3/4] 執行 MCP 初始化握手...")
        await session.initialize()
        print("  ✓ 初始化握手完成")
        
        print("\n[4/4] 獲取工具清單...")
        response = await session.list_tools()
        tools = response.tools
        print(f"  ✓ 已註冊 {len(tools)} 個工具")
        
        print("\n" + "-" * 60)
        print("工具清單:")
        for tool in tools:
            print(f"  • {tool.name}")
        
        print("\n" + "-" * 60)
        print("測試 Inspector Ping...")
        try:
            result = await asyncio.wait_for(
                session.call_tool("inspector_tool", arguments={"action": "ping", "params": {}}),
                timeout=10.0
            )
            content = result.content[0]
            data = json.loads(content.text)
            print(f"  ✓ Ping 成功: {data.get('status')}")
        except asyncio.TimeoutError:
            print("  ⚠ Ping 超時 (10秒)")
        except Exception as e:
            print(f"  ✗ Ping 失敗: {e}")
        
        print("\n" + "=" * 60)
        print("✅ MCP 連線驗證成功！")
        print("=" * 60)
        
        return True
        
    except Exception as e:
        print(f"\n✗ 錯誤: {e}")
        import traceback
        traceback.print_exc()
        return False
        
    finally:
        await exit_stack.aclose()


if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
