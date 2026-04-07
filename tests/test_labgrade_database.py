# Verify LabGrade_Database (Migration 20260111)
###
# [Imports]
###
import asyncio
import sys
from pathlib import Path
import json

# Add project root to path

###
# [Module Constants]
###
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.append(str(PROJECT_ROOT))

# Mock configuration for testing without full server
from src.config import get_config

async def test_lab_grade_features():
    from src.tools.database import get_db_manager
    from src.tools.database_inspector import SafeQueryAnalyzer
    
    print("=== Testing SafeQueryAnalyzer ===")
    risk1 = SafeQueryAnalyzer.analyze_risk("SELECT * FROM users")
    print(f"SELECT risk: {risk1['risk_level']} (Expected: LOW)")
    
    risk2 = SafeQueryAnalyzer.analyze_risk("DELETE FROM users WHERE id = 1")
    print(f"DELETE WHERE risk: {risk2['risk_level']} (Expected: HIGH)")
    
    risk3 = SafeQueryAnalyzer.analyze_risk("DROP TABLE important_data")
    print(f"DROP risk: {risk3['risk_level']} (Expected: CRITICAL)")
    
    print("\n=== Testing DatabaseManager Enhancements ===")
    db = await get_db_manager()
    
    # 1. Setup Data
    print("Creating test table...")
    await db.execute_write("CREATE TABLE IF NOT EXISTS test_lab (id INTEGER PRIMARY KEY, name TEXT)")
    await db.execute_write("DELETE FROM test_lab", confirm_destructive=True)
    await db.execute_write("INSERT INTO test_lab (name) VALUES ('Experiment 1')")
    
    # 2. Test Dry Run
    print("\nTesting Dry Run (Should return success but NOT persist)...")
    try:
        res = await db.execute_write(
            "INSERT INTO test_lab (name) VALUES ('Ghost Data')", 
            dry_run=True
        )
        print(f"Dry Run Result: {res['metadata']['mode']} (Expected: dry_run)")
        
        # Verify persistence
        rows = await db.execute_query("SELECT * FROM test_lab")
        count = len(rows['results'])
        print(f"Row count after dry run: {count} (Expected: 1)")
        if count == 1:
            print("✓ Dry Run passed: Data rolled back.")
        else:
            print("✗ Dry Run failed: Data persisted.")
            
    except Exception as e:
        print(f"✗ Dry Run Exception: {e}")

    # 3. Test Safety Guard
    print("\nTesting Safety Guard (Should block DELETE)...")
    try:
        await db.execute_write("DELETE FROM test_lab", confirm_destructive=False)
        print("✗ Safety Guard failed: Operation allowed.")
    except PermissionError as e:
        print(f"✓ Safety Guard passed: {str(e)[:50]}...")
        
    # 4. Test Explain Plan
    print("\nTesting EXPLAIN QUERY PLAN...")
    res = await db.execute_query("SELECT * FROM test_lab WHERE id = 1", explain=True)
    if res.get('plan'):
        print(f"✓ Explain Plan received: {res['plan'][0]['detail']}")
    else:
        print("✗ Explain Plan missing.")
        
    # 5. Test Visualization
    print("\nTesting Schema Visualization...")
    viz = db.get_visualization(await db.get_schema(), format="mermaid")
    if "erDiagram" in viz and "test_lab" in viz:
        print("✓ Mermaid conversion passed.")
        print(viz[:50] + "...")
    else:
        print("✗ Mermaid conversion failed.")

if __name__ == "__main__":
    try:
        asyncio.run(test_lab_grade_features())
    except Exception as e:
        print(f"Fatal Error: {e}") 
