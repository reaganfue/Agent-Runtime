# Verify Feature_CognitiveIntegration (Migration 20260111)

import pytest
import asyncio
from unittest.mock import MagicMock, AsyncMock, patch
from src.cognitive.engine import ThinkingEngine
from src.schemas.cognitive import AddStepRequest, ThoughtFrame, ToolStrategy, ThoughtMode, SummaryFormat
from src.core.session import Session

@pytest.fixture
def mock_session():
    session = MagicMock(spec=Session)
    session.session_id = "test_session_id"
    session.mission_id = "test_mission_id"
    session.thought_count = 0
    return session

@pytest.fixture
def mock_repo():
    repo = MagicMock()
    repo.db.execute_write = AsyncMock()
    repo.db.execute_query = AsyncMock()
    return repo

@pytest.mark.asyncio
async def test_add_step_success(mock_session, mock_repo):
    """Test standard thought step addition."""
    with patch("src.cognitive.engine.get_repository", new=AsyncMock(return_value=mock_repo)):
        engine = ThinkingEngine(mock_session)
        
        request = AddStepRequest(
            raw_thought="User wants to test.",
            next_step_tool_strategy=ToolStrategy(intent="Test", target_tool="pytest", reasoning="Verify"),
            next_thought_needed=True,
            frame=ThoughtFrame(
                task="Test Integration",
                thought_number=1, 
                total_thoughts=5, 
                thought="Thinking", 
                reasoning="Testing",
                plan=["Run test"],
                verification=["Check output"]
            ),
            mode=ThoughtMode.LINEAR
        )
        
        result = await engine.add_step(request)
        
        assert result.status == "success"
        assert result.step_id is not None
        
        # Verify Session Updated
        assert mock_session.thought_count == 1
        
        # Verify DB Write
        mock_repo.db.execute_write.assert_called_once()
        args = mock_repo.db.execute_write.call_args
        sql = args[0][0]
        params = args[0][1]
        
        assert "INSERT INTO cognitive_traces" in sql
        assert params["sid"] == "test_session_id"
        assert params["content"] == "User wants to test."

@pytest.mark.asyncio
async def test_add_step_revision(mock_session, mock_repo):
    """Test revision step."""
    with patch("src.cognitive.engine.get_repository", new=AsyncMock(return_value=mock_repo)):
        engine = ThinkingEngine(mock_session)
        
        request = AddStepRequest(
            raw_thought="Correcting previous step.",
            next_step_tool_strategy=ToolStrategy(intent="Revise", target_tool="none", reasoning="Revision"),
            next_thought_needed=False,
            frame=ThoughtFrame(
                task="Revise Step",
                plan=["Fix typo"],
                verification=["Check text"]
            ),
            mode=ThoughtMode.REVISION,
            revises_step_id="prev_step_123"
        )
        
        result = await engine.add_step(request)
        
        assert result.status == "success"
        mock_repo.db.execute_write.assert_called_once()
        params = mock_repo.db.execute_write.call_args[0][1]
        assert params["rev"] is True
        assert params["rev_id"] == "prev_step_123"

@pytest.mark.asyncio
async def test_hydrate_session(mock_session, mock_repo):
    """Test session state recovery."""
    with patch("src.cognitive.engine.get_repository", new=AsyncMock(return_value=mock_repo)):
        engine = ThinkingEngine(mock_session)
        
        # Mock DB Return
        mock_repo.db.execute_query.return_value = {"results": [{"count": 42}]}
        
        count = await engine.hydrate_session()
        
        assert count == 42
        assert mock_session.thought_count == 42
        
@pytest.mark.asyncio
async def test_get_summary(mock_session, mock_repo):
    """Test summary retrieval."""
    with patch("src.cognitive.engine.get_repository", new=AsyncMock(return_value=mock_repo)):
        engine = ThinkingEngine(mock_session)
        
        # Mock Traces
        traces = [
            {"id": "1", "content": "Thought 1"},
            {"id": "2", "content": "Thought 2"}
        ]
        mock_repo.db.execute_query.return_value = {"results": traces}
        
        summary = await engine.get_summary(SummaryFormat.JSON)
        
        assert summary["session_id"] == "test_session_id"
        assert summary["total_steps"] == 2
        assert summary["traces"] == traces
