"""
資料庫維護工具模組
=================
提供資料庫備份、還原與優化等 MCP 工具。
"""

import gzip
import json
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from src.config import get_config
from src.security import require_write_permission
from src.utils import get_logger
from src.utils.shared_helpers import format_tool_response, get_safe_filename

logger = get_logger(__name__)


###
# [Database Utilities]
###

def get_database_path() -> Path:
    """
    獲取資料庫檔案路徑。
    
    Returns:
        資料庫 Path
    """
    config = get_config()
    db_url = config.database.url
    
    # 解析 SQLite URL
    if db_url.startswith("sqlite:///"):
        path = db_url.replace("sqlite:///", "")
        return Path(path).resolve()
    
    raise ValueError(f"不支援的資料庫類型: {db_url}")


def get_backup_directory() -> Path:
    """
    獲取備份目錄。
    
    Returns:
        備份目錄 Path
    """
    backup_dir = Path("./backups")
    backup_dir.mkdir(parents=True, exist_ok=True)
    return backup_dir.resolve()


def get_database_size(db_path: Path) -> int:
    """
    獲取資料庫檔案大小。
    
    Args:
        db_path: 資料庫路徑
    
    Returns:
        檔案大小（位元組）
    """
    if db_path.exists():
        return db_path.stat().st_size
    return 0


###
# [Backup Operations]
###

def backup_database(backup_name: str | None = None, compress: bool = True) -> dict[str, Any]:
    """
    備份資料庫。
    
    Args:
        backup_name: 備份名稱（可選）
        compress: 是否壓縮
    
    Returns:
        備份結果
    """
    db_path = get_database_path()
    backup_dir = get_backup_directory()
    
    if not db_path.exists():
        return {"success": False, "error": f"資料庫不存在: {db_path}"}
    
    # 生成備份檔名
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    if backup_name:
        safe_name = get_safe_filename(backup_name)
        base_name = f"{safe_name}_{timestamp}"
    else:
        base_name = f"backup_{timestamp}"
    
    backup_path = backup_dir / f"{base_name}.db"
    
    try:
        # 使用 SQLite 的備份 API 確保一致性
        source_conn = sqlite3.connect(str(db_path))
        dest_conn = sqlite3.connect(str(backup_path))
        
        source_conn.backup(dest_conn)
        
        source_conn.close()
        dest_conn.close()
        
        original_size = get_database_size(db_path)
        backup_size = get_database_size(backup_path)
        
        # 壓縮
        final_path = backup_path
        if compress:
            compressed_path = backup_path.with_suffix(".db.gz")
            with open(backup_path, "rb") as f_in:
                with gzip.open(compressed_path, "wb") as f_out:
                    shutil.copyfileobj(f_in, f_out)
            
            backup_path.unlink()  # 刪除未壓縮版本
            final_path = compressed_path
            backup_size = get_database_size(final_path)
        
        logger.info("database_backup_completed", path=str(final_path), size=backup_size)
        
        return {
            "success": True,
            "backup_path": str(final_path),
            "original_size_bytes": original_size,
            "backup_size_bytes": backup_size,
            "compressed": compress,
            "timestamp": timestamp,
        }
    except Exception as e:
        logger.error("database_backup_failed", error=str(e))
        return {"success": False, "error": str(e)}


def restore_database(backup_file: str, confirm: bool = False) -> dict[str, Any]:
    """
    從備份還原資料庫。
    
    Args:
        backup_file: 備份檔案路徑
        confirm: 必須為 True 才會執行
    
    Returns:
        還原結果
    """
    if not confirm:
        return {
            "success": False,
            "error": "安全確認失敗：請將 confirm 設為 true 以執行還原操作。此操作將覆蓋現有資料庫！",
        }
    
    backup_path = Path(backup_file).resolve()
    db_path = get_database_path()
    
    if not backup_path.exists():
        return {"success": False, "error": f"備份檔案不存在: {backup_path}"}
    
    try:
        # 先備份當前資料庫
        pre_restore_backup = backup_database(backup_name="pre_restore", compress=False)
        
        # 解壓縮（如需要）
        temp_db_path = backup_path
        if backup_path.suffix == ".gz":
            temp_db_path = backup_path.with_suffix("")
            with gzip.open(backup_path, "rb") as f_in:
                with open(temp_db_path, "wb") as f_out:
                    shutil.copyfileobj(f_in, f_out)
        
        # 還原
        source_conn = sqlite3.connect(str(temp_db_path))
        dest_conn = sqlite3.connect(str(db_path))
        
        # 清空目標資料庫並還原
        dest_cursor = dest_conn.cursor()
        dest_cursor.executescript("VACUUM;")  # 清理
        dest_conn.close()
        
        # 覆蓋
        shutil.copy2(temp_db_path, db_path)
        
        # 清理暫存
        source_conn.close()
        if temp_db_path != backup_path:
            temp_db_path.unlink()
        
        logger.info("database_restore_completed", from_backup=str(backup_path))
        
        return {
            "success": True,
            "restored_from": str(backup_path),
            "pre_restore_backup": pre_restore_backup.get("backup_path"),
            "restored_size_bytes": get_database_size(db_path),
        }
    except Exception as e:
        logger.error("database_restore_failed", error=str(e))
        return {"success": False, "error": str(e)}


def optimize_database() -> dict[str, Any]:
    """
    優化資料庫（VACUUM + 重建索引）。
    
    Returns:
        優化結果
    """
    db_path = get_database_path()
    
    if not db_path.exists():
        return {"success": False, "error": f"資料庫不存在: {db_path}"}
    
    try:
        size_before = get_database_size(db_path)
        
        conn = sqlite3.connect(str(db_path))
        cursor = conn.cursor()
        
        # VACUUM 壓縮資料庫
        cursor.execute("VACUUM;")
        
        # 重建索引
        cursor.execute("REINDEX;")
        
        # 分析統計資訊
        cursor.execute("ANALYZE;")
        
        conn.close()
        
        size_after = get_database_size(db_path)
        saved = size_before - size_after
        
        logger.info("database_optimize_completed", before=size_before, after=size_after)
        
        return {
            "success": True,
            "size_before_bytes": size_before,
            "size_after_bytes": size_after,
            "space_saved_bytes": saved,
            "space_saved_percent": round((saved / size_before) * 100, 2) if size_before > 0 else 0,
        }
    except Exception as e:
        logger.error("database_optimize_failed", error=str(e))
        return {"success": False, "error": str(e)}


###
# [Tool Registration]
###

def register_database_maintenance_tools(mcp_server: Any) -> int:
    """
    註冊資料庫維護相關的 MCP 工具。
    
    Args:
        mcp_server: MCP 伺服器實例
        
    Returns:
        int: 註冊的工具數量
    """
    
    @mcp_server.tool()
    async def backup_db(backup_name: str | None = None, compress: bool = True) -> str:
        """
        快速備份資料庫。
        
        建立資料庫的完整備份，支援壓縮以節省空間。
        備份檔案將儲存在 backups/ 目錄下。
        
        Args:
            backup_name: 備份檔案名稱 (預設自動加時間戳)
            compress: 是否壓縮 (預設 true)
        
        Returns:
            JSON 格式的備份結果，包含備份路徑與檔案大小
        """
        result = backup_database(backup_name, compress)
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @mcp_server.tool()
    @require_write_permission
    async def restore_db(backup_file: str, confirm: bool = False) -> str:
        """
        從備份檔案還原資料庫。
        
        警告：此操作將覆蓋現有資料庫！執行前會自動建立當前資料庫的備份。
        
        Args:
            backup_file: 備份檔案路徑
            confirm: 安全確認，必須為 true 才會執行
        
        Returns:
            JSON 格式的還原結果
        """
        result = restore_database(backup_file, confirm)
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    @mcp_server.tool()
    @require_write_permission
    async def optimize_db() -> str:
        """
        資料庫優化 (VACUUM / 重建索引)。
        
        執行 VACUUM 壓縮資料庫、REINDEX 重建索引，以及 ANALYZE 更新統計資訊。
        可有效減少資料庫檔案大小並提升查詢效能。
        
        Returns:
            JSON 格式的優化結果，包含優化前後的大小對比
        """
        result = optimize_database()
        return json.dumps(result, ensure_ascii=False, indent=2)
    
    logger.info("database_maintenance_tools_registered", tool_count=3)
    return 3
