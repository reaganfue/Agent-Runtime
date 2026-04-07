# 智慧循環 (Smart Cycle v2) 操作手冊

## 1. 核心概念 (Core Concepts)

Smart Cycle 是基於 **TRC-V (Task-Review-Code-Verify)** 模型的軟體迭代開發循環。透過將開發過程標準化為四個階段，確保代碼變更的可控性與品質。

### 四大階段
1.  **🔍 Audit (檢測)**：掃描代碼庫，發現問題 (Quality Pylint, Security Checks, L5 Compliance)。
2.  **📝 Plan (規劃)**：分析檢測報告，制定修復或開發計畫 (Iteration Plan)。
3.  **⚙️ Implement (執行)**：依照計畫執行代碼變更 (使用 Shadow Protocol 確保安全)。
4.  **✅ Verify (驗證)**：執行測試與驗收，確認修復有效且無回歸。

---

## 2. GUI 操作介面說明

`launcher.py` 內建的「智慧循環」頁面提供了觀測與管理功能。

### 介面佈局
-   **控制面板 (Top)**：
    -   `當前任務`：指定操作所屬的 Mission ID (如 `m_d_123456`)。
    -   `階段選擇`：Audit / Plan / Implement / Verify。
    -   `執行階段`：觸發 AI 執行選定階段的工作。
-   **產物列表 (Left)**：
    -   顯示 `data/audits/` 目錄下的所有歷史報告 (`.json`)。
    -   按時間倒序排列。
-   **編輯器 (Right)**：
    -   檢視選定報告的詳細 JSON 內容。
    -   **💾 儲存變更**：直接修改 JSON 並寫回檔案 (用於手動覆寫 AI 判斷)。
    -   **🗑️ 清空內容**：清除畫面 (不刪除檔案)。

---

## 3. 標準作業流程 (SOP)

### 範例：修復一個代碼品質問題

1.  **啟動循環**：
    -   在 GUI 中輸入任務 ID (或使用 `active_mission`)。
    -   選擇 `Audit`，點擊「執行階段」。
    -   等待 AI 生成 `audit_report_TIMESTAMP.json`。

2.  **檢視與修正 (Review & Refine)**：
    -   點擊左側最新的 Audit Report。
    -   檢查 `findings` (發現的問題)。
    -   若發現誤報 (False Positive)，可直接在右側編輯器移除該條目，並點擊「儲存變更」。

3.  **規劃 (Plan)**：
    -   選擇 `Plan`，點擊「執行階段」。
    -   AI 會讀取最新的 (您可能修改過的) Audit Report。
    -   生成 `plan_TIMESTAMP.json`，列出具體的修改步驟。

4.  **執行 (Implement)**：
    -   選擇 `Implement`，點擊「執行階段」。
    -   AI 開始修改 Shadow Files。

5.  **驗證 (Verify)**：
    -   最後執行 `Verify`，確認問題已解決。

---

## 4. 檔案與數據管理

所有循環產物皆以 JSON 格式持久化儲存，確保過程可追溯。

-   **路徑**：`data/audits/`
-   **命名規則**：
    -   Audit: `audit_{mission_id}_{timestamp}.json`
    -   Plan: `plan_{mission_id}_{timestamp}.json`

### 如何清理數據？
目前系統保留所有歷史記錄。若需釋放空間，可直接刪除 `data/audits/` 下的舊 `.json` 檔案。

---

## 5. 常見問題 (FAQ)

**Q: 點擊「執行階段」後只有跳出視窗，沒有反應？**
A: 目前 GUI 處於 L5 實驗室模式，部分 AI 執行邏輯可能在背景運行或僅進行模擬演示 (針對尚未連接 LLM 本體的情況)。請檢查左側列表是否有新檔案生成。

**Q: 我修改了 Plan，AI 會照做嗎？**
A: 是的。在執行 `Implement` 之前，如果您手動修改並儲存了 `plan_*.json`，AI 在下一階段讀取時會採用您的版本。這就是 **Human-in-the-loop** 的設計精神。
