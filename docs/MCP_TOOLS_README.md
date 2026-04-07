# MCP (Model Context Protocol) 工具說明

## 概述
本專案已整合 MCP 工具集，提供 **26 個功能工具**，涵蓋軟體開發全生命週期。

## 系統狀態
- **工具總數**: 26
- **系統狀態**: 健康
- **運行時間**: 正常
- **已啟用模組**: 15/15 (100%)
- **可用技能**: 6 個

## 工具列表

### 1. database_tool - 資料庫操作
- **Actions**: query, write, schema, backup, restore, optimize, migration_status, migrate, rollback, export
- **驗證**: ✅ 正常
- **狀態**: 已啟用

### 2. browser_tool - 瀏覽器自動化
- **Actions**: navigate, screenshot, click, type, press, hover, drag, upload, dom, console, network, audit, pages, new_page, switch_page, close_page, clone_design
- **驗證**: ✅ 可用
- **狀態**: 已啟用

### 3. project_tool - 專案管理
- **Actions**: config, env, read_env, write_env, list_files, set_working_dir
- **驗證**: ✅ 正常
- **狀態**: 已啟用

### 4. log_tool - 日誌工具
- **Actions**: get, add, read_file, analyze, profile
- **驗證**: ✅ 可用
- **狀態**: 已啟用

### 5. quality_tool - 品質檢查
- **Actions**: style, test, deps, standard, security, complexity, dead_code, graph, health, chart
- **驗證**: ✅ 可用
- **狀態**: 已啟用

### 6. git_tool - Git 版本控制
- **Actions**: commit, diff, branch, log, changelog, smart_commit
- **驗證**: ✅ 正常
- **狀態**: 已啟用

### 7. search_tool - 搜尋工具
- **Actions**: search, replace
- **驗證**: ✅ 可用
- **狀態**: 已啟用

### 8. smart_cycle_tool - 迭代管理
- **Actions**: manage_mission, execute_cycle, query_mission, mega_cycle, audit, plan
- **驗證**: ✅ 可用
- **狀態**: 已啟用

### 9. memory_tool - 記憶系統
- **Actions**: read, write, search
- **驗證**: ✅ 正常
- **狀態**: 已啟用

### 10. version_tool - 版本管理
- **Actions**: current, bump, changelog
- **驗證**: ✅ 正常
- **狀態**: 已啟用

### 11. inspector_tool - 系統檢查
- **Actions**: ping, diagnose, format, list_tools, health, logs, loop_guard, metrics
- **驗證**: ✅ 正常
- **狀態**: 已啟用

### 12. sequential_thinking - 順序思考
- **Args**: thought, next_step_tool_strategy, next_thought_needed, thought_number, total_thoughts, is_revision, branch_from_thought, branch_id, revises_thought, needs_more_thought
- **驗證**: ✅ 可用
- **狀態**: 已啟用

### 13. reset_thinking_session - 重置思考會話
- **驗證**: ✅ 可用
- **狀態**: 已啟用

### 14. get_thinking_summary - 獲取思考總結
- **Args**: format (可選)
- **驗證**: ✅ 可用
- **狀態**: 已啟用

### 15. debug_analyze_error - 錯誤分析
- **功能**: 分析 Python Traceback 並提供根本原因假設
- **驗證**: ✅ 可用
- **狀態**: 已啟用

### 16. debug_create_fix - Shadow Fix
- **功能**: 為目標檔案建立副本修復
- **驗證**: ✅ 可用
- **狀態**: 已啟用

### 17. get_playbook - L5 優化手冊
- **功能**: 獲取 L5 優化戰術手冊與模式庫
- **Args**: level (可選, 預設 l5)
- **驗證**: ✅ 可用
- **狀態**: 已啟用

### 18. analyze_project - 專案分析
- **功能**: 根據 L5 標準偵測程式碼問題
- **Args**: level (可選), scope_path (可選)
- **驗證**: ✅ 可用
- **狀態**: 已啟用

### 19. create_plan - 優化計畫
- **功能**: 建立 TRC-V 結構的迭代計畫
- **Args**: run_id, findings, objective (可選)
- **驗證**: ✅ 可用
- **狀態**: 已啟用

### 20. create_patches - 修復補丁
- **功能**: 自動產生 Unified Diff 修復建議
- **Args**: run_id, findings, dry_run (可選)
- **驗證**: ✅ 可用
- **狀態**: 已啟用

### 21. verify_project - 驗收檢查
- **功能**: 執行 L5 合規性測試
- **Args**: checks (可選), scope_path (可選)
- **驗證**: ✅ 可用
- **狀態**: 已啟用

### 22. list_skills - 技能列表
- **功能**: 列出所有可用代理技能
- **驗證**: ✅ 正常
- **狀態**: 已啟用
- **可用技能**: architect, debugging, feature_dev, git_ops, optimization, security_auditor

### 23. load_skill - 技能注入
- **功能**: 載入專家技能到上下文
- **Args**: skill_name, mode (可選), max_bytes (可選)
- **驗證**: ✅ 正常
- **狀態**: 已啟用

### 24. verify_skill_used - 技能合規驗證
- **功能**: 驗證 Agent 產出是否符合技能定義
- **Args**: skill_name, output_text, checklist_evidence (可選)
- **驗證**: ✅ 正常
- **狀態**: 已啟用

### 25. get_policy - 治理策略
- **功能**: 獲取當前 Policy 設定
- **驗證**: ✅ 正常
- **狀態**: 已啟用

### 26. plugin_hello - 插件範例
- **功能**: 驗證 Plugin System 動態載入機制
- **Args**: name
- **驗證**: ✅ 可用
- **狀態**: 已啟用

## 可用技能清單

| 技能名稱 | 版本 | 描述 | 標籤 |
|:---------|:-----|:-----|:-----|
| architect | 2.1 | 首席系統架構師 (設計審查 & 模式匹配) | architecture, design, patterns |
| debugging | 2.1 | 智慧調試專家 (分析 -> 提案 -> 驗證) | debug, fix, self-healing |
| feature_dev | 2.1 | 功能開發負責人 (規劃 -> 實作 -> 驗證) | development, coding, smart-cycle |
| git_ops | 2.1 | Git 運維經理 (Status -> Diff -> Smart Commit) | git, version-control, automation |
| optimization | 2.1 | L5 優化專家 (分析 -> 規劃 -> 實作) | refactoring, quality, heavy-lifting |
| security_auditor | 2.1 | L5 安全審計員 (安全檢查 & 風險分析) | security, audit, risk |

## 使用方式

### 基本語法
```json
{
  "action": "工具動作",
  "params": {
    "參數1": "值1",
    "參數2": "值2"
  }
}
```

### 範例
1. 資料庫查詢:
```json
{
  "action": "query",
  "params": {"query": "SELECT * FROM users"}
}
```

2. Git 提交:
```json
{
  "action": "commit",
  "params": {"message": "更新內容", "files": ["src/main.py"]}
}
```

3. 程式碼搜尋:
```json
{
  "action": "search",
  "params": {"pattern": "def.*main", "include": "*.py"}
}
```

4. 載入技能:
```json
{
  "action": "load_skill",
  "params": {"skill_name": "debugging", "mode": "card"}
}
```

5. 系統健康檢查:
```json
{
  "action": "health",
  "params": {}
}
```

## 環境資訊
- **Python 版本**: 3.13.9
- **平台**: Windows-11
- **架構**: 64bit
- **工作目錄**: C:\Users\User\Desktop\mcp-v3.3.0
- **專案檔案數**: 1010 (Python 檔案: 172)

## 資料庫結構

系統包含以下資料表：
- `test_users` - 測試用戶
- `server_events` - 伺服器事件日誌
- `connection_logs` - 連線記錄
- `diagnostic_results` - 診斷結果
- `request_logs` - 請求日誌
- `crash_reports` - 崩潰報告
- `test_lab` - 測試環境
- `debug_events` - 調試事件
- `cognitive_traces` - 認知追蹤

## 驗證結果摘要

### 系統健康
- ✅ 事件循環正常運行 (max_lag: 0.018s)
- ✅ 記憶體使用: 72.45 MB
- ✅ CPU 使用率: 0.0%

### 模組狀態
- ✅ 所有 15 個模組已啟用
- ✅ 所有核心功能正常運作
- ✅ 技能系統正常運作

### 工具驗證
- ✅ database_tool - 正常
- ✅ browser_tool - 可用
- ✅ project_tool - 正常
- ✅ git_tool - 正常
- ✅ skills tools - 正常 (已修復)

## 版本資訊
- **MCP_TOOLS_README 版本**: 3.3.1
- **最後驗證**: 2026-01-11 18:46:40

---
生成時間: 2026-01-11
