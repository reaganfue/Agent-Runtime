###
# [Imports]
###
from fastapi import APIRouter, Depends, HTTPException, Query, status
from typing import List, Optional

from src.schemas.cognitive import (
    Session, CreateSessionRequest, AddStepRequest, AddStepResponse, 
    SummaryFormat, TraceNode, ValidationReport, 
    ToolHint, EngineConfig
)
from src.cognitive.engine import CognitiveEngine
from src.cognitive.repository import CognitiveRepository

router = APIRouter(prefix="/cognitive", tags=["Cognitive"])

# Dependency Injection for Engine
# In a real app, use a proper DI container or app.state
_repo = CognitiveRepository()
_config = EngineConfig()
_engine = CognitiveEngine(_repo, _config)

def get_engine():
    return _engine

@router.post("/sessions", response_model=Session, status_code=status.HTTP_201_CREATED)
def create_session(req: CreateSessionRequest, engine: CognitiveEngine = Depends(get_engine)):
    return engine.create_session(req)

@router.get("/sessions", response_model=List[Session])
def list_sessions(engine: CognitiveEngine = Depends(get_engine)):
    return engine.list_sessions()

@router.get("/sessions/{session_id}", response_model=Session)
def get_session(session_id: str, engine: CognitiveEngine = Depends(get_engine)):
    session = engine.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="找不到會話 (Session not found)")
    return session

@router.delete("/sessions/{session_id}", response_model=Session)
def close_session(session_id: str, engine: CognitiveEngine = Depends(get_engine)):
    session = engine.close_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session

@router.post("/sessions/{session_id}/steps", response_model=AddStepResponse)
def add_step(session_id: str, req: AddStepRequest, engine: CognitiveEngine = Depends(get_engine)):
    resp = engine.add_step(session_id, req)
    if not resp.ok:
        error_code = resp.error.code if resp.error else "UNKNOWN_ERROR"
        http_status = (
            status.HTTP_404_NOT_FOUND
            if error_code == "SESSION_NOT_FOUND"
            else status.HTTP_409_CONFLICT
        )
        raise HTTPException(status_code=http_status, detail=resp.error.message if resp.error else "Step rejected by policy")
    return resp

@router.get("/sessions/{session_id}/steps") # Response model complex
def list_steps(session_id: str, activeOnly: bool = False, engine: CognitiveEngine = Depends(get_engine)):
    steps = engine.get_steps(session_id)
    # activeOnly logic could be here or in engine
    return steps

@router.get("/sessions/{session_id}/summary")
def get_summary(
    session_id: str, 
    format: SummaryFormat = Query(SummaryFormat.TEXT), 
    engine: CognitiveEngine = Depends(get_engine)
):
    result = engine.get_summary(session_id, format)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result

@router.get("/sessions/{session_id}/trace", response_model=Optional[TraceNode])
def get_trace(session_id: str, engine: CognitiveEngine = Depends(get_engine)):
    return engine.get_trace(session_id)

@router.post("/validate", response_model=ValidationReport)
def validate_session(session_id: str, level: str = "basic", engine: CognitiveEngine = Depends(get_engine)):
    if level not in ("basic", "strict"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid validation level '{level}'. Accepted values: 'basic', 'strict'",
        )
    return engine.validate(session_id, level)

@router.post("/suggestions/tools", response_model=List[ToolHint])
def suggest_tools(workflow: str, riskLevel: str, engine: CognitiveEngine = Depends(get_engine)):
    normalised_risk = riskLevel.lower().strip()
    if normalised_risk not in ("p0", "p1", "p2"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid riskLevel '{riskLevel}'. Accepted values: 'p0', 'p1', 'p2'",
        )
    if not workflow or not workflow.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="workflow must be a non-empty string (e.g. '/plan', '/bugfix', '/refactor')",
        )
    return engine.suggest_tools(workflow, riskLevel)
