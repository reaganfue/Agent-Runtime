# Verify Tool_VersionControl (Migration 20260111)

###
# [Imports]
###
import sys
import os
import pytest
from pathlib import Path

# Ensure src is in path
sys.path.insert(0, os.getcwd())

from src.tools.version_control import get_current_version_logic, generate_changelog_logic

def test_version_control():
    print("Testing Version Control Tools...")
    
    # 1. Test get_current_version
    version = get_current_version_logic()
    print(f"✅ Current Version: {version}")
    
    if version != "0.1.0":
         print(f"⚠️ Unexpected version (expected 0.1.0, got {version})")
    
    # 2. Test generate_changelog
    print("Testing Changelog Generation...")
    changelog = generate_changelog_logic()
    print(f"✅ Changelog Generated ({len(changelog)} chars)")
    
    if "# Changelog" in changelog:
        print("✅ Header found.")
    else:
        print("❌ Header missing.")
        return False
        
    return True

if __name__ == "__main__":
    if test_version_control():
        sys.exit(0)
    else:
        sys.exit(1)
