# MCP 伺服器功能擴充計畫

## 📋 當前狀態
- **已實作工具數**: 35 個
- **功能模組**: 資料庫 (5) / 瀏覽器 (16) / 基礎設施 (5) / 調試 (5) / 品質管控 (4)

---

## 🎯 擴充建議

### 🔄 Git 版本控制組 (優先級：⭐⭐⭐)

#### commit_changes
自動 commit 變更並生成 commit message。
- **參數**: 
  - `message` (可選): 自訂 commit 訊息
  - `files` (可選): 要 commit 的檔案列表，預設為所有變更
- **返回**: commit hash 與結果

#### view_diff
查看當前工作區的變更差異。
- **參數**: 
  - `file_path` (可選): 特定檔案路徑
  - `staged` (可選): 是否只看已暫存的變更
- **返回**: diff 內容

#### switch_branch / create_branch
分支管理操作。
- **參數**: 
  - `branch_name`: 分支名稱
  - `create_if_not_exists` (可選): 不存在時自動建立
- **返回**: 當前分支資訊

#### get_commit_history
獲取 commit 歷史記錄。
- **參數**: 
  - `limit` (預設: 10): 返回筆數
  - `branch` (可選): 指定分支
- **返回**: commit 列表 (hash, author, date, message)

---

### 🔍 專案搜尋增強組 (優先級：⭐⭐⭐)

#### search_in_files
在整個專案中搜尋字串或正則表達式。
- **參數**: 
  - `pattern`: 搜尋模式 (支援正則)
  - `extensions` (可選): 限制副檔名
  - `exclude_dirs` (可選): 排除目錄
- **返回**: 匹配結果列表 (檔案路徑, 行號, 內容)

#### replace_in_files
批量替換字串 (重構利器)。
- **參數**: 
  - `search`: 要搜尋的字串
  - `replace`: 替換成的字串
  - `file_pattern` (可選): 檔案過濾模式
  - `dry_run` (預設: true): 是否只預覽不實際執行
- **返回**: 受影響的檔案列表與預覽

#### find_todos
掃描專案中的 TODO/FIXME 註解。
- **參數**: 
  - `tags` (預設: ["TODO", "FIXME", "HACK"]): 要搜尋的標籤
- **返回**: 待辦事項列表 (檔案, 行號, 內容)

---

### 🗄️ 資料庫維護組 (優先級：⭐⭐)

#### backup_database
快速備份資料庫。
- **參數**: 
  - `backup_name` (可選): 備份檔案名稱 (預設自動加時間戳)
  - `compress` (預設: true): 是否壓縮
- **返回**: 備份檔案路徑與大小

#### restore_database
從備份檔案還原資料庫。
- **參數**: 
  - `backup_file`: 備份檔案路徑
  - `confirm` (必須為 true): 安全確認
- **返回**: 還原結果

#### optimize_database
資料庫優化 (VACUUM / 重建索引)。
- **參數**: 無
- **返回**: 優化前後的資料庫大小對比

---

### 🛡️ 安全與進階品質檢測 (優先級：⭐⭐)

#### security_scan
檢查常見安全漏洞。
- **參數**: 
  - `file_path` (可選): 特定檔案，預設掃描整個專案
- **返回**: 潛在安全問題列表 (SQL injection, XSS, hardcoded secrets 等)

#### complexity_analysis
計算函式複雜度 (圈複雜度)。
- **參數**: 
  - `file_path`: Python 檔案路徑
  - `threshold` (預設: 10): 複雜度警告閾值
- **返回**: 函式複雜度報告

#### dead_code_finder
找出未使用的函式與變數。
- **參數**: 
  - `target_dir` (預設: "src"): 掃描目錄
- **返回**: 未使用的程式碼列表

---

### 📊 資料視覺化組 (優先級：⭐)

#### generate_chart
將資料轉換成圖表。
- **參數**: 
  - `data`: JSON 格式的資料
  - `chart_type`: 圖表類型 (line, bar, pie)
  - `output_path` (可選): 輸出檔案路徑
- **返回**: 圖表 HTML 或圖片 base64

#### create_dashboard
生成簡單的監控 dashboard。
- **參數**: 
  - `metrics`: JSON 格式的指標資料
  - `title`: Dashboard 標題
- **返回**: HTML dashboard 檔案路徑

---

### 🚀 API 測試組 (優先級：⭐)

#### test_api_endpoint
測試 REST API 端點。
- **參數**: 
  - `url`: API 端點 URL
  - `method`: HTTP 方法 (GET/POST/PUT/DELETE)
  - `headers` (可選): 請求標頭
  - `body` (可選): 請求主體
- **返回**: 回應狀態碼、標頭、主體

#### mock_api_response
模擬 API 回應 (測試用)。
- **參數**: 
  - `endpoint_pattern`: 端點模式
  - `mock_data`: 模擬資料
  - `status_code` (預設: 200): 回應狀態碼
- **返回**: Mock 設定確認

---

### 🔄 迭代管理模組 (優先級：⭐⭐⭐) [Phase 8]

整合開發、專案管理與重構的生命週期管理。

#### Development Iteration (自動開發)
- `set_iteration_goal`: 設定測試通過或功能完成目標
- `run_iteration_cycle`: 執行 "分析 -> 修改 -> 驗證" 循環
- `get_iteration_status`: 追蹤進度與成功率
- `stop_iteration`: 手動或條件中止

#### Project Iteration (專案管理)
- `create_iteration`: 建立 Sprint/Version
- `list_iterations`: 查看所有迭代
- `add_task_to_iteration`: 分派任務
- `complete_iteration`: 結案與生成報告

#### Refactor Iteration (重構優化)
- `analyze_refactor_opportunities`: 識別代碼異味 (Code Smells)
- `apply_refactor_step`: 執行原子化重構 (Extract/Rename)
- `verify_refactor`: 驗證重構安全性
- `rollback_refactor`: 一鍵回滾

---

## 🎖️ 實作優先級建議

### 第一優先 (立即實用)
1. **Git 版本控制組** - 開發必備，每次都會用到
2. **search_in_files + replace_in_files** - 重構與除錯神器
3. **Iteration Management** - 自動化開發循環 (New!)

### 第二優先 (品質提升)
3. **backup_database** - 資料安全保障
4. **find_todos** - 專案管理輔助
5. **complexity_analysis** - 程式碼品質監控

### 第三優先 (進階功能)
6. **security_scan** - 安全意識
7. **資料視覺化組** - 分析資料更直觀
8. **API 測試組** - 如果有開發 API 再考慮

---

## 💡 實作提示

- 每個新模組建議加上對應的功能開關 (如 `FEATURE_GIT`, `FEATURE_SEARCH`)
- Git 工具組需要檢查 `.git` 目錄存在性
- 搜尋功能要考慮大型專案的效能 (可加入檔案大小限制)
- 資料庫備份建議存放在 `backups/` 目錄
- 安全掃描可參考 `bandit` 或 `safety` 的規則庫

---

## 📝 註記

此計畫基於當前 35 個工具的基礎上規劃，建議依實際需求逐步實作。每個新功能都應撰寫對應的單元測試並更新 README 文件。
