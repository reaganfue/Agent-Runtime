# Verify Feature_SmartCycleOptimization (Migration 20260111)
"""
Smart Cycle Optimization Verification
=====================================
Verify Phase 2 features (Persistence, Smart Debug Integration) using the Shadow Controller.
"""

import pytest
import json
import asyncio
from datetime import datetime
from unittest.mock import MagicMock, patch, AsyncMock
from pathlib import Path

# Import the SHADOW controller
from src.tools.smart_cycle.controller import SmartCycleController
from src.tools.smart_cycle.models import AuditReport, AuditProfile, AuditLevel

class TestSmartCycleOptimization:
    
    @pytest.fixture
    def controller(self, tmp_path):
        # Patch config to use tmp_path
        with patch("src.tools.smart_cycle.controller.get_config") as mock_cfg, \
             patch("src.tools.smart_cycle.controller.get_data_dir", return_value=tmp_path):
            
            mock_cfg.return_value.system.root_path = tmp_path
            mock_cfg.return_value.smart_cycle.default_test_target = "tests"
            
            ctl = SmartCycleController()
            yield ctl

    @pytest.mark.asyncio
    async def test_persistence(self, controller):
        """測試 Audit Report 持久化。"""
        # 1. Mock Audit Engine
        # 1. Mock Audit Engine
        mock_report = AuditReport(
            runId="run_123",
            generatedAt=datetime.now(),
            scorecard={
                "overallScore": 85,
                "grade": "l4",
                "byCategory": {"style": 100}
            },
            findings=[],
            summary={"totalFindings": 0},
            nextActions=["Celebrate"]
        )
        controller.audit_engine = MagicMock()
        controller.audit_engine.start_audit = AsyncMock(return_value=mock_report)
        controller.planner_engine = MagicMock()
        
        # 2. Run Audit
        res = await controller.audit_project()
        
        # 3. Verify File Created
        path = controller.audit_dir / "run_123.json"
        assert path.exists()
        saved_data = json.loads(path.read_text(encoding="utf-8"))
        assert saved_data["runId"] == "run_123"
        
        # 4. Verify Load (via create_plan)
        controller.planner_engine.create_plan = MagicMock(return_value=MagicMock(model_dump=lambda mode: {}))
        
        # Force clear memory if it was used (but shadow uses disk only now)
        # Call create_plan
        await controller.create_iteration_plan("run_123")
        
        # Assert load happened (implicitly success if no error)

    @pytest.mark.asyncio
    async def test_smart_debug_integration(self, controller):
        """測試 Smart Debug 在 Mega Cycle 中的整合。"""
        # Patch feature flag
        with patch("src.tools.smart_cycle.controller.get_config") as mock_cfg:
            mock_cfg.return_value.features.smart_debug = True
            mock_cfg.return_value.smart_cycle.default_test_target = "tests"
            
            # Patch Debug Engine
            mock_debug = MagicMock()
            mock_debug.analyze_traceback.return_value = {
                "confidence": 0.9,
                "locations": [{"file": "src/broken.py"}],
                "error_type": "TestError"
            }
            
            with patch("src.tools.smart_cycle.controller.get_debug_engine", return_value=mock_debug):
                # Mock run_tests to fail
                controller._internal_run_tests = AsyncMock(return_value={"status": "failed", "output": "Traceback..."})
                controller._execute_style_check = AsyncMock(return_value={"result": {"details": []}})
                controller._resolve_target_path = MagicMock(return_value=Path("src"))
                
                # Execute
                report = await controller.execute_mega_cycle(focus=["test"], max_iterations=1)
                
                # Verify Debug Engine Called
                mock_debug.analyze_traceback.assert_called_once()
                
                # Verify Report Content
                step = report["steps"][0]
                assert "debug_analysis" in step
                assert step["debug_analysis"]["error_type"] == "TestError"
                assert step["fix_proposals"][0]["target"] == "src/broken.py"
