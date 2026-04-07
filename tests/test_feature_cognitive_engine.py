# Verify Feature_CognitiveEngine (Migration 20260111)
###
# [Imports]
###
import sys
import asyncio
import json
from pathlib import Path
from dataclasses import asdict


###
# [Module Constants]
###
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.append(str(PROJECT_ROOT))

from src.core.session import SessionManager
from src.cognitive.repository import get_repository
from src.tools.composite.sequential_thinking import register_sequential_thinking_tool

# Mock MCP Server to capture tool logic
class MockMcpServer:
    def __init__(self):
        self.tools = {}
    
    def tool(self):
        def decorator(func):
            self.tools[func.__name__] = func
            return func
        return decorator

async def test_cognitive_engine_vnext():
    print("=== Testing Cognitive Engine vNext (Phase 3.3) ===")
    
    # 1. Setup Session
    print("\n[Step 1] Setup Session")
    session = SessionManager.create(request_id="req-cog-1")
    token = SessionManager.set_context(session)
    print(f"✓ Session created: {session.session_id}")

    # 2. Register Tool
    server = MockMcpServer()
    register_sequential_thinking_tool(server)
    tool_func = server.tools["sequential_thinking"]
    print("✓ Tool registered.")

    # 3. Execute Tool (Thinking Step)
    print("\n[Step 2] Execute sequential_thinking")
    thought_content = "Optimizing the database schema for performance."
    strategy = {"intent": "Research database indexing", "target_tool": "search_tool", "reasoning": "Need index info"}
    
    result_json = await tool_func(
        thought=thought_content,
        next_step_tool_strategy=strategy,
        thought_number=1,
        total_thoughts=5
    )
    
    result = json.loads(result_json)
    if result["status"] == "success":
        data = result["data"]
        print("✓ Tool execution successful.")
        print(f"  Step ID: {data['thought_recorded'].get('step_id')}")
        print(f"  Hints: {data['tool_hints']}")
    else:
        print(f"✗ Tool execution failed: {result}")
        return

    # 4. Verify Persistence (Event Sourcing)
    print("\n[Step 3] Verify SQLite Persistence")
    repo = await get_repository()
    
    # We need to query cognitive_traces manually or via helper
    rows = await repo.db.execute_query(
        "SELECT * FROM cognitive_traces WHERE session_id = :sid",
        {"sid": session.session_id}
    )
    
    traces = rows["results"]
    if len(traces) == 1:
        t = traces[0]
        if t["thought_content"] == thought_content:
            print("✓ Trace persisted correctly.")
            # Verify JSON strategy
            saved_strat = json.loads(t["tool_strategy"])
            if saved_strat["intent"] == strategy["intent"]:
                print("✓ Strategy JSON preserved.")
            else:
                print(f"✗ Strategy mismatch: {saved_strat}")
        else:
            print(f"✗ Content mismatch: {t['thought_content']}")
    else:
        print(f"✗ Expected 1 trace, found {len(traces)}")

    # 5. Cleanup
    SessionManager.reset_context(token)

if __name__ == "__main__":
    asyncio.run(test_cognitive_engine_vnext())
