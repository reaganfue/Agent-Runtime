# Verify Integration_General (Migration 20260111)

###
# [Imports]
###
import asyncio
import json
import logging
import sys
from typing import Any, List, Set

# Setup path
sys.path.append(".")

from src.server import mcp
from src.config import get_config
from src.tools import register_all_tools

# Logger setup
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("IntegrationTest")


###
# [Module Constants]
###
EXPECTED_TOOLS = {
    # database
    "execute_sql", "execute_sql_write", "get_database_schema", "generate_types", "create_table",
    # browser
    "navigate_page", "click", "fill_form", "hover", "take_screenshot",
    "get_dom_tree", "get_console_logs", "performance_audit", "monitor_network",
    "close_page", "select_page", "new_page", "list_pages",
    "upload_file", "drag", "press_key", 
    # infrastructure
    "get_environment_info", "get_project_config", "list_project_files", "read_env_file", "write_env_file",
    # debugging
    "get_logs", "read_log_file", "analyze_error", "get_coding_standard", "validate_code_style",
    # quality
    "run_tests", "analyze_dependencies", "profile_execution", "get_commit_history",
    # git
    "commit_changes", "view_diff", "switch_branch", "get_commit_history",
    # search
    "search_in_files", "replace_in_files",
    # smart_cycle
    "manage_mission", "execute_cycle", "query_mission", "execute_mega_cycle",
    # memory
    "read_memory", "write_memory", "search_memory",
    # logger (agent-runtime-mcp)
    "add_log"
}

async def run_integration_test():
    logger.info("Starting Tool Discovery & Integration Test...")
    
    # 1. Initialize Server & Register Tools
    config = get_config()
    logger.info(f"Loaded Configuration: Features={config.features}")
    
    # Mock MCP server object that captures tool registrations
    registered_tools = {}
    
    class MockMCP:
        def tool(self, name=None):
            def decorator(func):
                tool_name = name or func.__name__
                registered_tools[tool_name] = func
                return func
            return decorator
            
    mock_mcp = MockMCP()
    
    # Register All tools
    # Note: src.server.register_all_tools uses the global 'mcp' object. 
    # We should use src.tools.register_all_tools which accepts an mcp instance.
    
    stats = register_all_tools(mock_mcp, config)
    logger.info(f"Registration Stats: {stats}")
    
    # 2. Verify Presence
    found_tools = set(registered_tools.keys())
    missing_tools = []
    
    for expected in EXPECTED_TOOLS:
        if expected not in found_tools:
            # Try fuzzy match or check if name differs
            missing_tools.append(expected)
            
    # 3. Report
    logger.info("="*30)
    logger.info(f"Total Tools Found: {len(found_tools)}")
    logger.info(f"Total Expected: {len(EXPECTED_TOOLS)}")
    
    if missing_tools:
        logger.error(f"MISSING TOOLS ({len(missing_tools)}):")
        for t in sorted(missing_tools):
            logger.error(f" - {t}")
    else:
        logger.info("SUCCESS: All expected tools are registered.")

    # 4. Save Report
    report = {
        "timestamp": "now",
        "found_count": len(found_tools),
        "missing_count": len(missing_tools),
        "found_tools": sorted(list(found_tools)),
        "missing_tools": sorted(missing_tools)
    }
    
    with open("data/tool_integration_report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

if __name__ == "__main__":
    asyncio.run(run_integration_test())
