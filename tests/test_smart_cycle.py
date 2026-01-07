"""
Smart Cycle 模組單元測試
======================
測試 manage_mission, execute_cycle, query_mission 等核心功能。
"""

import pytest
import sys
import json
from pathlib import Path

# 確保可以導入專案模組
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.mission import MissionStore, Mission, MissionType, MissionStatus


class TestMissionStore:
    """MissionStore 單元測試。"""
    
    def setup_method(self):
        """每個測試前重置 store。"""
        self.store = MissionStore()
    
    def test_create_mission(self):
        """測試建立任務。"""
        mission = self.store.create(
            name="測試任務",
            mission_type=MissionType.DEVELOPMENT,
        )
        
        assert mission.name == "測試任務"
        assert mission.type == MissionType.DEVELOPMENT
        assert mission.status == MissionStatus.PENDING
        assert mission.mission_id is not None
    
    def test_get_mission(self):
        """測試獲取任務。"""
        created = self.store.create(name="查詢測試", mission_type=MissionType.REFACTOR)
        
        retrieved = self.store.get(created.mission_id)
        
        assert retrieved is not None
        assert retrieved.mission_id == created.mission_id
        assert retrieved.name == "查詢測試"
    
    def test_get_nonexistent_mission(self):
        """測試獲取不存在的任務。"""
        result = self.store.get("nonexistent-id")
        assert result is None
    
    def test_update_status(self):
        """測試更新任務狀態。"""
        mission = self.store.create(name="狀態測試", mission_type=MissionType.DEVELOPMENT)
        
        updated = self.store.update_status(mission.mission_id, MissionStatus.IN_PROGRESS)
        
        assert updated is not None
        assert updated.status == MissionStatus.IN_PROGRESS
    
    def test_list_missions(self):
        """測試列出所有任務。"""
        self.store.create(name="任務1", mission_type=MissionType.DEVELOPMENT)
        self.store.create(name="任務2", mission_type=MissionType.REFACTOR)
        
        all_missions = self.store.list_all()
        
        assert len(all_missions) == 2
    
    def test_filter_by_status(self):
        """測試按狀態過濾。"""
        m1 = self.store.create(name="待處理", mission_type=MissionType.DEVELOPMENT)
        m2 = self.store.create(name="進行中", mission_type=MissionType.DEVELOPMENT)
        self.store.update_status(m2.mission_id, MissionStatus.IN_PROGRESS)
        
        pending = self.store.list_by_status(MissionStatus.PENDING)
        in_progress = self.store.list_by_status(MissionStatus.IN_PROGRESS)
        
        assert len(pending) == 1
        assert len(in_progress) == 1
        assert pending[0].name == "待處理"
    
    def test_delete_mission(self):
        """測試刪除任務。"""
        mission = self.store.create(name="待刪除", mission_type=MissionType.DEVELOPMENT)
        
        result = self.store.delete(mission.mission_id)
        
        assert result is True
        assert self.store.get(mission.mission_id) is None


class TestMission:
    """Mission 資料模型測試。"""
    
    def test_mission_to_dict(self):
        """測試 Mission 轉換為字典。"""
        mission = Mission(
            name="字典測試",
            type=MissionType.PROJECT,
        )
        
        d = mission.to_dict()
        
        assert d["name"] == "字典測試"
        assert d["type"] == "PROJECT"
        assert "mission_id" in d
        assert "created_at" in d
    
    def test_mission_update_iteration(self):
        """測試更新迭代次數。"""
        mission = Mission(
            name="迭代測試",
            type=MissionType.DEVELOPMENT,
        )
        
        initial = mission.iteration_count
        mission.increment_iteration()
        
        assert mission.iteration_count == initial + 1


class TestSmartCycleIntegration:
    """Smart Cycle 整合測試（Mock MCP）。"""
    
    def test_register_tools(self):
        """測試工具註冊。"""
        registered_tools = {}
        
        class MockMCP:
            def tool(self, name=None):
                def decorator(func):
                    tool_name = name or func.__name__
                    registered_tools[tool_name] = func
                    return func
                return decorator
        
        from src.tools.smart_cycle import register_smart_cycle_tools
        
        count = register_smart_cycle_tools(MockMCP())
        
        assert count == 4
        assert "manage_mission" in registered_tools
        assert "execute_cycle" in registered_tools
        assert "query_mission" in registered_tools
        assert "execute_mega_cycle" in registered_tools


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
