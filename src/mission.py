"""
任務管理核心模組 (Domain Layer)
=============================
定義任務 (Mission) 生態系統的核心邏輯，包含狀態機、持久化與生命週期管理。
"""

import json
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.utils import get_logger

logger = get_logger(__name__)

# 配置路徑 (可由外部 config 注入，此處使用常數)
PROJECT_ROOT = Path("C:/Users/User/Desktop/mcp - 複製")  # 注意：應動態獲取，暫時維持一致性
DATA_DIR = PROJECT_ROOT / "data" / "missions"
DATA_DIR.mkdir(parents=True, exist_ok=True)


class MissionStatus(Enum):
    """
    任務狀態列舉。
    """
    PLANNED = "planned"         # 規劃中
    IN_PROGRESS = "in_progress" # 執行中
    VERIFYING = "verifying"     # 驗證中
    COMPLETED = "completed"     # 已完成
    STOPPED = "stopped"         # 已中止


@dataclass
class Mission:
    """
    任務實體。
    
    Attributes:
        id: 任務唯一識別碼
        name: 任務名稱
        type: 任務類型 (feature, bugfix, refactor, etc.)
        status: 當前狀態
        parent_id: 父任務 ID
        config: 任務配置 (goals, constraints)
        context: 執行上下文 (variables, env)
        timeline: 執行歷程 (action logs)
        created_at: 建立時間
        updated_at:最後更新時間
    """
    id: str
    name: str
    type: str
    status: MissionStatus = MissionStatus.PLANNED
    parent_id: Optional[str] = None
    config: Dict[str, Any] = field(default_factory=dict)
    context: Dict[str, Any] = field(default_factory=dict)
    timeline: List[Dict[str, Any]] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    meta: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def create(cls, name: str, type: str, parent_id: Optional[str] = None, config: Optional[Dict] = None) -> "Mission":
        """建立新任務工廠方法。"""
        new_id = f"m_{type[0]}_{uuid.uuid4().hex[:6]}"
        return cls(
            id=new_id,
            name=name,
            type=type,
            parent_id=parent_id,
            config=config or {},
            meta={"cycle_count": 0}
        )

    def update(self, **kwargs):
        """更新屬性。"""
        for k, v in kwargs.items():
            if hasattr(self, k):
                setattr(self, k, v)
        self.touch()

    def touch(self):
        """更新時間戳記。"""
        self.updated_at = datetime.now().isoformat()
        
    def add_event(self, action: str, result: Any, context: Optional[Dict] = None):
        """記錄時間軸事件。"""
        event = {
            "timestamp": datetime.now().isoformat(),
            "action": action,
            "context": context or {},
            "result": result
        }
        self.timeline.append(event)
        self.touch()
        if "cycle_count" not in self.meta:
            self.meta["cycle_count"] = 0
        self.meta["cycle_count"] += 1

    def to_dict(self) -> Dict[str, Any]:
        """序列化。"""
        d = asdict(self)
        d["status"] = self.status.value
        return d
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Mission":
        """反序列化。"""
        if "status" in data:
            try:
                data["status"] = MissionStatus(data["status"])
            except ValueError:
                data["status"] = MissionStatus.PLANNED # Fallback
        return cls(**data)


class MissionManager:
    """
    任務管理器 (Service/Repository Layer)。
    負責任務的儲存、檢索與複雜操作。
    """

    def __init__(self, data_dir: Path = DATA_DIR):
        self.data_dir = data_dir

    def _get_path(self, mission_id: str) -> Path:
        return self.data_dir / f"{mission_id}.json"

    def save_mission(self, mission: Mission):
        """儲存任務到檔案系統。"""
        path = self._get_path(mission.id)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(mission.to_dict(), f, indent=2, ensure_ascii=False)
        logger.debug("mission_saved", mission_id=mission.id)

    def load_mission(self, mission_id: str) -> Optional[Mission]:
        """載入任務。"""
        path = self._get_path(mission_id)
        if not path.exists():
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return Mission.from_dict(data)
        except Exception as e:
            logger.error("mission_load_failed", mission_id=mission_id, error=str(e))
            return None

    def list_missions(self, filters: Dict[str, str] = {}) -> List[Mission]:
        """列出符合條件的任務。"""
        results = []
        for f in self.data_dir.glob("*.json"):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                # 簡單過濾邏輯
                match = True
                for k, v in filters.items():
                    # 支援對 meta 欄位的搜尋 (e.g. meta.cycle_count)
                    if "." in k:
                        key_parts = k.split(".")
                        val = data
                        for kp in key_parts:
                            val = val.get(kp, {})
                        if str(val) != str(v):
                            match = False
                            break
                    elif str(data.get(k)) != str(v):
                        match = False
                        break
                
                if match:
                    results.append(Mission.from_dict(data))
            except Exception:
                continue
        
        # 預設按更新時間排序 (新 -> 舊)
        return sorted(results, key=lambda x: x.updated_at, reverse=True)

# 全域單例
mission_manager = MissionManager()
