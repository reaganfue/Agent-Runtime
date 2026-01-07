"""
進階程式碼分析工具模組
===================
提供安全掃描、複雜度分析與死碼偵測等 MCP 工具。
"""

import ast
import json
import os
import re
from pathlib import Path
from typing import Any

from src.config import get_config
from src.utils import get_logger
from src.utils.shared_helpers import (
    format_tool_response,
    validate_file_path,
    get_project_root,
)

logger = get_logger(__name__)


###
# [Security Scanner]
###

# 常見安全問題模式
SECURITY_PATTERNS = [
    {
        "id": "HARDCODED_SECRET",
        "pattern": r"(password|secret|api_key|token|credential)\s*=\s*['\"][^'\"]+['\"]",
        "severity": "HIGH",
        "description": "硬編碼的敏感資訊",
    },
    {
        "id": "SQL_INJECTION",
        "pattern": r"execute\s*\(\s*['\"].*%s.*['\"]",
        "severity": "HIGH",
        "description": "潛在的 SQL 注入漏洞",
    },
    {
        "id": "EVAL_USAGE",
        "pattern": r"eval\s*\(",
        "severity": "MEDIUM",
        "description": "使用 eval() 函數",
    },
    {
        "id": "EXEC_USAGE",
        "pattern": r"exec\s*\(",
        "severity": "MEDIUM",
        "description": "使用 exec() 函數",
    },
    {
        "id": "SHELL_INJECTION",
        "pattern": r"subprocess\.(call|run|Popen)\s*\([^)]*shell\s*=\s*True",
        "severity": "HIGH",
        "description": "Shell 命令注入風險",
    },
    {
        "id": "DEBUG_MODE",
        "pattern": r"DEBUG\s*=\s*True",
        "severity": "LOW",
        "description": "Debug 模式開啟",
    },
    {
        "id": "INSECURE_HASH",
        "pattern": r"(md5|sha1)\s*\(",
        "severity": "MEDIUM",
        "description": "使用不安全的雜湊演算法",
    },
]


def scan_file_for_security_issues(file_path: Path) -> list[dict[str, Any]]:
    """
    掃描單一檔案的安全問題。
    
    Args:
        file_path: 檔案路徑
    
    Returns:
        發現的問題列表
    """
    issues = []
    
    try:
        content = file_path.read_text(encoding="utf-8")
        lines = content.split("\n")
        
        for pattern_info in SECURITY_PATTERNS:
            pattern = re.compile(pattern_info["pattern"], re.IGNORECASE)
            
            for line_num, line in enumerate(lines, 1):
                if pattern.search(line):
                    issues.append({
                        "file": str(file_path),
                        "line": line_num,
                        "rule_id": pattern_info["id"],
                        "severity": pattern_info["severity"],
                        "description": pattern_info["description"],
                        "code_snippet": line.strip()[:100],
                    })
    except Exception as e:
        logger.warning("security_scan_file_failed", file=str(file_path), error=str(e))
    
    return issues


###
# [Complexity Analyzer]
###

class ComplexityVisitor(ast.NodeVisitor):
    """
    AST 訪問器：計算圈複雜度 (Cyclomatic Complexity)。
    """
    
    def __init__(self):
        self.functions: list[dict[str, Any]] = []
        self._current_complexity = 0
        self._current_function = None
    
    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._analyze_function(node)
        
    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._analyze_function(node)
    
    def _analyze_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        """分析函式複雜度。"""
        complexity = 1  # 基礎複雜度
        
        for child in ast.walk(node):
            # 分支結構增加複雜度
            if isinstance(child, (ast.If, ast.While, ast.For, ast.AsyncFor)):
                complexity += 1
            elif isinstance(child, ast.ExceptHandler):
                complexity += 1
            elif isinstance(child, (ast.And, ast.Or)):
                complexity += 1
            elif isinstance(child, ast.comprehension):
                complexity += 1
            elif isinstance(child, ast.Assert):
                complexity += 1
        
        self.functions.append({
            "name": node.name,
            "line": node.lineno,
            "complexity": complexity,
        })
        
        # 繼續訪問內部定義
        self.generic_visit(node)


def analyze_file_complexity(file_path: Path, threshold: int = 10) -> dict[str, Any]:
    """
    分析檔案中函式的圈複雜度。
    
    Args:
        file_path: Python 檔案路徑
        threshold: 複雜度警告閾值
    
    Returns:
        複雜度分析報告
    """
    try:
        content = file_path.read_text(encoding="utf-8")
        tree = ast.parse(content)
        
        visitor = ComplexityVisitor()
        visitor.visit(tree)
        
        high_complexity = [f for f in visitor.functions if f["complexity"] >= threshold]
        
        return {
            "file": str(file_path),
            "functions": visitor.functions,
            "total_functions": len(visitor.functions),
            "high_complexity_count": len(high_complexity),
            "high_complexity_functions": high_complexity,
            "average_complexity": (
                sum(f["complexity"] for f in visitor.functions) / len(visitor.functions)
                if visitor.functions else 0
            ),
        }
    except SyntaxError as e:
        return {
            "file": str(file_path),
            "error": f"語法錯誤: {e}",
        }
    except Exception as e:
        return {
            "file": str(file_path),
            "error": str(e),
        }


###
# [Dead Code Finder]
###

class DefinitionCollector(ast.NodeVisitor):
    """
    AST 訪問器：收集所有函式與類別定義。
    """
    
    def __init__(self):
        self.definitions: dict[str, dict[str, Any]] = {}
        self.references: set[str] = set()
    
    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        # 跳過以底線開頭的私有函式和 dunder 方法
        if not node.name.startswith('_'):
            self.definitions[node.name] = {
                "type": "function",
                "line": node.lineno,
            }
        self.generic_visit(node)
    
    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        if not node.name.startswith('_'):
            self.definitions[node.name] = {
                "type": "async_function",
                "line": node.lineno,
            }
        self.generic_visit(node)
    
    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        if not node.name.startswith('_'):
            self.definitions[node.name] = {
                "type": "class",
                "line": node.lineno,
            }
        self.generic_visit(node)
    
    def visit_Name(self, node: ast.Name) -> None:
        self.references.add(node.id)
        self.generic_visit(node)
    
    def visit_Attribute(self, node: ast.Attribute) -> None:
        self.references.add(node.attr)
        self.generic_visit(node)


def find_dead_code(file_path: Path) -> dict[str, Any]:
    """
    尋找檔案中未使用的定義。
    
    Args:
        file_path: Python 檔案路徑
    
    Returns:
        死碼分析報告
    """
    try:
        content = file_path.read_text(encoding="utf-8")
        tree = ast.parse(content)
        
        collector = DefinitionCollector()
        collector.visit(tree)
        
        potentially_unused = []
        for name, info in collector.definitions.items():
            if name not in collector.references:
                potentially_unused.append({
                    "name": name,
                    "type": info["type"],
                    "line": info["line"],
                })
        
        return {
            "file": str(file_path),
            "total_definitions": len(collector.definitions),
            "potentially_unused": potentially_unused,
            "unused_count": len(potentially_unused),
        }
    except SyntaxError as e:
        return {
            "file": str(file_path),
            "error": f"語法錯誤: {e}",
        }
    except Exception as e:
        return {
            "file": str(file_path),
            "error": str(e),
        }


###
# [Tool Registration]
###

def register_advanced_analysis_tools(mcp_server: Any) -> int:
    """
    註冊進階分析相關的 MCP 工具。
    
    Args:
        mcp_server: MCP 伺服器實例
        
    Returns:
        int: 註冊的工具數量
    """
    
    @mcp_server.tool()
    async def security_scan(file_path: str | None = None) -> str:
        """
        檢查常見安全漏洞。
        
        掃描專案中的潛在安全問題，如硬編碼密碼、SQL 注入風險等。
        
        Args:
            file_path: 特定檔案路徑，預設掃描整個專案
        
        Returns:
            JSON 格式的安全問題列表
        """
        all_issues = []
        
        if file_path:
            valid, result = validate_file_path(file_path, must_exist=True, must_be_file=True)
            if not valid:
                return format_tool_response(False, error=str(result))
            
            issues = scan_file_for_security_issues(result)
            all_issues.extend(issues)
        else:
            # 掃描整個專案
            project_root = get_project_root()
            for py_file in project_root.rglob("*.py"):
                # 跳過虛擬環境和快取目錄
                if any(part in py_file.parts for part in ['venv', 'env', '__pycache__', '.git', 'node_modules']):
                    continue
                issues = scan_file_for_security_issues(py_file)
                all_issues.extend(issues)
        
        # 按嚴重程度排序
        severity_order = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
        all_issues.sort(key=lambda x: severity_order.get(x["severity"], 3))
        
        logger.info("security_scan_completed", issues_found=len(all_issues))
        
        return json.dumps({
            "total_issues": len(all_issues),
            "by_severity": {
                "HIGH": len([i for i in all_issues if i["severity"] == "HIGH"]),
                "MEDIUM": len([i for i in all_issues if i["severity"] == "MEDIUM"]),
                "LOW": len([i for i in all_issues if i["severity"] == "LOW"]),
            },
            "issues": all_issues,
        }, ensure_ascii=False, indent=2)
    
    @mcp_server.tool()
    async def complexity_analysis(file_path: str, threshold: int = 10) -> str:
        """
        計算函式複雜度 (圈複雜度)。
        
        分析 Python 檔案中各函式的複雜度，識別需要重構的高複雜度函式。
        
        Args:
            file_path: Python 檔案路徑
            threshold: 複雜度警告閾值 (預設 10)
        
        Returns:
            JSON 格式的複雜度報告
        """
        valid, result = validate_file_path(file_path, must_exist=True, must_be_file=True)
        if not valid:
            return format_tool_response(False, error=str(result))
        
        report = analyze_file_complexity(result, threshold)
        
        logger.info("complexity_analysis_completed", file=file_path)
        
        return json.dumps(report, ensure_ascii=False, indent=2)
    
    @mcp_server.tool()
    async def dead_code_finder(target_dir: str = "src") -> str:
        """
        找出未使用的函式與類別。
        
        掃描指定目錄，識別可能未被引用的程式碼定義。
        
        注意：此工具的結果為「潛在」死碼，可能存在誤報。
        跨檔案引用和動態調用可能無法偵測。
        
        Args:
            target_dir: 掃描目錄 (預設 "src")
        
        Returns:
            JSON 格式的死碼列表
        """
        project_root = get_project_root()
        target_path = project_root / target_dir
        
        if not target_path.exists():
            return format_tool_response(False, error=f"目錄不存在: {target_dir}")
        
        all_reports = []
        total_unused = 0
        
        for py_file in target_path.rglob("*.py"):
            if "__pycache__" in py_file.parts:
                continue
            
            report = find_dead_code(py_file)
            if report.get("unused_count", 0) > 0:
                all_reports.append(report)
                total_unused += report["unused_count"]
        
        logger.info("dead_code_finder_completed", files_with_unused=len(all_reports), total_unused=total_unused)
        
        return json.dumps({
            "target_directory": target_dir,
            "files_with_unused_code": len(all_reports),
            "total_potentially_unused": total_unused,
            "reports": all_reports,
        }, ensure_ascii=False, indent=2)
    
    logger.info("advanced_analysis_tools_registered", tool_count=3)
    return 3
