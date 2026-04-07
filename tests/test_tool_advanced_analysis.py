# Verify Tool_AdvancedAnalysis (Migration 20260111)

###
# [Imports]
###
import sys
import os
import json
import pytest
from pathlib import Path

# Ensure src is in path
sys.path.insert(0, os.getcwd())

from src.tools.advanced_analysis import build_dependency_graph, generate_mermaid_graph

def test_dependency_analysis():
    """Test dependency graph generation."""
    # Use existing src directory as target
    src_path = Path("src")
    if not src_path.exists():
        pytest.skip("src directory not found")
        
    graph = build_dependency_graph(src_path)
    
    assert graph, "Graph should not be empty"
    assert len(graph) > 0, "Graph should contain modules"
    
    # Check for known modules
    # When scanning 'src', the keys are relative to 'src'
    expected_key = "middleware.core"
    assert expected_key in graph, f"'{expected_key}' should be in graph. Keys: {list(graph.keys())[:5]}"
    
    # Test Mermaid Gen
    mermaid = generate_mermaid_graph(graph)
    assert "graph TD" in mermaid, "Mermaid graph should start with 'graph TD'"

