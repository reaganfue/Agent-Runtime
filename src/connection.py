"""
連線追蹤模組
============
追蹤 MCP 客戶端連線資訊，包含連線 ID、IP、時間戳等。
"""

import json
import socket
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Any

from src.utils import get_logger

logger = get_logger(__name__)

# 連線記錄存放目錄
CONNECTION_LOG_DIR = Path(__file__).parent.parent / "logs" / "connections"


@dataclass
class ConnectionInfo:
    """
    連線資訊資料結構。
    
    Attributes:
        connection_id: 唯一連線識別碼
        client_name: 客戶端名稱
        connected_at: 連線時間
        local_ip: 本機 IP
        local_port: 本機埠號
        hostname: 主機名稱
        user_agent: 客戶端標識
        protocol: 傳輸協議
        is_active: 是否活躍中
        last_activity: 最後活動時間
        request_count: 請求次數
    """
    connection_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    client_name: str = "Unknown"
    connected_at: str = field(default_factory=lambda: datetime.now().isoformat())
    local_ip: str = ""
    local_port: int = 0
    hostname: str = ""
    user_agent: str = ""
    protocol: str = "stdio"
    is_active: bool = True
    last_activity: str = ""
    request_count: int = 0
    pid: int = 0
    
    def __post_init__(self):
        """初始化後處理。"""
        if not self.local_ip:
            self.local_ip = self._get_local_ip()
        if not self.hostname:
            self.hostname = socket.gethostname()
        if not self.last_activity:
            self.last_activity = self.connected_at
        if not self.pid:
            import os
            self.pid = os.getpid()
    
    @staticmethod
    def _get_local_ip() -> str:
        """獲取本機 IP 地址。"""
        try:
            # 建立臨時連線以獲取本機 IP
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except Exception as e:
            logger.debug("local_ip_lookup_failed", error=str(e))
            return "127.0.0.1"
    
    def to_dict(self) -> dict[str, Any]:
        """轉換為字典。"""
        return asdict(self)
    
    def update_activity(self) -> None:
        """更新最後活動時間並增加請求計數。"""
        self.last_activity = datetime.now().isoformat()
        self.request_count += 1
    
    def to_display(self) -> str:
        """格式化為顯示文字。"""
        return (
            f"[{self.connection_id}] {self.client_name}\n"
            f"  IP: {self.local_ip} | 主機: {self.hostname}\n"
            f"  協議: {self.protocol} | 請求數: {self.request_count}\n"
            f"  連線時間: {self.connected_at}\n"
            f"  最後活動: {self.last_activity}"
        )


class ConnectionTracker:
    """
    連線追蹤器。
    
    管理所有 MCP 客戶端連線的生命週期。
    
    Attributes:
        connections: 連線字典
        current_connection: 當前活躍連線
    """
    
    def __init__(self):
        """初始化追蹤器。"""
        self.connections: dict[str, ConnectionInfo] = {}
        self.current_connection: ConnectionInfo | None = None
        
        logger.info("connection_tracker_initialized")
    
    def register_connection(
        self,
        client_name: str = "MCP Client",
        protocol: str = "stdio",
        user_agent: str = "",
    ) -> ConnectionInfo:
        """
        註冊新連線。
        
        Args:
            client_name: 客戶端名稱
            protocol: 傳輸協議
            user_agent: 客戶端標識
        
        Returns:
            ConnectionInfo: 連線資訊
        """
        conn = ConnectionInfo(
            client_name=client_name,
            protocol=protocol,
            user_agent=user_agent,
        )
        
        self.connections[conn.connection_id] = conn
        self.current_connection = conn
        
        logger.info(
            "connection_registered",
            connection_id=conn.connection_id,
            client=client_name,
            ip=conn.local_ip,
        )
        
        # 儲存連線記錄
        self._save_connection_log(conn)
        
        return conn
    
    def update_activity(self, connection_id: str | None = None) -> None:
        """
        更新連線活動。
        
        Args:
            connection_id: 連線 ID，預設為當前連線
        """
        conn_id = connection_id or (self.current_connection.connection_id if self.current_connection else None)
        
        if conn_id and conn_id in self.connections:
            self.connections[conn_id].update_activity()
    
    def disconnect(self, connection_id: str | None = None) -> None:
        """
        標記連線為已斷開。
        
        Args:
            connection_id: 連線 ID，預設為當前連線
        """
        conn_id = connection_id or (self.current_connection.connection_id if self.current_connection else None)
        
        if conn_id and conn_id in self.connections:
            self.connections[conn_id].is_active = False
            logger.info("connection_disconnected", connection_id=conn_id)
            
            # 更新記錄
            self._save_connection_log(self.connections[conn_id])
    
    def get_active_connections(self) -> list[ConnectionInfo]:
        """獲取所有活躍連線。"""
        return [c for c in self.connections.values() if c.is_active]
    
    def get_all_connections(self) -> list[ConnectionInfo]:
        """獲取所有連線。"""
        return list(self.connections.values())
    
    def get_connection_stats(self) -> dict[str, Any]:
        """
        獲取連線統計資訊。
        
        Returns:
            統計資訊字典
        """
        all_conns = list(self.connections.values())
        active = [c for c in all_conns if c.is_active]
        
        total_requests = sum(c.request_count for c in all_conns)
        
        return {
            "total_connections": len(all_conns),
            "active_connections": len(active),
            "total_requests": total_requests,
            "local_ip": ConnectionInfo._get_local_ip(),
            "hostname": socket.gethostname(),
        }
    
    def _save_connection_log(self, conn: ConnectionInfo) -> None:
        """儲存連線記錄至檔案。"""
        try:
            CONNECTION_LOG_DIR.mkdir(parents=True, exist_ok=True)
            
            log_file = CONNECTION_LOG_DIR / "connections.jsonl"
            
            with open(log_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(conn.to_dict(), ensure_ascii=False) + "\n")
                
        except Exception as e:
            logger.warning("connection_log_save_failed", error=str(e))
    
    def load_connection_history(self, limit: int = 100) -> list[dict[str, Any]]:
        """
        載入歷史連線記錄。
        
        Args:
            limit: 返回數量限制
        
        Returns:
            歷史連線記錄列表
        """
        log_file = CONNECTION_LOG_DIR / "connections.jsonl"
        
        if not log_file.exists():
            return []
        
        try:
            with open(log_file, "r", encoding="utf-8") as f:
                lines = f.readlines()
            
            # 取最後 N 條
            records = []
            for line in lines[-limit:]:
                try:
                    records.append(json.loads(line.strip()))
                except json.JSONDecodeError:
                    pass
            
            return records
        except Exception as e:
            logger.error("history_load_failed", error=str(e))
            return []


# 全域追蹤器實例
_tracker: ConnectionTracker | None = None


def get_tracker() -> ConnectionTracker:
    """獲取連線追蹤器單例。"""
    global _tracker
    if _tracker is None:
        _tracker = ConnectionTracker()
    return _tracker


def register_connection(
    client_name: str = "MCP Client",
    protocol: str = "stdio",
) -> ConnectionInfo:
    """
    便捷函數：註冊新連線。
    
    Args:
        client_name: 客戶端名稱
        protocol: 傳輸協議
    
    Returns:
        連線資訊
    """
    return get_tracker().register_connection(client_name, protocol)


def get_connection_stats() -> dict[str, Any]:
    """便捷函數：獲取連線統計。"""
    return get_tracker().get_connection_stats()
