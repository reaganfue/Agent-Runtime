@echo off
chcp 65001 >nul
title MCP 伺服器啟動器

cd /d "%~dp0"

echo.
echo  ╔══════════════════════════════════════════╗
echo  ║     統一代理生態系統 MCP 伺服器          ║
echo  ╚══════════════════════════════════════════╝
echo.

:: 啟動 Conda 環境
call conda activate base 2>nul

:: 檢查當前 Python 是否可用且版本正確
python -c "import sys; exit(0 if sys.version_info >= (3, 11) else 1)" 2>nul
if errorlevel 1 (
    echo [警告] 預設 Python 環境未正確載入 (檢測到 3.10 或更低)。
    echo [資訊] 嘗試使用已知的正確路徑: C:\Users\User\miniconda3\python.exe
    "C:\Users\User\miniconda3\python.exe" launcher.py
) else (
    echo [成功] 使用 Python 環境:
    python --version
    python launcher.py
)

pause
