"""
Verify Optimization Workflow (L5-OPT)
=====================================
Tests the full cycle: Analyze -> Plan -> Patch -> Verify.
"""
import asyncio
import sys
from pathlib import Path
from pprint import pprint

# Ensure src is in path
sys.path.append(str(Path(__file__).parent.parent))

from src.tools.optimization.api import (
    analyze_project_api, 
    create_plan_api, 
    create_patches_api,
    verify_project_api
)
from src.utils.shared_helpers import safe_json_parse

async def verify_optimization_flow():
    print("=== L5-OPT Optimization Workflow Verification ===")
    
    # 1. Analyze (Self-scan)
    print("\n[1] Analyzing src/tools/optimization/ ...")
    analyze_res = await analyze_project_api("src/tools/optimization/", level="l5")
    an_data = _parse(analyze_res)
    assert an_data["ok"], "Analysis failed"
    findings = an_data["data"]["findings"]
    print(f"    Found {len(findings)} findings.")
    
    # 2. Plan
    if findings:
        print(f"\n[2] Creating Plan for run {an_data['data']['runId']} ...")
        plan_res = await create_plan_api(an_data['data']['runId'], findings)
        pl_data = _parse(plan_res)
        assert pl_data["ok"], "Planning failed"
        plan = pl_data["data"]
        print(f"    Created Plan: {plan['planId']} with {len(plan['phases'])} phases.")
    else:
        print("\n[2] Skipping Plan (no findings)")

    # 3. Patch
    if findings:
        print(f"\n[3] Creating Patches ...")
        patch_res = await create_patches_api(an_data['data']['runId'], findings)
        pt_data = _parse(patch_res)
        assert pt_data["ok"], "Patching failed"
        patches = pt_data["data"]["patches"]
        print(f"    Generated {len(patches)} patches.")
        if patches:
            print(f"    Sample Patch: {patches[0]['title']}")
    
    # 4. Verify
    print("\n[4] Running Verification Gates ...")
    verify_res = await verify_project_api("src/tools/optimization/")
    vf_data = _parse(verify_res)
    assert vf_data["ok"], "Verification failed"
    print("    Verification result:", vf_data["data"]["ok"])
    
    print("\n✅ L5-OPT Workflow Verified Successfully!")

def _parse(json_str: str):
    return safe_json_parse(json_str)

if __name__ == "__main__":
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(verify_optimization_flow())
