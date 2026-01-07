"""
無命令列視窗啟動器
==================
雙擊此檔案可啟動 GUI 而不顯示命令列視窗。
"""
import subprocess
import sys
from pathlib import Path

# 取得專案目錄
project_root = Path(__file__).parent

# 優先使用 Conda 環境的 Python
CONDA_PYTHON = r"C:\Users\User\miniconda3\pythonw.exe"
SYSTEM_PYTHON = sys.executable

target_python = CONDA_PYTHON if Path(CONDA_PYTHON).exists() else SYSTEM_PYTHON

# 啟動 GUI（無控制台窗口）
subprocess.Popen(
    [target_python, "launcher.py"],
    cwd=str(project_root),
    creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
)
