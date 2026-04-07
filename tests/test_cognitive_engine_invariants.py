"""
ThinkingEngine._check_invariants 與 CognitiveEngine CRUD 單元測試
=================================================================
Task T008 — Phase 3 生產就緒 (L2)

覆蓋範圍：
- ThinkingEngine._check_invariants：4 項不變量的正常 / 違反路徑
- CognitiveEngine：Session CRUD、close 後 add_step、suggest_tools、validate
"""

from __future__ import annotations

import pytest
import pytest_asyncio
from datetime import datetime, timezone
from typing import Any, Dict, List
from unittest.mock import AsyncMock, MagicMock

from src.cognitive.engine import CognitiveEngine, ThinkingEngine, _MAX_STEPS_PER_SESSION
from src.core.session import Session
from src.schemas.cognitive import (
    AddStepRequest,
    AddStepResponse,
    CreateSessionRequest,
    EngineConfig,
    RiskLevel,
    SessionStatus,
    SummaryFormat,
    ThoughtMode,
    ThoughtFrame,
    ToolStrategy,
)


# ═══════════════════════════════════════════════════════════════
# Helpers — factory functions keep test bodies concise
# ═══════════════════════════════════════════════════════════════

def make_tool_strategy(intent: str = "plan next step") -> ToolStrategy:
    return ToolStrategy(
        intent=intent,
        target_tool="sequential_thinking",
        reasoning="default test strategy",
    )


def make_thought_frame() -> ThoughtFrame:
    return ThoughtFrame(
        task="test task",
        plan=["step 1"],
        verification=["check result"],
    )


def make_add_step_request(
    mode: ThoughtMode = ThoughtMode.LINEAR,
    revises_step_id: str | None = None,
    branch_from_step_id: str | None = None,
) -> AddStepRequest:
    return AddStepRequest(
        mode=mode,
        revises_step_id=revises_step_id,
        branch_from_step_id=branch_from_step_id,
        frame=make_thought_frame(),
        next_thought_needed=False,
        next_step_tool_strategy=make_tool_strategy(),
    )


def make_session(thought_count: int = 0, session_id: str = "sess-test-001") -> Session:
    return Session(session_id=session_id, thought_count=thought_count)


def make_mock_repo(trace_exists: bool = True) -> MagicMock:
    """
    Return a mock CognitiveRepository whose db.execute_query returns
    a result set that signals whether a target trace exists.
    """
    repo = MagicMock()
    repo.db = MagicMock()

    if trace_exists:
        query_result = {"results": [{"id": "existing-trace-id"}]}
    else:
        query_result = {"results": []}

    repo.db.execute_query = AsyncMock(return_value=query_result)
    return repo


def make_cognitive_engine() -> CognitiveEngine:
    config = EngineConfig()
    repo = MagicMock()
    return CognitiveEngine(repo=repo, config=config)


def make_create_request(
    title: str = "Test Session",
    workflow: str | None = "/plan",
    risk_level: RiskLevel | None = RiskLevel.P1,
) -> CreateSessionRequest:
    return CreateSessionRequest(
        title=title,
        workflow=workflow,
        risk_level=risk_level,
    )


# ═══════════════════════════════════════════════════════════════
# ThinkingEngine._check_invariants
# ═══════════════════════════════════════════════════════════════

class TestCheckInvariants:
    """Unit tests for ThinkingEngine._check_invariants (async)."""

    @pytest.mark.asyncio
    async def test_normal_step_passes_all_invariants(self):
        """Linear step with no special fields should pass without raising."""
        session = make_session(thought_count=0)
        engine = ThinkingEngine(session)
        repo = make_mock_repo(trace_exists=False)  # no DB query expected for LINEAR
        request = make_add_step_request(mode=ThoughtMode.LINEAR)

        # Must not raise
        await engine._check_invariants(request, repo)

    @pytest.mark.asyncio
    async def test_invariant1_raises_when_session_at_capacity(self):
        """
        Invariant 1: thought_count >= _MAX_STEPS_PER_SESSION must raise ValueError.
        The check fires before the count is incremented, so equality also triggers it.
        """
        session = make_session(thought_count=_MAX_STEPS_PER_SESSION)
        engine = ThinkingEngine(session)
        repo = make_mock_repo()
        request = make_add_step_request()

        with pytest.raises(ValueError, match="session capacity exceeded"):
            await engine._check_invariants(request, repo)

    @pytest.mark.asyncio
    async def test_invariant1_does_not_raise_one_step_below_capacity(self):
        """thought_count = max - 1 is still within limit."""
        session = make_session(thought_count=_MAX_STEPS_PER_SESSION - 1)
        engine = ThinkingEngine(session)
        repo = make_mock_repo(trace_exists=False)
        request = make_add_step_request(mode=ThoughtMode.LINEAR)

        await engine._check_invariants(request, repo)  # must not raise

    @pytest.mark.asyncio
    async def test_invariant2_revision_mode_without_revises_id_raises(self):
        """
        Invariant 2a: mode=REVISION but revises_step_id absent → ValueError.
        """
        session = make_session()
        engine = ThinkingEngine(session)
        repo = make_mock_repo()
        request = make_add_step_request(mode=ThoughtMode.REVISION, revises_step_id=None)

        with pytest.raises(ValueError, match="mode is REVISION but revises_step_id is absent"):
            await engine._check_invariants(request, repo)

    @pytest.mark.asyncio
    async def test_invariant2_revises_id_without_revision_mode_raises(self):
        """
        Invariant 2b: revises_step_id provided but mode != REVISION → ValueError.
        """
        session = make_session()
        engine = ThinkingEngine(session)
        repo = make_mock_repo()
        request = make_add_step_request(
            mode=ThoughtMode.LINEAR,
            revises_step_id="some-step-id",
        )

        with pytest.raises(ValueError, match="expected REVISION"):
            await engine._check_invariants(request, repo)

    @pytest.mark.asyncio
    async def test_invariant3_revision_target_not_found_raises(self):
        """
        Invariant 3: revises_step_id points to a trace that does not exist
        in this session → ValueError.
        """
        session = make_session()
        engine = ThinkingEngine(session)
        repo = make_mock_repo(trace_exists=False)  # simulate missing trace
        request = make_add_step_request(
            mode=ThoughtMode.REVISION,
            revises_step_id="nonexistent-trace-id",
        )

        with pytest.raises(ValueError, match="revision target not found"):
            await engine._check_invariants(request, repo)

    @pytest.mark.asyncio
    async def test_invariant3_revision_target_found_passes(self):
        """
        Invariant 3 (happy path): revises_step_id resolves to an existing
        trace in the same session → no error.
        """
        session = make_session()
        engine = ThinkingEngine(session)
        repo = make_mock_repo(trace_exists=True)
        request = make_add_step_request(
            mode=ThoughtMode.REVISION,
            revises_step_id="existing-trace-id",
        )

        await engine._check_invariants(request, repo)  # must not raise

    @pytest.mark.asyncio
    async def test_invariant4_branch_origin_without_branch_mode_raises(self):
        """
        Invariant 4: branch_from_step_id provided but mode != BRANCH → ValueError.
        """
        session = make_session()
        engine = ThinkingEngine(session)
        repo = make_mock_repo()
        request = make_add_step_request(
            mode=ThoughtMode.LINEAR,
            branch_from_step_id="parent-step-id",
        )

        with pytest.raises(ValueError, match="expected BRANCH"):
            await engine._check_invariants(request, repo)

    @pytest.mark.asyncio
    async def test_invariant4_branch_mode_with_origin_passes(self):
        """
        Invariant 4 (happy path): BRANCH mode with branch_from_step_id → no error.
        """
        session = make_session()
        engine = ThinkingEngine(session)
        repo = make_mock_repo()
        request = make_add_step_request(
            mode=ThoughtMode.BRANCH,
            branch_from_step_id="parent-step-id",
        )

        await engine._check_invariants(request, repo)  # must not raise

    @pytest.mark.asyncio
    async def test_invariant4_branch_mode_without_origin_passes(self):
        """
        BRANCH mode with no branch_from_step_id is not a violation of invariant 4,
        which only checks the 'has_branch_origin → is_branch_mode' direction.
        """
        session = make_session()
        engine = ThinkingEngine(session)
        repo = make_mock_repo()
        request = make_add_step_request(mode=ThoughtMode.BRANCH)

        await engine._check_invariants(request, repo)  # must not raise


# ═══════════════════════════════════════════════════════════════
# CognitiveEngine — Session CRUD
# ═══════════════════════════════════════════════════════════════

class TestCognitiveEngineSessionCrud:
    """Unit tests for CognitiveEngine session lifecycle methods."""

    def test_create_session_returns_active_session(self):
        engine = make_cognitive_engine()
        req = make_create_request(title="My Session")

        session = engine.create_session(req)

        assert session.title == "My Session"
        assert session.status == SessionStatus.ACTIVE
        assert session.session_id is not None

    def test_list_sessions_empty_on_fresh_engine(self):
        engine = make_cognitive_engine()
        assert engine.list_sessions() == []

    def test_list_sessions_returns_created_sessions(self):
        engine = make_cognitive_engine()
        engine.create_session(make_create_request(title="A"))
        engine.create_session(make_create_request(title="B"))

        sessions = engine.list_sessions()
        assert len(sessions) == 2
        titles = {s.title for s in sessions}
        assert titles == {"A", "B"}

    def test_list_sessions_sorted_by_created_at_descending(self):
        engine = make_cognitive_engine()
        first = engine.create_session(make_create_request(title="first"))
        second = engine.create_session(make_create_request(title="second"))

        sessions = engine.list_sessions()
        # Most recently created should appear first
        assert sessions[0].session_id == second.session_id
        assert sessions[1].session_id == first.session_id

    def test_get_session_returns_correct_session(self):
        engine = make_cognitive_engine()
        created = engine.create_session(make_create_request())

        retrieved = engine.get_session(created.session_id)

        assert retrieved is not None
        assert retrieved.session_id == created.session_id

    def test_get_session_returns_none_for_unknown_id(self):
        engine = make_cognitive_engine()
        assert engine.get_session("does-not-exist") is None

    def test_close_session_updates_status_to_closed(self):
        engine = make_cognitive_engine()
        created = engine.create_session(make_create_request())

        closed = engine.close_session(created.session_id)

        assert closed is not None
        assert closed.status == SessionStatus.CLOSED

    def test_close_session_returns_none_for_unknown_id(self):
        engine = make_cognitive_engine()
        assert engine.close_session("ghost-session") is None

    def test_add_step_to_closed_session_returns_session_closed_error(self):
        """After close_session, add_step must reject with SESSION_CLOSED (409 semantic)."""
        engine = make_cognitive_engine()
        created = engine.create_session(make_create_request())
        engine.close_session(created.session_id)

        request = make_add_step_request()
        response: AddStepResponse = engine.add_step(created.session_id, request)

        assert response.ok is False
        assert response.error is not None
        assert response.error.code == "SESSION_CLOSED"

    def test_add_step_to_active_session_returns_ok(self):
        engine = make_cognitive_engine()
        created = engine.create_session(make_create_request())
        request = make_add_step_request()

        response: AddStepResponse = engine.add_step(created.session_id, request)

        assert response.ok is True
        assert response.error is None

    def test_add_step_to_nonexistent_session_returns_session_not_found(self):
        engine = make_cognitive_engine()
        response = engine.add_step("ghost-session", make_add_step_request())

        assert response.ok is False
        assert response.error.code == "SESSION_NOT_FOUND"


# ═══════════════════════════════════════════════════════════════
# CognitiveEngine — suggest_tools
# ═══════════════════════════════════════════════════════════════

class TestSuggestTools:
    """Unit tests for CognitiveEngine.suggest_tools."""

    def test_known_workflow_and_risk_returns_hints(self):
        engine = make_cognitive_engine()
        hints = engine.suggest_tools(workflow="/plan", risk_level="p1")

        assert len(hints) > 0
        tool_names: List[str] = [tool for hint in hints for tool in hint.tools]
        assert "sequential_thinking" in tool_names

    def test_p0_risk_plan_workflow_includes_governance(self):
        engine = make_cognitive_engine()
        hints = engine.suggest_tools(workflow="/plan", risk_level="p0")

        all_tools = [tool for hint in hints for tool in hint.tools]
        assert "govern_tool" in all_tools

    def test_unknown_workflow_falls_back_to_default_rules(self):
        """An unrecognised workflow should still produce hints via the default rule table."""
        engine = make_cognitive_engine()
        hints = engine.suggest_tools(workflow="/unknown_workflow", risk_level="p1")

        assert len(hints) > 0

    def test_risk_level_normalised_case_insensitive(self):
        engine = make_cognitive_engine()
        lower = engine.suggest_tools(workflow="/plan", risk_level="p1")
        upper = engine.suggest_tools(workflow="/plan", risk_level="P1")

        assert len(lower) == len(upper)
        assert [h.hint for h in lower] == [h.hint for h in upper]

    def test_p2_risk_returns_lighter_toolset_than_p0(self):
        engine = make_cognitive_engine()
        p0_hints = engine.suggest_tools(workflow="/plan", risk_level="p0")
        p2_hints = engine.suggest_tools(workflow="/plan", risk_level="p2")

        p0_tools = {tool for h in p0_hints for tool in h.tools}
        p2_tools = {tool for h in p2_hints for tool in h.tools}
        # P0 should include governance tools that P2 does not require
        assert "govern_tool" in p0_tools
        assert "govern_tool" not in p2_tools

    def test_no_duplicate_tool_sets_in_results(self):
        """Deduplication logic: same frozenset of tools must not appear twice."""
        engine = make_cognitive_engine()
        hints = engine.suggest_tools(workflow="/refactor", risk_level="p0")

        seen: set = set()
        for hint in hints:
            key = frozenset(hint.tools)
            assert key not in seen, f"Duplicate tool set found: {hint.tools}"
            seen.add(key)


# ═══════════════════════════════════════════════════════════════
# CognitiveEngine — validate
# ═══════════════════════════════════════════════════════════════

class TestValidate:
    """Unit tests for CognitiveEngine.validate."""

    def test_basic_validation_passes_for_active_session(self):
        engine = make_cognitive_engine()
        created = engine.create_session(make_create_request())

        report = engine.validate(created.session_id, level="basic")

        assert report.ok is True
        assert len(report.violations) == 0

    def test_basic_validation_fails_for_unknown_session(self):
        engine = make_cognitive_engine()
        report = engine.validate("ghost-session", level="basic")

        assert report.ok is False
        codes = [v.code for v in report.violations]
        assert "SESSION_NOT_FOUND" in codes

    def test_strict_validation_fails_when_risk_level_missing(self):
        engine = make_cognitive_engine()
        created = engine.create_session(
            CreateSessionRequest(title="No Risk Session", risk_level=None)
        )

        report = engine.validate(created.session_id, level="strict")

        assert report.ok is False
        codes = [v.code for v in report.violations]
        assert "MISSING_RISK_LEVEL" in codes

    def test_strict_validation_fails_when_title_empty(self):
        """An empty title should trigger EMPTY_TITLE violation in strict mode."""
        engine = make_cognitive_engine()
        # Bypass validation by injecting a session with blank title directly
        from src.schemas.cognitive import Session as CognitiveSession
        blank_session = CognitiveSession(
            sessionId="sess-blank-title",
            title="   ",
            status=SessionStatus.ACTIVE,
            createdAt=datetime.now(timezone.utc),
            updatedAt=datetime.now(timezone.utc),
        )
        engine._sessions[blank_session.session_id] = blank_session

        report = engine.validate(blank_session.session_id, level="strict")

        assert report.ok is False
        codes = [v.code for v in report.violations]
        assert "EMPTY_TITLE" in codes

    def test_strict_validation_passes_for_fully_configured_session(self):
        engine = make_cognitive_engine()
        created = engine.create_session(
            make_create_request(title="Complete Session", risk_level=RiskLevel.P1)
        )

        report = engine.validate(created.session_id, level="strict")

        assert report.ok is True
        assert len(report.violations) == 0

    def test_validate_basic_does_not_check_risk_level(self):
        """basic mode must not raise MISSING_RISK_LEVEL even when risk_level is absent."""
        engine = make_cognitive_engine()
        created = engine.create_session(
            CreateSessionRequest(title="Basic Only", risk_level=None)
        )

        report = engine.validate(created.session_id, level="basic")

        codes = [v.code for v in report.violations]
        assert "MISSING_RISK_LEVEL" not in codes

    def test_validate_includes_active_invariants_in_report(self):
        engine = make_cognitive_engine()
        created = engine.create_session(make_create_request())

        basic_report = engine.validate(created.session_id, level="basic")
        strict_report = engine.validate(created.session_id, level="strict")

        assert "session_exists" in basic_report.invariants
        assert "status_valid" in basic_report.invariants
        assert "risk_level_set" in strict_report.invariants
        assert "title_non_empty" in strict_report.invariants

    def test_validate_closed_session_still_passes_basic(self):
        """A closed session has a valid status and should pass basic validation."""
        engine = make_cognitive_engine()
        created = engine.create_session(make_create_request())
        engine.close_session(created.session_id)

        report = engine.validate(created.session_id, level="basic")

        assert report.ok is True
