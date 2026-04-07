# Verify Feature_SmartCycleV2 (Migration 20260111)
###
# [Imports]
###
import pytest
import uuid
from datetime import datetime
from unittest.mock import MagicMock, AsyncMock, patch
from typing import Dict, Any

from src.tools.composite.smart_cycle import register_smart_cycle_tool
from src.tools.smart_cycle.models import (
    AuditReport, Scorecard, Finding, RiskLevel, CheckCategory, 
    FindingSeverity, Location, Evidence
)

@pytest.fixture
def mock_server():
    server = MagicMock()
    tools = {}
    server.tool = lambda: (lambda f: tools.update({f.__name__: f}) or f)
    server.tools = tools 
    return server

@pytest.mark.asyncio
async def test_audit_project(mock_server):
    """Verify audit action logic."""
    register_smart_cycle_tool(mock_server)
    smart_cycle = mock_server.tools["smart_cycle_tool"]
    
    # Mock engines
    with patch("src.tools.smart_cycle.audit_engine.AuditEngine") as MockAuditEngine, \
         patch("src.tools.smart_cycle.planner_engine.PlannerEngine") as MockPlannerEngine:
        
        mock_audit_engine = MockAuditEngine.return_value
        # Mock start_audit return value
        report = AuditReport(
            runId="run-123",
            generatedAt=datetime.now(),
            scorecard=Scorecard(overallScore=80, grade="l4", byCategory={}),
            findings=[],
            summary={"totalFindings": 0, "bySeverity": {}, "byCategory": {}, "topRisks": []},
            nextActions=[]
        )
        mock_audit_engine.start_audit = AsyncMock(return_value=report)
        
        # Execute
        res_str = await smart_cycle(action="audit", params={"level": "l5"})
        
        # Verify
        assert "success" in res_str
        assert "runId" in res_str
        assert "run-123" in res_str
        mock_audit_engine.start_audit.assert_called_once()

@pytest.mark.asyncio
async def test_create_plan_flow(mock_server):
    """Verify plan creation flow (Audit -> Plan)."""
    register_smart_cycle_tool(mock_server)
    smart_cycle = mock_server.tools["smart_cycle_tool"]
    
    # Needs to utilize the same controller instance or mock properly
    # The composite tool creates a new controller on registration.
    # However, each tool call re-uses that closure? No, register call creates it once.
    # So state is preserved across calls for the same registration.
    
    # But checking implementation:
    # def register_smart_cycle_tool(mcp_server):
    #     controller = SmartCycleController()
    #     ...
    # So yes, controller is persistent for the lifespan of the tool registration.
    
    # We need to ensure we patch the classes used inside the controller instance that was created.
    # But since controller is instantiated at definition time of `smart_cycle_tool` (inside register func),
    # patching `src.tools.smart_cycle.controller.AuditEngine` before calling register might work if imports are done at top level.
    # But `_get_engines` does lazy import inside the method.
    # So patching `src.tools.smart_cycle.audit_engine.AuditEngine` should work.
    
    with patch("src.tools.smart_cycle.audit_engine.AuditEngine.start_audit", new_callable=AsyncMock) as mock_start_audit, \
         patch("src.tools.smart_cycle.planner_engine.PlannerEngine.create_plan") as mock_create_plan:
             
         # 1. Audit
        report = AuditReport(
            runId="run-123",
            generatedAt=datetime.now(),
            scorecard=Scorecard(overallScore=80, grade="l4", byCategory={}),
            findings=[],
            summary={"totalFindings": 0, "bySeverity": {}, "byCategory": {}, "topRisks": []},
            nextActions=[]
        )
        mock_start_audit.return_value = report
        
        await smart_cycle(action="audit", params={})
        
        # 2. Plan
        # Mock planner response
        from src.tools.smart_cycle.models import IterationPlan, AuditLevel, CompletionGate
        plan = IterationPlan(
            planId="plan-456",
            createdAt=datetime.now(),
            level=AuditLevel.L5,
            objective="Fix stuff",
            phases=[],
            completionGate=CompletionGate()
        )
        mock_create_plan.return_value = plan
        
        res_str = await smart_cycle(action="plan", params={"run_id": "run-123"})
        
        # Verify
        assert "plan-456" in res_str
        mock_create_plan.assert_called_once()
        # Verify passed report is the one we returned from audit (by checking runId)
        args, _ = mock_create_plan.call_args
        assert args[0].runId == "run-123"

