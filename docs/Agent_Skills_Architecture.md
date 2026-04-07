# Agent Skills Architecture: The Dual-Brain System
> 2026-01-11 | Architecture Decision Record

## 1. 核心哲學：雙腦架構 (Dual-Brain Architecture)

我們在 MCP Server 中引入了 **"Agent Skills" (主動技能)** 機制，解決了傳統 MCP 工具「被動等待調用」的局限性。

| 特性 | **MCP Tools (The Hands)** | **Agent Skills (The Brain)** |
| :--- | :--- | :--- |
| **性質** | 被動執行 (Passive Execution) | 主動注入 (Active Injection) |
| **載體** | Python Functions (`src/tools/`) | Markdown Context (`src/skills/`) |
| **作用** | 提供能力 (Capabilities) | 提供思維 (Cognitive Framework) |
| **觸發** | AI 決定調用 | AI 載入後，**強制**成為當下 Context |
| **範例** | `write_file`, `run_query` | `optimization_expert`, `security_auditor` |

## 2. 自動鏈接 (Auto-Chaining) 與 閉環 (Closed Loop)

透過 Skill System，我們可以實現 AI 的**自我驅動 (Self-Driving)** 開發模式：

1.  **啟動**: 用戶輸入目標（例如：「修復 Bug」）。
2.  **鏈接**: AI 依序載入不同 Skill 形成閉環。
    *   `load_skill("debugging")` -> 分析錯誤，產出 Fix。
    *   `load_skill("quality_assurance")` -> 執行測試，驗證 Fix。
    *   `load_skill("git_ops")` -> 提交變更，生成 Log。

AI 從單純的「工具使用者」升級為「流程架構師」，能夠 orchestrate 複雜的長流程任務。

## 3. 技術實作
- **Registry**: `src/skills/*.md` (YAML Frontmatter + System Prompts)
- **Engine**: `src/skills/loader.py` (Hot-Reload supported)
- **Interface**: `load_skill(name)`, `list_skills()`

## 4. 未來展望
這套架構讓 MCP Server 成為一個 **「可攜帶的專家靈魂庫」**。
任何接入此 Server 的 LLM (Claude, Gemini, OpenAI)，都能瞬間獲得 L5 級別的工程思維與規範。
