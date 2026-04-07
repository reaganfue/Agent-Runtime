# CLAUDE.md — Agent Runtime MCP v4.0

> 本檔案是 AI 工程助手的專案掃描設定。閱讀本檔案後，你將完整理解本專案的架構、規範、流程與禁令，
> 可以直接進入任何工程任務而無需額外上下文詢問。

---

## 1. 專案身分

**名稱**：Agent Runtime MCP（前身：Unified MCP Server v3.3.0）
**定位**：自包含、零配置、可攜帶的 AI Agent 執行環境
**語言**：Python 3.11+ | 繁體中文文件與註解
**框架**：FastMCP (MCP SDK 1.25+) + Pydantic v2 + SQLite
**認知框架**：L5-UCF TRC-V-M（統一認知框架）

### 核心理念

```
Markdown 即行為   → Agent 的人格/規則/流程定義在 .md 檔案中，改 .md 就改行為
教練不是門禁     → Policy 回傳教練式回應（分數 + 原因 + 建議 + 範例），而非二元 allow/deny
TRC-V-M 閉環    → 所有任務走 Task→Reference→Code→Verify→Merge，每步可追溯
帶著走           → 單檔啟動，不依賴機器狀態
```

---

## 2. 目錄結構

```
mcp-v3.3.0/                          # 專案根目錄
├── src/                              # 核心原始碼
│   ├── server.py                     # FastMCP 主程式入口
│   ├── config.py                     # Pydantic Settings 配置管理（env prefix: MCP_）
│   ├── security.py                   # SecurityContext 身份驗證
│   ├── connection.py                 # MCP 連線管理
│   ├── storage.py                    # 資料路徑管理（APP_ROOT, LOG_DIR, DATA_DIR）
│   ├── bootstrap.py                  # [Phase 6 ✅] Zero-Config 自動引導（RuntimeInitializer）
│   ├── connector.py                  # [Phase 6 ✅] 連接設定生成（Claude Desktop / VS Code）
│   │
│   ├── runtime/                      # [Phase 1 ✅] .md 行為管理引擎
│   │   ├── models.py                 # 15 個 Pydantic Models（AgentDefinition, PolicyDefinition, ...）
│   │   ├── parser.py                 # MarkdownBehaviorParser — 解析 YAML frontmatter + Markdown body
│   │   └── watcher.py                # RuntimeWatcher — 檔案變更偵測 + 熱重載
│   │
│   ├── agents/                       # [Phase 3 ✅] 認知 Agent 引擎
│   │   ├── models.py                 # 20+ Pydantic Models（Route, Cognitive, Execution）
│   │   ├── router.py                 # AgentRouter — 語意路由（keyword/regex/intent/TF-IDF）
│   │   ├── cognitive.py              # CognitiveAgent — plan/assess/compare/decompose/verify
│   │   └── executor.py               # AgentExecutor — TRC-V-M 完整執行鏈路
│   │
│   ├── cognitive/                    # 認知引擎（思考鏈、推理、規劃）
│   │   ├── engine.py                 # CognitiveEngine（sequential thinking 核心）
│   │   └── repository.py             # 思考鏈持久化（SQLite）
│   │
│   ├── policy/                       # 治理引擎
│   │   ├── manager.py                # PolicyManager（規則載入、評估、合規分數）
│   │   ├── models.py                 # Policy 資料模型
│   │   └── repository.py             # 規則持久化
│   │
│   ├── middleware/                    # 中介層
│   │   ├── core.py                   # protect_tool 裝飾器（日誌 + 安全 + Watchdog + LoopGuard）
│   │   ├── policy.py                 # Policy 攔截中介
│   │   ├── request_logger.py         # 請求日誌
│   │   └── rules.py                  # 規則引擎
│   │
│   ├── tools/                        # 工具層
│   │   ├── __init__.py               # TOOL_REGISTRY — 工具註冊表（所有 composite 工具在此登記）
│   │   ├── composite/                # 複合工具（對外主要介面）
│   │   │   ├── runtime_tool.py       # [Phase 1 ✅] runtime_tool — 9 個 action
│   │   │   ├── database.py           # database_tool
│   │   │   ├── browser.py            # browser_tool
│   │   │   ├── git.py                # git_tool
│   │   │   ├── search.py             # search_tool
│   │   │   ├── project.py            # project_tool
│   │   │   ├── quality.py            # quality_tool
│   │   │   ├── inspector.py          # inspector_tool
│   │   │   ├── memory.py             # memory_tool
│   │   │   ├── govern.py              # [Phase 2 ✅] govern_tool — 6 個 action
│   │   │   ├── agent_hub.py          # [Phase 3 ✅] agent_hub_tool — 6 個 action
│   │   │   ├── think.py              # [Phase 3 ✅] think_tool — 5 個 action
│   │   │   ├── sequential_thinking.py # sequential_thinking（認知工具，舊版）
│   │   │   ├── smart_cycle.py/       # smart_cycle_tool（任務管理）
│   │   │   ├── log.py                # log_tool
│   │   │   └── version.py            # version_tool
│   │   └── *.py                      # 低階工具邏輯（被 composite 包裝，不直接對外）
│   │
│   ├── schemas/                      # 共用資料模型（避免循環依賴的公共介面層）
│   ├── skills/                       # 舊版技能系統（正遷移至 runtime/agents/）
│   ├── adapters/                     # 多 LLM 適配器（Anthropic, OpenAI, Google）
│   ├── plugins/                      # 外掛載入器
│   ├── ui/                           # GUI 介面
│   │   ├── launcher_app.py           # 主啟動器（MCPServerLauncher）
│   │   ├── runtime_editor.py         # [Phase 5 ✅] Runtime 管理（RuntimeTab + 模板 + 審計）
│   │   └── l5_tabs.py                # 認知引擎 + 智慧循環分頁
│   ├── observability/                # 可觀察性（logger, metrics, tracing）
│   └── utils/                        # 共用工具（crash_dump, validators, loop_guard, watchdog）
│
├── runtime/                          # [Phase 1 ✅] .md 行為定義（Agent 的靈魂）
│   ├── agents/                       # Agent 人格定義（6 個 + _custom/）
│   │   ├── architect.md              # 首席系統架構師
│   │   ├── debugging.md              # 智慧調試專家
│   │   ├── feature_dev.md            # 資深功能開發者
│   │   ├── git_ops.md                # Git 運維經理
│   │   ├── optimization.md           # L5 優化專家
│   │   ├── security_auditor.md       # L5 安全審計員
│   │   └── _custom/                  # 使用者自訂（不進版控）
│   ├── policies/                     # 治理規則定義
│   │   ├── default.md                # 全域預設策略
│   │   ├── security.md               # 安全策略（deny 模式）
│   │   ├── sql-safety.md             # SQL 安全規則（coaching 模式）
│   │   └── _custom/
│   ├── workflows/                    # 工作流程定義
│   │   ├── trc-v.md                  # TRC-V-M 思維循環
│   │   ├── shadow-protocol.md        # 影子開發協議
│   │   └── _custom/
│   └── manifest.json                 # 自動產生的索引（由 parser.py 生成）
│
├── tests/                            # 測試套件（210+ passed, 48 runtime tests）
├── config/                           # 舊版配置（policies/default.json，正遷移至 runtime/policies/）
├── data/                             # SQLite 資料庫、日誌、審計軌跡
├── plans/                            # ADR 與實作計畫文件
├── ITERATION_PLAN.md                 # 全局迭代計畫 v3（Phase 0-6 + 時程 + 成功指標）
├── AUDIT_REPORT.md                   # 專案審計報告
├── AGENTS.md                         # 舊版 Rules + Workflows（正遷移至 runtime/）
├── pyproject.toml                    # 專案配置（依賴、ruff、pytest）
├── launcher.py                       # GUI 啟動器入口
└── build.py                          # PyInstaller 打包腳本
```

---

## 3. 啟動與執行

```bash
# 安裝依賴
pip install -e ".[dev]"

# GUI 模式
python launcher.py

# MCP stdio 模式（供 Claude Desktop / VS Code 連接）
python launcher.py --stdio
# 或
python -m src.server --stdio

# 執行測試
pytest tests/ -v --no-cov          # 快速
pytest tests/ -v                   # 含覆蓋率
pytest tests/test_runtime_*.py -v  # 僅 Runtime 測試

# 程式碼檢查
ruff check src/
ruff format src/
```

### 環境變數

所有配置透過 Pydantic Settings 管理，env prefix 為 `MCP_`：

| 變數 | 預設值 | 說明 |
|------|--------|------|
| `MCP_SERVER_MODE` | development | 運行模式 |
| `MCP_READ_ONLY` | false | 唯讀模式 |
| `MCP_ACCESS_TOKEN` | null | 訪問令牌 |
| `MCP_FEATURE_DATABASE` | true | 啟用資料庫工具 |
| `MCP_FEATURE_BROWSER` | true | 啟用瀏覽器工具 |
| `MCP_FEATURE_GIT` | true | 啟用 Git 工具 |

---

## 4. 認知框架：TRC-V-M

本專案強制遵循 L5-UCF TRC-V-M 思維循環。**任何涉及代碼修改的任務都必須走此流程。**

```
T → R → C → V → M
      ↑___________│
           Fail
```

### T（Task Definition）
定義目標、範圍邊界、成功判準（可量化）、限制條件、輸入/輸出格式。
若影響檔案 ≥ 3 或涉及跨模組依賴，必須輸出完整 PRP（執行前整備協議）。

### R（Reference）
查詢既有 codebase patterns、檢查相似實作、識別依賴、形成執行計畫。
必須先讀取相關原始碼再行動——**拒絕瞎猜**。

### C（Code / Construct）
實作解決方案。若涉及修改既有檔案，啟動 **Shadow Protocol**（先在影子副本驗證，再合併）。
保持最小變更原則：一次只做一件事。

### V（Verify）
對照成功判準執行測試。Gate 決策：
- Pass → 進入 M
- Fail → 列出缺口清單，回歸 R 或 C

### M（Merge）
更新版本號、建立回滾點、提交語意化 Commit（Conventional Commits）。

---

## 5. 編碼規範

### 5.1 命名

| 類型 | 慣例 | 範例 |
|------|------|------|
| 模組 | snake_case | `runtime_tool.py` |
| 類別 | PascalCase | `MarkdownBehaviorParser` |
| 函式 | snake_case | `parse_file()` |
| 常數 | SCREAMING_SNAKE | `TOOL_REGISTRY` |
| 環境變數 | SCREAMING_SNAKE | `MCP_SERVER_MODE` |
| Pydantic Model | PascalCase | `AgentDefinition` |

### 5.2 Type Hints — 強制

所有函式必須有完整型別標註。使用 `from __future__ import annotations` 啟用延遲求值。

```python
# ✅ 正確
def parse_file(self, file_path: Union[str, Path]) -> AgentDefinition: ...

# ❌ 禁止
def parse_file(self, file_path): ...
```

### 5.3 Docstrings — 強制

所有公開類別和函式必須有 docstring。模組級 docstring 描述用途。

```python
"""
MarkdownBehaviorParser v4.0
===========================
解析 runtime/ 目錄下的 .md 定義檔。
"""
```

### 5.4 Import 排序

```python
# 1. 標準庫
from __future__ import annotations
import hashlib
from pathlib import Path

# 2. 第三方
from pydantic import BaseModel, Field
import yaml

# 3. 本專案
from src.runtime.models import AgentDefinition
from src.utils import get_logger
```

### 5.5 工具回傳格式 — 統一回應信封

所有 MCP 工具回傳必須遵循統一格式：

```python
# ✅ 正確
return json.dumps({
    "status": "success",     # "success" | "error"
    "action": action,         # 操作名稱
    "data": result,           # 結果資料
}, ensure_ascii=False, indent=2)

# ❌ 禁止：裸回傳
return str(result)
```

### 5.6 錯誤處理

| 層級 | 判斷標準 | 策略 |
|------|---------|------|
| L1 可重試 | 網路逾時、暫時性故障 | 指數退避重試（max 3 次） |
| L2 可降級 | 非核心功能失敗 | 降級回應 + 告警 |
| L3 必須中斷 | 資料完整性風險 | 立即中斷 + 回滾 |
| L4 系統級 | OOM、致命配置錯誤 | graceful shutdown |

**禁止 bare except。** 所有 except 必須指定異常類型：

```python
# ✅ 正確
except (ParseError, ValidationError) as e:
    logger.error("parse_failed", error=str(e))

# ❌ 禁止
except:
    pass
```

---

## 6. .md 行為定義格式

### 6.1 Agent 定義（runtime/agents/*.md）

```yaml
---
kind: agent                    # 必填：定義類型
name: architect                # 必填：唯一識別名（snake_case）
display_name: 首席系統架構師     # 顯示名稱
description: ...               # 描述
version: "4.0"                 # 語意版本
tags: [architecture, design]   # 標籤

triggers:                      # 語意路由觸發條件
  keywords: [架構, 重構]        #   關鍵字精確匹配
  regex: ["(?i)refactor"]      #   正則表達式
  intent: ["design_review"]    #   意圖分類

decision_rules:                # Agent 選擇邏輯
  priority: 80                 #   0-100 越高越優先
  conditions: [...]            #   適用條件
  conflicts_with: [optimization] # 互斥 Agent
  fallback_to: feature_dev     #   低信心時退回

governance:                    # 治理規則
  invariants: [...]            #   不可違反的鐵律
  checklist: [...]             #   完成前必驗清單
  risk_level: medium           #   low / medium / high / critical
  requires_approval: false     #   是否需要人類確認

capabilities:                  # 工具能力
  tools_allowed: [search_tool] #   允許的工具白名單
  tools_denied: [browser_tool] #   禁止的工具黑名單
  max_iterations: 10           #   最大迭代次數

output:                        # 輸出偏好
  format: markdown             #   markdown / text / json
  language: zh-TW              #   語言
  include_diagram: true        #   是否含架構圖
---
(Markdown body：行為描述、思考順序、工具箱)
```

### 6.2 Policy 定義（runtime/policies/*.md）

```yaml
---
kind: policy
name: sql-safety
scope: database                # global / database / security / ...
enforcement: coaching          # coaching（教練式）/ deny（硬阻擋）/ allow（放行）
rules:
  - id: require-where-clause
    severity: critical
    coaching:
      reason: "原因說明"
      standard: "對應標準"
      suggestion: "修正建議"
      example: "before/after 範例"
---
```

### 6.3 Workflow 定義（runtime/workflows/*.md）

```yaml
---
kind: workflow
name: trc-v
steps:
  - id: task
    name: "T — Task"
    actions: [...]
    tools: [sequential_thinking]
    gate: "任務目標已明確定義"
flow:
  on_gate_fail: "回退至上一步"
  max_retries: 3
---
```

---

## 7. 工具架構

### 7.1 層級

| 層級 | 名稱 | 說明 | 範例 |
|------|------|------|------|
| L0 Primary | 語意入口（對外曝光） | IDE 預設顯示 | runtime_tool, agent_hub_tool, govern_tool, think_tool |
| L1 Composite | 複合工具（AI 可調用） | 功能性入口 | database_tool, git_tool, search_tool |
| L2 Internal | 低階邏輯（僅 Agent 內部） | 不對外曝光 | src/tools/*.py 中的原始函式 |

### 7.2 工具註冊流程

所有工具在 `src/tools/__init__.py` 的 `TOOL_REGISTRY` 中登記。新增工具步驟：

1. 在 `src/tools/composite/` 建立新的複合工具檔案
2. 實作 `register_xxx_tool(mcp_server) -> int` 函式
3. 在 `TOOL_REGISTRY` 新增條目
4. 撰寫對應測試

### 7.3 runtime_tool 可用 Action（Phase 1 已完成）

| Action | 說明 | 參數 |
|--------|------|------|
| `info` | Server 完整能力清單 | — |
| `list_agents` | 列出所有 Agent | — |
| `list_policies` | 列出所有 Policy | — |
| `list_workflows` | 列出所有 Workflow | — |
| `get_definition` | 取得 .md 完整內容 | `{kind, name}` |
| `update_definition` | 修改 .md（觸發熱重載） | `{kind, name, content}` |
| `create_agent` | 從模板建立新 Agent | `{name, display_name?, description?}` |
| `validate` | 驗證 .md 格式 | `{kind?, name?, content?}` |
| `reload` | 手動觸發完整重載 | — |

### 7.4 agent_hub_tool 可用 Action（Phase 3 已完成）

| Action | 說明 | 參數 |
|--------|------|------|
| `ask` | 完整 TRC-V-M 執行 | `{request, context?, priority?, agent?, affected_files?}` |
| `plan` | 僅 T 階段規劃 | `{request, context?, priority?, agent?}` |
| `verify` | V 階段驗收 | `{plan, results?, agent?}` |
| `route` | 語意路由測試 | `{request, context?}` |
| `list` | 列出可用 Agent | — |
| `info` | 路由表與狀態 | — |

### 7.5 think_tool 可用 Action（Phase 3 已完成）

| Action | 說明 | 參數 |
|--------|------|------|
| `think` | 結構化思考（相容 sequential_thinking） | `{thought/request, context?, priority?}` |
| `plan` | 快速規劃 | `{request, priority?}` |
| `assess` | 風險評估 | `{description, affected_files?, affected_modules?}` |
| `compare` | 方案比較矩陣 | `{question, options: [{name, pros, cons, effort}]}` |
| `decompose` | TRC-V-M 任務拆解 | `{objective, priority?}` |

---

## 8. 安全與治理規則

### 8.1 硬性禁令（不可覆寫）

| 禁令 | 範圍 | 原因 |
|------|------|------|
| 禁止 bare except | 全域 | 隱藏錯誤，無法定位問題 |
| 禁止 `rm -rf`、`DROP TABLE` 無 WHERE | 系統指令 / SQL | 不可逆破壞操作 |
| 禁止提交 .env / *.pem / *_secret* | Git | 機敏資訊洩漏 |
| 禁止直接修改 src/core/* | 開發 | 必須走 Shadow Protocol |
| 禁止無 type hints 的公開函式 | 程式碼品質 | 型別安全強制 |
| 禁止 f-string 拼接 SQL | 資料庫 | SQL Injection 風險 |

### 8.2 教練式治理（Coaching Mode）

當規則被觸發時，不只回傳「不允許」，而是回傳完整教練式回應：

```json
{
  "action": "deny",
  "score": 0.15,
  "rule_id": "require-where-clause",
  "reason": "無 WHERE 子句的 DELETE 會影響整個表",
  "standard": "SQL Safety: 所有修改操作必須明確指定影響範圍",
  "suggestions": ["添加 WHERE 子句限定範圍"],
  "examples": [{"before": "DELETE FROM users", "after": "DELETE FROM users WHERE status = 'inactive'"}]
}
```

### 8.3 Shadow Protocol

涉及修改既有檔案時的強制隔離流程：

```
Create _shadow.py → Implement on shadow → Verify tests → Gate pass? → Apply to original → Cleanup
```

觸發條件：修改 `src/core/*`、`src/server.py`、`src/policy/*`、`src/middleware/*`、資料庫 Schema。

---

## 9. Git 規範

### 9.1 Conventional Commits

```
<type>(<scope>): <description>
```

| type | 說明 | 範例 |
|------|------|------|
| feat | 新功能 | `feat(runtime): add runtime_tool with 9 actions` |
| fix | Bug 修復 | `fix(conftest): remove deprecated event_loop fixture` |
| refactor | 重構 | `refactor(tools): consolidate to composite pattern` |
| test | 測試 | `test(runtime): add 48 parser/watcher/tool tests` |
| docs | 文件 | `docs: update ITERATION_PLAN.md to v3` |
| chore | 建構/依賴 | `chore(deps): add pyyaml>=6.0` |

### 9.2 提交前檢查

```bash
ruff check src/                # Lint 通過（0 errors）
pytest tests/ -x --no-cov     # 測試通過
```

---

## 10. 測試規範

### 10.1 檔案命名

| 類型 | 命名 | 路徑 |
|------|------|------|
| 單元 / 整合測試 | `test_*.py` | tests/ |
| 功能驗證測試 | `Verify_*.py` | tests/ |
| E2E 測試 | `Verify_MCP_Client_E2E.py` | tests/ |

### 10.2 測試寫法

```python
import pytest
from src.runtime.models import AgentDefinition

class TestParseFile:
    """使用 class 分組同一功能的測試"""

    def test_parse_agent(self, parser, tmp_runtime):
        """測試名稱描述預期行為"""
        agent = parser.parse_file(tmp_runtime / "agents" / "test.md")
        assert isinstance(agent, AgentDefinition)
        assert agent.name == "test"

    def test_file_not_found(self, parser):
        """邊界情況：檔案不存在"""
        with pytest.raises(ParseError, match="File not found"):
            parser.parse_file("/nonexistent.md")
```

### 10.3 Fixture 規則

- 使用 `tmp_path` 或 `tmp_runtime` 建立隔離測試環境
- 避免依賴外部服務（mock 之）
- async 測試使用 `pytest.mark.asyncio`（pyproject.toml 已設 `asyncio_mode = "auto"`）
- conftest.py 使用 `async with` 管理 lifecycle，不使用已棄用的 `event_loop` fixture

### 10.4 當前測試狀態

| 指標 | 數值 |
|------|------|
| Total tests | 333+ (Phase 6 — v4.0 RC) |
| Passing | 333+ all passed（48 runtime + 62 policy + 106 agent + 13 tool-tier + 41 editor + 27 bootstrap + others） |
| Phase 1-3 focused | 216 passed (48 + 62 + 106) |
| Pre-existing failures | 0（Phase 4 已修復全部 15 個歷史失敗） |
| Coverage | 60%+ |
| Target coverage | 75% |

---

## 11. 任務路由表

收到工程任務時，根據關鍵字自動路由到對應 Agent 和優先級：

| 關鍵字 | 路由 Agent | Workflow | 預設優先級 |
|--------|-----------|----------|-----------|
| 架構、設計、design、ADR、重構 | architect | trc-v | P2 |
| 新功能、feature、實作、開發 | feature_dev | trc-v | P3 |
| bug、error、錯誤、壞了、debug | debugging | trc-v + shadow | P1 |
| 優化、效能、重構、tech debt | optimization | trc-v + shadow | P5 |
| git、commit、push、merge | git_ops | trc-v | P3 |
| security、安全、漏洞、密鑰 | security_auditor | trc-v | P1 |
| test、測試、coverage | feature_dev | trc-v | P3 |
| deploy、部署、release | git_ops | trc-v | P2 |
| review、PR、審查 | architect | trc-v | P2 |

---

## 12. 分級交付合約

所有任務輸出依優先級分級，避免低優先級任務產生冗餘交付物：

### Tier 1：完整交付（P1 / P2）

必須輸出 6 項：Summary、Conclusions、Action Items、Verification Report、Uncertainties、Evidence。

### Tier 2：標準交付（P3）

必須輸出 3 項：Summary、Verification Report、Action Items。

### Tier 3：精簡交付（P4 / P5）

輸出 1 項：Summary（含完成確認）。

---

## 13. 開發進度快照

| Phase | 名稱 | 狀態 | 關鍵產物 |
|-------|------|------|---------|
| 0 | 清理與基礎整備 | ✅ 完成 | ruff 0 errors, 210 tests, 60% coverage |
| 1 | .md 行為管理系統 | ✅ 完成 | runtime/, parser, watcher, runtime_tool, 48 tests |
| 2 | 教練式治理引擎 | ✅ 完成 | CoachingResponse, govern_tool(6 actions), 審計, 62 tests |
| 3 | 認知 Agent 引擎 | ✅ 完成 | AgentRouter, CognitiveAgent, AgentExecutor, agent_hub_tool, think_tool, 106 tests |
| 4 | 工具精簡與 IDE 偵測 | ✅ 完成 | ToolTier(L0/L1/L2), workspace_tool, Hello Handshake, 15→0 failures, 13 tests |
| 5 | 可視化 UI | ✅ 完成 | RuntimeTab, DefinitionManager, 12 模板, 審計日誌, 語法高亮, 41 tests |
| 6 | Zero-Config 封裝 | ✅ 完成 | RuntimeInitializer, ConnectionConfigGenerator, Docker, PyInstaller, 27 tests |

**詳細計畫**：見 `ITERATION_PLAN.md`

---

## 14. 關鍵依賴

```toml
# pyproject.toml [project.dependencies]
mcp>=1.0.0            # MCP Protocol SDK (FastMCP)
pydantic>=2.0         # 資料模型 + 驗證
pydantic-settings>=2.0 # 環境變數配置管理
pyyaml>=6.0           # YAML frontmatter 解析
structlog>=24.0       # 結構化日誌
aiosqlite>=0.19       # 非同步 SQLite
rich>=13.0            # Terminal UI
playwright>=1.40      # 瀏覽器自動化（可選）
```

---

## 15. 常見操作速查

### 新增一個 Agent

```bash
# 方式 1：透過 runtime_tool（程式化）
runtime_tool(action="create_agent", params={"name": "my_agent", "display_name": "我的 Agent"})

# 方式 2：手動建立 .md 檔案
# 在 runtime/agents/ 下建立 my_agent.md，遵循 §6.1 格式
# RuntimeWatcher 會在 3 秒內自動偵測並載入
```

### 修改 Agent 行為

直接編輯 `runtime/agents/<name>.md`，修改 YAML frontmatter 或 Markdown body。
RuntimeWatcher 自動偵測變更並熱重載，無需重啟 Server。

### 新增一條治理規則

在 `runtime/policies/` 新增 .md 檔案，遵循 §6.2 格式。
或在現有 policy .md 的 `rules` 陣列中新增條目。

### 新增一個 MCP 工具

1. 在 `src/tools/composite/` 建立 `my_tool.py`
2. 實作 `register_my_tool(mcp_server) -> int`
3. 在 `src/tools/__init__.py` 的 `TOOL_REGISTRY` 新增：
   ```python
   ("my_feature", "src.tools.composite.my_tool", "register_my_tool"),
   ```
4. 撰寫 `tests/test_my_tool.py`

### 執行 Runtime 診斷

```python
# 在 MCP 客戶端中
runtime_tool(action="info")           # 檢視完整能力清單
runtime_tool(action="validate", params={"kind": "agent", "name": "architect"})  # 驗證特定 .md
runtime_tool(action="reload")         # 強制全量重載
```

---

## 16. 已知限制與注意事項

1. **Python 3.11+**：本專案使用 `str | None` 語法和 `asyncio.TaskGroup`，不支援 3.10。
2. **Playwright 可選**：瀏覽器工具需 `playwright install chromium`，但 Server 核心不依賴它。
3. **SQLite 單寫入者**：aiosqlite 在高併發寫入時可能出現鎖競爭，生產環境考慮 WAL 模式。
4. **Pre-existing test failures**：✅ 已於 Phase 4 全部修復（15→0），涵蓋 8 個測試檔案。
5. **E2E 測試需要 Server**：`Verify_MCP_Client_E2E.py` 需要實際啟動 Server，CI 中標記為 `deselected`。
6. **config.py 循環依賴**：`src.storage` import 位於 `get_app_root` 之後（帶 `# noqa: E402`），這是刻意設計。
