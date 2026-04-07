"""
複合資料庫工具 (Composite Database Tool)
======================================
整合所有資料庫相關操作的複合工具 (Router Pattern)。
整合項目: database, maintenance, migration, export
"""

###
# [Imports]
###
import asyncio
import json
from typing import Any, Dict, Literal

from src.utils import get_logger
from src.tools.database import get_db_manager
from src.tools.database_maintenance import backup_database, restore_database, optimize_database
from src.tools.migration import get_migration_manager
from src.tools.export import export_table_csv, export_table_json, export_query_result

logger = get_logger(__name__)

DatabaseAction = Literal[
    "query", 
    "write", 
    "schema", 
    "backup", 
    "restore", 
    "optimize",
    "migration_status",
    "migrate",
    "rollback",
    "export"
]

async def _handle_query(params: Dict[str, Any]) -> Dict[str, Any]:
    query = params.get("query")
    if not query:
        raise ValueError("動作 'query' 需要參數 'query'")
    
    db = await get_db_manager()
    results = await db.execute_query(
        query, 
        params.get("params"),
        explain=params.get("explain", False)
    )
    return results # execute_query now returns a rich dict, so just return it directly

async def _handle_write(params: Dict[str, Any]) -> Dict[str, Any]:
    query = params.get("query")
    if not query:
        raise ValueError("動作 'write' 需要參數 'query'")
    
    db = await get_db_manager()
    result = await db.execute_write(
        query, 
        params.get("params"),
        confirm_destructive=params.get("confirm_destructive", False),
        dry_run=params.get("dry_run", False)
    )
    return result

async def _handle_schema(params: Dict[str, Any]) -> Dict[str, Any]:
    db = await get_db_manager()
    schema = await db.get_schema()
    
    fmt = params.get("format")
    if fmt in ["mermaid", "markdown"]:
        viz = db.get_visualization(schema, fmt)
        return {"schema": schema, "visualization": viz, "format": fmt}
        
    return {"schema": schema}

async def _handle_backup(params: Dict[str, Any]) -> Dict[str, Any]:
    return await asyncio.to_thread(
        backup_database,
        backup_name=params.get("backup_name"),
        compress=params.get("compress", True)
    )

async def _handle_restore(params: Dict[str, Any]) -> Dict[str, Any]:
    backup_file = params.get("backup_file")
    if not backup_file:
        raise ValueError("動作 'restore' 需要參數 'backup_file'")
        
    return await asyncio.to_thread(
        restore_database,
        backup_file=backup_file,
        confirm=params.get("confirm", False)
    )

async def _handle_optimize(params: Dict[str, Any]) -> Dict[str, Any]:
    return await asyncio.to_thread(optimize_database)

async def _handle_migration_status(params: Dict[str, Any]) -> Dict[str, Any]:
    mgr = await get_migration_manager()
    pending = await mgr.get_pending_migrations()
    applied = await mgr.get_applied_migrations()
    return {
        "status": "ok",
        "pending": [m.dict() for m in pending],
        "applied": [m.dict() for m in applied]
    }

async def _handle_migrate(params: Dict[str, Any]) -> Dict[str, Any]:
    mgr = await get_migration_manager()
    migration_id = params.get("migration_id")
    if migration_id:
        result = await mgr.apply_migration(migration_id)
        return {"result": result}
    else:
        summary = await mgr.apply_all_pending()
        return {"summary": summary}

async def _handle_rollback(params: Dict[str, Any]) -> Dict[str, Any]:
    mgr = await get_migration_manager()
    migration_id = params.get("migration_id")
    if not migration_id:
        raise ValueError("動作 'rollback' 需要參數 'migration_id'")
    
    result = await mgr.rollback_migration(migration_id)
    return {"result": result}

async def _handle_export(params: Dict[str, Any]) -> Dict[str, Any]:
    table_name = params.get("table_name")
    query = params.get("query")
    fmt = params.get("format", "csv")
    
    if not table_name and not query:
        raise ValueError("動作 'export' 需要提供 'table_name' 或 'query'")
    
    if table_name:
        if fmt == "json":
            return await export_table_json(table_name)
        else:
            return await export_table_csv(table_name)
    else:
        return await export_query_result(query, fmt)


def register_database_tool(mcp_server: Any) -> int:
    
    @mcp_server.tool()
    async def database_tool(
        action: DatabaseAction,
        params: Dict[str, Any] = {}
    ) -> str:
        """
        [Composite Database Tool] 資料庫操作工具。
        
        Actions:
            - query: 執行 SQL 查詢 (params: {query, params?, explain?})
            - write: 執行寫入/更新 (params: {query, params?, dry_run?, confirm_destructive?})
            - schema: 獲取資料庫結構 (params: {format?: 'json'|'mermaid'|'markdown'})
            - backup: 備份資料庫 (params: {backup_name?, compress?})
            - restore: 還原資料庫 (params: {backup_file, confirm})
            - optimize: 優化資料庫 (VACUUM/REINDEX)
            - migration_status: 查看遷移狀態
            - migrate: 執行遷移 (params: {migration_id?})
            - rollback: 回滾遷移 (params: {migration_id})
            - export: 匯出資料 (params: {table_name|query, format?})
        """
        handlers = {
            "query": _handle_query,
            "write": _handle_write,
            "schema": _handle_schema,
            "backup": _handle_backup,
            "restore": _handle_restore,
            "optimize": _handle_optimize,
            "migration_status": _handle_migration_status,
            "migrate": _handle_migrate,
            "rollback": _handle_rollback,
            "export": _handle_export
        }
        
        handler = handlers.get(action)
        if not handler:
            return json.dumps({
                "status": "error",
                "error": f"Unknown action: {action}"
            }, ensure_ascii=False)
            
        try:
            result = await handler(params)
            return json.dumps({
                "status": "success",
                "action": action,
                "data": result
            }, ensure_ascii=False, indent=2)
            
        except Exception as e:
            logger.error("database_tool_error", action=action, error=str(e))
            return json.dumps({
                "status": "error",
                "action": action,
                "error": str(e)
            }, ensure_ascii=False)

    return 1
