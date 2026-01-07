"""
搜尋增強工具
=======================
提供專案範圍的搜尋和取代功能。
工業級：高性能、正則表達式支持和乾運行安全性。
"""

import json
import re
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from src.utils import get_logger

logger = get_logger(__name__)
PROJECT_ROOT = Path(os.getcwd())

# Performance and Safety limits
MAX_FILE_SIZE_MB = 10
EXCLUDE_DIRS = {".git", ".idea", "__pycache__", "venv", "env", "node_modules", ".ai"}
TEXT_EXTENSIONS = {".py", ".md", ".txt", ".json", ".js", ".ts", ".html", ".css", ".xml", ".yaml", ".yml", ".toml", ".bat", ".sh"}

def is_text_file(path: Path) -> bool:
    """Check if file is safely searchable text file."""
    return (
        path.suffix.lower() in TEXT_EXTENSIONS and
        path.stat().st_size < MAX_FILE_SIZE_MB * 1024 * 1024
    )

def register_search_tools(mcp_server: Any) -> int:
    """
    Register Search Enhancement tools.
    """
    
    @mcp_server.tool()
    async def search_in_files(
        pattern: str, 
        extensions: Optional[List[str]] = None, 
        exclude_dirs: Optional[List[str]] = None
    ) -> str:
        """
        在整個專案中搜尋字串或正則表達式。
        
        Args:
            pattern: 搜尋模式 (支援 Python Regex)
            extensions: 限制副檔名 (例如 [".py", ".md"])，預設為常用文字檔
            exclude_dirs: 額外排除的目錄 (預設排除 .git, __pycache__ 等)
            
        Returns:
            匹配結果列表 (檔案路徑, 行號, 內容)
        """
        results = []
        excludes = EXCLUDE_DIRS.union(set(exclude_dirs or []))
        exts = set(extensions) if extensions else TEXT_EXTENSIONS
        
        try:
            regex = re.compile(pattern)
        except re.error as e:
            return f"Invalid regex pattern: {e}"
            
        search_count = 0
        file_count = 0
        
        for root, dirs, files in os.walk(PROJECT_ROOT):
            # Prune directories
            dirs[:] = [d for d in dirs if d not in excludes]
            
            for file in files:
                file_path = Path(root) / file
                if file_path.suffix.lower() not in exts:
                    continue
                    
                if not is_text_file(file_path):
                    continue
                    
                file_count += 1
                try:
                    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                        lines = f.readlines()
                        
                    for i, line in enumerate(lines):
                        if regex.search(line):
                            results.append({
                                "file": str(file_path.relative_to(PROJECT_ROOT)),
                                "line": i + 1,
                                "content": line.strip()[:200]  # Limit content length
                            })
                            search_count += 1
                            
                    if search_count >= 1000:  # Hard limit
                        break
                except Exception:
                    continue
            
            if search_count >= 1000:
                break
                
        return json.dumps({
            "status": "success",
            "matches_count": len(results),
            "files_scanned": file_count,
            "results": results[:50],  # Return limited results to avoid token overflow
            "note": "Result limited to first 50 matches" if len(results) > 50 else ""
        }, indent=2, ensure_ascii=False)

    @mcp_server.tool()
    async def replace_in_files(
        search: str, 
        replace: str, 
        file_pattern: str = "**/*",
        dry_run: bool = True
    ) -> str:
        """
        批量替換字串 (Refactoring Helper)。
        
        Args:
            search: 要搜尋的字串 (Regex string)
            replace: 替換成的字串 (可使用 group references 如 \1)
            file_pattern: 檔案過濾模式 (Glob)，例如 "src/**/*.py"
            dry_run: 是否只預覽不實際執行 (True/False)
            
        Returns:
            受影響的檔案列表與預覽
        """
        changes = []
        try:
            regex = re.compile(search)
        except re.error as e:
            return f"Invalid regex pattern: {e}"
            
        # Find files matching pattern
        for file_path in PROJECT_ROOT.glob(file_pattern):
            if not file_path.is_file() or not is_text_file(file_path):
                continue
                
            # Skip if in excluded dir
            if any(part in EXCLUDE_DIRS for part in file_path.parts):
                continue

            try:
                with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                    content = f.read()
                    
                if regex.search(content):
                    new_content = regex.sub(replace, content)
                    if new_content != content:
                        changes.append(str(file_path.relative_to(PROJECT_ROOT)))
                        
                        if not dry_run:
                            with open(file_path, "w", encoding="utf-8") as f:
                                f.write(new_content)
            except Exception as e:
                logger.warning("replace_error", file=str(file_path), error=str(e))
                continue
                
        return json.dumps({
            "status": "success",
            "mode": "dry_run" if dry_run else "live",
            "files_affected_count": len(changes),
            "files_affected": changes
        }, indent=2, ensure_ascii=False)

    logger.info("search_tools_registered", tool_count=2)
    return 2
