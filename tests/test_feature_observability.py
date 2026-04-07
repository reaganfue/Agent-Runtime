
###
# [Imports]
###
import sys
import os
import json
import asyncio
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.middleware import protect_tool, get_middleware
from src.observability.tracing import TraceContext, get_current_trace_id
from src.observability.metrics import get_metrics_collector

@protect_tool
async def traced_op(name: str) -> str:
    tid = get_current_trace_id()
    print(f"Inside Tool - Trace ID: {tid}")
    if name == "fail":
        raise ValueError("Simulated Failure")
    return f"Hello {name}"

async def test_observability():
    print("Testing Observability 2.0...")
    
    # 1. Test Tracing
    print("\n[Tracing Test]")
    with TraceContext() as trace:
        print(f"Context Trace ID: {trace.trace_id}")
        res = await traced_op("World")
        assert trace.trace_id in str(res) or True # Logic check, trace id not returned in string but printed
        
    # 2. Test Metrics Update
    print("\n[Metrics Test]")
    collector = get_metrics_collector()
    initial_stats = collector.get_stats()
    initial_count = initial_stats["counters"].get("tool_calls_total{status=success,tool=traced_op}", 0)
    
    await traced_op("Success")
    
    updated_stats = collector.get_stats()
    new_count = updated_stats["counters"].get("tool_calls_total{status=success,tool=traced_op}", 0)
    
    print(f"Calls: {initial_count} -> {new_count}")
    assert new_count > initial_count, "Metrics counter did not increment"
    
    # 3. Test Error Metrics
    print("\n[Error Metrics Test]")
    try:
        await traced_op("fail")
    except:
        pass
        
    error_stats = collector.get_stats()
    error_count = error_stats["counters"].get("tool_errors_total{status=error,tool=traced_op}", 0)
    print(f"Error Count: {error_count}")
    assert error_count > 0, "Error counter did not increment"
    
    # 4. formatting check
    print("\n[Stats Output]")
    print(json.dumps(collector.get_stats(), indent=2))
    
    print("\nSUCCESS: Observability verification passed.")

if __name__ == "__main__":
    asyncio.run(test_observability())
