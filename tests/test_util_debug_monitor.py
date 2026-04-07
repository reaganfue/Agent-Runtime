###
# [Imports]
###
import sys
import time
from pathlib import Path

# Add project root to path

###
# [Module Constants]
###
PROJECT_ROOT = Path(__file__).parent.absolute()
sys.path.insert(0, str(PROJECT_ROOT))

from src.connection import get_tracker, CONNECTION_LOG_DIR
from src.storage import get_app_root, get_log_dir

def debug_monitor():
    print(f"Project Root (Local): {PROJECT_ROOT}")
    print(f"App Root (SSOT): {get_app_root()}")
    print(f"Log Dir (Global): {get_log_dir('connections')}")
    print(f"Log Dir (Module): {CONNECTION_LOG_DIR}")
    
    # Verify consistency
    if get_log_dir('connections') != CONNECTION_LOG_DIR:
        print("❌ Path Mismatch! Storage module and Connection module disagree.")
    else:
        print("✅ Path Consistency Verified.")

    # 1. Initialize Tracker
    tracker = get_tracker()
    print("Tracker initialized")
    
    # 2. Register Connection
    conn = tracker.register_connection(client_name="DebugScript", protocol="debug")
    print(f"Connection Registered: {conn.connection_id}")
    
    # 3. Simulate Activity
    print("Simulating activity...")
    tracker.update_activity()
    tracker.update_activity()
    tracker.update_activity()
    
    # 4. Check File
    monitor_file = CONNECTION_LOG_DIR / "monitor.json"
    print(f"Checking file: {monitor_file}")
    
    if monitor_file.exists():
        print("✅ monitor.json exists")
        with open(monitor_file, "r", encoding="utf-8") as f:
            print("--- File Content ---")
            print(f.read())
            print("--------------------")
    else:
        print("❌ monitor.json does NOT exist")
        
    # Check connections.jsonl
    log_file = CONNECTION_LOG_DIR / "connections.jsonl"
    if log_file.exists():
        print("✅ connections.jsonl exists")
    else:
        print("❌ connections.jsonl does NOT exist")

if __name__ == "__main__":
    debug_monitor()
