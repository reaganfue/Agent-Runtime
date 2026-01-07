# 專案審查與歸檔計劃

## 目標
1.  **知識歸檔**：將任務紀錄與執行成果保存至 `.ai` 資料夾。
2.  **代碼審查**：確保 `src/` 目錄下的代碼符合 L4 工業級標準（型別安全、錯誤處理、文件）。
3.  **功能驗證**：對照 `MCP 功能測試計劃.TXT` 確認功能實作狀態。
4.  **啟動器檢查**：驗證 `launcher.py` 及 `.bat/.pyw` 啟動腳本的正確性。

## 擬定變更
### 1. 歸檔
- 將 `task.md`, `implementation_plan.md`, `walkthrough.md` 複製到 `C:\Users\User\Desktop\mcp\.ai\memory\`。

### 2. 代碼審查 (L4 標準)
- **重點檢查項目**：
    - `src/config.py`: 配置載入與驗證。
    - `src/tools/`: 工具模組的錯誤處理與型別提示。
    - `launcher.py`: 啟動邏輯與環境檢查。
- **檢查工具**：
    - 使用 `grep` 尋找 `print` (應使用 logger)。
    - 使用 `grep` 尋找 `Any` 或缺失的型別提示。
    - 檢查 `try-except` 是否過於寬泛 (如 `except Exception: pass`)。

### 3. 啟動器修正
- 檢查 `啟動伺服器.bat` 中的 Python 路徑與環境變數。
- 檢查 `啟動伺服器.pyw` 的執行參數。

## 驗證計劃
- **靜態分析**：產出審查報告。
- **模擬啟動**：嘗試執行啟動腳本 (Dry Run)。
