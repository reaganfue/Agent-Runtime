# Verify Core_SessionIsolation (Migration 20260111)
###
# [Imports]
###
import sys
import asyncio
from pathlib import Path

# Add project root to path

###
# [Module Constants]
###
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.append(str(PROJECT_ROOT))

from src.core.session import SessionManager, Session
from src.tools.debugging import get_manager

async def test_session_isolation():
    print("=== Testing Session Isolation (L5) ===")
    
    # 1. Test Global Fallback
    print("\n[Case 1] Global Fallback")
    try:
        mgr_fallback = get_manager()
        await mgr_fallback.add_log("INFO", "Fallback Log")
        logs = await mgr_fallback.get_logs()
        if len(logs) > 0 and logs[-1]["message"] == "Fallback Log":
            print("✓ Global fallback works.")
        else:
            print("✗ Global fallback failed.")
    except Exception as e:
        print(f"✗ Global fallback error: {e}")
        import traceback
        traceback.print_exc()

    # 2. Test Session A
    print("\n[Case 2] Session A Isolation")
    session_a = SessionManager.create(request_id="req-A")
    token_a = SessionManager.set_context(session_a)
    
    mgr_a = get_manager()
    await mgr_a.add_log("INFO", "Log from A")
    
    logs_a = await mgr_a.get_logs()
    if len(logs_a) == 1 and logs_a[0]["message"] == "Log from A":
        print("✓ Session A logging active.")
    else:
        print(f"✗ Session A logging mismatch: {len(logs_a)} logs.")
        
    SessionManager.reset_context(token_a)
    
    # 3. Test Session B (Should be empty)
    print("\n[Case 3] Session B Isolation")
    session_b = SessionManager.create(request_id="req-B")
    token_b = SessionManager.set_context(session_b)
    
    mgr_b = get_manager()
    logs_b_initial = await mgr_b.get_logs()
    
    if len(logs_b_initial) == 0:
        print("✓ Session B starts empty (Isolated from A and Fallback).")
    else:
        print(f"✗ Session B leaked logs: {logs_b_initial}")
        
    await mgr_b.add_log("INFO", "Log from B")
    logs_b_final = await mgr_b.get_logs()
    
    if len(logs_b_final) == 1 and logs_b_final[0]["message"] == "Log from B":
        print("✓ Session B logging independent.")
    else:
        print("✗ Session B logging failed.")

    SessionManager.reset_context(token_b)

    # 4. Verify Fallback Persistence (or not)
    # Note: Fallback session persists because it is global
    print("\n[Case 4] Fallback Persistence Check")
    mgr_fallback_2 = get_manager()
    logs_f2 = await mgr_fallback_2.get_logs()
    if any(l["message"] == "Fallback Log" for l in logs_f2):
        print("✓ Fallback session persisted.")
    else:
        print("✗ Fallback session lost data.")
        
    # Verify A didn't leak to Fallback
    if any(l["message"] == "Log from A" for l in logs_f2):
        print("✗ Leak Detected: Session A logs found in Global Fallback.")
    else:
        print("✓ No Leak from A to Global.")

if __name__ == "__main__":
    asyncio.run(test_session_isolation())
