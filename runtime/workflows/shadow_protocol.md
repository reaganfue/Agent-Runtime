---
# ═══════════════════════════════════════════
# Workflow Definition v4.0 — Agent Runtime MCP
# ═══════════════════════════════════════════
kind: workflow
name: shadow-protocol
display_name: 影子開發協議 (Shadow Protocol)
description: 隔離式開發流程——禁止直接修改核心檔案，必須通過影子副本驗證
version: "4.0"
tags: [safety, isolation, shadow, development]

# ── Steps ──
steps:
  - id: create
    name: "Create — 建立影子副本"
    description: 為目標檔案建立 _shadow 副本
    actions:
      - "識別要修改的目標檔案"
      - "建立 {filename}_shadow.py 副本"
      - "確認副本內容與原檔一致"
    tools: [project_tool]
    gate: "影子副本已建立且內容一致"

  - id: implement
    name: "Implement — 隔離實作"
    description: 在影子副本上進行所有修改
    actions:
      - "在 _shadow.py 上實作變更"
      - "保持最小變更原則"
      - "不觸碰原檔"
    tools: [project_tool, search_tool]
    gate: "修改已完成且原檔未被觸碰"

  - id: verify
    name: "Verify — 驗證影子副本"
    description: 針對影子副本執行測試
    actions:
      - "執行單元測試 (指向 _shadow.py)"
      - "執行回歸測試"
      - "確認無新增錯誤"
    tools: [quality_tool, inspector_tool]
    gate: "所有測試通過 + 無回歸"

  - id: gate
    name: "Gate — 品質閘門"
    description: 通過品質與安全檢查
    actions:
      - "verify_project 品質檢查"
      - "security_auditor 安全掃描 (若涉及敏感操作)"
      - "用戶確認 (若 risk_level >= high)"
    tools: [quality_tool, inspector_tool]
    gate: "品質閘門通過 + 安全檢查通過"

  - id: apply
    name: "Apply — 合併與清理"
    description: 將驗證通過的影子副本合併回原檔
    actions:
      - "將 _shadow.py 內容替換回原檔"
      - "刪除 _shadow.py 副本"
      - "刪除臨時測試檔案"
    tools: [project_tool, git_tool]
    gate: "原檔已更新 + 影子副本已刪除 + 提交完成"

# ── Flow Control ──
flow:
  on_gate_fail: "回退至 implement 重新修改"
  max_retries: 3
  timeout_minutes: 20
  abort_conditions:
    - "原檔在 Shadow 期間被其他流程修改"
    - "連續 3 次 Gate 失敗"
---
# 影子開發協議 (Shadow Protocol)

Shadow Protocol 是核心安全機制，確保所有對關鍵代碼的修改都在隔離環境中驗證。

```mermaid
graph TD
    A[Create _shadow.py] --> B[Implement on Shadow]
    B --> C[Verify Tests]
    C --> D{Gate Pass?}
    D -->|Yes| E[Apply: Replace Original]
    D -->|No| B
    E --> F[Cleanup: Delete Shadow]
```

## 核心鐵律

1. **絕不直接修改 src/core/** — 所有變更必須先在影子副本上驗證
2. **影子副本必須通過所有測試** — 包括單元測試與回歸測試
3. **清理責任** — 合併後必須刪除所有 _shadow 檔案與臨時測試

## 適用場景

- 修改核心業務邏輯 (`src/core/*`, `src/server.py`)
- 修改資料庫 Schema 或 Migration
- 修改安全相關模組 (`src/policy/*`, `src/middleware/*`)
