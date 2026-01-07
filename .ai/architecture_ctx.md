# MCP 伺服器架構文檔

## 專案概述
**統一代理生態系統 MCP 伺服器** - 本地可運行的 Model Context Protocol 伺服器，整合數據庫管理、瀏覽器自動化與調試監控功能。

## 技術棧

| 類別 | 技術 | 說明 |
|------|------|------|
| 語言 | Python 3.11+ | 強型別、非同步支援 |
| 協議 | MCP SDK | Anthropic 官方 SDK |
| 驗證 | Pydantic v2 | 型別安全的配置管理 |
| 日誌 | structlog | JSON 結構化輸出 |
| 資料庫 | aiosqlite | 非同步 SQLite |
| 瀏覽器 | Playwright | CDP 原生支援 |
| GUI | Tkinter | 跨平台啟動器 |

## 架構圖

```
┌─────────────────────────────────────────────────────────────┐
│                      MCP 客戶端                              │
│         (Cursor / VS Code / Claude Desktop)                 │
└─────────────────────┬───────────────────────────────────────┘
                      │ stdio/SSE
┌─────────────────────▼───────────────────────────────────────┐
│                    server.py                                 │
│                  MCP 伺服器核心                              │
├─────────────────────────────────────────────────────────────┤
├─────────────────────────────────────────────────────────────┤
│                   middleware.py                              │
│          安全中間件 & 請求日誌 (Request Logger)              │
├──────────┬──────────┬──────────────┬───────────────────────┤
│ database │ browser  │infrastructure│    debugging         │
│   工具   │   工具   │     工具      │       工具           │
└──────────┴──────────┴──────────────┴───────────────────────┘

subgraph Observability [可觀測性]
    J[TraceContext]
    K[CrashDumper]
    L[StructLog]
end

C -.-> J
C -.-> K
C -.-> L
```

## 模組結構

```
mcp/
├── .ai/                    # AI 協作文檔
├── src/
│   ├── __init__.py
│   ├── server.py           # MCP 伺服器主程式
│   ├── config.py           # Pydantic Settings
│   ├── security.py         # 權限與認證
│   ├── middleware.py       # 安全中間件
│   ├── mission.py          # 任務管理核心
│   ├── tools/
│   │   ├── database.py           # SQL 工具 (5)
│   │   ├── browser/              # 瀏覽器工具 (16) [已模組化]
│   │   │   ├── core.py           # 核心基礎設施
│   │   │   ├── controller.py     # 控制器
│   │   │   └── tools.py          # 工具註冊
│   │   ├── infrastructure.py     # 基礎設施 (5)
│   │   ├── debugging.py          # 調試工具 (5)
│   │   ├── quality.py            # 品質管控 (4)
│   │   ├── git_control.py        # Git 版本控制 (4)
│   │   ├── search.py             # 搜尋工具 (2)
│   │   ├── smart_cycle.py        # 迭代管理 (4)
│   │   ├── memory.py             # 記憶系統 (3)
│   │   ├── advanced_analysis.py  # 進階分析 (3) [NEW]
│   │   └── database_maintenance.py # 資料庫維護 (3) [NEW]
│   └── utils/
│       ├── __init__.py           # 日誌模組
│       ├── validators.py         # 輸入驗證
│       ├── tracing.py            # 追蹤上下文
│       ├── crash_dump.py         # 崩潰報告
│       └── shared_helpers.py     # 共用輔助函數 [NEW]
├── tests/                        # 單元測試 (7 檔案)
├── launcher.py                   # GUI 啟動器
├── 啟動伺服器.bat                # 雙擊啟動
└── pyproject.toml                # 專案配置
```

## 安全機制

| 機制 | 說明 |
|------|------|
| Middleware | 攔截 DROP/TRUNCATE/SQL 注入 |
| 唯讀模式 | `MCP_READ_ONLY=true` 禁止寫入 |
| PAT 驗證 | 個人訪問令牌認證 |
| 專案範圍 | 限制可存取的專案 |
| 功能分組 | 可選擇性禁用工具組 |

## 架構決策記錄

| 日期 | 決策 | 原因 |
|------|------|------|
| 2026-01-06 | MCP SDK | 官方 SDK 穩定性佳 |
| 2026-01-06 | Playwright | CDP 原生、API 現代 |
| 2026-01-06 | SQLite | 零配置、本地優先 |
| 2026-01-06 | Middleware 層 | 防止 AI 幻覺破壞 |
| 2026-01-06 | Context Manager | 瀏覽器錯誤自動恢復 |
| 2026-01-06 | Request Logger | 可觀測性與除錯分析 |
| 2026-01-06 | Pystray | 啟動器最小化至系統匣 |
| 2026-01-06 | Quality Module | 實現 Self-Correction 能力 |
| 2026-01-06 | CrashDumper | 自動化驗屍報告 |
| 2026-01-07 | LoggingMCPWrapper | 無侵入式請求日誌追蹤 |
| 2026-01-07 | Dynamic Tool Discovery | 系統自檢動態掃描工具模組 |
