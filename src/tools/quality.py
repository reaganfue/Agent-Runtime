"""
品質控制工具
====================
提供用於強制執行編碼標準、運行測試和分析依賴關係的工具。
工業級：實現了「策略即程式碼」和「自動化驗證」。
"""

import ast
import json
import re
import subprocess
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.config import get_config
from src.utils import get_logger

logger = get_logger(__name__)

# Constants
PROJECT_ROOT = Path(os.getcwd())
DOCS_DIR = PROJECT_ROOT / "docs"
STANDARD_DOC = DOCS_DIR / "CODING_STANDARD.md"

def run_tests_logic(target: str = "tests") -> Dict[str, Any]:
    """Internal logic for running tests, reusable by other modules."""
    try:
        cmd = ["pytest", target, "-q", "--tb=no"]
        result = subprocess.run(
            cmd, 
            cwd=PROJECT_ROOT, 
            capture_output=True, 
            text=True
        )
        
        output = result.stdout + result.stderr
        status = "passed" if result.returncode == 0 else "failed"
        
        summary = ""
        lines = output.strip().split('\n')
        if lines:
            summary = lines[-1]
            
        return {
            "status": status,
            "target": target,
            "return_code": result.returncode,
            "summary": summary,
            "raw_output": output[:2000]
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}


async def validate_code_style_logic(file_path: str) -> str:
    """Internal logic for code style validation."""
    try:
        target_path = PROJECT_ROOT / file_path.lstrip("/\\")
        if not target_path.exists():
            return f"Error: File not found: {file_path}"
            
        if target_path.suffix != ".py":
            return "Skipped: Only Python files are validated."
            
        with open(target_path, "r", encoding="utf-8") as f:
            content = f.read()
            
        # Regex to find standard headers: ###\n# [Section Name]\n###
        header_pattern = re.compile(r"###\s*\n#\s*\[(.*?)\]\s*\n###", re.MULTILINE)
        matches = header_pattern.findall(content)
        
        if not matches:
            return json.dumps({
                "status": "failed",
                "file": file_path,
                "message": "No Industrial Section Headers found.",
                "suggestion": "Please add headers like '### # [Imports] ###' to structure your code."
            }, indent=2)
            
        return json.dumps({
            "status": "passed",
            "file": file_path,
            "sections_found": matches,
            "message": f"Found {len(matches)} valid section headers."
        }, indent=2)
        
    except Exception as e:
        return f"Validation Error: {str(e)}"

def register_quality_tools(mcp_server: Any) -> int:
    """
    Register Quality Control tools.
    """
    
    @mcp_server.tool()
    async def validate_code_style(file_path: str) -> str:
        """
        驗證 Python 檔案是否符合工業級編碼標準。
        
        檢查項目：
        - 是否存在 '### # [Section]' 區塊標頭。
        
        Args:
            file_path: 檔案相對路徑 (例如 'src/server.py')
            
        Returns:
            驗證報告
        """
        return await validate_code_style_logic(file_path)

    @mcp_server.tool()
    async def get_coding_standard() -> str:
        """
        獲取當前的編碼標準摘要。
        使用此工具了解所需的檔案結構和除錯工作流程。
        """
        if not STANDARD_DOC.exists():
            return "Error: CODING_STANDARD.md not found in docs/."
            
        try:
            with open(STANDARD_DOC, "r", encoding="utf-8") as f:
                content = f.read()
            return content
        except Exception as e:
            return f"Error reading standard: {str(e)}"

    @mcp_server.tool()
    async def run_tests(target: str = "tests") -> str:
        """
        使用 pytest 執行自動化測試。
        
        Args:
            target: 要測試的目錄或檔案 (預設: "tests")
            
        Returns:
            測試結果的 JSON 摘要
        """
        result = run_tests_logic(target)
        if result.get("status") == "error":
            return f"Test Execution Failed: {result.get('message')}"
        return json.dumps(result, indent=2, ensure_ascii=False)

    @mcp_server.tool()
    async def analyze_dependencies(file_path: str) -> str:
        """
        分析 Python 檔案的導入和依賴關係。
        
        Args:
            file_path: Python 檔案的相對路徑
            
        Returns:
            已導入模組的列表
        """
        try:
            target_path = PROJECT_ROOT / file_path.lstrip("/\\")
            if not target_path.exists():
                return f"Error: File not found: {file_path}"
                
            with open(target_path, "r", encoding="utf-8") as f:
                tree = ast.parse(f.read(), filename=str(target_path))
                
            imports = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        imports.append(alias.name)
                elif isinstance(node, ast.ImportFrom):
                    module = node.module or ""
                    imports.append(module)
            
            return json.dumps({
                "file": file_path,
                "imports": sorted(list(set(imports))),
                "count": len(imports)
            }, indent=2)
            
        except Exception as e:
            return f"Analysis Failed: {str(e)}"

    logger.info("quality_tools_registered", tool_count=4)
    return 4
