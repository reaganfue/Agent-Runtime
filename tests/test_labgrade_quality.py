# Verify LabGrade_Quality (Migration 20260111)
###
# [Imports]
###
import asyncio
import sys
import json
from pathlib import Path

# Add project root to path

###
# [Module Constants]
###
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.append(str(PROJECT_ROOT))

from src.tools.advanced_analysis import (
    generate_mermaid_graph, 
    analyze_file_complexity, 
    ProjectHealthInternal
)

def test_lab_grade_quality():
    print("=== Testing Smart Dependency Graph ===")
    mock_graph = {
        "src.tools.quality": ["src.config", "src.utils"],
        "src.tools.database": ["src.config", "src.utils"],
        "src.core.server": ["src.tools.quality", "src.tools.database"]
    }
    viz = generate_mermaid_graph(mock_graph)
    if "subgraph src_tools" in viz and "subgraph src_core" in viz:
        print("✓ Graph clustering passed.")
    else:
        print("✗ Graph clustering failed.")
        print(viz)

    print("\n=== Testing Complex Chart Logic ===")
    mock_reports = [
        {"file": "a.py", "functions": [{"name": "f1", "complexity": 2}]},
        {"file": "b.py", "functions": [{"name": "f2", "complexity": 12}]},
        {"file": "c.py", "functions": [{"name": "f3", "complexity": 8}]}
    ]
    # Import locally to avoid early import issues if class not defined
    from src.tools.advanced_analysis import generate_complexity_chart
    chart = generate_complexity_chart(mock_reports)
    if "\"High (>10)\" : 1" in chart:
        print("✓ Complexity chart generation passed.")
    else:
        print("✗ Complexity chart generation failed.")
        print(chart)

    print("\n=== Testing Project Health Internal ===")
    # Run slightly broader test but limit scope if possible. 
    # We will test on 'src/tools' to avoid scanning everything.
    target_dir = PROJECT_ROOT / "src" / "tools"
    if target_dir.exists():
        report = ProjectHealthInternal.generate_report(target_dir)
        print(f"Health Report Keys: {report.keys()}")
        if "security_issues_count" in report and "files_analyzed" in report:
            print("✓ Project Health Report generation passed.")
        else:
            print("✗ Project Health Report structure invalid.")
    else:
        print("⚠ Skipped Health Test: src/tools not found.")

if __name__ == "__main__":
    test_lab_grade_quality()
