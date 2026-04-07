
###
# [Imports]
###
import sys
import os
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from src.tools.composite import (
        register_browser_tool,
        register_quality_tool,
        register_search_tool,
        register_memory_tool,
        register_smart_cycle_tool,
        register_inspector_tool
    )
    print("SUCCESS: All composite tools imported successfully.")
    
    # Check if they are functions
    assert callable(register_browser_tool)
    assert callable(register_quality_tool)
    assert callable(register_search_tool)
    assert callable(register_memory_tool)
    assert callable(register_smart_cycle_tool)
    assert callable(register_inspector_tool)
    print("SUCCESS: All registration functions are callable.")
    
except ImportError as e:
    print(f"FAILURE: ImportError: {e}")
    sys.exit(1)
except AssertionError as e:
    print(f"FAILURE: Assertion failed: {e}")
    sys.exit(1)
except Exception as e:
    print(f"FAILURE: Unexpected error: {e}")
    sys.exit(1)
