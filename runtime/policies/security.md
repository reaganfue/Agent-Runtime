---
# ═══════════════════════════════════════════
# Policy Definition v4.0 — Agent Runtime MCP
# ═══════════════════════════════════════════
kind: policy
name: security
display_name: 安全治理策略
description: 針對高風險操作的安全閘門與阻擋規則
version: "4.0"
scope: security
enforcement: deny
tags: [security, safety, risk-gating]

# ── Rules ──
rules:
  - id: deny-dangerous-commands
    description: 阻擋危險的系統指令
    pattern: "command_execution"
    condition: "command matches rm -rf, DROP TABLE, TRUNCATE, format, mkfs"
    severity: critical
    coaching:
      reason: "這些指令具有不可逆的破壞性，一旦執行無法還原"
      standard: "Deny by Default: 任何系統級破壞操作必須被阻擋"
      suggestion: "使用安全的替代方案：trash-put 代替 rm、soft-delete 代替 DROP"

  - id: deny-sensitive-file-access
    description: 阻擋對敏感檔案的直接存取
    pattern: "file_read"
    condition: "path matches .env, credentials.*, *_secret*, *.pem, *.key"
    severity: critical
    coaching:
      reason: "直接讀取敏感檔案可能導致機密洩漏"
      standard: "環境變數存取必須透過 config.py 的 Settings 類別"
      suggestion: "使用 from src.config import settings; settings.API_KEY"

  - id: p0-approval-gate
    description: P0 風險操作必須請求用戶確認
    pattern: "high_risk_action"
    condition: "action involves DB migration, batch delete, env modification"
    severity: critical
    coaching:
      reason: "P0 操作影響範圍大，需要人類確認以避免意外損失"
      standard: "Risk Gating: P0 操作需明確的用戶授權"
      suggestion: "呼叫 notify_user 說明操作內容與影響範圍，等待確認後再執行"
---
# 安全治理策略

此策略定義了安全閘門，用於阻擋或要求確認高風險操作。

## 阻擋規則

- 危險系統指令 (rm -rf, DROP TABLE, etc.) → **立即阻擋**
- 敏感檔案直接存取 (.env, *.pem, etc.) → **立即阻擋**
- P0 風險操作 (DB Migration, 批量刪除) → **要求用戶確認**

## 教練模式

所有被阻擋的操作都會附帶教練式回應，說明：
1. 為什麼被阻擋 (reason)
2. 對應的安全標準 (standard)
3. 安全的替代做法 (suggestion)
