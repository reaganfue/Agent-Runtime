"""
輸入驗證器模組
=============
提供通用的輸入驗證功能，確保資料完整性與安全性。
"""

import re
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, field_validator


class SQLQueryInput(BaseModel):
    """
    SQL 查詢驗證器。
    
    Attributes:
        query: SQL 查詢語句
        params: 查詢參數（防止 SQL 注入）
    """
    
    query: str = Field(..., min_length=1, max_length=10000, description="SQL 查詢語句")
    params: dict[str, Any] | None = Field(default=None, description="查詢參數")
    
    @field_validator("query")
    @classmethod
    def validate_query(cls, v: str) -> str:
        """
        驗證 SQL 查詢的基本安全性。
        
        禁止危險操作如 DROP DATABASE、TRUNCATE 等。
        """
        dangerous_patterns = [
            r"\bDROP\s+DATABASE\b",
            r"\bTRUNCATE\s+TABLE\b",
            r";\s*DROP\b",
            r"--",  # SQL 註解可能被利用
        ]
        
        query_upper = v.upper()
        for pattern in dangerous_patterns:
            if re.search(pattern, query_upper, re.IGNORECASE):
                raise ValueError(f"偵測到潛在危險的 SQL 模式: {pattern}")
        
        return v.strip()


class FilePathInput(BaseModel):
    """
    檔案路徑驗證器。
    
    Attributes:
        path: 檔案路徑
        must_exist: 路徑是否必須存在
    """
    
    path: str = Field(..., min_length=1, description="檔案路徑")
    must_exist: bool = Field(default=False, description="是否必須存在")
    
    @field_validator("path")
    @classmethod
    def validate_path(cls, v: str) -> str:
        """
        驗證路徑安全性，防止目錄遍歷攻擊。
        """
        # 禁止路徑遍歷符號
        if ".." in v:
            raise ValueError("路徑不得包含 '..' 目錄遍歷符號")
        
        # 正規化路徑
        normalized = Path(v).resolve()
        return str(normalized)
    
    def get_path(self) -> Path:
        """獲取 Path 物件。"""
        path = Path(self.path)
        if self.must_exist and not path.exists():
            raise FileNotFoundError(f"路徑不存在: {self.path}")
        return path


class URLInput(BaseModel):
    """
    URL 驗證器。
    
    Attributes:
        url: 網址
        allowed_schemes: 允許的協議
    """
    
    url: str = Field(..., min_length=1, description="網址")
    allowed_schemes: list[str] = Field(
        default=["http", "https"],
        description="允許的協議"
    )
    
    @field_validator("url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        """驗證 URL 格式。"""
        from urllib.parse import urlparse
        
        parsed = urlparse(v)
        if not parsed.scheme or not parsed.netloc:
            raise ValueError(f"無效的 URL 格式: {v}")
        
        return v


class ElementSelectorInput(BaseModel):
    """
    DOM 元素選擇器驗證器。
    
    Attributes:
        selector: CSS 選擇器或 XPath
        selector_type: 選擇器類型
    """
    
    selector: str = Field(..., min_length=1, max_length=500, description="選擇器")
    selector_type: str = Field(default="css", pattern="^(css|xpath)$", description="選擇器類型")
    
    @field_validator("selector")
    @classmethod
    def validate_selector(cls, v: str) -> str:
        """基本選擇器驗證。"""
        # 禁止可能的腳本注入
        if "<script" in v.lower() or "javascript:" in v.lower():
            raise ValueError("選擇器包含非法內容")
        return v.strip()


def validate_read_only_operation(operation_type: str, is_read_only: bool) -> None:
    """
    驗證操作是否符合唯讀模式。
    
    Args:
        operation_type: 操作類型 (read/write)
        is_read_only: 是否處於唯讀模式
    
    Raises:
        PermissionError: 當唯讀模式下嘗試寫入操作
    """
    if is_read_only and operation_type == "write":
        raise PermissionError("伺服器處於唯讀模式，無法執行寫入操作")
