"""
CoachingResponse 資料模型測試
============================
Phase 2 T2.5.1 — 測試教練式治理的核心資料模型。
"""

from __future__ import annotations

import pytest
from datetime import datetime

from src.policy.models import (
    PolicyAction,
    CoachingMode,
    CoachingExample,
    CoachingResponse,
    MergedCoachingResponse,
    AuditEntry,
    PolicyResult,
)


# ═══════════════════════════════════════════
# CoachingExample
# ═══════════════════════════════════════════

class TestCoachingExample:
    """CoachingExample 模型測試"""

    def test_create_example(self):
        ex = CoachingExample(
            before="DELETE FROM users",
            after="DELETE FROM users WHERE status = 'inactive'",
            explanation="加入 WHERE 子句限定範圍",
        )
        assert ex.before == "DELETE FROM users"
        assert ex.after == "DELETE FROM users WHERE status = 'inactive'"
        assert "WHERE" in ex.explanation

    def test_serialize(self):
        ex = CoachingExample(before="bad", after="good")
        data = ex.model_dump()
        assert data["before"] == "bad"
        assert data["after"] == "good"
        assert data["explanation"] == ""


# ═══════════════════════════════════════════
# CoachingResponse
# ═══════════════════════════════════════════

class TestCoachingResponse:
    """CoachingResponse 模型測試"""

    def test_default_is_allowed(self):
        r = CoachingResponse()
        assert r.is_allowed is True
        assert r.is_denied is False
        assert r.needs_approval is False
        assert r.score == 1.0

    def test_deny_response(self):
        r = CoachingResponse(
            action=PolicyAction.DENY,
            score=0.1,
            rule_id="require-where-clause",
            reason="無 WHERE 子句",
            standard="SQL Safety",
            suggestions=["添加 WHERE 子句"],
            severity="critical",
        )
        assert r.is_denied is True
        assert r.is_allowed is False
        assert r.score == 0.1
        assert r.rule_id == "require-where-clause"
        assert len(r.suggestions) == 1

    def test_approval_response(self):
        r = CoachingResponse(action=PolicyAction.REQUIRE_APPROVAL)
        assert r.needs_approval is True
        assert r.is_allowed is False
        assert r.is_denied is False

    def test_score_boundary(self):
        r_low = CoachingResponse(score=0.0)
        r_high = CoachingResponse(score=1.0)
        assert r_low.score == 0.0
        assert r_high.score == 1.0

    def test_score_out_of_range(self):
        with pytest.raises(Exception):
            CoachingResponse(score=1.5)
        with pytest.raises(Exception):
            CoachingResponse(score=-0.1)

    def test_to_legacy_result(self):
        r = CoachingResponse(
            action=PolicyAction.DENY,
            reason="測試原因",
        )
        legacy = r.to_legacy_result()
        assert isinstance(legacy, PolicyResult)
        assert legacy.action == PolicyAction.DENY
        assert legacy.reason == "測試原因"

    def test_to_summary(self):
        r = CoachingResponse(
            action=PolicyAction.DENY,
            score=0.3,
            rule_id="test-rule",
            reason="test reason",
        )
        summary = r.to_summary()
        assert summary["action"] == "deny"
        assert summary["score"] == 0.3
        assert summary["rule_id"] == "test-rule"

    def test_to_full(self):
        r = CoachingResponse(
            action=PolicyAction.ALLOW,
            score=0.9,
            rule_id="test",
            suggestions=["a", "b"],
            examples=[CoachingExample(before="x", after="y")],
        )
        full = r.to_full()
        assert full["action"] == "allow"
        assert len(full["suggestions"]) == 2
        assert len(full["examples"]) == 1

    def test_serialization_roundtrip(self):
        r = CoachingResponse(
            action=PolicyAction.DENY,
            score=0.15,
            rule_id="test-rule",
            reason="原因",
            standard="標準",
            suggestions=["建議1", "建議2"],
            examples=[
                CoachingExample(before="之前", after="之後", explanation="說明"),
            ],
            reasoning_chain=["步驟1", "步驟2"],
            next_steps=["下一步"],
            policy_name="sql-safety",
            severity="critical",
        )
        json_str = r.model_dump_json()
        r2 = CoachingResponse.model_validate_json(json_str)
        assert r2.score == 0.15
        assert r2.rule_id == "test-rule"
        assert len(r2.examples) == 1
        assert r2.examples[0].before == "之前"


# ═══════════════════════════════════════════
# MergedCoachingResponse
# ═══════════════════════════════════════════

class TestMergedCoachingResponse:
    """合併回應測試"""

    def test_empty_is_allowed(self):
        m = MergedCoachingResponse()
        assert m.is_allowed is True
        assert m.overall_score == 1.0
        assert m.all_suggestions == []
        assert m.all_reasons == []

    def test_merge_multiple_responses(self):
        r1 = CoachingResponse(
            action=PolicyAction.ALLOW,
            score=0.8,
            suggestions=["建議A"],
            reason="原因1",
        )
        r2 = CoachingResponse(
            action=PolicyAction.DENY,
            score=0.2,
            suggestions=["建議B", "建議C"],
            reason="原因2",
        )
        m = MergedCoachingResponse(
            action=PolicyAction.DENY,
            overall_score=0.5,
            responses=[r1, r2],
            total_rules_checked=10,
            total_rules_triggered=2,
        )
        assert m.is_allowed is False
        assert m.total_rules_triggered == 2
        assert len(m.all_suggestions) == 3
        assert len(m.all_reasons) == 2

    def test_dedup_suggestions(self):
        r1 = CoachingResponse(suggestions=["A", "B"])
        r2 = CoachingResponse(suggestions=["B", "C"])
        m = MergedCoachingResponse(responses=[r1, r2])
        assert m.all_suggestions == ["A", "B", "C"]

    def test_to_legacy_result(self):
        r1 = CoachingResponse(action=PolicyAction.DENY, reason="原因1")
        m = MergedCoachingResponse(
            action=PolicyAction.DENY,
            responses=[r1],
        )
        legacy = m.to_legacy_result()
        assert legacy.action == PolicyAction.DENY
        assert "原因1" in legacy.reason


# ═══════════════════════════════════════════
# AuditEntry
# ═══════════════════════════════════════════

class TestAuditEntry:
    """審計條目測試"""

    def test_create_entry(self):
        entry = AuditEntry(
            id="test-001",
            tool_name="database_tool",
            action_name="execute_sql",
            request_params={"query": "SELECT 1"},
            response=CoachingResponse(
                action=PolicyAction.ALLOW,
                score=0.9,
            ),
        )
        assert entry.tool_name == "database_tool"
        assert entry.response.score == 0.9

    def test_to_record(self):
        entry = AuditEntry(
            id="test-002",
            tool_name="git_tool",
            response=CoachingResponse(
                action=PolicyAction.DENY,
                score=0.1,
                rule_id="deny-force-push",
            ),
        )
        record = entry.to_record()
        assert record["tool_name"] == "git_tool"
        assert record["score"] == 0.1
        assert record["action"] == "deny"
        assert record["rule_id"] == "deny-force-push"

    def test_default_timestamp(self):
        entry = AuditEntry(tool_name="test")
        assert isinstance(entry.timestamp, datetime)


# ═══════════════════════════════════════════
# CoachingMode
# ═══════════════════════════════════════════

class TestCoachingMode:
    """治理模式測試"""

    def test_enum_values(self):
        assert CoachingMode.COACHING.value == "coaching"
        assert CoachingMode.STRICT.value == "strict"
        assert CoachingMode.PERMISSIVE.value == "permissive"

    def test_from_string(self):
        assert CoachingMode("coaching") == CoachingMode.COACHING
        assert CoachingMode("strict") == CoachingMode.STRICT
