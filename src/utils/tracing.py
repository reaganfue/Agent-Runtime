"""
Tracing Utility Module
=====================

Provides distributed tracing capabilities for the MCP server.
Uses contextvars to maintain Trace ID and Span ID across async calls.

Google-Grade Observability:
Each request gets a unique TraceID. Logs produced during that request 
are automatically tagged with this ID, allowing for precise filtering 
and causality analysis.
"""

import uuid
import contextvars
from typing import Optional

# Context Variables
_trace_id_ctx = contextvars.ContextVar("trace_id", default=None)
_span_id_ctx = contextvars.ContextVar("span_id", default=None)
_parent_id_ctx = contextvars.ContextVar("parent_id", default=None)


class TraceContext:
    """
    Manages the lifecycle of a trace.
    Use as a context manager to automatically set/reset IDs.
    """

    def __init__(self, trace_id: Optional[str] = None, parent_id: Optional[str] = None):
        self.trace_id = trace_id or uuid.uuid4().hex
        self.span_id = uuid.uuid4().hex
        self.parent_id = parent_id
        
        self._tokens = {}

    def __enter__(self):
        self._tokens["trace_id"] = _trace_id_ctx.set(self.trace_id)
        self._tokens["span_id"] = _span_id_ctx.set(self.span_id)
        self._tokens["parent_id"] = _parent_id_ctx.set(self.parent_id)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if "trace_id" in self._tokens:
            _trace_id_ctx.reset(self._tokens["trace_id"])
        if "span_id" in self._tokens:
            _span_id_ctx.reset(self._tokens["span_id"])
        if "parent_id" in self._tokens:
            _parent_id_ctx.reset(self._tokens["parent_id"])


def get_current_trace_id() -> Optional[str]:
    """Get the current trace ID."""
    return _trace_id_ctx.get()


def get_current_span_id() -> Optional[str]:
    """Get the current span ID."""
    return _span_id_ctx.get()


def get_current_parent_id() -> Optional[str]:
    """Get the current parent span ID."""
    return _parent_id_ctx.get()


def inject_tracing_info(logger, method_name, event_dict):
    """
    Structlog processor to inject tracing info into logs.
    """
    trace_id = get_current_trace_id()
    span_id = get_current_span_id()
    parent_id = get_current_parent_id()

    if trace_id:
        event_dict["trace_id"] = trace_id
    if span_id:
        event_dict["span_id"] = span_id
    if parent_id:
        event_dict["parent_id"] = parent_id
        
    return event_dict
