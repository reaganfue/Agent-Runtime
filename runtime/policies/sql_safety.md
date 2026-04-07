---
# ═══════════════════════════════════════════
# Policy Definition v4.0 — Agent Runtime MCP
# ═══════════════════════════════════════════
kind: policy
name: sql-safety
display_name: SQL 安全策略
description: 針對資料庫操作的安全規則，防止數據損失與注入攻擊
version: "4.0"
scope: database
enforcement: coaching
tags: [sql, database, safety, injection]

# ── Rules ──
rules:
  - id: require-where-clause
    description: UPDATE/DELETE 必須包含 WHERE 子句
    pattern: "sql_query"
    condition: "query is UPDATE or DELETE without WHERE clause"
    severity: critical
    coaching:
      reason: "無 WHERE 子句的 UPDATE/DELETE 會影響整個表的所有行"
      standard: "SQL Safety: 所有修改操作必須明確指定影響範圍"
      suggestion: "添加 WHERE 子句限定影響範圍，例如 WHERE id = ?"
      example: "UPDATE users SET status = 'inactive' WHERE last_login < '2025-01-01'"

  - id: dry-run-first
    description: 寫入操作前必須先執行 Dry Run
    pattern: "sql_write"
    condition: "INSERT/UPDATE/DELETE without prior SELECT count"
    severity: warning
    coaching:
      reason: "先確認影響範圍可以避免意外的大規模數據變更"
      standard: "Dry Run Protocol: 寫入前先用 SELECT COUNT(*) 確認影響行數"
      suggestion: "先執行 SELECT COUNT(*) FROM table WHERE [same_condition] 確認影響範圍"

  - id: no-raw-sql-interpolation
    description: 禁止直接字串拼接 SQL 參數
    pattern: "sql_construction"
    condition: "SQL string contains f-string or format() with user input"
    severity: critical
    coaching:
      reason: "字串拼接是 SQL Injection 的首要攻擊向量"
      standard: "Parameterized Query: 所有用戶輸入必須通過參數化查詢"
      suggestion: "使用 cursor.execute('SELECT * FROM t WHERE id = ?', (user_id,))"
      example: |
        # 危險: f"SELECT * FROM users WHERE name = '{name}'"
        # 安全: cursor.execute("SELECT * FROM users WHERE name = ?", (name,))
---
# SQL 安全策略

此策略確保所有資料庫操作安全可控。

## 規則摘要

1. **WHERE 子句強制**: 所有 UPDATE/DELETE 必須包含 WHERE
2. **Dry Run 優先**: 寫入前先確認影響範圍
3. **參數化查詢**: 禁止 SQL 字串拼接，防止注入攻擊
