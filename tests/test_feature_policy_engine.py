
###
# [Imports]
###
import sys
import os
import asyncio
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.middleware import protect_tool, get_middleware
from src.security import OperationBlockedError
from src.policy.repository import get_policy_repository
from src.policy.models import PolicySet, PolicyRule, RiskLevel, PolicyAction


@protect_tool
async def sensitive_op(path: str) -> str:
    return f"Processed {path}"

async def test_policy_enforcement():
    print("Testing Policy Engine Integration...")
    
    # 1. Setup specific policy for test
    repo = get_policy_repository()
    
    # Create a test policy that DENIES access to "sensitive.txt"
    test_rule = PolicyRule(
        id="test-deny-sensitive",
        name="Deny Sensitive File",
        resource_pattern="sensitive.txt",
        tool_actions=["sensitive_op"],
        risk_level=RiskLevel.HIGH,
        enforcement=PolicyAction.DENY
    )
    
    policy_set = PolicySet(rules=[test_rule])
    repo.save_policy(policy_set)
    print("Test policy saved.")
    
    # 2. Test Allowed Path
    try:
        res = await sensitive_op(path="normal.txt")
        print(f"Allowed Op: {res}")
        assert res == "Processed normal.txt"
    except Exception as e:
        print(f"FAILURE: Normal op blocked: {e}")
        return

    # 3. Test Denied Path
    print("Testing Denied Op...")
    try:
        await sensitive_op(path="sensitive.txt")
        print("FAILURE: Denied op was ALLOWED!")
    except OperationBlockedError as e:
        print(f"SUCCESS: Op blocked as expected: {e}")
    except Exception as e:
        print(f"FAILURE: Unexpected error: {type(e)} - {e}")

    # 4. Restore Defaults (Optional, but good for cleanup)
    # In a real test suite we would use a temporary file or mock
    print("Policy Engine verification complete.")

if __name__ == "__main__":
    asyncio.run(test_policy_enforcement())
