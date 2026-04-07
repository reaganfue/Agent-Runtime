---
# ═══════════════════════════════════════════
# Policy Definition v4.0 — Agent Runtime MCP
# ═══════════════════════════════════════════
kind: policy
name: default
display_name: 預設全域治理策略
description: 適用於所有 Agent 的基礎行為限制與合規規則
version: "4.0"
scope: global
enforcement: coaching
tags: [governance, baseline, global]

# ── Rules ──
rules:
  - id: unified-envelope
    description: 所有工具回傳必須遵循統一回應信封格式
    pattern: "tool_output"
    condition: "output must contain 'status' or 'ok' key"
    severity: warning
    coaching:
      reason: "統一回應信封確保下游消費者可以一致地解析結果"
      standard: "Unified Response Envelope: {status, data?, error?}"
      suggestion: "將 return value 包裝為 json.dumps({'status': 'success', 'data': result})"
      example: |
        return json.dumps({"status": "success", "action": action, "data": result})

  - id: no-direct-core-modification
    description: 禁止直接修改 src/core/* 下的檔案
    pattern: "file_write"
    condition: "target path matches src/core/*"
    severity: error
    coaching:
      reason: "核心模組直接修改容易引入回歸，必須使用 Shadow Protocol"
      standard: "Shadow Protocol: 所有核心變更必須通過影子檔案驗證"
      suggestion: "建立 _shadow.py 副本 → 在副本上修改 → 測試通過後再合併"

  - id: no-secrets-in-output
    description: 確保輸出不包含機敏資訊
    pattern: "output_content"
    condition: "output matches API key, password, or token patterns"
    severity: critical
    coaching:
      reason: "機敏資訊洩漏是最嚴重的安全風險之一"
      standard: "Zero Secrets in Output: 所有輸出必須經過脫敏處理"
      suggestion: "使用 [REDACTED] 替換敏感值，或使用環境變數引用"
---
# 預設全域治理策略

此策略適用於所有 Agent，定義了基礎行為邊界與合規要求。

## 核心原則

1. **統一回應信封**: 所有工具輸出必須遵循 `{status, data?, error?}` 格式
2. **影子協議**: 核心模組變更必須通過影子檔案隔離驗證
3. **零洩漏**: 任何輸出不得包含 API Keys、密碼或 Token

## 適用範圍

此策略為 `global` 範圍，自動套用至所有 Agent 的執行流程。
個別 Agent 可在其 `governance` 區段中定義更嚴格的規則（但不能放寬此策略的限制）。
