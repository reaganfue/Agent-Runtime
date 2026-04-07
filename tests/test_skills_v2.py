
import sys
import os
import json
from pathlib import Path

# Add project root to path
project_root = Path(os.getcwd())
sys.path.append(str(project_root))

from src.skills.loader import SkillLoader
from src.tools.skills import verify_skill_used_impl as verify_skill_used, load_skill_impl as load_skill

def test_governance_loop():
    print("=== Testing Skills v2.0 Governance ===")
    
    # 1. Load Optimization Skill (Card Mode)
    print("\n[Step 1] Loading Skill (Card Mode)...")
    # Simulate tool call (we call the function directly, but it returns JSON string)
    resp_json = load_skill(skill_name="optimization", mode="card")
    resp = json.loads(resp_json)
    
    if not resp.get("ok"):
        print(f"FAIL: Load failed: {resp}")
        return False
        
    data = resp["data"]
    print(f"  > Loaded: {data['descriptor']['name']}")
    print(f"  > Mode: {data['mode']}")
    if "card" not in data:
        print("FAIL: Card data missing")
        return False
    print("  > Card received. Invariants:", len(data['card']['invariants']))

    # 2. Simulate Non-Compliant Output (Verification should Fail)
    print("\n[Step 2] Testing Verification (Expect FAIL)...")
    bad_output = "I fixed the code."
    verify_resp_json = verify_skill_used(
        skill_name="optimization",
        output_text=bad_output,
        checklist_evidence=[]
    )
    v_resp = json.loads(verify_resp_json)["data"]
    
    if v_resp["ok"]:
        print("FAIL: Verification passed but should have failed!")
        return False
    print(f"  > Verification correctly failed. Missing items: {len(v_resp['missingChecklist'])}")

    # 3. Simulate Compliant Output (Verification should Pass)
    # Note: Our simple mock verification checks if checklist strings are in output/evidence
    # Ideally we'd need to mock the checklist contents first in the skill.md
    print("\n[Step 3] Testing Verification (Expect PASS)...")
    
    # We cheat a bit by injecting the checklist items into the output because our mock verifier checks substrings
    # Real L5 verifier would use semantic analysis
    fake_checklist_content = " ".join(v_resp['missingChecklist']) 
    good_output = f"I fixed the code. {fake_checklist_content}"
    
    verify_resp_json_2 = verify_skill_used(
        skill_name="optimization",
        output_text=good_output,
        checklist_evidence=[]
    )
    v_resp_2 = json.loads(verify_resp_json_2)["data"]
    
    if not v_resp_2["ok"]:
        print(f"FAIL: Verification failed: {v_resp_2['missingChecklist']}")
        return False
        
    print("  > Verification Passed!")
    return True

if __name__ == "__main__":
    success = test_governance_loop()
    sys.exit(0 if success else 1)
