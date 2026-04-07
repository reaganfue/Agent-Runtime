
###
# [Imports]
###
import sys
import asyncio
from pathlib import Path
from mcp.server.fastmcp import FastMCP

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.server import register_all_tools
from src.config import get_config

async def verify_plugins():
    print("Verifying Plugin System...")
    
    # 1. Initialize Server (Mock)
    config = get_config()
    # Force mock mcp to allow registration
    # In real server.py we use a global mcp, here we might need to patch or reuse
    from src.server import mcp
    
    # 2. Register Tools (includes Plugins)
    count = register_all_tools()
    print(f"Total tools registered: {count}")
    
    # 3. Check for Plugin Tool
    found = False
    for tool in mcp._tool_manager.list_tools():
        if tool.name == "plugin_hello":
            found = True
            print(f"FOUND Plugin Tool: {tool.name}")
            # Call it
            res = await mcp.call_tool("plugin_hello", {"name": "Tester"})
            print(f"Result: {res}")
            assert "Hello from plugin, Tester!" in str(res)
            break
            
    if found:
        print("SUCCESS: Plugin loaded and executed.")
    else:
        print("FAILURE: Plugin tool not found.")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(verify_plugins())
