# Verify Tool_AutoFix (Migration 20260111)

import os
import sys
import pytest
from pathlib import Path

# Force current directory to be first in sys.path
sys.path.insert(0, os.getcwd())
print(f"DEBUG: sys.path[0] = {sys.path[0]}")
print(f"DEBUG: CWD = {os.getcwd()}")

try:
    import src.tools.quality
    print(f"DEBUG: src.tools.quality file = {src.tools.quality.__file__}")
except ImportError as e:
    print(f"DEBUG: Failed to import src.tools.quality: {e}")

from src.tools.quality import inject_section_headers, _validate_code_style_sync
import json

TEST_FILE_CONTENT = """
import os
import sys

CONST_VAR = "test"

def my_func():
    pass
"""

def test_inject_section_headers(tmp_path):
    # 1. Setup invalid file
    p = tmp_path / "bad_style.py"
    p.write_text(TEST_FILE_CONTENT, encoding="utf-8")
    file_path = str(p)
    
    from unittest.mock import patch
    with patch("src.tools.quality._project_root", return_value=tmp_path):
        # 2. Verify it fails validation initially
        report_orig = _validate_code_style_sync(file_path)
        assert report_orig["status"] == "failed"
        assert "No Industrial Section Headers found" in report_orig["message"]
        
        # 3. Apply Fix
        changed = inject_section_headers(file_path)
        assert changed is True
        
        # 4. Verify Content
        new_content = p.read_text(encoding="utf-8")
        print(f"--- Fixed Content ---\n{new_content}\n---------------------")
        
        assert "# [Imports]" in new_content
        assert "# [Module Constants]" in new_content
        
        # 5. Verify it passes validation now
        report_new = _validate_code_style_sync(file_path)
        assert report_new["status"] == "passed"
        
        # 6. Verify Idempotency (Running again should do nothing)
        changed_again = inject_section_headers(file_path)
        assert changed_again is False

if __name__ == "__main__":
    # Manually run if executed as script
    try:
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmpdir:
            test_inject_section_headers(Path(tmpdir))
        print("✅ Auto-Fix Test Passed")
    except Exception as e:
        print(f"❌ Auto-Fix Test Failed: {e}")
        import traceback
        traceback.print_exc()
