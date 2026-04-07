---
# ═══════════════════════════════════════════
# Workflow Definition v4.0 — Agent Runtime MCP
# ═══════════════════════════════════════════
kind: workflow
name: trc-v
display_name: TRC-V 循環 (L5 思維模型)
description: Task → Reference → Code → Verify — Agent 執行任務的標準思維框架
version: "4.0"
tags: [thinking, methodology, l5, core-loop]

# ── Steps ──
steps:
  - id: task
    name: "T — Task & Skill"
    description: 確認任務目標，載入對應 Agent Skill
    actions:
      - "理解用戶意圖與任務邊界"
      - "選擇並載入最適合的 Agent (load_skill)"
      - "確認成功判準 (Definition of Done)"
    tools: [sequential_thinking, load_skill]
    gate: "任務目標與成功判準已明確定義"

  - id: reference
    name: "R — Reference & Plan"
    description: 蒐集參考資料，建立執行計畫
    actions:
      - "搜尋相關代碼與文件 (search_tool)"
      - "分析專案結構與依賴 (analyze_project)"
      - "建立執行計畫 (create_plan)"
    tools: [search_tool, project_tool, sequential_thinking]
    gate: "執行計畫已建立且風險已評估"

  - id: code
    name: "C — Code & Shadow"
    description: 在影子環境中實作變更
    actions:
      - "建立影子副本 (Shadow Protocol)"
      - "在隔離環境中撰寫代碼"
      - "確保最小變更原則"
    tools: [project_tool, git_tool]
    gate: "影子代碼已完成且通過初步檢查"

  - id: verify
    name: "V — Verify & Gate"
    description: 驗證變更品質，通過合規閘門
    actions:
      - "執行測試套件 (verify_project)"
      - "通過品質閘門 (quality_tool)"
      - "確認無回歸 (Regression)"
    tools: [quality_tool, inspector_tool]
    gate: "所有測試通過 + 品質閘門通過"

  - id: merge
    name: "M — Merge & Deploy"
    description: 合併影子代碼至主線
    actions:
      - "將驗證通過的代碼合併回原檔"
      - "清理影子副本"
      - "提交變更 (git_tool)"
    tools: [git_tool, project_tool]
    gate: "代碼已合併 + 影子副本已清理 + Commit 完成"

# ── Flow Control ──
flow:
  on_gate_fail: "回退至上一步驟重新執行"
  max_retries: 3
  timeout_minutes: 30
---
# TRC-V 循環 (L5 思維模型)

TRC-V 是 Agent 執行任何任務的標準思維框架。

```mermaid
graph LR
    T[Task & Skill] --> R[Reference & Plan]
    R --> C[Code & Shadow]
    C --> V[Verify & Gate]
    V --> M[Merge & Deploy]
    V -.->|Gate Fail| R
```

## 步驟詳解

### T — Task & Skill
確認任務目標，載入對應的 Expert Agent。每個任務開始前必須明確 Definition of Done。

### R — Reference & Plan
蒐集上下文並建立執行計畫。包含搜尋相關代碼、分析依賴、評估風險。

### C — Code & Shadow
在影子環境中實作。核心原則：**最小變更**，一次只做一件事。

### V — Verify & Gate
驗證品質。所有測試必須通過，品質閘門必須過關。若失敗，回退至 R 重新規劃。

### M — Merge & Deploy
合併至主線，清理影子副本，提交語意化 Commit。
