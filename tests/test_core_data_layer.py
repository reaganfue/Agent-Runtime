# Verify Core_DataLayer (Migration 20260111)
###
# [Imports]
###
import sys
import asyncio
import json
from pathlib import Path


###
# [Module Constants]
###
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.append(str(PROJECT_ROOT))

from src.cognitive.repository import get_repository
from src.core.session import SessionManager
from src.tools.database import get_db_manager

async def test_unified_data_layer():
    print("=== Testing Unified Data Layer (Phase 3.2) ===")
    
    # 1. Initialize Repository & Schema
    print("\n[Step 1] Initialize Repository")
    try:
        repo = await get_repository()
        print("✓ Repository initialized.")
    except Exception as e:
        print(f"✗ Repository initialization failed: {e}")
        return

    # 2. Verify Schema Creation
    print("\n[Step 2] Verify Schema")
    db = await get_db_manager()
    schema = await db.get_schema()
    table_names = [t["table_name"] for t in schema]
    
    required_tables = ["debug_events", "cognitive_traces"]
    missing = [t for t in required_tables if t not in table_names]
    
    if not missing:
        print(f"✓ All tables present: {required_tables}")
    else:
        print(f"✗ Missing tables: {missing}")

    # 3. Test Debug Event Persistence
    print("\n[Step 3] Persist Debug Event")
    session_id = "test-session-db-1"
    req_id = "req-db-1"
    
    event_id = await repo.add_debug_event(
        session_id=session_id,
        request_id=req_id,
        level="INFO",
        message="Persistence Test Message",
        context={"foo": "bar"}
    )
    print(f"✓ Event inserted with ID: {event_id}")
    
    # 4. Verify Retrieval
    print("\n[Step 4] Retrieve Debug Event")
    events = await repo.get_debug_events(session_id=session_id)
    
    if len(events) == 1:
        e = events[0]
        if e["message"] == "Persistence Test Message" and e["context"].get("foo") == "bar":
            print("✓ Event retrieved correctly with context.")
        else:
            print(f"✗ Event content mismatch: {e}")
    else:
        print(f"✗ Expected 1 event, got {len(events)}")

if __name__ == "__main__":
    asyncio.run(test_unified_data_layer())
