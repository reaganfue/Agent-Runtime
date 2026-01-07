"""
數據庫工具模組
=============
提供 SQL 查詢、資料表管理與型別生成等 MCP 工具。
"""

import asyncio
import json
from pathlib import Path
from typing import Any

import aiosqlite

from src.config import get_config
from src.security import require_permission, require_write_permission, PermissionLevel
from src.middleware import protect_tool
from src.utils import get_logger
from src.utils.validators import SQLQueryInput

logger = get_logger(__name__)


class DatabaseManager:
    """
    數據庫管理器。
    
    封裝非同步 SQLite 操作，提供連接池與錯誤處理。
    
    Attributes:
        db_path: 數據庫檔案路徑
        _connection: 資料庫連接實例
    """
    
    def __init__(self, db_url: str | None = None):
        """
        初始化數據庫管理器。
        
        Args:
            db_url: 數據庫連接字串 (預設從配置讀取)
        """
        config = get_config()
        url = db_url or config.database.url
        
        # 解析 SQLite URL
        if url.startswith("sqlite:///"):
            self.db_path = Path(url.replace("sqlite:///", ""))
        else:
            self.db_path = Path(url)
        
        self._connection: aiosqlite.Connection | None = None
        logger.info("database_manager_initialized", db_path=str(self.db_path))
    
    async def connect(self) -> None:
        """
        建立資料庫連接。
        
        Raises:
            IOError: 當無法建立資料庫連接時拋出
        """
        try:
            # 確保目錄存在
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            
            self._connection = await aiosqlite.connect(self.db_path)
            self._connection.row_factory = aiosqlite.Row
            logger.info("database_connected", db_path=str(self.db_path))
        except Exception as e:
            logger.error("database_connection_failed", error=str(e), db_path=str(self.db_path))
            raise IOError(f"無法連接資料庫 {self.db_path}: {e}") from e
    
    async def disconnect(self) -> None:
        """關閉資料庫連接。"""
        if self._connection:
            await self._connection.close()
            self._connection = None
            logger.info("database_disconnected")
    
    async def execute_query(
        self, 
        query: str, 
        params: dict[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        """
        執行 SQL 查詢。
        
        Args:
            query: SQL 查詢語句
            params: 查詢參數
        
        Returns:
            查詢結果列表
        
        Raises:
            ValueError: 當 SQL 查詢驗證失敗時拋出
            RuntimeError: 當查詢執行失敗時拋出
        """
        if not self._connection:
            await self.connect()
        
        try:
            # 驗證查詢
            validated = SQLQueryInput(query=query, params=params)
            
            logger.debug("executing_query", query=validated.query[:100])
            
            async with self._connection.execute(
                validated.query, 
                validated.params or {}
            ) as cursor:
                rows = await cursor.fetchall()
                columns = [desc[0] for desc in cursor.description] if cursor.description else []
                
                results = [dict(zip(columns, row)) for row in rows]
                logger.info("query_executed", rows_returned=len(results))
                return results
        except ValueError:
            raise  # 重新拋出驗證錯誤
        except Exception as e:
            logger.error("query_execution_failed", error=str(e), query=query[:50])
            raise RuntimeError(f"SQL 查詢執行失敗: {e}") from e
    
    async def execute_write(
        self, 
        query: str, 
        params: dict[str, Any] | None = None
    ) -> int:
        """
        執行寫入操作 (INSERT/UPDATE/DELETE)。
        
        Args:
            query: SQL 語句
            params: 查詢參數
        
        Returns:
            受影響的列數
        """
        if not self._connection:
            await self.connect()
        
        validated = SQLQueryInput(query=query, params=params)
        
        logger.debug("executing_write", query=validated.query[:100])
        
        async with self._connection.execute(
            validated.query,
            validated.params or {}
        ) as cursor:
            await self._connection.commit()
            affected = cursor.rowcount
            logger.info("write_executed", rows_affected=affected)
            return affected
    
    async def get_schema(self) -> list[dict[str, Any]]:
        """
        獲取資料庫結構。
        
        Returns:
            資料表與欄位資訊列表
        """
        tables = await self.execute_query(
            "SELECT name, sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )
        
        schema = []
        for table in tables:
            columns = await self.execute_query(f"PRAGMA table_info({table['name']})")
            schema.append({
                "table_name": table["name"],
                "create_sql": table["sql"],
                "columns": columns,
            })
        
        return schema
    
    def generate_typescript_types(self, schema: list[dict[str, Any]]) -> str:
        """
        根據資料庫結構生成 TypeScript 型別定義。
        
        Args:
            schema: 資料庫結構資訊
        
        Returns:
            TypeScript 型別定義字串
        """
        type_map = {
            "INTEGER": "number",
            "REAL": "number",
            "TEXT": "string",
            "BLOB": "Uint8Array",
            "NULL": "null",
        }
        
        lines = [
            "// 自動生成的 TypeScript 型別定義",
            f"// 生成時間: {asyncio.get_event_loop().time()}",
            "",
        ]
        
        for table in schema:
            interface_name = "".join(
                word.capitalize() for word in table["table_name"].split("_")
            )
            
            lines.append(f"export interface {interface_name} {{")
            
            for col in table["columns"]:
                col_type = type_map.get(col["type"].upper(), "unknown")
                nullable = "| null" if not col["notnull"] else ""
                lines.append(f"  {col['name']}: {col_type}{nullable};")
            
            lines.append("}")
            lines.append("")
        
        return "\n".join(lines)


# 模組級別的資料庫管理器實例
_db_manager: DatabaseManager | None = None


async def get_db_manager() -> DatabaseManager:
    """獲取資料庫管理器單例。"""
    global _db_manager
    if _db_manager is None:
        _db_manager = DatabaseManager()
        await _db_manager.connect()
    return _db_manager


def register_database_tools(mcp_server: Any) -> int:
    """
    註冊數據庫相關的 MCP 工具。
    
    Args:
        mcp_server: MCP 伺服器實例
    """
    
    @mcp_server.tool()
    async def execute_sql(query: str, params: str | None = None) -> str:
        """
        執行 SQL 查詢並返回結果。
        
        適用於 SELECT 查詢操作。對於 INSERT/UPDATE/DELETE，
        請使用 execute_sql_write 工具。
        
        Args:
            query: SQL 查詢語句
            params: JSON 格式的查詢參數 (可選)
        
        Returns:
            JSON 格式的查詢結果
        """
        db = await get_db_manager()
        parsed_params = json.loads(params) if params else None
        results = await db.execute_query(query, parsed_params)
        return json.dumps(results, ensure_ascii=False, indent=2)
    
    @mcp_server.tool()
    async def execute_sql_write(query: str, params: str | None = None) -> str:
        """
        執行寫入操作 (INSERT/UPDATE/DELETE)。
        
        此工具需要寫入權限。在唯讀模式下無法使用。
        危險操作（DROP TABLE, TRUNCATE 等）會被中間件放攔。
        
        Args:
            query: SQL 語句
            params: JSON 格式的查詢參數 (可選)
        
        Returns:
            JSON 格式的操作結果，包含受影響的列數
        """
        # 手動檢查權限 (Workaround for Decorator issue)
        from src.security import SecurityContext, check_permission, PermissionLevel
        ctx = SecurityContext.from_config()
        check_permission(ctx, PermissionLevel.WRITE)
        
        db = await get_db_manager()
        parsed_params = json.loads(params) if params else None
        affected = await db.execute_write(query, parsed_params)
        return json.dumps({
            "success": True,
            "rows_affected": affected,
        }, ensure_ascii=False)
    
    @mcp_server.tool()
    async def get_database_schema() -> str:
        """
        獲取資料庫完整結構。
        
        返回所有資料表及其欄位定義。
        
        Returns:
            JSON 格式的資料庫結構
        """
        db = await get_db_manager()
        schema = await db.get_schema()
        return json.dumps(schema, ensure_ascii=False, indent=2)
    
    @mcp_server.tool()
    async def generate_types() -> str:
        """
        根據資料庫結構生成 TypeScript 型別定義。
        
        自動將 SQLite 型別轉換為對應的 TypeScript 型別。
        
        Returns:
            TypeScript 型別定義程式碼
        """
        db = await get_db_manager()
        schema = await db.get_schema()
        return db.generate_typescript_types(schema)
    
    @mcp_server.tool()
    async def create_table(
        table_name: str,
        columns: str,
    ) -> str:
        """
        建立新的資料表。
        
        Args:
            table_name: 資料表名稱
            columns: JSON 格式的欄位定義，例如：
                     [{"name": "id", "type": "INTEGER", "primary_key": true},
                      {"name": "title", "type": "TEXT", "nullable": false}]
        
        Returns:
            建立結果
        """
        # Manual Security Check
        from src.security import SecurityContext, check_permission, PermissionLevel
        ctx = SecurityContext.from_config()
        check_permission(ctx, PermissionLevel.WRITE)

        db = await get_db_manager()
        
        # 解析欄位定義
        cols = json.loads(columns)
        col_defs = []
        
        for col in cols:
            parts = [col["name"], col["type"]]
            if col.get("primary_key"):
                parts.append("PRIMARY KEY")
            if col.get("autoincrement"):
                parts.append("AUTOINCREMENT")
            if not col.get("nullable", True):
                parts.append("NOT NULL")
            if "default" in col:
                parts.append(f"DEFAULT {col['default']}")
            
            col_defs.append(" ".join(parts))
        
        sql = f"CREATE TABLE IF NOT EXISTS {table_name} ({', '.join(col_defs)})"
        await db.execute_write(sql)
        
        return json.dumps({
            "success": True,
            "message": f"資料表 '{table_name}' 建立成功",
            "sql": sql,
        }, ensure_ascii=False)
    
    logger.info("database_tools_registered", tool_count=5)
    return 5
