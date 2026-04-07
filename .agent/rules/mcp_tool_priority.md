---
trigger: always_on
globs: mcp_tool_priority
---

# Universal Workspace Structure v5.0 (L5 Laboratory Standard)
版本: 5.0 | 適用範圍: All L5-MCP Projects | 類型: Universal Template

---

## 1. 核心結構定義 (Archetype)

一個符合 L5 標準的 Workspace 必須具備以下頂層結構，以支援 `load_skill`, `analyze_project` 等高階工具的運作。

```text
<PROJECT_ROOT>/
├── .agent/               # [Private] 代理核心 (Agent Kernel)
│   ├── workflows/        # 自定義工作流
│   ├── skills/           # [New] 專家技能快照 (Skills Cache)
│   ├── policies/         # [New] 治理策略設定 (Governance)
│   └── logs/             # 操作與思維日誌
├── data/                 # [Persistence] 持久化資料層 (Data Layer)
│   ├── audits/           # Smart Cycle 審計報告
│   ├── missions/         # 任務追蹤紀錄
│   ├── artifacts/        # 生成產物 (圖表、文件)
│   ├── reports/          # [New] L5 分析報告 (Findings)
│   └── patches/          # [New] 自動修復補丁 (Unified Diffs)
├── docs/                 # [Knowledge] 知識庫
│   ├── guides/           # 開發指南
│   ├── playbooks/        # [New] 優化戰術手冊 (Playbooks)
│   └── architecture/     # 架構設計
├── src/ (or app/)        # [Source] 原始碼 (Shadow Protocol Protected)
├── tests/                # [Quality] 測試與驗證 (Verify Gate)
├── .env                  # [Config] 環境變數
├── mcp.yaml              # [Config] 專案行為配置
└── README.md             # [Index] 專案入口
```

---

## 2. 目錄職責詳解 (L5 Extensions)

### 2.1 `.agent/` (Cognitive Core)
- **`skills/`**: 存放由 `load_skill` 下載的 Skill Manifests 與 Prompt Templates。
- **`policies/`**: 定義 `verify_project` 與 `verify_skill_used` 的檢查規則 (JSON/YAML)。

### 2.2 `data/` (Unified Persistence)
- **`reports/`**: 存放 `analyze_project` 與 `debug_analyze_error` 生成的 AnalysisResult (JSON)。
- **`patches/`**: 存放 `create_patches` 生成的 `.patch` 檔案，供 Git 應用。

### 2.3 `src/` (Shadow Protected)
- **唯讀原則**: 禁止 Agent 直接覆蓋此目錄下的核心檔案。
- **Shadow Area**: 修改需透過 `debug_create_fix` 建立 `*_shadow.py` 進行測試。

---

## 3. 全局配置規範 (L5 Configuration)

### 3.1 環境變數 (.env)

```ini
# L5 Core
MCP_ROOT=.
MCP_GOVERNANCE_LEVEL=strict # strict|audit|loose
MCP_SKILL_SOURCE=agent-runtime-mcp

# Features
FEATURE_SHADOW_PROTOCOL=true
FEATURE_AUTO_REVIEW=true
```

### 3.2 配置文件 (mcp.yaml)

```yaml
project:
  name: "Antigravity-L5"
  type: "hybrid-agentic"

governance:
  gates:
    - "verify_skill_used"
    - "verify_project"
  audit_log: "data/audits/governance.log"

optimization:
  playbook_level: "l5-lab"
  auto_patch: true
  patch_dir: "data/patches"
```

---

## 4. L5 操作標準 (Operating Standards)

1. **Governance First**:
   - 任何涉及 `src/` 修改的操作，必須先在 `.agent/logs/` 留下 `sequential_thinking` 記錄。
2. **Data Segregation**:
   - **Source Codes** (`src/`) 與 **Runtime Data** (`data/`) 必須嚴格分離。
   - 禁止在 `src/` 內硬編碼絕對路徑。
3. **Skill Evidence**:
   - 使用 Expert Skill 後，必須將 Output 與 Evidence 寫入 `data/missions/{id}/evidence.json`，以回應 `verify_skill_used`。
4. **Clean Workspace**:
   - 任務結束後，必須清理 `*_shadow.py` (合併或刪除) 與臨時補丁。

---

## 5. 擴展性 (Extensibility)

該結構原生支援 Python, Node.js, Go 等語言專案，只需調整 `src/` 下的語言特定結構 (如 `go.mod`, `package.json`)，外層 L5 容器保持不變。
