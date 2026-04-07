# Verify Feature_Security (Migration 20260111)

import pytest
from unittest.mock import MagicMock, patch
from src.middleware.policy import PolicyEnforcementRule
from src.security import OperationContext
from src.policy.models import PolicyAction, MergedCoachingResponse, CoachingResponse

@pytest.fixture
def mock_session():
    session = MagicMock()
    session.thought_count = 0
    return session

@pytest.fixture
def rule():
    return PolicyEnforcementRule()

def test_high_impact_no_thought(rule, mock_session):
    """Test blocking high impact tools without thought."""
    with patch("src.core.session.SessionManager.get_current", return_value=mock_session):
        ctx = OperationContext(
            tool_name="write_to_file",
            args=[],
            kwargs={"target": "foo.py"}
        )
        
        is_blocked, reason = rule.evaluate(ctx)
        
        assert is_blocked is True
        assert "Policy Violation" in reason
        assert "sequential_thinking" in reason

def test_high_impact_with_thought(rule, mock_session):
    """Test allowing high impact tools with thought."""
    mock_session.thought_count = 5

    with patch("src.core.session.SessionManager.get_current", return_value=mock_session), \
         patch("src.middleware.policy.get_policy_manager") as mock_pm:

        # Mock PM to allow
        mock_pm.return_value.evaluate.return_value = MergedCoachingResponse(
            action=PolicyAction.ALLOW,
            overall_score=1.0,
            total_rules_checked=0,
            total_rules_triggered=0
        )

        ctx = OperationContext(
            tool_name="write_to_file",
            args=[],
            kwargs={"target": "foo.py"}
        )

        is_blocked, reason = rule.evaluate(ctx)

        assert is_blocked is False
        assert reason is None

def test_policy_manager_deny(rule, mock_session):
    """Test PolicyManager specific denial."""
    mock_session.thought_count = 5 # Satisfy thought check

    with patch("src.core.session.SessionManager.get_current", return_value=mock_session), \
         patch("src.middleware.policy.get_policy_manager") as mock_pm:

        # Create a real CoachingResponse
        coaching_response = CoachingResponse(
            action=PolicyAction.DENY,
            score=0.0,
            rule_id="test_rule",
            reason="Forbidden Path",
            severity="high"
        )

        mock_pm.return_value.evaluate.return_value = MergedCoachingResponse(
            action=PolicyAction.DENY,
            overall_score=0.0,
            total_rules_checked=1,
            total_rules_triggered=1,
            responses=[coaching_response]
        )

        ctx = OperationContext(
            tool_name="read_file", # Not high impact, but PM might deny
            args=[],
            kwargs={"path": "/etc/shadow"}
        )

        is_blocked, reason = rule.evaluate(ctx)

        assert is_blocked is True
        assert "Forbidden Path" in reason
