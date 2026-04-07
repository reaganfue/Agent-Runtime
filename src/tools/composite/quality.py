"""
複合品質工具 (Composite Quality Tool)
===================================
整合程式碼品質檢查、測試與分析的複合工具 (Router Pattern)。
整合項目: quality, advanced_analysis
"""

###
# [Imports]
###
import json
from typing import Any, Dict, Literal

from src.utils import get_logger
from src.tools.quality import (
    validate_code_style_logic, 
    run_tests_logic, 
    analyze_dependencies_logic, 
    get_coding_standard_logic
)
from src.tools.advanced_analysis import (
    scan_file_for_security_issues,
    analyze_file_complexity,
    find_dead_code,
    build_dependency_graph,
    generate_mermaid_graph,
    ProjectHealthInternal,
    generate_complexity_chart
)
from pathlib import Path
from src.config import get_config

logger = get_logger(__name__)

QualityAction = Literal[
    "style", 
    "test", 
    "deps", 
    "standard", 
    "security", 
    "complexity", 
    "dead_code", 
    "graph"
]

async def _handle_style(params: Dict[str, Any]) -> str:
    file_path = params.get("file_path")
    auto_fix = params.get("auto_fix", False)
    if not file_path:
        raise ValueError("動作 'style' 需要參數 'file_path'")
    return await validate_code_style_logic(file_path, auto_fix=auto_fix)

async def _handle_test(params: Dict[str, Any]) -> str:
    target = params.get("target", "tests")
    
    import asyncio
    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(None, run_tests_logic, target)
    
    if result.get("status") == "error":
        return f"測試執行失敗 (Test Execution Failed): {result.get('message')}"
    return json.dumps(result, indent=2, ensure_ascii=False)

async def _handle_deps(params: Dict[str, Any]) -> str:
    file_path = params.get("file_path")
    if not file_path:
        raise ValueError("動作 'deps' 需要參數 'file_path'")
    return analyze_dependencies_logic(file_path)

async def _handle_standard(params: Dict[str, Any]) -> str:
    return get_coding_standard_logic()

async def _handle_security(params: Dict[str, Any]) -> Any:
    # advanced_analysis.scan_file_for_security_issues accepts Path object
    file_path = params.get("file_path")
    if not file_path:
        # Default scan all? No, signature says file_path required for scan_file...
        # But wait, original tool said "file_path optional default scan project"?
        # Let's check advanced_analysis tool definition.
        # But here I am calling the underlying function.
        # scan_file_for_security_issues takes Path.
        # If I want to scan project, I need to implement iteration here or finding files.
        # For L4 compliance, let's just support single file for now or check if original tool supports bulk.
        # Original `security_scan` (lines 76-108 in advanced_analysis) scans SINGLE file.
        # Wait, if I want full scan, I might need to implement logic.
        # I'll stick to single file for now or "src" handling.
        
        # 實際上 `scan_file_for_security_issues` 針對單一檔案。
        # 遞迴功能最好由 `execute_mega_cycle` 或類似工具完成。
        # 若實作，我會要求 file_path 或預設為 "." 並遞迴掃描。
        # 現在請遵循底層函數的行為。
        raise ValueError("動作 'security' 需要參數 'file_path'")
        
    return scan_file_for_security_issues(Path(file_path))

async def _handle_complexity(params: Dict[str, Any]) -> Any:
    file_path = params.get("file_path")
    threshold = params.get("threshold", 10)
    if not file_path:
        raise ValueError("動作 'complexity' 需要參數 'file_path'")
        
    return analyze_file_complexity(Path(file_path), threshold)

async def _handle_dead_code(params: Dict[str, Any]) -> Any:
    target_dir = params.get("target_dir", "src")
    return find_dead_code(Path(target_dir))

async def _handle_graph(params: Dict[str, Any]) -> Any:
    target = params.get("target", "src")
    fmt = params.get("format", "json")
    
    graph = build_dependency_graph(Path(target))
    
    if fmt == "mermaid":
        return generate_mermaid_graph(graph)
    else:
        return graph

async def _handle_health(params: Dict[str, Any]) -> Any:
    target_dir = params.get("target_dir", "src")
    _project_root = get_config().system.root_path  # noqa: F841 — reserved for future path resolution
    # Actually ProjectHealthInternal takes Path.
    # We need to resolve it.
    # But advanced_analysis.ProjectHealthInternal is internal class but I imported it.
    # It's better to use the tool wrapper logic if possible but here I am the router.
    # Let's use ProjectHealthInternal directly.
    target_path = get_config().system.root_path / target_dir
    return ProjectHealthInternal.generate_report(target_path)

async def _handle_chart(params: Dict[str, Any]) -> Any:
    """Generate complexity chart."""
    # This requires running complexity analysis first?
    # Or just returning a blank chart?
    # Ideally it runs analysis on target.
    target_dir = params.get("target_dir", "src")
    target_path = get_config().system.root_path / target_dir
    
    reports = []
    # Simplified logic: scan directory for complexity
    for py_file in target_path.rglob("*.py"):
        if "venv" in py_file.parts or "__pycache__" in py_file.parts:
            continue
        res = analyze_file_complexity(py_file)
        if "functions" in res:
             reports.append(res)
             
    return generate_complexity_chart(reports)


def register_quality_tool(mcp_server: Any) -> int:
    
    @mcp_server.tool()
    async def quality_tool(
        action: QualityAction,
        params: Dict[str, Any] = {}
    ) -> str:
        """
        [Composite Quality Tool] 執行程式碼品質檢查與分析。
        
        Args:
            action: 操作類型
                - style: 風格檢查 (params: {file_path})
                - test: 執行測試 (params: {target?})
                - deps: 分析檔案依賴 (params: {file_path})
                - standard: 獲取編碼標準
                - security: 安全掃描 (params: {file_path})
                - complexity: 複雜度分析 (params: {file_path, threshold?})
                - dead_code: 死碼偵測 (params: {target_dir?})
                - graph: 依賴圖 (params: {target?, format?})
                - health: 專案健康檢查 (params: {target_dir?})
                - chart: 複雜度圖表 (params: {target_dir?})
            params: 各操作所需的參數字典
            
        Returns:
            JSON 格式的操作結果或字串報告
        """
        handlers = {
            "style": _handle_style,
            "test": _handle_test,
            "deps": _handle_deps,
            "standard": _handle_standard,
            "security": _handle_security,
            "complexity": _handle_complexity,
            "dead_code": _handle_dead_code,
            "graph": _handle_graph,
            "health": _handle_health,
            "chart": _handle_chart
        }
        
        handler = handlers.get(action)
        if not handler:
            return json.dumps({
                "status": "error",
                "error": f"Unknown action: {action}"
            }, ensure_ascii=False)
            
        try:
            result = await handler(params)
            
            # Format handling
            if isinstance(result, str):
                try:
                    json.loads(result)
                    return result
                except (json.JSONDecodeError, ValueError):
                    return json.dumps({
                        "status": "success",
                        "action": action,
                        "output": result
                    }, ensure_ascii=False, indent=2)
            else:
                return json.dumps({
                    "status": "success",
                    "action": action,
                    "data": result
                }, ensure_ascii=False, indent=2)
            
        except Exception as e:
            logger.error("quality_tool_error", action=action, error=str(e))
            return json.dumps({
                "status": "error",
                "action": action,
                "error": str(e)
            }, ensure_ascii=False)

    return 1
