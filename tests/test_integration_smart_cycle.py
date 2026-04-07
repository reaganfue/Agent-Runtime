# Verify Integration_SmartCycle (Migration 20260111)
"""
Smart Cycle 模組單元測試
======================
測試 manage_mission, execute_cycle, query_mission 等核心功能。
"""

###
# [Imports]
###
import pytest
import sys
import json
from pathlib import Path
from unittest.mock import patch, MagicMock

# 確保可以導入專案模組
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.mission import MissionManager, Mission, MissionStatus


class TestMissionManager:
    """MissionManager 單元測試。"""
    
    def setup_method(self):
        """每個測試前建立臨時目錄的 manager。"""
        import tempfile
        self.temp_dir = Path(tempfile.mkdtemp())
        self.manager = MissionManager(data_dir=self.temp_dir)
    
    def teardown_method(self):
        """清理臨時目錄。"""
        import shutil
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir)
    
    def test_save_and_load_mission(self):
        """測試儲存和載入任務。"""
        mission = Mission.create(
            name="測試任務",
            type="development",
        )
        
        self.manager.save_mission(mission)
        loaded = self.manager.load_mission(mission.id)
        
        assert loaded is not None
        assert loaded.name == "測試任務"
        assert loaded.type == "development"
        assert loaded.id == mission.id
    
    def test_load_nonexistent_mission(self):
        """測試載入不存在的任務。"""
        result = self.manager.load_mission("nonexistent-id")
        assert result is None
    
    def test_list_missions_empty(self):
        """測試列出空任務列表。"""
        missions = self.manager.list_missions()
        assert len(missions) == 0
    
    def test_list_missions_with_filter(self):
        """測試按條件過濾任務。"""
        m1 = Mission.create(name="任務A", type="development")
        m2 = Mission.create(name="任務B", type="refactor")
        
        self.manager.save_mission(m1)
        self.manager.save_mission(m2)
        
        # 過濾 type
        dev_missions = self.manager.list_missions({"type": "development"})
        assert len(dev_missions) == 1
        assert dev_missions[0].name == "任務A"


class TestMission:
    """Mission 資料模型測試。"""
    
    def test_mission_create(self):
        """測試 Mission 工廠方法。"""
        mission = Mission.create(
            name="新任務",
            type="feature",
        )
        
        assert mission.name == "新任務"
        assert mission.type == "feature"
        assert mission.id.startswith("m_f_")  # type[0] = 'f'
        assert mission.status == MissionStatus.PLANNED
    
    def test_mission_to_dict(self):
        """測試 Mission 轉換為字典。"""
        mission = Mission.create(
            name="字典測試",
            type="project",
        )
        
        d = mission.to_dict()
        
        assert d["name"] == "字典測試"
        assert d["type"] == "project"
        assert "id" in d
        assert "created_at" in d
        assert d["status"] == "planned"  # Enum value
    
    def test_mission_from_dict(self):
        """測試 Mission 從字典還原。"""
        data = {
            "id": "m_t_123456",
            "name": "還原測試",
            "type": "test",
            "status": "in_progress",
            "config": {"key": "value"},
        }
        
        mission = Mission.from_dict(data)
        
        assert mission.id == "m_t_123456"
        assert mission.name == "還原測試"
        assert mission.status == MissionStatus.IN_PROGRESS
    
    def test_mission_add_event(self):
        """測試記錄事件。"""
        mission = Mission.create(name="事件測試", type="dev")
        
        mission.add_event("start", {"result": "ok"})
        
        assert len(mission.timeline) == 1
        assert mission.timeline[0]["action"] == "start"
        assert mission.meta["cycle_count"] == 1
    
    def test_mission_update(self):
        """測試更新屬性。"""
        mission = Mission.create(name="更新測試", type="dev")
        original_updated = mission.updated_at
        
        import time
        time.sleep(0.01)  # 確保時間差
        mission.update(name="已更新名稱")
        
        assert mission.name == "已更新名稱"
        assert mission.updated_at != original_updated


# Legacy tests (TestSmartCycleTools, TestMegaCycle, TestHandleCycleAction, TestSmartCycleIntegration) 
# have been checking functions that were refactored into SmartCycleController.
# Coverage is now provided by tests/test_smart_cycle_v2_shadow.py




