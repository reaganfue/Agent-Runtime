"""
MCP Server Launcher (Safe Wrapper)
==================================
This wrapper ensures that import errors (e.g., missing dependencies)
are caught and reported instead of causing a silent crash.
"""
import sys
import os
import traceback
from datetime import datetime
from pathlib import Path
import tkinter as tk
import tkinter.messagebox

def safe_start():
    try:
        # Add project root to sys.path explicitly
        current_dir = Path(__file__).parent.absolute()
        if str(current_dir) not in sys.path:
            sys.path.insert(0, str(current_dir))
            
        # Attempt to import the real application
        from src.ui.launcher_app import main as app_main
        app_main()
        
    except Exception:
        # Global Crash Handler
        crash_file = Path("launcher_crash.log")
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # 1. Write Log
        with open(crash_file, "a", encoding="utf-8") as f:
            f.write(f"\n{'='*50}\n")
            f.write(f"CRASH REPORT: {timestamp}\n")
            f.write(f"{'='*50}\n")
            traceback.print_exc(file=f)
            f.write("\n")
            
        # 2. Show UI Alert (if possible)
        try:
            root = tk.Tk()
            root.withdraw()
            explanation = (
                "Application failed to start.\n"
                "See launcher_crash.log for details.\n\n"
                "Common Causes:\n"
                "1. Missing dependencies (pip install -e .)\n"
                "2. Wrong Python environment.\n"
            )
            try:
                with open(crash_file, "r", encoding="utf-8") as f:
                    log_content = f.read()[-500:] # Last 500 chars
                explanation += f"\nError Trace:\n{log_content}..."
            except: 
                pass
                
            tkinter.messagebox.showerror("Launcher Crash", explanation)
        except:
            pass
        
        sys.exit(1)

if __name__ == "__main__":
    safe_start()
