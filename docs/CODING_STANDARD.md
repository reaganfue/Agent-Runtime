# Google-Style Industrial Coding Standard (MCP Project)

## 1. 核心哲學
代碼即文件。每個檔案應具備清晰的導航結構，讓團隊成員與 AI 代理能以 O(1) 的複雜度定位功能模組。

## 2. 檔案結構規範 (Section Headers)
每個 Python 檔案內部必須使用統一的 **區塊標頭 (Block Headers)** 來區分不同職責的代碼段。

### 格式範例
```python
###
# [功能模組名稱]
###
# 模組詳細說明 (可選)
```

### 標準區塊順序 (Standard Template)
1.  **[Meta Information]**: Docstrings, encoding.
2.  **[Imports]**: Standard lib, 3rd party, Local (sorted).
3.  **[Constants & Config]**: Global constants, paths.
4.  **[Helper Classes/Functions]**: Utility components.
5.  **[Main Logic - Initialization]**: `__init__` and setup.
6.  **[Main Logic - Core Features]**: Grouped by feature (e.g., UI Tabs, Business Logic).
7.  **[Event Handlers]**: Callbacks, signal handling.
8.  **[Entry Point]**: `if __name__ == "__main__":`

## 3. 工業級除錯流程 (The Google-Beat Debug Workflow)

除錯不再是 "Print Debugging"，而是一個嚴謹的科學過程。

### Stage 1: 監控與發現 (Monitor)
- **工具**: 啟動器 >「🔗 連線監控」與「📝 請求紀錄」。
- **動作**: 觀察紅燈/失敗狀態，確認異常發生時間點。

### Stage 2: 現場還原 (Triaging)
- **工具**: 啟動器 >「🐞 崩潰分析」。
- **動作**:
    1. 開啟 Crash Report。
    2. 檢查 **Stack Trace** 定位崩潰行數。
    3. 檢查 **Locals** 確認當時變數狀態 (是否為 None? 格式錯誤?)。
    4. 檢查 **System State** 確認是否 OOM (Out of Memory)。

### Stage 3: 根本原因分析 (RCA)
- **工具**: `TraceContext` (Logs).
- **動作**:
    1. 複製該請求的 `TraceID`。
    2. 使用 `get_logs(search=TraceID)` 拉出完整調用鏈。
    3. 分析是哪一個環節的輸入數據導致了下游崩潰。

### Stage 4: 效能剖析 (Profiling) - *如遇效能問題*
- **工具**: `profile_execution`
- **動作**: 編寫一段重現代碼，傳入 Profile 工具，找出耗時熱點 (Hot Path)。

### Stage 5: 修復與記錄 (Fix & Log)
- **動作**:
    1. 修復代碼。
    2. 在 `DEBUG_JOURNAL.md` (或 Commit Message) 記錄 RCA 結果。
    3. 確保新增單元測試防止回歸 (Regression)。
