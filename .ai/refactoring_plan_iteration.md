# MCP 迭代功能重構計畫 (Unified Iteration Logic)

## 1. 問題分析 (Status Quo)

目前 `src/tools/iteration.py` 將迭代功能拆分為三個獨立垂直領域（開發、專案、重構），導致以下問題：

1.  **工具碎片化**: Agent 需要掃描 10+ 個工具才能找到對應的迭代操作 (`set_iteration_goal`, `create_iteration`, `analyze_refactor`...)。
2.  **上下文分散**: "開發迭代" 與 "專案迭代" 資料不互通，無法將一個開發中的 Bug Fix 直接關聯到專案 Sprint 任務。
3.  **效能低落**: Agent 為了一個簡單的狀態更新 (Update Status)，需要多次來回調用 (Get -> Update)。
4.  **重複邏輯**: 三種迭代模式底層皆為「目標 -> 執行 -> 驗證」循環，代碼存在大量重複。

## 2. 重構目標 (Objectives)

1.  **統一模型 (Unified Model)**: 將所有迭代類型抽象為 **"Session" (會話)** 或 **"Cycle" (循環)**，統一資料結構。
2.  **整合接口 (Consolidated API)**: 將 12+ 個工具縮減為 **3-4 個核心全能工具**。
3.  **批次處理 (Batching)**: 支援單次調用完成「建立 + 分派 + 啟動」或「執行 + 更新狀態」。
4.  **高效能 (High Performance)**: 減少 I/O 與 Token 消耗，提供更豐富的上下文回傳。

## 3. 架構設計 (Proposed Architecture)

### 核心概念：Unified Session
不再區分 `Project`, `Development`, `Refactor` 為不同實體，而是透過 `type` 標籤區分，並共享基礎屬性。

```python
class Session:
    id: str
    type: str  # "project", "feature", "bugfix", "refactor"
    parent_id: Optional[str] # 支援子任務/子迭代
    status: str
    context: Dict # 任意 metadata (git branch, target files...)
    timeline: List[Event]
```

### 新工具設計 (Proposed Tools)

我們將原本的 10+ 個工具整合為 **3 個核心工具**：

#### 1. `manage_mission` (生命週期與配置)
*全能型管理工具，負責建立、配置、結束任務。*

- **功能**: Create, Update, Stop, Complete
- **參數**:
    - `action`: "create" | "update" | "complete" | "archive"
    - `type`: "sprint" | "task" | "refactor" (僅 create 用)
    - `parent_id`: 關聯上層迭代 (如將 Bug Fix 關聯到 Sprint)
    - `config`: { goals, context, constraints }
- **優勢**: Agent 可以一次性建立並設定好所有參數，不用分段呼叫。

#### 2. `execute_cycle` (執行與推動)
*核心驅動工具，負責「執行一步」並回報結果。*

- **功能**: 執行測試、記錄進度、更新狀態、觸發自動化邏輯
- **參數**:
    - `mission_id`: 任務 ID
    - `action`: "run_tests" | "commit" | "log_progress" | "analyze"
    - `context`: 執行所需的額外參數 (如修改了哪些檔案)
- **智慧邏輯**:
    - 若 action="run_tests"，後端可直接調用 pytest 並將結果寫入 mission timeline，**Agent 不需再額外調用 `run_tests` 工具**，直接獲得結果與分析。
    - 支援 "Auto-Commit"：測試通過後自動 commit。

#### 3. `query_mission` (檢索與感知)
*統一查詢接口。*

- **功能**: 獲取狀態、歷史、報告
- **參數**:
    - `query`: "status" | "history" | "summary" | "tree"
    - `filters`: { type, status }
- **回傳**: 經過摘要的精簡資訊，避免 Token 爆炸。

## 4. 遷移路徑 (Migration Plan)

1.  **Phase 1: 核心實作**
    - 建立 `src/tools/smart_cycle.py` (新模組)。
    - 實作 `IterationManager` 統一後端邏輯。
    - 建立統一的 `backups` 與 `data` 結構。

2.  **Phase 2: 邏輯遷移**
    - 將 `run_tests` (Quality)、`commit_changes` (Git) 的邏輯整合進 `execute_cycle` 的 hook 中。
    - 廢棄 `src/tools/iteration.py`。

3.  **Phase 3: 驗證**
    - 測試新舊邏輯的差異。
    - 驗證 Agent 在處理複合任務時的 Step 數是否減少。

## 5. 預期效益

| 指標 | 舊架構 | 新架構 | 改善 |
|:---|:---|:---|:---|
| 工具數量 | 12+ | 3 | **-75%** |
| 建立迭代所需 Step | 2-3 | 1 | **-66%** |
| 執行測試循環所需 Step | 3-4 (Edit->Test->Log) | 1 (Execute) | **-70%** |
| 上下文連貫性 | 低 (分散在不同檔案) | 高 (統一 Timeline) | **High** |
