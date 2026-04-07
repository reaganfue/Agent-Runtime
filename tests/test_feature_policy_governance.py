# Verify Feature_PolicyGovernance (Migration 20260111)
###
# [Imports]
###
import pytest
import asyncio
import sys
from pathlib import Path

# Add project root to path

###
# [Module Constants]
###
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.append(str(PROJECT_ROOT))

from unittest.mock import MagicMock, patch
from src.security import OperationContext, OperationBlockedError
from src.middleware.rules import RiskGuardRule
# from src.tools.smart_cycle import execute_cycle
from src.middleware.core import SecurityMiddleware
from src.config import get_config

# Mock OperationContext
def create_ctx(tool_name: str, **kwargs):
    return OperationContext(
        tool_name=tool_name,
        args=[],
        kwargs=kwargs
    )

def test_risk_guard_blocks_commands():
    rule = RiskGuardRule()
    
    # 1. Block 'rm -rf'
    ctx = create_ctx("run_command", command="rm -rf /tmp")
    blocked, reason = rule.evaluate(ctx)
    assert blocked
    assert "High-risk command blocked" in reason
    
    # 2. Block 'format c:'
    ctx = create_ctx("run_command", command="format c: /q")
    blocked, reason = rule.evaluate(ctx)
    assert blocked
    assert "blocked: format c:" in reason

    # 3. Allow 'echo'
    ctx = create_ctx("run_command", command="echo hello")
    blocked, reason = rule.evaluate(ctx)
    assert not blocked

def test_risk_guard_blocks_paths():
    rule = RiskGuardRule()
    
    # 1. Block system path
    ctx = create_ctx("read_file", path="C:\\Windows\\System32\\drivers\\etc\\hosts")
    blocked, reason = rule.evaluate(ctx)
    assert blocked
    assert "Access to system path blocked" in reason
    
    # 2. Block Linux system path
    ctx = create_ctx("read_file", path="/etc/passwd")
    blocked, reason = rule.evaluate(ctx)
    assert blocked
    assert "blocked: /etc" in reason
    
    # 3. Allow user path
    # Note: resolving paths requires them to exist or be in project context.
    # We test the logic simply checks string prefix for absolute paths in the BANNED_PATHS list.
    # RiskGuardRule._check_path_safety resolves path. 
    # If path doesn't exist, it might pass or fail depending on resolution.
    # But for a theoretical safe path:
    ctx = create_ctx("read_file", path="C:\\Users\\User\\safe_file.txt")
    blocked, reason = rule.evaluate(ctx)
    assert not blocked

def test_policy_gate_blocks_thoughtless_action():
    from src.middleware.policy import PolicyEnforcementRule
    from src.core.session import Session, SessionManager
    
    # Setup - thought_count = 0
    session = Session(session_id="test_sess_0", thought_count=0)
    token = SessionManager.set_context(session)
    
    try:
        rule = PolicyEnforcementRule()
        # Mock create_ctx but we need to ensure policy manager doesn't crash
        # For this unit test, we might mock get_policy_manager too, or assume default allow.
        # But G1 logic is *before* policy manager.
        
        ctx = create_ctx("write_to_file", target_file="test.txt", content="foo")
        
        # Should Block
        blocked, reason = rule.evaluate(ctx)
        assert blocked
        assert "Policy Violation" in reason
        assert "sequential_thinking" in reason
        
        # Setup - thought_count = 1
        session.thought_count = 1
        
        # Should Allow (as far as G1 is concerned, manager might block if not mocked)
        # We need to mock get_policy_manager if it relies on DB
        with patch('src.middleware.policy.get_policy_manager') as mock_pm:
             mock_pm.return_value.evaluate.return_value = MagicMock(action="ALLOW")
             blocked, reason = rule.evaluate(ctx)
             assert not blocked
             
    finally:
        SessionManager.reset_context(token)

if __name__ == "__main__":
    import unittest.mock
    try:
        test_risk_guard_blocks_commands()
        print("✓ Risk Guard Commands Test Passed")
        test_risk_guard_blocks_paths()
        print("✓ Risk Guard Paths Test Passed")
        test_policy_gate_blocks_thoughtless_action()
        print("✓ Policy Gate (G1) Test Passed")
    except AssertionError as e:
        print(f"✗ Test Failed: {e}")
        exit(1)
