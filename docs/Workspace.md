# Universal Workspace Structure (Composite Standard)
版本: 5.0 | 適用範圍: All MCP Projects | 類型: Universal Template

---

## 1. 核心結構定義 (Archetype)

一個標準的 Universal Workspace 必須具備以下頂層結構，以支援統一代理生態系統 (Unified Agent Ecosystem) 的自動化操作。

```text
<PROJECT_ROOT>/
├── .agent/               # [Private] 代理狀態與記憶 (Agent State)
├── data/                 # [Persistence] 持久化資料 (Data Layer)
├── docs/                 # [Documentation] 項目文檔 (Knowledge Base)
├── src/ (or app/)        # [Source] 原始碼 (User Land)
├── tests/                # [Verification] 測試套件 (Quality Gate)
├── .env                  # [Config] 環境變數 (Secrets)
└── README.md             # [Index] 項目入口
```

---

## 2. 目錄職責詳解

### 2.1 `.agent/` (Agent State)
此目錄存放 Agent 的認知狀態與工作流定義，不得手動修改。
- **`workflows/`**: 自定義工作流 (.md/.yaml)。
- **`memory/`**: 短期記憶快照 (Optional)。
- **`logs/`**: Agent 操作日誌 (非應用程式日誌)。

### 2.2 `data/` (Persistence Layer)
系統標準化的資料存儲區，所有生成資料必須歸檔於此。
- **`audits/`**: 智慧循環 (Smart Cycle) 的審計報告。
- **`missions/`**: 任務執行狀態與歷史記錄。
- **`artifacts/`**: 過程產物 (圖表、報告、中間檔)。

### 2.3 `docs/` (Knowledge Base)
標準化文檔體系，確保 AI 與人類開發者能同步理解。
- **`guides/`**: 開發指南與規範 (e.g. `GEMINI範例.md`, `Workflows的Global.txt`).
- **`architecture/`**: 架構設計圖 (Mermaid/Text).
- **`Workspace.md`**: 本文件 (結構定義).

### 2.4 `src/` (User Land)
開發者的業務代碼。Agent 透過 **Shadow Protocol** 進行操作。
- 必須包含明確的模組結構 (Modular Design).
- 必須具備類型提示 (Type Hints).

---

## 3. 全局配置規範 (Global Configuration)

### 3.1 環境變數 (.env)
定義系統運行的必要參數。

```ini
# Core
MCP_ROOT=.                  # 專案根目錄
MCP_ENV=development         # 環境 (dev/prod/test)

# Features
FEATURE_SMART_CYCLE=true    # 啟用智慧循環
FEATURE_SHADOW_MODE=true    # 強制影子開發

# Agent
AGENT_NAME=Antigravity
AGENT_MODEL=Gemini-Pro
```

### 3.2 配置文件 (config.yaml / pyproject.toml)
專案級別的工具行為設定。

```yaml
# mcp.yaml Example
smart_cycle:
  auto_commit: false
  audit_level: l5
  persistence_dir: data/audits

quality:
  linter: ruff
  formatter: black
  test_runner: pytest
```

---

## 4. L5 操作標準 (Operating Standards)

### 4.1 持久化規則
- **禁止**: 將狀態數據寫入 `src/` 或根目錄。
- **必須**: 所有動態生成的數據 (Reports, Logs, States) 必須寫入 `data/` 下的對應子目錄。

### 4.2 路徑解析
- Agent 必須使用 **相對路徑** 或 **基於 MCP_ROOT 的絕對路徑**。
- 不得依賴 User 的 Home 目錄或系統絕對路徑 (e.g. `C:\Windows`).

### 4.3 影子開發 (Shadow Protocol)
- 修改 `src/` 內的代碼時，必須先在同級目錄建立 `*_shadow.*` 副本。
- 只有通過 `tests/` 驗證後，才可執行覆蓋操作。

---

## 5. 擴展性 (Extensibility)
此結構支援多語言專案 (Python, Node.js, Go)。
- **Python**: 使用 `src/` + `pyproject.toml`
- **Node.js**: 使用 `src/` + `package.json`
- **Go**: 使用 `cmd/` + `pkg/` + `go.mod`

---
