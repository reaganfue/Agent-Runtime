@echo off
chcp 65001 >nul
title MCP 伺服器測試

cd /d "%~dp0"

echo.
echo  ╔══════════════════════════════════════════╗
echo  ║     MCP 伺服器配置測試                   ║
echo  ╚══════════════════════════════════════════╝
echo.

:: 啟動 Conda 環境
call conda activate base

python -m src.server --test

echo.
pause
