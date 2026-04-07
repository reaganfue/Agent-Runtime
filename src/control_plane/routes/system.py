"""
System & Events API Routes
==========================
系統健康檢查與事件查詢 API。
"""

###
# [Imports]
###
from fastapi import APIRouter, Query
from typing import Optional, List
from datetime import datetime

from src.schemas.control_plane import (
    HealthStatus, HealthStatusLevel, Event, EventType, MissionArtifact
)
from src.data_model.events import EventRepository
from src.utils.watchdog import get_watchdog

router = APIRouter(tags=["System", "Events"])

_event_repo = EventRepository()


@router.get("/health", response_model=HealthStatus)
def health_check():
    """系統健康狀態"""
    import time
    import psutil
    
    process = psutil.Process()
    
    return HealthStatus(
        status=HealthStatusLevel.OK,
        uptimeSeconds=time.time() - process.create_time(),
        cpuPercent=process.cpu_percent(interval=0.1),
        memoryMb=process.memory_info().rss / (1024 * 1024),
        loopLagSeconds=get_watchdog().get_stats()["current_lag_seconds"]
    )


@router.get("/events", response_model=List[Event])
def list_events(
    event_type: Optional[EventType] = Query(None),
    session_id: Optional[str] = Query(None),
    mission_id: Optional[str] = Query(None),
    since: Optional[datetime] = Query(None),
    until: Optional[datetime] = Query(None),
    limit: int = Query(100, ge=1, le=1000)
):
    """查詢事件日誌"""
    return _event_repo.query_events(
        event_type=event_type,
        session_id=session_id,
        mission_id=mission_id,
        since=since,
        until=until,
        limit=limit
    )


@router.get("/missions/{mission_id}/artifacts", response_model=List[MissionArtifact])
def get_mission_artifacts(mission_id: str):
    """取得任務產物列表"""
    return _event_repo.get_artifacts_by_mission(mission_id)
