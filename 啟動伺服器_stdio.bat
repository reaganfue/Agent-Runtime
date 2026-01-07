@echo off
chcp 65001 >nul
title MCP 伺服器 (stdio 模式)

cd /d "%~dp0"

echo.
echo  ╔══════════════════════════════════════════╗
echo  ║     MCP 伺服器 - stdio 模式              ║
echo  ║     等待 MCP 客戶端連接...               ║
echo  ╚══════════════════════════════════════════╝
echo.
echo  按 Ctrl+C 停止伺服器
echo.

:: 啟動 Conda 環境
call conda activate base

python -m src.server --stdio

pause
