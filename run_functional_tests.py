
import asyncio
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

# Add project root to path
PROJECT_ROOT = Path(__file__).parent
sys.path.append(str(PROJECT_ROOT))

# Import Managers
from src.tools.database import get_db_manager
from src.tools.browser import get_controller, get_page_manager
from src.tools.debugging import get_manager as get_debug_manager
from src.tools.infrastructure import get_manager as get_infra_manager

# Test Result Structure
TEST_RESULTS = []

async def run_test(name: str, test_func: Callable, *args, **kwargs):
    """Run a test case and record result."""
    start_time = datetime.now()
    try:
        print(f"Running test: {name}...", end="", flush=True)
        # Handle both async and sync functions
        if asyncio.iscoroutinefunction(test_func):
            result = await test_func(*args, **kwargs)
        else:
            result = test_func(*args, **kwargs)
            
        duration = (datetime.now() - start_time).total_seconds()
        print(f" PASSED ({duration:.2f}s)")
        TEST_RESULTS.append({
            "name": name,
            "status": "PASS",
            "duration": duration,
            "error": None
        })
        return result
    except Exception as e:
        duration = (datetime.now() - start_time).total_seconds()
        print(f" FAILED ({duration:.2f}s)\n  Error: {e}")
        TEST_RESULTS.append({
            "name": name,
            "status": "FAIL",
            "duration": duration,
            "error": str(e)
        })
        return None

async def test_database_tools():
    """Test 5 Database Tools."""
    print("\n=== Testing Database Tools ===")
    db = await get_db_manager()
    
    # 1. execute_sql_write (Create Table)
    await run_test(
        "create_table",
        db.execute_write,
        "CREATE TABLE IF NOT EXISTS test_users (id INTEGER PRIMARY KEY, name TEXT)"
    )
    
    # 2. execute_sql_write (Insert)
    # Fix: Use dict for named parameters as required by SQLQueryInput validation
    await run_test(
        "execute_sql_write (INSERT)",
        db.execute_write,
        "INSERT INTO test_users (name) VALUES (:name)",
        {"name": "Test User"}
    )
    
    # 3. execute_sql (Select)
    await run_test(
        "execute_sql (SELECT)",
        db.execute_query,
        "SELECT * FROM test_users"
    )
    
    # 4. get_database_schema
    schema = await run_test(
        "get_database_schema",
        db.get_schema
    )
    
    # 5. generate_types (Sync)
    if schema:
        # Note: generate_typescript_types is synchronous
        await run_test(
            "generate_types",
            db.generate_typescript_types,
            schema
        )

async def test_browser_tools():
    """Test 16 Browser Tools."""
    print("\n=== Testing Browser Tools ===")
    controller = get_controller()
    pm = await get_page_manager()
    
    # Setup - Navigate to a test page
    test_url = "https://example.com"
    
    # 1. navigate_page
    await run_test("navigate_page", controller.navigate, test_url)
    
    # 2. get_dom_tree
    await run_test("get_dom_tree", controller.get_dom_tree)
    
    # 3. take_screenshot
    await run_test("take_screenshot", controller.take_screenshot)
    
    # 4. get_console_logs
    await run_test("get_console_logs", controller.get_console_logs)
    
    # 5. monitor_network
    await run_test("monitor_network", controller.monitor_network)
    
    # 6. performance_audit
    await run_test("performance_audit", controller.performance_audit)
    
    # 7. click (Simulated)
    # Note: On example.com there isn't much to click, but we catch errors if selector invalid
    # We use a tolerant selector or expect a timeout/error if strict, but let's try 'h1' which exists
    await run_test("click", controller.click, "h1")
    
    # 8. fill_form (Simulated)
    try:
        await run_test("fill_form", controller.fill_form, "body", "test")
    except:
        pass

    # 9. press_key
    await run_test("press_key", controller.press_key, "Enter")
    
    # 10. hover
    page = pm.current_page
    if page:
         await run_test("hover", page.hover, "h1")
    
    # 11-12. drag/upload skipped in mock run
    
    # Page Management
    # 13. new_page
    await run_test("new_page", pm.new_page, "about:blank")
    
    # 14. list_pages
    await run_test("list_pages", pm.list_pages)
    
    # 15. select_page
    await run_test("select_page", pm.select_page, 0)
    
    # 16. close_page
    await run_test("close_page", pm.close_page, 1)

async def test_debugging_tools():
    """Test 4 Debugging Tools."""
    print("\n=== Testing Debugging Tools ===")
    manager = get_debug_manager()
    
    # 1. add_log (Sync)
    await run_test("add_log", manager.add_log, "INFO", "Test log message")
    
    # 2. get_logs (Sync)
    await run_test("get_logs", manager.get_logs)
    
    # 3. analyze_error (Sync)
    error_text = "ModuleNotFoundError: No module named 'foo'"
    await run_test("analyze_error", manager.analyze_error, error_text)
    
    # 4. read_log_file (Sync, Mock file)
    log_dir = PROJECT_ROOT / "logs"
    if log_dir.exists() and any(log_dir.iterdir()):
        f = next(log_dir.iterdir())
        if f.is_file():
            await run_test("read_log_file", manager.read_log_file, f.name)
    else:
         print("Skipping read_log_file (no logs found)")

async def test_infrastructure_tools():
    """Test 5 Infrastructure Tools."""
    print("\n=== Testing Infrastructure Tools ===")
    manager = get_infra_manager()
    
    # 1. get_project_config (Sync)
    await run_test("get_project_config", manager.get_project_config)
    
    # 2. get_environment_info (Sync)
    await run_test("get_environment_info", manager.get_environment_info)
    
    # 3. list_project_files (Sync)
    await run_test("list_project_files", manager.list_project_files)

    # 4. write_env_file (Sync)
    await run_test("write_env_file", manager.write_env_file, {"TEST_VAR": "true"}, ".env.test")
    
    # 5. read_env_file (Sync)
    await run_test("read_env_file", manager.read_env_file, ".env.test")
    
    if (PROJECT_ROOT / ".env.test").exists():
        (PROJECT_ROOT / ".env.test").unlink()

def generate_report():
    """Generate Markdown Report."""
    passed = len([r for r in TEST_RESULTS if r["status"] == "PASS"])
    failed = len([r for r in TEST_RESULTS if r["status"] == "FAIL"])
    total = len(TEST_RESULTS)
    
    report = f"""# MCP 功能驗證測試報告

**測試時間**: {datetime.now().isoformat()}
**測試總數**: {total}
**通過**: {passed}
**失敗**: {failed}

## 測試詳情

| 功能名稱 | 狀態 | 耗時 (s) | 錯誤訊息 |
| :--- | :---: | :---: | :--- |
"""
    
    for r in TEST_RESULTS:
        status_icon = "✅" if r["status"] == "PASS" else "❌"
        error_msg = str(r["error"]).replace("\n", " ") if r["error"] else "-"
        report += f"| {r['name']} | {status_icon} | {r['duration']:.2f} | {error_msg} |\n"
    
    report_path = PROJECT_ROOT / "test_report.md"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report)
    
    print(f"\nReport generated at: {report_path}")

async def main():
    print("Starting MCP Functional Tests...")
    
    try:
        await test_database_tools()
        await test_debugging_tools()
        await test_infrastructure_tools()
        await test_browser_tools() # Last because it's heaviest
    except Exception as e:
        print(f"Global Error: {e}")
    finally:
        generate_report()
        # Cleanup
        try:
            from src.tools.browser import cleanup_browser, get_page_manager
            pm = await get_page_manager()
            await pm.cleanup()
            await cleanup_browser()
            
            from src.tools.database import get_db_manager
            db = await get_db_manager()
            await db.disconnect()
        except:
            pass

if __name__ == "__main__":
    asyncio.run(main())
