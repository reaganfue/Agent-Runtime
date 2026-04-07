
###
# [Imports]
###
import sys
import os
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from mcp.server.fastmcp import FastMCP
from src.config import get_config
from src.tools import register_all_tools

def test_integration():
    print("Starting Integration Verification...")
    
    # 1. Setup
    config = get_config()
    mcp = FastMCP("IntegrationTest")
    
    # 2. Register Tools
    print("Calling register_all_tools...")
    try:
        stats = register_all_tools(mcp, config)
    except Exception as e:
        print(f"FAILURE: register_all_tools raised exception: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
        
    # 3. Verify Stats
    print(f"Registration Stats: {stats}")
    
    expected_keys = {
        "database", "browser", "infrastructure", "debugging", "quality",
        "git", "search", "iteration", "memory", "version_control", 
        "inspector", "sequential_thinking"
    }
    
    # Note: 'infrastructure' maps to 'project' tool
    #       'debugging' maps to 'log' tool
    #       'iteration' maps to 'smart_cycle' tool
    
    missing = expected_keys - set(stats.keys())
    if missing:
        # Check if they are enabled in config
        real_missing = []
        for key in missing:
            if getattr(config.features, key, False):
                real_missing.append(key)
        
        if real_missing:
            print(f"FAILURE: Missing registered features: {real_missing}")
            sys.exit(1)
            
    # Verify counts (should be 1 for most composite tools)
    total = sum(stats.values())
    print(f"Total tools registered: {total}")
    
    if total < 10:
        print("WARNING: Total tool count seems low. Expected ~12.")
        
    print("SUCCESS: Tool registration integration passed.")

if __name__ == "__main__":
    test_integration()
