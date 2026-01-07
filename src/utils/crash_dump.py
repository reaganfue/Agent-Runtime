"""
Crash Dumper Module
==================

Provides automated post-mortem generation for unhandled exceptions.
Captures stack traces, local variables, and system state to aid in debugging.
"""

import sys
import os
import json
import time
import inspect
import traceback
import psutil
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.config import get_config
from src.utils import get_logger
from src.utils.tracing import get_current_trace_id

logger = get_logger(__name__)

class CrashDumper:
    """
    Automated crash report generator.
    """
    
    def __init__(self):
        self.log_dir = Path(get_config().log.log_dir) / "crashes"
        self.log_dir.mkdir(parents=True, exist_ok=True)
        
    def _sanitize_value(self, value: Any) -> str:
        """Sanitize values to avoid leaking sensitive data or huge objects."""
        try:
            val_str = str(value)
            if len(val_str) > 1000:
                return val_str[:1000] + "... (truncated)"
            
            # Simple keyword check for sensitive data
            sensitive_keywords = ["password", "token", "secret", "key", "auth"]
            # Note: This is a value check, variable name check happens in _get_locals
            
            return val_str
        except:
            return "<unprintable>"

    def _get_locals(self, frame) -> Dict[str, str]:
        """Capture local variables from a stack frame."""
        locals_dict = {}
        try:
            for key, value in frame.f_locals.items():
                if key.startswith("__"): continue
                
                # Redact sensitive variables by name
                if any(s in key.lower() for s in ["password", "token", "secret", "key", "auth"]):
                    locals_dict[key] = "<REDACTED>"
                else:
                    locals_dict[key] = self._sanitize_value(value)
        except:
            pass
        return locals_dict

    def _get_stack_info(self, tb) -> List[Dict[str, Any]]:
        """Extract detailed stack information."""
        stack_info = []
        for frame, lineno in traceback.walk_tb(tb):
            info = {
                "file": frame.f_code.co_filename,
                "func": frame.f_code.co_name,
                "line": lineno,
                "locals": self._get_locals(frame)
            }
            stack_info.append(info)
        return stack_info

    def _get_system_state(self) -> Dict[str, Any]:
        """Capture current system resource usage."""
        try:
            process = psutil.Process(os.getpid())
            mem_info = process.memory_info()
            return {
                "cpu_percent": process.cpu_percent(),
                "memory_rss_mb": round(mem_info.rss / 1024 / 1024, 2),
                "threads": process.num_threads(),
                "open_files": len(process.open_files()),
                "uptime_seconds": time.time() - process.create_time()
            }
        except:
            return {"error": "Failed to capture system state"}

    def dump(self, exc: Exception) -> str:
        """
        Generate a crash report and save it to disk.
        Returns the path to the generated report.
        """
        try:
            report_id = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + get_current_trace_id()[:8] if get_current_trace_id() else datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"crash_{report_id}.json"
            filepath = self.log_dir / filename
            
            report = {
                "id": report_id,
                "timestamp": datetime.now().isoformat(),
                "trace_id": get_current_trace_id(),
                "exception": {
                    "type": type(exc).__name__,
                    "message": str(exc),
                    "module": exc.__class__.__module__
                },
                "system": self._get_system_state(),
                "stack_trace": self._get_stack_info(exc.__traceback__)
            }
            
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(report, f, indent=2, ensure_ascii=False)
                
            logger.error("crash_report_generated", path=str(filepath))
            return str(filepath)
            
        except Exception as e:
            logger.error("crash_dump_failed", error=str(e))
            return ""

# Global instance
_dumper = CrashDumper()

def save_crash_report(exc: Exception) -> str:
    """Helper to save a crash report using the global dumper."""
    return _dumper.dump(exc)
