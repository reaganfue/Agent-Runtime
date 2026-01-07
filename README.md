# 統一代理生態系統 MCP 伺服器

<p align="center">
  <strong>本地可運行的 MCP (Model Context Protocol) 伺服器</strong><br>
  整合數據庫管理、瀏覽器自動化與調試監控功能
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Standard-L4%20Industrial-blue?style=flat-square" alt="L4 Standard">
  <img src="https://img.shields.io/badge/Tests-30%2F30%20Passed-success?style=flat-square" alt="Tests Passed">
  <img src="https://img.shields.io/badge/Python-3.11%2B-blue?style=flat-square" alt="Python Version">
</p>
<p align="center">
  <em>Verified by Unified Agent (Antigravity) - 2026-01-06</em>
</p>

---

## ✨ 功能特色

### 🗄️ 數據庫與架構管理
- **SQL 查詢執行** - SELECT/INSERT/UPDATE/DELETE
- **資料表建立** - JSON 定義自動建立
- **TypeScript 型別生成** - 根據 Schema 自動生成

### 🌐 瀏覽器自動化 (16 個工具)
- **截圖與視覺分析** - 擷取頁面或元素
- **DOM 結構檢視** - 獲取頁面結構樹
- **控制台日誌** - 讀取 console.log 與錯誤
- **網路請求審核** - 監控 API 請求
- **效能審計** - LCP, CLS, TTFB 等指標
- **分頁管理** - 建立/切換/關閉分頁
- **用戶行為模擬** - click, fill, hover, drag, upload

### 🛠️ 基礎設施管理
- **專案配置** - 獲取伺服器與功能狀態
- **環境變數** - 讀寫 .env 檔案
- **專案掃描** - 列出專案結構

### 🔍 調試與監控
- **請求追蹤 (New)** - 視覺化查看所有 AI 請求紀錄 (Request Inspector)
- **智慧狀態 (New)** - 自動偵測外部連線並顯示活躍狀態
- **系統匣支援 (New)** - 最小化至右下角背景運行
- **日誌檢索** - 搜尋與篩選運行時日誌
- **錯誤分析** - 堆疊追蹤與修復建議
- **全鏈路追蹤 (TraceContext)** - 每個請求附帶 TraceID
- **自動化驗屍 (CrashDumper)** - 崩潰時自動生成詳細報告
- **效能剖析 (Profiler)** - 識別程式效能瓶頸

### 🏭 工業級標準
- **代碼地圖** - 嚴格的 Section Headers 結構
- **除錯 SOP** - 標準化的 Monitor -> Triage -> RCA 流程

---

## 🚀 快速開始

### 方式一：雙擊啟動

| 檔案 | 功能 |
|------|------|
| `啟動伺服器.bat` | 開啟 GUI 控制台 |
| `啟動伺服器.pyw` | 靜默開啟 GUI (推薦) |
| `測試配置.bat` | 測試伺服器配置 |

### 方式二：命令列

```bash
# 安裝依賴
pip install -e ".[dev]"
playwright install chromium

# 啟動 GUI
python launcher.py

# 啟動 stdio 模式 (供 MCP 客戶端連接)
python -m src.server --stdio

# 測試配置
python -m src.server --test
```

---

## 🔧 配置

複製 `.env.example` 為 `.env` 並調整：

```bash
copy .env.example .env
```

### 環境變數

| 變數 | 說明 | 預設值 |
|------|------|--------|
| `MCP_READ_ONLY` | 唯讀模式 | `false` |
| `FEATURE_DATABASE` | 數據庫工具 | `true` |
| `FEATURE_BROWSER` | 瀏覽器工具 | `true` |
| `FEATURE_INFRASTRUCTURE` | 基礎設施工具 | `true` |
| `FEATURE_DEBUGGING` | 調試工具 | `true` |
| `BROWSER_HEADLESS` | 無頭模式 | `true` |

---

## 📦 如何連線 MCP 伺服器

### 步驟一：確認伺服器資訊

啟動 GUI 後，在「🔗 連線監控」分頁可查看：
- **主機名稱**: 您的電腦名稱
- **本機 IP**: 伺服器 IP 地址
- **連線 ID**: 每次連線的唯一識別碼

### 步驟二：配置 MCP 客戶端

> ⚠️ **重要**：本專案需要 **Python 3.11+**。如果您的系統預設 Python 版本較低，請使用完整路徑指向正確版本。

#### Antigravity

1. 開啟設定目錄：`%USERPROFILE%\.gemini\antigravity\`
2. 建立或編輯 `mcp_config.json` 檔案
3. 加入以下配置（**注意使用完整 Python 路徑**）：

```json
{
  "mcpServers": {
    "unified-mcp": {
      "command": "C:/Users/User/miniconda3/python.exe",
      "args": ["-m", "src.server", "--stdio"],
      "cwd": "C:/Users/User/Desktop/mcp"
    }
  }
}
```

4. 重新啟動 Antigravity

> 💡 **疑難排解**：如果出現 `ModuleNotFoundError`，請確認：
> 1. `command` 使用的是 Python 3.11+ 的完整路徑
> 2. 已在該 Python 環境執行 `pip install -e .` 安裝專案

#### Cursor

1. 開啟 Cursor 設定目錄：`%USERPROFILE%\.cursor\`
2. 建立或編輯 `mcp.json` 檔案
3. 加入以下配置：

```json
{
  "mcpServers": {
    "unified-mcp": {
      "command": "python",
      "args": ["-m", "src.server", "--stdio"],
      "cwd": "C:/Users/User/Desktop/mcp"
    }
  }
}
```

4. 重新啟動 Cursor

> 💡 **快捷操作**: 在 GUI 啟動器中點擊「📋 複製配置」可自動複製配置

#### VS Code (Copilot)

在 VS Code 設定中搜尋 "MCP"，配置伺服器連接參數。

#### Claude Desktop

編輯 Claude Desktop 的 MCP 設定檔，加入相同配置。

### 步驟三：驗證連線

1. 啟動伺服器（雙擊 `啟動伺服器.bat` 或執行 `python -m src.server --stdio`）
2. 在 MCP 客戶端中使用任一工具
3. 在 GUI 的「🔗 連線監控」分頁查看連線記錄

### 連線追蹤功能

伺服器會自動記錄每次連線：
- **連線 ID**: 唯一識別碼
- **客戶端名稱**: MCP Client
- **IP 地址**: 客戶端 IP
- **連線時間**: 時間戳記
- **請求次數**: 工具調用統計

連線記錄存放於 `logs/connections/connections.jsonl`

---

## 🧪 測試

```bash
pytest tests/ -v
# 25 passed in 0.24s
```

---

## 📚 工具清單 (48 個)

<details>
<summary><strong>🗄️ 數據庫工具 (5 個) - 資料存取與管理</strong></summary>

| 工具名稱 | 功能說明 | 啟動時機 (When to use) |
| :--- | :--- | :--- |
| `execute_sql` | 執行 SELECT 查詢語句。 | 當需要檢索特定數據、生成報表或驗證資料內容時使用。 |
| `execute_sql_write` | 執行 INSERT, UPDATE, DELETE 等寫入操作。 | 當需要新增記錄、更新狀態或刪除舊資料時使用 (需寫入權限)。 |
| `get_database_schema` | 獲取完整的資料庫資料表結構 (Schema)。 | 在編寫 SQL 查詢前使用，以了解資料表名稱、欄位名稱與關聯性。 |
| `generate_types` | 根據 Schema 自動生成 TypeScript 型別定義。 | 當開發前端應用程式或需要強型別整合時使用。 |
| `create_table` | 使用 JSON 定義快速建立新資料表。 | 當需要為新功能建立儲存空間，且不想手寫複雜 CREATE TABLE 語句時使用。 |
</details>

<details>
<summary><strong>🌐 瀏覽器工具 (16 個) - 網頁自動化與測試</strong></summary>

**導航與分頁管理**
| 工具名稱 | 功能說明 | 啟動時機 (When to use) |
| :--- | :--- | :--- |
| `navigate_page` | 讓瀏覽器導航至指定 URL。 | 當需要開始訪問一個網站或跳轉頁面時使用。 |
| `new_page` | 開啟一個新的空白分頁或指定網址。 | 當需要多工處理或保持當前頁面狀態同時訪問新頁面時。 |
| `list_pages` | 列出所有開啟的分頁資訊 (ID, Title, URL)。 | 當分頁過多需要確認當前上下文，或切換分頁前使用。 |
| `select_page` | 切換焦點至指定索引的分頁。 | 當需要在不同分頁間切換操作時使用。 |
| `close_page` | 關閉當前或指定的分頁。 | 當任務完成或需要釋放資源時使用。 |

**頁面分析與感知**
| 工具名稱 | 功能說明 | 啟動時機 (When to use) |
| :--- | :--- | :--- |
| `take_screenshot` | 擷取全頁或特定元素的截圖。 | 當需要視覺驗證 UI 顯示、記錄錯誤畫面或確認渲染結果時。 |
| `get_dom_tree` | 獲取簡化版的 DOM 結構樹。 | 當 LLM 需要理解頁面佈局以決定如何點擊或填寫表單時必用。 |
| `get_console_logs` | 獲取瀏覽器的 Console 輸出 (Log/Error)。 | 當網頁功能異常，需要檢查是否為前端 JavaScript 錯誤時使用。 |
| `monitor_network` | 捕捉頁面的網路請求 (API Calls, Resources)。 | 當需要分析 API 回傳值、檢查載入效能或除錯網路問題時使用。 |
| `performance_audit` | 測量頁面效能指標 (LCP, CLS, TTFB)。 | 當需要優化網頁載入速度或進行 SEO 技術審計時使用。 |

**互動操作**
| 工具名稱 | 功能說明 | 啟動時機 (When to use) |
| :--- | :--- | :--- |
| `click` | 模擬滑鼠點擊指定選擇器 (Selector) 的元素。 | 當需要透過點擊按鈕、連結來觸發功能時使用。 |
| `fill_form` | 在輸入框 (Input/Textarea) 填入文字。 | 當需要登入、搜尋、填寫表單資料時使用。 |
| `press_key` | 模擬鍵盤按鍵 (如 Enter, Tab, Arrows)。 | 當需要提交表單、關閉對話框或進行鍵盤導航時使用。 |
| `hover` | 模擬滑鼠懸停在元素上。 | 當需要觸發下拉選單、Tooltip 提示或懸停特效時使用。 |
| `drag` | 將元素從 A 點拖曳至 B 點。 | 當需要操作看板 (Kanban)、滑桿或排序清單時使用。 |
| `upload_file` | 上傳檔案至 `<input type="file">` 元素。 | 當流程需要上傳圖片、文件等本地檔案時使用。 |
</details>

<details>
<summary><strong>🛠️ 基礎設施工具 (5 個) - 系統配置與環境</strong></summary>

| 工具名稱 | 功能說明 | 啟動時機 (When to use) |
| :--- | :--- | :--- |
| `get_project_config` | 獲取伺服器當前的配置與功能開關狀態。 | 當不確定伺服器名稱、模式或哪些功能被啟用時使用。 |
| `get_environment_info` | 獲取詳細的執行環境資訊 (OS, Python 版本, 路徑)。 | 當遇到路徑相關錯誤或需要確認 Python 環境 (如 Conda vs System) 時使用。 |
| `list_project_files` | 列出專案目錄下的檔案結構。 | 當需要探索專案架構、尋找特定檔案或確認檔案位置時使用。 |
| `read_env_file` | 讀取 `.env` 檔案中的環境變數。 | 當需要檢查 API Key、資料庫連線字串等敏感配置是否正確時使用。 |
| `write_env_file` | 新增或更新 `.env` 檔案變數。 | 當需要動態切換配置、更新金鑰或設定新的環境參數時使用。 |
</details>

<details>
<summary><strong>🔍 調試工具 (4 個) - 日誌與錯誤分析</strong></summary>

| 工具名稱 | 功能說明 | 啟動時機 (When to use) |
| :--- | :--- | :--- |
| `get_logs` | 獲取伺服器運行時的記憶體日誌 (近期紀錄)。 | 當剛發生錯誤，需要立即查看最近幾筆操作紀錄時使用。 |
| `read_log_file` | 讀取磁碟上的完整日誌檔案。 | 當需要追溯歷史問題，或記憶體日誌已被覆蓋時使用。 |
| `add_log` | 手動寫入一條結構化日誌。 | 當需要在複雜流程中留下標記 (Checkpoint) 或記錄自定義除錯訊息時使用。 |
| `analyze_error` | 傳入錯誤訊息，獲得 AI 分析的根因與建議。 | 當遇到看不懂的 Traceback 或 Error Message，需要專家級修復建議時使用。 |
| `profile_execution` | 分析 Python 程式碼片段的效能瓶頸 (cProfile)。 | 當覺得某段程式碼執行速度很慢，想知道時間花在哪裡時使用。 |

> 💡 **提示**: 啟動器的「📝 請求紀錄」分頁提供了更直觀的視覺化介面，可即時監控上述工具的調用狀況與參數詳情。
</details>

<details>
<summary><strong>🏭 品質管控工具 (4 個) - 規範與測試</strong></summary>

| 工具名稱 | 功能說明 | 啟動時機 (When to use) |
| :--- | :--- | :--- |
| `validate_code_style` | 驗證檔案是否符合「工業級區塊標頭」規範。 | 在完成代碼編輯後，確保提交的代碼符合專案結構要求時使用。 |
| `get_coding_standard` | 獲取當前的編碼標準與除錯 SOP 摘要。 | 當忘記檔案結構應該長什麼樣，或需要參考標準作業流程時使用。 |
| `run_tests` | 執行自動化測試 (pytest) 並獲取結果摘要。 | 在修改功能後，驗證是否破壞現有功能 (Regression Testing) 時必用。 |
| `analyze_dependencies` | 分析 Python 檔案的導入 (Imports) 關係。 | 當需要重構模組，或想了解檔案依賴了哪些外部套件時使用。 |
</details>

<details>
<summary><strong>⌨️ IDE 整合工具 (6 個) - Git 與搜尋</strong></summary>

| 工具名稱 | 功能說明 | 啟動時機 (When to use) |
| :--- | :--- | :--- |
| `commit_changes` | 提交變更 (git commit)。 | 完成一個小功能或修復後，需要保存版本時使用。 |
| `view_diff` | 查看當前變更差異 (git diff)。 | 在提交前，檢查自己到底改了什麼檔案與內容時使用。 |
| `switch_branch` | 切換或建立 Git 分支。 | 開始新任務前，建立獨立分支以隔離變更時使用。 |
| `get_commit_history` | 查看 Git 提交歷史。 | 追溯之前的修改紀錄或尋找特定版本時使用。 |
| `search_in_files` | 專案全域正則搜尋。 | 尋找變數引用、特定字串或代碼片段在整個專案的位置時使用。 |
| `replace_in_files` | 批量搜尋並取代 (支援 Regex)。 | 重構變數名稱、更新 API 呼叫或大規模修改文字時使用。 |
</details>

<details>
<summary><strong>🔄 智慧迭代工具 (Smart Cycle) (4 個) - 整合開發引擎</strong></summary>

| 工具名稱 | 功能說明 | 啟動時機 (When to use) |
| :--- | :--- | :--- |
| `manage_mission` | 全能型任務管理 (建立/更新/結束)。 | 無論是 Sprint 規劃、Bug 修復或功能開發，都從這裡開始。一次調用即可設定目標與上下文。 |
| `execute_cycle` | 執行開發循環 (測試/提交/分析)。 | 核心引擎。告訴它 "Run Tests" 或 "Commit"，它會自動處理執行、記錄日誌並回傳結果。支援 "測試通過自動提交"。 |
| `execute_mega_cycle` | 大型迭代優化 (Style->Test->Commit)。 | **Pro功能**。一鍵對整個模組進行品質審計、格式修復、測試與提交。 |
| `query_mission` | 統一查詢介面 (狀態/歷史/摘要)。 | 想知道 "現在進度到哪" 或 "剛剛發生什麼事" 時使用。 |
</details>

<details>
<summary><strong>🧠 長期記憶工具 (Memory) (3 個) - 知識庫管理</strong></summary>

| 工具名稱 | 功能說明 | 啟動時機 (When to use) |
| :--- | :--- | :--- |
| `read_memory` | 讀取專案記憶。 | 當需要回顧過去的決策、架構限制或用戶偏好時使用。 |
| `write_memory` | 寫入或更新記憶。 | 當做出重大決策、發現重要知識或需要永久保存某些資訊時使用。 |
| `search_memory` | 關鍵字搜尋記憶。 | 當不確定具體 Key，只記得關鍵字時使用。 |
</details>

---

## 🔒 安全性

| 機制 | 說明 |
|------|------|
| **Middleware 中間件** | 攔截 DROP/TRUNCATE/SQL 注入 |
| **唯讀模式** | `MCP_READ_ONLY=true` 禁止寫入 |
| **功能分組** | 可單獨禁用特定工具組 |
| **訪問令牌** | 支援 PAT 身份驗證 |
| **輸入驗證** | Pydantic 型別驗證 |

---

## 📁 專案結構

```
mcp/
├── src/                    # 原始碼
│   ├── server.py           # MCP 主程式
│   ├── middleware.py       # 安全中間件
│   └── tools/              # 工具模組
├── tests/                  # 單元測試
├── .ai/                    # AI 協作文檔
├── launcher.py             # GUI 啟動器
├── 啟動伺服器.bat          # 雙擊啟動
└── pyproject.toml          # 專案配置
```

---

## 📄 授權

MIT License
