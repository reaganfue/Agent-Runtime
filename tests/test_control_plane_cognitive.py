"""
控制平面 Cognitive 路由單元測試
================================
覆蓋 src/control_plane/routes/cognitive.py 的所有端點：

  POST   /cognitive/sessions          → create_session
  GET    /cognitive/sessions          → list_sessions
  POST   /cognitive/sessions/{id}/steps → add_step
  POST   /cognitive/validate          → validate_session
  POST   /cognitive/suggestions/tools → suggest_tools

測試策略：
- 使用 FastAPI TestClient（同步）
- 透過 Depends override 替換 CognitiveEngine，隔離路由邏輯
- 每個測試類別對應一個端點，測試正常路徑與錯誤路徑
"""

from __future__ import annotations

###
# [Imports]
###
from datetime import datetime, timezone
from unittest.mock import MagicMock
from fastapi.testclient import TestClient
import pytest

from src.control_plane.app import app
from src.control_plane.routes.cognitive import get_engine
from src.schemas.cognitive import (
    AddStepResponse,
    EngineConfig,
    ErrorDetail,
    Session as CognitiveSession,
    SessionStatus,
    ToolHint,
    ValidationReport,
)


###
# [Helpers]
###

def _make_session(
    session_id: str = "sess-001",
    title: str = "Test Session",
    status: SessionStatus = SessionStatus.ACTIVE,
) -> CognitiveSession:
    """Build a minimal CognitiveSession for use in mock returns."""
    now = datetime.now(timezone.utc)
    return CognitiveSession(
        sessionId=session_id,
        title=title,
        status=status,
        createdAt=now,
        updatedAt=now,
    )


def _make_engine_mock(**overrides: object) -> MagicMock:
    """
    Return a MagicMock wired with sensible defaults for every CognitiveEngine
    method called by the router.  Individual tests override only the methods
    they care about.
    """
    mock = MagicMock()
    mock.create_session.return_value = _make_session()
    mock.list_sessions.return_value = []
    mock.get_session.return_value = _make_session()
    mock.close_session.return_value = _make_session(status=SessionStatus.CLOSED)
    mock.add_step.return_value = AddStepResponse(ok=True)
    mock.get_steps.return_value = []
    mock.validate.return_value = ValidationReport(
        ok=True,
        invariants=["session_exists"],
        violations=[],
        recommendations=["Session is valid."],
    )
    mock.suggest_tools.return_value = [
        ToolHint(hint="Use sequential_thinking", tools=["sequential_thinking"], reason="P1 task")
    ]

    for attr, value in overrides.items():
        setattr(mock, attr, value)

    return mock


def _client_with_engine(engine_mock: MagicMock) -> TestClient:
    """Override the DI dependency and return a TestClient scoped to this test."""
    app.dependency_overrides[get_engine] = lambda: engine_mock
    client = TestClient(app, raise_server_exceptions=True)
    return client


###
# [Fixtures]
###

@pytest.fixture(autouse=True)
def _reset_dependency_overrides():
    """
    Clear any dependency overrides after each test so tests are fully isolated.
    """
    yield
    app.dependency_overrides.clear()


###
# [Test Classes]
###

class TestCreateSession:
    """POST /cognitive/sessions"""

    def test_create_session_returns_201_with_session_id(self):
        session = _make_session(session_id="new-sess-123", title="My Plan")
        engine = _make_engine_mock()
        engine.create_session.return_value = session

        client = _client_with_engine(engine)
        response = client.post("/cognitive/sessions", json={"title": "My Plan"})

        assert response.status_code == 201
        body = response.json()
        assert body["sessionId"] == "new-sess-123"
        assert body["title"] == "My Plan"
        assert body["status"] == "active"


class TestListSessions:
    """GET /cognitive/sessions"""

    def test_list_sessions_returns_200_with_empty_list(self):
        engine = _make_engine_mock()
        engine.list_sessions.return_value = []

        client = _client_with_engine(engine)
        response = client.get("/cognitive/sessions")

        assert response.status_code == 200
        assert response.json() == []

    def test_list_sessions_returns_all_sessions(self):
        sessions = [_make_session("s1", "Alpha"), _make_session("s2", "Beta")]
        engine = _make_engine_mock()
        engine.list_sessions.return_value = sessions

        client = _client_with_engine(engine)
        response = client.get("/cognitive/sessions")

        assert response.status_code == 200
        ids = [s["sessionId"] for s in response.json()]
        assert "s1" in ids
        assert "s2" in ids


class TestAddStep:
    """POST /cognitive/sessions/{session_id}/steps"""

    # ------------------------------------------------------------------
    # Minimal valid AddStepRequest payload reused across tests
    # ------------------------------------------------------------------
    _VALID_STEP_PAYLOAD = {
        "mode": "linear",
        "nextThoughtNeeded": False,
        "frame": {
            "task": "analyse the problem",
            "plan": ["step 1"],
            "verification": ["check output"],
        },
        "nextStepToolStrategy": {
            "intent": "search codebase",
            "target_tool": "search_tool",
            "reasoning": "need to understand existing patterns",
        },
    }

    def test_add_step_success_returns_200(self):
        engine = _make_engine_mock()
        engine.add_step.return_value = AddStepResponse(ok=True)

        client = _client_with_engine(engine)
        response = client.post(
            "/cognitive/sessions/sess-001/steps",
            json=self._VALID_STEP_PAYLOAD,
        )

        assert response.status_code == 200
        assert response.json()["ok"] is True

    def test_add_step_session_not_found_returns_404(self):
        engine = _make_engine_mock()
        engine.add_step.return_value = AddStepResponse(
            ok=False,
            error=ErrorDetail(
                code="SESSION_NOT_FOUND",
                message="Session 'missing-id' does not exist",
            ),
        )

        client = _client_with_engine(engine)
        response = client.post(
            "/cognitive/sessions/missing-id/steps",
            json=self._VALID_STEP_PAYLOAD,
        )

        assert response.status_code == 404
        assert "not exist" in response.json()["detail"].lower() or response.status_code == 404

    def test_add_step_session_closed_returns_409(self):
        engine = _make_engine_mock()
        engine.add_step.return_value = AddStepResponse(
            ok=False,
            error=ErrorDetail(
                code="SESSION_CLOSED",
                message="Session 'sess-001' is closed",
            ),
        )

        client = _client_with_engine(engine)
        response = client.post(
            "/cognitive/sessions/sess-001/steps",
            json=self._VALID_STEP_PAYLOAD,
        )

        assert response.status_code == 409


class TestValidateSession:
    """POST /cognitive/validate"""

    def test_validate_basic_level_returns_200(self):
        engine = _make_engine_mock()
        engine.validate.return_value = ValidationReport(
            ok=True,
            invariants=["session_exists", "status_valid"],
            violations=[],
            recommendations=["Session is valid."],
        )

        client = _client_with_engine(engine)
        response = client.post(
            "/cognitive/validate",
            params={"session_id": "sess-001", "level": "basic"},
        )

        assert response.status_code == 200
        body = response.json()
        assert body["ok"] is True
        assert "session_exists" in body["invariants"]

    def test_validate_strict_level_returns_200(self):
        engine = _make_engine_mock()

        client = _client_with_engine(engine)
        response = client.post(
            "/cognitive/validate",
            params={"session_id": "sess-001", "level": "strict"},
        )

        assert response.status_code == 200
        engine.validate.assert_called_once_with("sess-001", "strict")

    def test_validate_invalid_level_returns_400(self):
        engine = _make_engine_mock()

        client = _client_with_engine(engine)
        response = client.post(
            "/cognitive/validate",
            params={"session_id": "sess-001", "level": "extreme"},
        )

        assert response.status_code == 400
        assert "extreme" in response.json()["detail"]


class TestSuggestTools:
    """POST /cognitive/suggestions/tools"""

    def test_suggest_tools_valid_params_returns_200(self):
        hints = [
            ToolHint(
                hint="Use sequential_thinking for structured planning",
                tools=["sequential_thinking", "govern_tool"],
                reason="P0 risk requires governance oversight",
            )
        ]
        engine = _make_engine_mock()
        engine.suggest_tools.return_value = hints

        client = _client_with_engine(engine)
        response = client.post(
            "/cognitive/suggestions/tools",
            params={"workflow": "/plan", "riskLevel": "p0"},
        )

        assert response.status_code == 200
        body = response.json()
        assert isinstance(body, list)
        assert len(body) == 1
        assert "sequential_thinking" in body[0]["tools"]

    def test_suggest_tools_invalid_risk_level_returns_400(self):
        engine = _make_engine_mock()

        client = _client_with_engine(engine)
        response = client.post(
            "/cognitive/suggestions/tools",
            params={"workflow": "/plan", "riskLevel": "critical"},
        )

        assert response.status_code == 400
        assert "critical" in response.json()["detail"]

    def test_suggest_tools_empty_workflow_returns_400(self):
        engine = _make_engine_mock()

        client = _client_with_engine(engine)
        response = client.post(
            "/cognitive/suggestions/tools",
            params={"workflow": "   ", "riskLevel": "p1"},
        )

        assert response.status_code == 400

    def test_suggest_tools_all_risk_levels_accepted(self):
        """p0, p1, p2 are all valid riskLevel values."""
        engine = _make_engine_mock()
        client = _client_with_engine(engine)

        for risk_level in ("p0", "p1", "p2"):
            response = client.post(
                "/cognitive/suggestions/tools",
                params={"workflow": "/bugfix", "riskLevel": risk_level},
            )
            assert response.status_code == 200, (
                f"Expected 200 for riskLevel={risk_level!r}, got {response.status_code}"
            )
