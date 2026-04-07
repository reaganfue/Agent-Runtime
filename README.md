# Agent Runtime MCP v4.0

<p align="center">
  <strong>自包含、零配置、可攜帶的 AI Agent 執行環境</strong><br>
  基於 MCP (Model Context Protocol) 標準，以 Markdown 驅動 Agent 行為
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Runtime-v4.0-blue?style=flat-square" alt="Runtime v4.0">
  <img src="https://img.shields.io/badge/Python-3.11+-3776ab?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/MCP-FastMCP_1.25+-green?style=flat-square" alt="MCP SDK">
  <img src="https://img.shields.io/badge/Tests-333+_passed-brightgreen?style=flat-square" alt="Tests">
  <img src="https://img.shields.io/badge/License-MIT-yellow?style=flat-square" alt="MIT">
</p>

---

## 概述

Agent Runtime MCP 是一個自包含的 AI Agent 執行環境，實作 Anthropic 的 [Model Context Protocol (MCP)](https://modelcontextprotocol.io/) 標準。它讓你能透過編輯 Markdown 檔案來定義 Agent 的人格、治理規則和工作流程——改 `.md` 就改行為，無需重啟伺服器。

### 核心理念

- **Markdown 即行為** — Agent 的人格、規則、流程定義在 `.md` 檔案中，支援熱重載
- **教練不是門禁** — Policy 引擎回傳教練式回應（分數 + 原因 + 建議 + 範例），而非二元 allow/deny
- **TRC-V-M 閉環** — 所有任務走 Task → Reference → Code → Verify → Merge，每步可追溯
- **帶著走** — 單檔啟動，不依賴機器狀態；支援 Docker、PyInstaller、原始碼三種部署方式

---

## 功能特色

### Markdown 行為管理系統

在 `runtime/` 目錄下以 YAML frontmatter + Markdown body 定義 Agent、Policy、Workflow。`RuntimeWatcher` 監控檔案變更，3 秒內自動熱重載。

```yaml
# runtime/agents/architect.md
---
kind: agent
name: architect
display_name: 首席系統架構師
triggers:
  keywords: [架構, 重構, design]
  intent: [design_review]
governance:
  risk_level: medium
  checklist: [結構圖已更新, ADR 已記錄]
---
（Markdown body：行為描述、思考邏輯、工具箱）
```

### 教練式治理引擎

Policy 規則觸發時回傳完整教練式回應，包含分數、違規原因、對應標準、修正建議和 before/after 範例，幫助使用者學習而非單純阻擋。

### 認知 Agent 引擎

- **語意路由** — 4 種策略（keyword / regex / intent / TF-IDF）自動將請求路由至最佳 Agent
- **認知能力** — plan / assess / compare / decompose / verify 五種認知操作
- **TRC-V-M 執行鏈** — 完整的 Task → Reference → Code → Verify → Merge 閉環

### 工具層級系統

| 層級 | 說明 | 範例 |
|------|------|------|
| L0 Primary | IDE 預設顯示的語意入口 | `runtime_tool`, `agent_hub_tool`, `think_tool` |
| L1 Composite | AI 可調用的功能性工具 | `database_tool`, `git_tool`, `search_tool` |
| L2 Internal | Agent 內部邏輯，不對外曝光 | 低階工具函式 |

### Zero-Config 啟動

`RuntimeInitializer` 在首次啟動時自動建立目錄結構、預設定義和健康檢查，無需手動配置。`ConnectionConfigGenerator` 一鍵產生 Claude Desktop 和 VS Code 的 MCP 連接設定。

---

## 快速開始

### 安裝

```bash
# 從原始碼安裝
pip install -e ".[dev]"

# （可選）安裝瀏覽器自動化
playwright install chromium
```

### 啟動

```bash
# MCP stdio 模式（供 Claude Desktop / VS Code 連接）
python -m src.server --stdio

# GUI 模式
python launcher.py

# 測試模式（驗證配置）
python -m src.server --test
```

### Docker

```bash
# 建置映像
docker build -t agent-runtime-mcp .

# 執行（stdio 模式）
docker run -i agent-runtime-mcp

# 掛載自訂 runtime/
docker run -i -v ./my-runtime:/app/runtime agent-runtime-mcp
```

---

## MCP 客戶端設定

### Claude Desktop

```json
{
  "mcpServers": {
    "agent-runtime-mcp": {
      "command": "python",
      "args": ["-m", "src.server", "--stdio"],
      "cwd": "/path/to/agent-runtime-mcp",
      "env": {
        "MCP_SERVER_MODE": "production"
      }
    }
  }
}
```

### VS Code

```json
{
  "servers": {
    "agent-runtime-mcp": {
      "type": "stdio",
      "command": "python",
      "args": ["-m", "src.server", "--stdio"],
      "cwd": "/path/to/agent-runtime-mcp"
    }
  }
}
```

> 也可使用 `ConnectionConfigGenerator` 自動產生：
> ```python
> from src.connector import ConnectionConfigGenerator
> gen = ConnectionConfigGenerator()
> gen.generate_all()
> ```

---

## 專案結構

```
agent-runtime-mcp/
├── src/                          # 核心原始碼
│   ├── server.py                 # FastMCP 主程式入口
│   ├── config.py                 # Pydantic Settings 配置管理
│   ├── bootstrap.py              # Zero-Config 自動引導
│   ├── connector.py              # 連接設定生成器
│   ├── runtime/                  # .md 行為管理引擎
│   │   ├── models.py             # 15 個 Pydantic Models
│   │   ├── parser.py             # YAML frontmatter + Markdown 解析
│   │   └── watcher.py            # 檔案變更偵測 + 熱重載
│   ├── agents/                   # 認知 Agent 引擎
│   │   ├── router.py             # 語意路由
│   │   ├── cognitive.py          # 認知能力（plan/assess/compare/...）
│   │   └── executor.py           # TRC-V-M 執行鏈
│   ├── policy/                   # 教練式治理引擎
│   ├── tools/composite/          # 複合工具（MCP 對外介面）
│   ├── middleware/                # 中介層（安全、日誌、Watchdog）
│   └── ui/                       # GUI 介面（Runtime 編輯器）
│
├── runtime/                      # .md 行為定義（Agent 的靈魂）
│   ├── agents/                   # Agent 人格定義
│   ├── policies/                 # 治理規則
│   └── workflows/                # 工作流程
│
├── tests/                        # 測試套件（333+ tests）
├── docs/                         # 技術文件
├── config/                       # 配置檔案
├── plugins/                      # 外掛系統
├── resources/                    # 靜態資源（圖示）
│
├── CLAUDE.md                     # AI 工程助手上下文
├── ITERATION_PLAN.md             # 迭代計畫（Phase 0-6）
├── Dockerfile                    # Docker 容器化
├── build.py                      # PyInstaller 打包
├── launcher.py                   # GUI 啟動器入口
└── pyproject.toml                # 專案配置與依賴
```

---

## 開發

### 測試

```bash
# 執行全部測試
pytest tests/ -v

# 快速測試（不含覆蓋率）
pytest tests/ -v --no-cov

# 特定模組測試
pytest tests/test_runtime_*.py -v      # Runtime 引擎
pytest tests/test_policy_*.py -v       # Policy 引擎
pytest tests/test_agent_*.py -v        # Agent 引擎
pytest tests/test_bootstrap_*.py -v    # Bootstrap
```

### 程式碼品質

```bash
ruff check src/        # Lint
ruff format src/       # 格式化
```

### 環境變數

所有配置透過 Pydantic Settings 管理，env prefix 為 `MCP_`：

| 變數 | 預設值 | 說明 |
|------|--------|------|
| `MCP_SERVER_MODE` | `development` | 運行模式 |
| `MCP_READ_ONLY` | `false` | 唯讀模式 |
| `MCP_FEATURE_DATABASE` | `true` | 啟用資料庫工具 |
| `MCP_FEATURE_BROWSER` | `true` | 啟用瀏覽器工具 |
| `MCP_FEATURE_GIT` | `true` | 啟用 Git 工具 |

完整配置清單見 `src/config.py` 及 `.env.example`。

---

## 技術棧

| 元件 | 技術 |
|------|------|
| 協議 | MCP (Model Context Protocol) |
| 框架 | FastMCP (MCP SDK 1.25+) |
| 語言 | Python 3.11+ |
| 資料模型 | Pydantic v2 |
| 資料庫 | SQLite (aiosqlite) |
| 日誌 | structlog |
| 測試 | pytest |
| 容器化 | Docker (multi-stage) |
| 打包 | PyInstaller |

---

## 授權

MIT License

---

<p align="center">
  <sub>Agent Runtime MCP v4.0 — Markdown-Driven AI Agent Execution Environment</sub>
</p>
