"""
共用輔助函數模組
===============
統一抽取重複的輔助邏輯，提供標準化的工具回應格式與驗證功能。
"""

import json
import os
from pathlib import Path
from typing import Any

from src.utils import get_logger

logger = get_logger(__name__)


###
# [JSON 處理]
###

def safe_json_parse(text: str, default: Any = None) -> Any:
    """
    安全解析 JSON 字串。
    
    Args:
        text: JSON 字串
        default: 解析失敗時的預設值
    
    Returns:
        解析結果或預設值
    """
    try:
        return json.loads(text)
    except (json.JSONDecodeError, TypeError) as e:
        logger.warning("json_parse_failed", error=str(e), text_preview=text[:100] if text else None)
        return default


def safe_json_dumps(obj: Any, indent: int = 2) -> str:
    """
    安全序列化為 JSON 字串。
    
    Args:
        obj: 要序列化的物件
        indent: 縮排空格數
    
    Returns:
        JSON 字串
    """
    try:
        return json.dumps(obj, ensure_ascii=False, indent=indent, default=str)
    except (TypeError, ValueError) as e:
        logger.error("json_dumps_failed", error=str(e))
        return json.dumps({"error": str(e)})


###
# [工具回應格式化]
###

def format_tool_response(
    success: bool,
    data: Any = None,
    message: str | None = None,
    error: str | None = None,
) -> str:
    """
    標準化工具回應格式。
    
    Args:
        success: 操作是否成功
        data: 回應資料
        message: 成功訊息
        error: 錯誤訊息
    
    Returns:
        JSON 格式的標準化回應
    """
    response = {"success": success}
    
    if data is not None:
        response["data"] = data
    if message:
        response["message"] = message
    if error:
        response["error"] = error
    
    return safe_json_dumps(response)


def format_list_response(items: list[Any], total: int | None = None) -> str:
    """
    格式化列表回應。
    
    Args:
        items: 項目列表
        total: 總數（可選，用於分頁）
    
    Returns:
        JSON 格式的列表回應
    """
    response = {
        "items": items,
        "count": len(items),
    }
    if total is not None:
        response["total"] = total
    
    return safe_json_dumps(response)


###
# [路徑驗證]
###

def validate_file_path(
    path: str,
    must_exist: bool = True,
    must_be_file: bool = False,
    must_be_dir: bool = False,
    allowed_extensions: list[str] | None = None,
) -> tuple[bool, str | Path]:
    """
    驗證檔案路徑。
    
    Args:
        path: 要驗證的路徑
        must_exist: 路徑必須存在
        must_be_file: 必須是檔案
        must_be_dir: 必須是目錄
        allowed_extensions: 允許的副檔名列表
    
    Returns:
        (是否有效, 錯誤訊息或 Path 物件)
    """
    try:
        p = Path(path).resolve()
    except Exception as e:
        return False, f"無效的路徑格式: {e}"
    
    if must_exist and not p.exists():
        return False, f"路徑不存在: {p}"
    
    if must_be_file and p.exists() and not p.is_file():
        return False, f"不是檔案: {p}"
    
    if must_be_dir and p.exists() and not p.is_dir():
        return False, f"不是目錄: {p}"
    
    if allowed_extensions:
        ext = p.suffix.lower()
        if ext not in [e.lower() if e.startswith('.') else f'.{e.lower()}' for e in allowed_extensions]:
            return False, f"不允許的副檔名 {ext}，允許: {allowed_extensions}"
    
    return True, p


def get_project_root() -> Path:
    """
    獲取專案根目錄。
    
    Returns:
        專案根目錄 Path
    """
    # 從當前工作目錄向上搜尋包含 pyproject.toml 的目錄
    current = Path.cwd()
    
    for parent in [current] + list(current.parents):
        if (parent / "pyproject.toml").exists():
            return parent
        if (parent / ".git").exists():
            return parent
    
    # 預設返回當前目錄
    return current


###
# [字串處理]
###

def truncate_text(text: str, max_length: int = 200, suffix: str = "...") -> str:
    """
    截斷過長文字。
    
    Args:
        text: 原始文字
        max_length: 最大長度
        suffix: 截斷後綴
    
    Returns:
        截斷後的文字
    """
    if len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix


def normalize_line_endings(text: str) -> str:
    """
    統一換行符號為 LF。
    
    Args:
        text: 原始文字
    
    Returns:
        統一換行符號後的文字
    """
    return text.replace('\r\n', '\n').replace('\r', '\n')


###
# [環境偵測]
###

def is_running_in_ci() -> bool:
    """
    檢測是否在 CI 環境中運行。
    
    Returns:
        是否在 CI 環境
    """
    ci_env_vars = ['CI', 'GITHUB_ACTIONS', 'GITLAB_CI', 'JENKINS_URL', 'TRAVIS']
    return any(os.environ.get(var) for var in ci_env_vars)


def get_safe_filename(name: str) -> str:
    """
    將字串轉換為安全的檔案名稱。
    
    Args:
        name: 原始名稱
    
    Returns:
        安全的檔案名稱
    """
    # 移除或替換不安全字元
    unsafe_chars = '<>:"/\\|?*'
    for char in unsafe_chars:
        name = name.replace(char, '_')
    return name.strip()
