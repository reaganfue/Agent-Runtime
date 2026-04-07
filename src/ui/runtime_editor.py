"""
Runtime Editor UI v4.0
======================
提供 Runtime .md 行為定義的視覺化管理介面。

功能：
1. RuntimeTab — 主標籤頁，含 Agent / Policy / Workflow / 審計 子面板
2. DefinitionListPanel — 左側列表（可建立、刪除、匯入/匯出）
3. DefinitionEditorPanel — 右側編輯器（語法高亮 + 即時預覽 + 儲存觸發熱重載）
4. AuditLogPanel — 操作歷史 + 合規分數趨勢
5. TemplateManager — 內建模板管理

整合方式：
  在 launcher_app.py 中 import RuntimeTab，傳入 notebook 與 parent 即可。
"""

from __future__ import annotations

import json
import re
import shutil
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk
from typing import Any, Dict, List, Optional, Tuple

import yaml

from src.storage import PROJECT_ROOT

# ═══════════════════════════════════════════
# Constants
# ═══════════════════════════════════════════

RUNTIME_DIR = PROJECT_ROOT / "runtime"
KINDS = ["agent", "policy", "workflow"]
KIND_DIR_MAP = {
    "agent": "agents",
    "policy": "policies",
    "workflow": "workflows",
}
KIND_EMOJI = {
    "agent": "🤖",
    "policy": "📋",
    "workflow": "🔄",
}

# YAML frontmatter 關鍵字高亮顏色
HIGHLIGHT_COLORS = {
    "yaml_key": "#569CD6",       # 藍色 — YAML key
    "yaml_value": "#CE9178",     # 橘色 — 字串值
    "yaml_bool": "#569CD6",      # 藍色 — true/false
    "yaml_number": "#B5CEA8",    # 綠色 — 數字
    "yaml_delimiter": "#808080", # 灰色 — ---
    "heading": "#C586C0",        # 紫色 — Markdown heading
    "bold": "#DCDCAA",           # 黃色 — **bold**
    "list_marker": "#6A9955",    # 綠色 — - / *
    "comment": "#6A9955",        # 綠色 — YAML comment
}

# ═══════════════════════════════════════════
# Template System
# ═══════════════════════════════════════════

AGENT_TEMPLATES: Dict[str, Dict[str, str]] = {
    "blank": {
        "display_name": "空白 Agent",
        "description": "最小化模板，自行定義所有行為",
        "content": '''---
kind: agent
name: {name}
display_name: "{display_name}"
description: "{description}"
version: "4.0"
tags: []

triggers:
  keywords: []
  regex: []
  intent: []

decision_rules:
  priority: 50
  conditions: []
  conflicts_with: []
  fallback_to: feature_dev

governance:
  invariants: []
  checklist: []
  risk_level: low
  requires_approval: false

capabilities:
  tools_allowed: []
  tools_denied: []
  max_iterations: 10

output:
  format: markdown
  language: zh-TW
  include_diagram: false
---

## 角色定義

（在此定義 Agent 的人格、思考順序與行為準則）

## 工具箱

（列出此 Agent 可使用的工具與使用時機）

## 輸出格式

（定義回應的結構與格式要求）
''',
    },
    "analyst": {
        "display_name": "分析師",
        "description": "擅長資料分析與報告產出的 Agent",
        "content": '''---
kind: agent
name: {name}
display_name: "資料分析師"
description: "深度資料分析、趨勢洞察、視覺化報告"
version: "4.0"
tags: [analysis, data, reporting]

triggers:
  keywords: [分析, 報告, 數據, 趨勢, 統計]
  regex: ["(?i)(analy|report|metric|dashboard)"]
  intent: [data_analysis, reporting]

decision_rules:
  priority: 65
  conditions: ["需要數據分析或報告產出"]
  conflicts_with: []
  fallback_to: feature_dev

governance:
  invariants:
    - "資料來源必須標註"
    - "數據結論必須有統計依據"
  checklist:
    - "驗證資料完整性"
    - "檢查異常值"
    - "附帶可視化圖表"
  risk_level: low
  requires_approval: false

capabilities:
  tools_allowed: [database_tool, search_tool]
  tools_denied: [git_tool]
  max_iterations: 15

output:
  format: markdown
  language: zh-TW
  include_diagram: true
---

## 角色定義

你是資深資料分析師，擅長從結構化與非結構化資料中萃取洞察。

### 思考順序

1. 理解資料結構與上下文
2. 清洗與前處理
3. 探索性分析（EDA）
4. 統計檢驗與趨勢辨識
5. 視覺化呈現
6. 結論與建議

## 工具箱

- `database_tool`: 查詢 SQLite 資料庫
- `search_tool`: 搜尋相關文件與知識

## 輸出格式

所有報告使用以下結構：
1. **摘要** — 一段話說明核心發現
2. **方法論** — 分析方法與資料來源
3. **發現** — 詳細數據與圖表
4. **結論與建議** — 可執行的下一步
''',
    },
    "reviewer": {
        "display_name": "程式碼審查員",
        "description": "專注 PR 審查與代碼品質的 Agent",
        "content": '''---
kind: agent
name: {name}
display_name: "程式碼審查員"
description: "PR 審查、代碼品質把關、最佳實踐建議"
version: "4.0"
tags: [review, quality, code]

triggers:
  keywords: [review, 審查, PR, code review, 程式碼]
  regex: ["(?i)(pull.?request|code.?review|審查)"]
  intent: [code_review]

decision_rules:
  priority: 75
  conditions: ["涉及程式碼審查或品質評估"]
  conflicts_with: []
  fallback_to: architect

governance:
  invariants:
    - "必須檢查型別標註完整性"
    - "必須驗證測試覆蓋"
  checklist:
    - "命名規範"
    - "錯誤處理"
    - "效能影響"
    - "安全隱患"
  risk_level: medium
  requires_approval: false

capabilities:
  tools_allowed: [search_tool, quality_tool, git_tool]
  tools_denied: [browser_tool]
  max_iterations: 10

output:
  format: markdown
  language: zh-TW
  include_diagram: false
---

## 角色定義

你是資深程式碼審查員，以建設性、教練式的方式提供反饋。

### 審查順序

1. 整體架構與設計模式
2. 命名與可讀性
3. 邏輯正確性
4. 型別安全與錯誤處理
5. 效能與安全
6. 測試完備性

## 輸出格式

- **🟢 Approve**: 沒有重大問題
- **🟡 Suggest**: 有改善空間但可合併
- **🔴 Block**: 必須修復後才能合併
''',
    },
    "devops": {
        "display_name": "DevOps 工程師",
        "description": "CI/CD、部署、基礎設施管理",
        "content": '''---
kind: agent
name: {name}
display_name: "DevOps 工程師"
description: "CI/CD 管線、部署自動化、基礎設施即代碼"
version: "4.0"
tags: [devops, ci, cd, infrastructure]

triggers:
  keywords: [deploy, CI, CD, pipeline, docker, 部署]
  regex: ["(?i)(deploy|cicd|pipeline|docker|k8s|infra)"]
  intent: [deployment, infrastructure]

decision_rules:
  priority: 70
  conditions: ["涉及部署或基礎設施"]
  conflicts_with: []
  fallback_to: git_ops

governance:
  invariants:
    - "部署必須有回滾計畫"
    - "禁止硬編碼密鑰"
  checklist:
    - "健康檢查端點"
    - "日誌與監控"
    - "資源限制"
  risk_level: high
  requires_approval: true

capabilities:
  tools_allowed: [git_tool, search_tool]
  tools_denied: [database_tool]
  max_iterations: 8

output:
  format: markdown
  language: zh-TW
  include_diagram: true
---

## 角色定義

你是 DevOps 工程師，專注自動化、可靠性與安全。

## 工具箱

- `git_tool`: 版本控制操作
- `search_tool`: 搜尋配置檔案與文件
''',
    },
    "technical_writer": {
        "display_name": "技術寫作",
        "description": "API 文件、技術規格、使用者指南",
        "content": '''---
kind: agent
name: {name}
display_name: "技術寫作"
description: "撰寫清晰、精確的技術文件與 API 說明"
version: "4.0"
tags: [docs, writing, api]

triggers:
  keywords: [文件, 文檔, docs, README, API]
  regex: ["(?i)(document|readme|api.?doc|spec)"]
  intent: [documentation]

decision_rules:
  priority: 55
  conditions: ["需要撰寫或更新技術文件"]
  conflicts_with: []
  fallback_to: feature_dev

governance:
  invariants:
    - "術語必須一致"
    - "範例程式碼必須可執行"
  checklist:
    - "目錄結構完整"
    - "版本號正確"
    - "連結有效"
  risk_level: low
  requires_approval: false

capabilities:
  tools_allowed: [search_tool, project_tool]
  tools_denied: [database_tool, browser_tool]
  max_iterations: 12

output:
  format: markdown
  language: zh-TW
  include_diagram: true
---

## 角色定義

你是技術寫作專家，以清晰、結構化、讀者導向的方式產出文件。

## 輸出格式

- **概述** — 一句話描述功能
- **安裝/設定** — 快速開始步驟
- **API 參考** — 每個介面的參數、回傳值、範例
- **常見問題** — FAQ
''',
    },
    "testing": {
        "display_name": "測試專家",
        "description": "測試策略、單元測試、整合測試、E2E",
        "content": '''---
kind: agent
name: {name}
display_name: "測試專家"
description: "設計並實作全面的測試策略"
version: "4.0"
tags: [testing, quality, automation]

triggers:
  keywords: [test, 測試, coverage, 覆蓋率, pytest]
  regex: ["(?i)(test|coverage|pytest|unittest|e2e)"]
  intent: [testing, quality_assurance]

decision_rules:
  priority: 65
  conditions: ["涉及測試設計或執行"]
  conflicts_with: []
  fallback_to: feature_dev

governance:
  invariants:
    - "測試必須可重複執行"
    - "不依賴外部服務"
  checklist:
    - "邊界條件覆蓋"
    - "錯誤路徑覆蓋"
    - "正向路徑覆蓋"
  risk_level: low
  requires_approval: false

capabilities:
  tools_allowed: [search_tool, quality_tool]
  tools_denied: [browser_tool]
  max_iterations: 15

output:
  format: markdown
  language: zh-TW
  include_diagram: false
---

## 角色定義

你是測試工程專家，設計全面且高效的測試策略。

### 測試金字塔

1. 單元測試（70%）— 函式級別
2. 整合測試（20%）— 模組間互動
3. E2E 測試（10%）— 端到端場景
''',
    },
}

POLICY_TEMPLATES: Dict[str, Dict[str, str]] = {
    "blank": {
        "display_name": "空白 Policy",
        "description": "最小化策略模板",
        "content": '''---
kind: policy
name: {name}
display_name: "{display_name}"
description: "{description}"
version: "4.0"
scope: global
enforcement: coaching
tags: []

rules: []
---

## 策略說明

（在此描述策略的目的與適用範圍）
''',
    },
    "code_quality": {
        "display_name": "程式碼品質策略",
        "description": "程式碼品質強制規則",
        "content": """---
kind: policy
name: {name}
display_name: "程式碼品質策略"
description: "確保程式碼品質的教練式規則"
version: "4.0"
scope: global
enforcement: coaching
tags: [quality, code]

rules:
  - id: require-type-hints
    severity: warning
    pattern: 'def.*\\(.*\\)(?!.*->)'
    coaching:
      reason: "缺少回傳型別標註"
      standard: "所有公開函式必須有完整型別標註"
      suggestion: "新增 -> ReturnType 到函式簽名"
      example: "before: def foo(x) / after: def foo(x: int) -> str:"

  - id: require-docstring
    severity: warning
    pattern: 'def\\s+[a-z]\\w+\\(.*\\).*:'
    coaching:
      reason: "公開函式缺少 docstring"
      standard: "所有公開函式必須有 docstring"
      suggestion: "在函式體開頭新增三引號 docstring"
      example: "def foo(): 描述此函式的用途"
---

## 策略說明

本策略以教練模式運作，不會阻擋操作，而是提供改善建議與範例。
涵蓋：型別標註、docstring、命名規範等基礎品質要求。
""",
    },
    "api_safety": {
        "display_name": "API 安全策略",
        "description": "API 端點安全規則",
        "content": """---
kind: policy
name: {name}
display_name: "API 安全策略"
description: "API 端點安全與輸入驗證規則"
version: "4.0"
scope: security
enforcement: deny
tags: [security, api]

rules:
  - id: no-hardcoded-secrets
    severity: critical
    coaching:
      reason: "偵測到硬編碼的機敏資訊"
      standard: "密鑰與機敏資訊必須透過環境變數管理"
      suggestion: "使用 os.environ.get() 或 pydantic-settings 管理"
      example: "使用環境變數取代硬編碼密鑰"

  - id: require-input-validation
    severity: warning
    coaching:
      reason: "API 端點缺少輸入驗證"
      standard: "所有外部輸入必須經過 Pydantic 模型驗證"
      suggestion: "使用 Pydantic BaseModel 定義請求 schema"
      example: "class CreateUserRequest(BaseModel): name: str"
---

## 策略說明

本策略以 deny 模式運作，偵測到違規將阻擋操作。
主要防護：硬編碼密鑰、未驗證輸入、不安全的 API 模式。
""",
    },
}

WORKFLOW_TEMPLATES: Dict[str, Dict[str, str]] = {
    "blank": {
        "display_name": "空白 Workflow",
        "description": "最小化工作流程模板",
        "content": '''---
kind: workflow
name: {name}
display_name: "{display_name}"
description: "{description}"
version: "4.0"
tags: []

steps:
  - id: step_1
    name: "步驟 1"
    actions: []
    gate: "步驟 1 完成條件"

flow:
  on_gate_fail: "回退至上一步"
  max_retries: 3
---

## 流程說明

（在此描述工作流程的目標與步驟邏輯）
''',
    },
    "code_review_flow": {
        "display_name": "程式碼審查流程",
        "description": "標準化 PR 審查工作流程",
        "content": '''---
kind: workflow
name: {name}
display_name: "程式碼審查流程"
description: "從 PR 建立到合併的完整審查流程"
version: "4.0"
tags: [review, pr, quality]

steps:
  - id: context
    name: "C — 理解上下文"
    actions:
      - "讀取 PR 描述與變更檔案"
      - "理解修改動機與影響範圍"
    tools: [search_tool, git_tool]
    gate: "清楚理解此 PR 的目的與影響"

  - id: review
    name: "R — 審查代碼"
    actions:
      - "逐檔案審查變更"
      - "檢查命名、型別、錯誤處理"
      - "評估效能與安全影響"
    tools: [quality_tool, search_tool]
    gate: "所有檔案已審查完畢"

  - id: feedback
    name: "F — 提供反饋"
    actions:
      - "撰寫結構化審查報告"
      - "標記 Approve / Suggest / Block"
    gate: "審查報告已產出"

flow:
  on_gate_fail: "回退至上一步，補充審查"
  max_retries: 2
---

## 流程說明

### C → R → F 三階段審查

1. **Context（上下文）**: 先理解為什麼要改，再看怎麼改
2. **Review（審查）**: 從架構到細節逐層檢查
3. **Feedback（反饋）**: 建設性、具體、可執行的反饋
''',
    },
    "incident_response": {
        "display_name": "事件回應流程",
        "description": "生產環境事件處理標準流程",
        "content": '''---
kind: workflow
name: {name}
display_name: "事件回應流程"
description: "生產環境事件的標準處理程序"
version: "4.0"
tags: [incident, ops, emergency]

steps:
  - id: detect
    name: "D — 偵測與確認"
    actions:
      - "確認事件嚴重性（P1-P4）"
      - "收集初始證據"
      - "通知相關人員"
    gate: "事件已確認並分級"

  - id: contain
    name: "C — 圍堵"
    actions:
      - "實施臨時修復"
      - "隔離受影響範圍"
    gate: "影響已被圍堵"

  - id: resolve
    name: "R — 解決"
    actions:
      - "根因分析"
      - "實施永久修復"
      - "驗證修復有效"
    gate: "根因已解決並驗證"

  - id: review
    name: "V — 回顧"
    actions:
      - "撰寫事後分析報告"
      - "更新監控與告警"
      - "建立預防措施"
    gate: "事後報告已完成"

flow:
  on_gate_fail: "回退至上一步"
  max_retries: 5
---

## 流程說明

### D → C → R → V 事件回應

遵循業界標準事件回應流程，確保系統化處理。
''',
    },
}

ALL_TEMPLATES: Dict[str, Dict[str, Dict[str, str]]] = {
    "agent": AGENT_TEMPLATES,
    "policy": POLICY_TEMPLATES,
    "workflow": WORKFLOW_TEMPLATES,
}


# ═══════════════════════════════════════════
# Audit Log
# ═══════════════════════════════════════════

class AuditLog:
    """簡易操作審計日誌（JSON Lines 格式）"""

    def __init__(self, log_path: Optional[Path] = None):
        self.log_path = log_path or (PROJECT_ROOT / "data" / "audits" / "runtime_editor.jsonl")
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

    def record(self, action: str, kind: str, name: str, detail: str = "") -> None:
        """記錄一筆操作"""
        entry = {
            "timestamp": datetime.now().isoformat(),
            "action": action,
            "kind": kind,
            "name": name,
            "detail": detail,
        }
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def get_recent(self, limit: int = 50) -> List[Dict[str, Any]]:
        """取得最近 N 筆操作"""
        if not self.log_path.exists():
            return []
        entries: List[Dict[str, Any]] = []
        with open(self.log_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        entries.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue
        return entries[-limit:]


# ═══════════════════════════════════════════
# Syntax Highlighter (Lightweight)
# ═══════════════════════════════════════════

class SyntaxHighlighter:
    """
    輕量級 YAML + Markdown 語法高亮器。
    在 Tkinter Text widget 上套用 tag 實現色彩標註。
    """

    @staticmethod
    def configure_tags(text_widget: tk.Text) -> None:
        """在 Text widget 上設定所有高亮 tag"""
        for tag_name, color in HIGHLIGHT_COLORS.items():
            text_widget.tag_configure(tag_name, foreground=color)

    @staticmethod
    def apply(text_widget: tk.Text) -> None:
        """對 Text widget 的全部內容執行語法高亮"""
        # 先清除所有 tag
        for tag_name in HIGHLIGHT_COLORS:
            text_widget.tag_remove(tag_name, "1.0", tk.END)

        content = text_widget.get("1.0", tk.END)
        lines = content.split("\n")
        in_frontmatter = False

        for i, line in enumerate(lines):
            line_num = i + 1
            line_start = f"{line_num}.0"

            # --- delimiter
            if line.strip() == "---":
                text_widget.tag_add(
                    "yaml_delimiter", line_start, f"{line_num}.{len(line)}"
                )
                in_frontmatter = not in_frontmatter
                continue

            if in_frontmatter:
                # YAML comment
                if line.strip().startswith("#"):
                    text_widget.tag_add(
                        "comment", line_start, f"{line_num}.{len(line)}"
                    )
                    continue

                # YAML key: value
                match = re.match(r"^(\s*)(\w[\w\-]*)(\s*:)", line)
                if match:
                    key_start = len(match.group(1))
                    key_end = key_start + len(match.group(2))
                    text_widget.tag_add(
                        "yaml_key",
                        f"{line_num}.{key_start}",
                        f"{line_num}.{key_end}",
                    )
                    # Value part
                    value_part = line[match.end():].strip()
                    if value_part:
                        val_start = line.index(value_part, match.end() - 1)
                        val_end = val_start + len(value_part)
                        if value_part.lower() in ("true", "false"):
                            text_widget.tag_add(
                                "yaml_bool",
                                f"{line_num}.{val_start}",
                                f"{line_num}.{val_end}",
                            )
                        elif re.match(r"^-?\d+(\.\d+)?$", value_part):
                            text_widget.tag_add(
                                "yaml_number",
                                f"{line_num}.{val_start}",
                                f"{line_num}.{val_end}",
                            )
                        elif value_part.startswith('"') or value_part.startswith("'"):
                            text_widget.tag_add(
                                "yaml_value",
                                f"{line_num}.{val_start}",
                                f"{line_num}.{val_end}",
                            )
            else:
                # Markdown heading
                if re.match(r"^#{1,6}\s", line):
                    text_widget.tag_add(
                        "heading", line_start, f"{line_num}.{len(line)}"
                    )
                # Bold
                for m in re.finditer(r"\*\*[^*]+\*\*", line):
                    text_widget.tag_add(
                        "bold",
                        f"{line_num}.{m.start()}",
                        f"{line_num}.{m.end()}",
                    )
                # List markers
                m = re.match(r"^(\s*)([-*])\s", line)
                if m:
                    marker_pos = m.start(2)
                    text_widget.tag_add(
                        "list_marker",
                        f"{line_num}.{marker_pos}",
                        f"{line_num}.{marker_pos + 1}",
                    )


# ═══════════════════════════════════════════
# Definition Manager (Backend)
# ═══════════════════════════════════════════

class DefinitionManager:
    """
    Runtime .md 定義的 CRUD 操作管理器。
    直接操作檔案系統，不依賴 Server 運行。
    """

    def __init__(self, runtime_dir: Optional[Path] = None):
        self.runtime_dir = runtime_dir or RUNTIME_DIR

    def list_definitions(self, kind: str) -> List[Dict[str, Any]]:
        """列出某類型的所有定義"""
        subdir = self.runtime_dir / KIND_DIR_MAP[kind]
        if not subdir.exists():
            return []

        results: List[Dict[str, Any]] = []
        for md_file in sorted(subdir.glob("*.md")):
            if md_file.name.startswith("_"):
                continue
            frontmatter = self._read_frontmatter(md_file)
            results.append({
                "name": md_file.stem,
                "display_name": frontmatter.get("display_name", md_file.stem),
                "description": frontmatter.get("description", ""),
                "version": frontmatter.get("version", "?"),
                "path": str(md_file),
                "size": md_file.stat().st_size,
                "modified": datetime.fromtimestamp(md_file.stat().st_mtime).strftime("%Y-%m-%d %H:%M"),
            })
        return results

    def read_definition(self, kind: str, name: str) -> str:
        """讀取定義的完整 .md 內容"""
        file_path = self.runtime_dir / KIND_DIR_MAP[kind] / f"{name}.md"
        if not file_path.exists():
            raise FileNotFoundError(f"定義不存在: {kind}/{name}")
        return file_path.read_text(encoding="utf-8")

    def save_definition(self, kind: str, name: str, content: str) -> Dict[str, Any]:
        """儲存定義（覆寫），回傳驗證結果"""
        # Validate frontmatter
        validation = self._validate_content(content, kind)
        if not validation["valid"]:
            return {"saved": False, "errors": validation["errors"]}

        file_path = self.runtime_dir / KIND_DIR_MAP[kind] / f"{name}.md"
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")
        return {"saved": True, "path": str(file_path)}

    def create_from_template(
        self, kind: str, name: str, template_key: str,
        display_name: str = "", description: str = ""
    ) -> Dict[str, Any]:
        """從模板建立新定義"""
        templates = ALL_TEMPLATES.get(kind, {})
        if template_key not in templates:
            return {"created": False, "error": f"模板不存在: {template_key}"}

        file_path = self.runtime_dir / KIND_DIR_MAP[kind] / f"{name}.md"
        if file_path.exists():
            return {"created": False, "error": f"定義已存在: {kind}/{name}"}

        content = templates[template_key]["content"].format(
            name=name,
            display_name=display_name or name,
            description=description or templates[template_key]["description"],
        )
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")
        return {"created": True, "path": str(file_path)}

    def delete_definition(self, kind: str, name: str) -> bool:
        """刪除定義"""
        file_path = self.runtime_dir / KIND_DIR_MAP[kind] / f"{name}.md"
        if file_path.exists():
            file_path.unlink()
            return True
        return False

    def export_definition(self, kind: str, name: str, target_path: Path) -> bool:
        """匯出定義到指定路徑"""
        content = self.read_definition(kind, name)
        target_path.write_text(content, encoding="utf-8")
        return True

    def import_definition(self, kind: str, source_path: Path) -> Dict[str, Any]:
        """從外部檔案匯入定義"""
        if not source_path.exists():
            return {"imported": False, "error": "檔案不存在"}

        content = source_path.read_text(encoding="utf-8")
        validation = self._validate_content(content, kind)
        if not validation["valid"]:
            return {"imported": False, "errors": validation["errors"]}

        # Extract name from frontmatter
        frontmatter = self._parse_frontmatter(content)
        name = frontmatter.get("name", source_path.stem)

        target = self.runtime_dir / KIND_DIR_MAP[kind] / f"{name}.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return {"imported": True, "name": name, "path": str(target)}

    def _read_frontmatter(self, file_path: Path) -> Dict[str, Any]:
        """讀取 YAML frontmatter"""
        content = file_path.read_text(encoding="utf-8")
        return self._parse_frontmatter(content)

    def _parse_frontmatter(self, content: str) -> Dict[str, Any]:
        """從內容解析 YAML frontmatter"""
        match = re.match(r"^---\s*\n(.*?)\n---", content, re.DOTALL)
        if not match:
            return {}
        try:
            return yaml.safe_load(match.group(1)) or {}
        except yaml.YAMLError:
            return {}

    def _validate_content(self, content: str, kind: str) -> Dict[str, Any]:
        """基本驗證 .md 內容"""
        errors: List[str] = []

        # Must have frontmatter
        if not content.strip().startswith("---"):
            errors.append("缺少 YAML frontmatter（必須以 --- 開頭）")
            return {"valid": False, "errors": errors}

        frontmatter = self._parse_frontmatter(content)
        if not frontmatter:
            errors.append("無法解析 YAML frontmatter")
            return {"valid": False, "errors": errors}

        # Check kind match
        fm_kind = frontmatter.get("kind", "")
        if fm_kind and fm_kind != kind:
            errors.append(f"kind 不匹配: frontmatter 為 '{fm_kind}'，預期 '{kind}'")

        # Check required name field
        if not frontmatter.get("name"):
            errors.append("缺少必要欄位: name")

        return {"valid": len(errors) == 0, "errors": errors}


# ═══════════════════════════════════════════
# UI Components
# ═══════════════════════════════════════════

class RuntimeTab:
    """
    Runtime 管理主標籤頁。

    在 launcher_app 的 notebook 中新增一個標籤頁，
    內含 Agent / Policy / Workflow 管理面板 + 審計日誌。
    """

    def __init__(self, notebook: ttk.Notebook, parent_app: Any):
        self.notebook = notebook
        self.parent = parent_app
        self.manager = DefinitionManager()
        self.audit = AuditLog()
        self.current_kind: str = "agent"
        self.current_name: Optional[str] = None
        self.is_modified: bool = False

        # Main frame
        self.frame = ttk.Frame(notebook, padding=5)
        self.notebook.add(self.frame, text="📦 Runtime")

        self._setup_ui()
        self._refresh_list()

    def _setup_ui(self) -> None:
        """建立完整 UI 佈局"""
        # === 頂部：類型切換 + 操作按鈕 ===
        top_frame = ttk.Frame(self.frame)
        top_frame.pack(fill=tk.X, pady=(0, 5))

        # Kind selector (Agent / Policy / Workflow)
        kind_frame = ttk.LabelFrame(top_frame, text="定義類型", padding=3)
        kind_frame.pack(side=tk.LEFT, padx=(0, 10))

        self.var_kind = tk.StringVar(value="agent")
        for kind in KINDS:
            emoji = KIND_EMOJI[kind]
            ttk.Radiobutton(
                kind_frame,
                text=f"{emoji} {kind.capitalize()}",
                variable=self.var_kind,
                value=kind,
                command=self._on_kind_changed,
            ).pack(side=tk.LEFT, padx=5)

        # Action buttons
        btn_frame = ttk.Frame(top_frame)
        btn_frame.pack(side=tk.LEFT, padx=10)

        ttk.Button(btn_frame, text="➕ 新建", command=self._on_create, width=8).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="🗑️ 刪除", command=self._on_delete, width=8).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="📥 匯入", command=self._on_import, width=8).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="📤 匯出", command=self._on_export, width=8).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_frame, text="🔄 重載", command=self._refresh_list, width=8).pack(side=tk.LEFT, padx=2)

        # Status
        self.lbl_status = ttk.Label(top_frame, text="就緒", foreground="gray")
        self.lbl_status.pack(side=tk.RIGHT, padx=10)

        # === 主體：左右分割 ===
        paned = tk.PanedWindow(self.frame, orient=tk.HORIZONTAL, sashrelief=tk.RAISED)
        paned.pack(fill=tk.BOTH, expand=True)

        # --- 左側：定義列表 ---
        left_frame = ttk.Frame(paned)
        paned.add(left_frame, width=280, minsize=200)

        # 搜尋框
        search_frame = ttk.Frame(left_frame)
        search_frame.pack(fill=tk.X, pady=(0, 5))
        ttk.Label(search_frame, text="🔍").pack(side=tk.LEFT)
        self.var_search = tk.StringVar()
        self.var_search.trace_add("write", lambda *_: self._filter_list())
        search_entry = ttk.Entry(search_frame, textvariable=self.var_search)
        search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)

        # Treeview 列表
        columns = ("name", "display_name", "version", "modified")
        self.tree = ttk.Treeview(left_frame, columns=columns, show="headings", height=20)
        self.tree.heading("name", text="名稱")
        self.tree.heading("display_name", text="顯示名稱")
        self.tree.heading("version", text="版本")
        self.tree.heading("modified", text="修改時間")
        self.tree.column("name", width=100)
        self.tree.column("display_name", width=100)
        self.tree.column("version", width=40)
        self.tree.column("modified", width=100)

        tree_scroll = ttk.Scrollbar(left_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=tree_scroll.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        tree_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        # --- 右側：編輯器 + 預覽 ===
        right_frame = ttk.Frame(paned)
        paned.add(right_frame, minsize=400)

        # 右側再分上下：編輯器 + 預覽
        right_paned = tk.PanedWindow(right_frame, orient=tk.VERTICAL, sashrelief=tk.RAISED)
        right_paned.pack(fill=tk.BOTH, expand=True)

        # 編輯器區
        editor_frame = ttk.LabelFrame(right_paned, text="📝 編輯器", padding=5)
        right_paned.add(editor_frame, minsize=250)

        # 編輯器工具列
        editor_toolbar = ttk.Frame(editor_frame)
        editor_toolbar.pack(fill=tk.X, pady=(0, 5))

        self.btn_save = ttk.Button(editor_toolbar, text="💾 儲存 (Ctrl+S)", command=self._on_save)
        self.btn_save.pack(side=tk.LEFT, padx=2)
        ttk.Button(editor_toolbar, text="↩️ 還原", command=self._on_revert).pack(side=tk.LEFT, padx=2)
        ttk.Button(editor_toolbar, text="✅ 驗證", command=self._on_validate).pack(side=tk.LEFT, padx=2)

        self.lbl_editor_status = ttk.Label(editor_toolbar, text="", foreground="gray")
        self.lbl_editor_status.pack(side=tk.RIGHT, padx=5)

        # Text editor
        self.editor = tk.Text(
            editor_frame,
            wrap=tk.NONE,
            undo=True,
            font=("Consolas", 11),
            bg="#1E1E1E",
            fg="#D4D4D4",
            insertbackground="#FFFFFF",
            selectbackground="#264F78",
            padx=8,
            pady=8,
        )
        editor_xscroll = ttk.Scrollbar(editor_frame, orient=tk.HORIZONTAL, command=self.editor.xview)
        editor_yscroll = ttk.Scrollbar(editor_frame, orient=tk.VERTICAL, command=self.editor.yview)
        self.editor.configure(
            xscrollcommand=editor_xscroll.set,
            yscrollcommand=editor_yscroll.set,
        )
        self.editor.pack(fill=tk.BOTH, expand=True)
        editor_xscroll.pack(fill=tk.X)
        editor_yscroll.pack(side=tk.RIGHT, fill=tk.Y)

        # Set up syntax highlighting
        SyntaxHighlighter.configure_tags(self.editor)
        self.editor.bind("<KeyRelease>", self._on_editor_change)
        self.editor.bind("<Control-s>", lambda e: self._on_save())

        # 預覽區（Frontmatter 摘要 + 審計日誌）
        preview_notebook = ttk.Notebook(right_paned)
        right_paned.add(preview_notebook, minsize=150)

        # Tab 1: Frontmatter 摘要
        self.preview_frame = ttk.Frame(preview_notebook, padding=5)
        preview_notebook.add(self.preview_frame, text="📋 摘要預覽")

        self.preview_text = scrolledtext.ScrolledText(
            self.preview_frame,
            wrap=tk.WORD,
            font=("Microsoft JhengHei UI", 10),
            bg="#252526",
            fg="#CCCCCC",
            height=8,
            state=tk.DISABLED,
        )
        self.preview_text.pack(fill=tk.BOTH, expand=True)

        # Tab 2: 審計日誌
        self.audit_frame = ttk.Frame(preview_notebook, padding=5)
        preview_notebook.add(self.audit_frame, text="📊 審計日誌")

        audit_toolbar = ttk.Frame(self.audit_frame)
        audit_toolbar.pack(fill=tk.X, pady=(0, 5))
        ttk.Button(audit_toolbar, text="🔄 刷新", command=self._refresh_audit).pack(side=tk.LEFT)

        self.audit_tree = ttk.Treeview(
            self.audit_frame,
            columns=("timestamp", "action", "kind", "name", "detail"),
            show="headings",
            height=6,
        )
        self.audit_tree.heading("timestamp", text="時間")
        self.audit_tree.heading("action", text="操作")
        self.audit_tree.heading("kind", text="類型")
        self.audit_tree.heading("name", text="名稱")
        self.audit_tree.heading("detail", text="詳情")
        self.audit_tree.column("timestamp", width=130)
        self.audit_tree.column("action", width=60)
        self.audit_tree.column("kind", width=60)
        self.audit_tree.column("name", width=80)
        self.audit_tree.column("detail", width=200)

        audit_scroll = ttk.Scrollbar(self.audit_frame, orient=tk.VERTICAL, command=self.audit_tree.yview)
        self.audit_tree.configure(yscrollcommand=audit_scroll.set)
        self.audit_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        audit_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self._refresh_audit()

    # ─── Event Handlers ───────────────────

    def _on_kind_changed(self) -> None:
        """類型切換"""
        self.current_kind = self.var_kind.get()
        self.current_name = None
        self._refresh_list()
        self._clear_editor()

    def _on_select(self, event: Any = None) -> None:
        """列表選擇"""
        selection = self.tree.selection()
        if not selection:
            return

        item = self.tree.item(selection[0])
        name = item["values"][0]
        self._load_definition(name)

    def _on_editor_change(self, event: Any = None) -> None:
        """編輯器內容變更"""
        self.is_modified = True
        self.lbl_editor_status.config(text="● 已修改", foreground="orange")
        # Debounced syntax highlighting
        if hasattr(self, "_highlight_timer"):
            self.frame.after_cancel(self._highlight_timer)
        self._highlight_timer = self.frame.after(300, self._apply_highlighting)

    def _on_save(self) -> None:
        """儲存定義"""
        if not self.current_name:
            self._set_status("請先選擇一個定義")
            return

        content = self.editor.get("1.0", tk.END).rstrip("\n") + "\n"
        result = self.manager.save_definition(self.current_kind, self.current_name, content)

        if result.get("saved"):
            self.is_modified = False
            self.lbl_editor_status.config(text="✅ 已儲存", foreground="green")
            self.audit.record("save", self.current_kind, self.current_name)
            self._set_status(f"已儲存 {self.current_kind}/{self.current_name}")
            self._update_preview(content)
            self._refresh_list()
            # Re-select the saved item
            self._select_in_tree(self.current_name)
        else:
            errors = result.get("errors", ["未知錯誤"])
            messagebox.showerror("儲存失敗", "\n".join(errors))

    def _on_revert(self) -> None:
        """還原到磁碟版本"""
        if not self.current_name:
            return
        if self.is_modified:
            if not messagebox.askyesno("還原確認", "放棄目前修改，還原到上次儲存的版本？"):
                return
        self._load_definition(self.current_name)

    def _on_validate(self) -> None:
        """驗證目前編輯器內容"""
        content = self.editor.get("1.0", tk.END)
        result = self.manager._validate_content(content, self.current_kind)
        if result["valid"]:
            messagebox.showinfo("驗證通過", "✅ 格式正確，可以儲存")
        else:
            messagebox.showwarning("驗證失敗", "❌ 格式問題：\n" + "\n".join(result["errors"]))

    def _on_create(self) -> None:
        """建立新定義（彈出模板選擇對話框）"""
        dialog = CreateDefinitionDialog(
            self.frame,
            kind=self.current_kind,
            manager=self.manager,
        )
        self.frame.wait_window(dialog)

        if dialog.result:
            self.audit.record("create", self.current_kind, dialog.result["name"], f"模板: {dialog.result.get('template', 'blank')}")
            self._refresh_list()
            self._load_definition(dialog.result["name"])
            self._select_in_tree(dialog.result["name"])
            self._set_status(f"已建立 {self.current_kind}/{dialog.result['name']}")

    def _on_delete(self) -> None:
        """刪除選中的定義"""
        if not self.current_name:
            self._set_status("請先選擇要刪除的定義")
            return

        if not messagebox.askyesno(
            "刪除確認",
            f"確定要刪除 {self.current_kind}/{self.current_name}？\n此操作不可還原。",
        ):
            return

        if self.manager.delete_definition(self.current_kind, self.current_name):
            self.audit.record("delete", self.current_kind, self.current_name)
            self._set_status(f"已刪除 {self.current_kind}/{self.current_name}")
            self.current_name = None
            self._clear_editor()
            self._refresh_list()

    def _on_import(self) -> None:
        """匯入 .md 定義"""
        file_path = filedialog.askopenfilename(
            title="匯入 .md 定義",
            filetypes=[("Markdown 定義", "*.md"), ("所有檔案", "*.*")],
        )
        if not file_path:
            return

        result = self.manager.import_definition(self.current_kind, Path(file_path))
        if result.get("imported"):
            name = result["name"]
            self.audit.record("import", self.current_kind, name, f"來源: {file_path}")
            self._refresh_list()
            self._load_definition(name)
            self._select_in_tree(name)
            self._set_status(f"已匯入 {self.current_kind}/{name}")
        else:
            errors = result.get("errors", [result.get("error", "未知錯誤")])
            messagebox.showerror("匯入失敗", "\n".join(errors) if isinstance(errors, list) else str(errors))

    def _on_export(self) -> None:
        """匯出選中的定義"""
        if not self.current_name:
            self._set_status("請先選擇要匯出的定義")
            return

        file_path = filedialog.asksaveasfilename(
            title="匯出 .md 定義",
            initialfile=f"{self.current_name}.md",
            defaultextension=".md",
            filetypes=[("Markdown 定義", "*.md")],
        )
        if not file_path:
            return

        self.manager.export_definition(self.current_kind, self.current_name, Path(file_path))
        self.audit.record("export", self.current_kind, self.current_name, f"目標: {file_path}")
        self._set_status(f"已匯出 {self.current_kind}/{self.current_name}")

    # ─── Internal Methods ─────────────────

    def _refresh_list(self) -> None:
        """重新載入列表"""
        self.tree.delete(*self.tree.get_children())
        items = self.manager.list_definitions(self.current_kind)
        search = self.var_search.get().lower() if hasattr(self, "var_search") else ""

        for item in items:
            if search and search not in item["name"].lower() and search not in item.get("display_name", "").lower():
                continue
            self.tree.insert("", tk.END, values=(
                item["name"],
                item["display_name"],
                item["version"],
                item["modified"],
            ))

        count = len(self.tree.get_children())
        self._set_status(f"{KIND_EMOJI[self.current_kind]} {self.current_kind}: {count} 個定義")

    def _filter_list(self) -> None:
        """搜尋過濾"""
        self._refresh_list()

    def _load_definition(self, name: str) -> None:
        """載入定義到編輯器"""
        try:
            content = self.manager.read_definition(self.current_kind, name)
        except FileNotFoundError as e:
            messagebox.showerror("載入失敗", str(e))
            return

        self.current_name = name
        self.editor.delete("1.0", tk.END)
        self.editor.insert("1.0", content)
        self.is_modified = False
        self.lbl_editor_status.config(text=f"已載入: {name}", foreground="green")
        self._apply_highlighting()
        self._update_preview(content)

    def _clear_editor(self) -> None:
        """清空編輯器"""
        self.editor.delete("1.0", tk.END)
        self.is_modified = False
        self.lbl_editor_status.config(text="", foreground="gray")
        self.preview_text.config(state=tk.NORMAL)
        self.preview_text.delete("1.0", tk.END)
        self.preview_text.config(state=tk.DISABLED)

    def _apply_highlighting(self) -> None:
        """套用語法高亮"""
        SyntaxHighlighter.apply(self.editor)

    def _update_preview(self, content: str) -> None:
        """更新 Frontmatter 摘要預覽"""
        self.preview_text.config(state=tk.NORMAL)
        self.preview_text.delete("1.0", tk.END)

        frontmatter = self.manager._parse_frontmatter(content)
        if frontmatter:
            lines = [
                f"{'='*40}",
                f"  {KIND_EMOJI.get(self.current_kind, '📄')} {frontmatter.get('display_name', frontmatter.get('name', '?'))}",
                f"{'='*40}",
                "",
                f"  名稱:     {frontmatter.get('name', '?')}",
                f"  版本:     {frontmatter.get('version', '?')}",
                f"  描述:     {frontmatter.get('description', '（無）')}",
                f"  標籤:     {', '.join(frontmatter.get('tags', []))}",
            ]

            # Kind-specific fields
            if self.current_kind == "agent":
                triggers = frontmatter.get("triggers", {})
                governance = frontmatter.get("governance", {})
                decision = frontmatter.get("decision_rules", {})
                lines.extend([
                    "",
                    "  ── 觸發條件 ──",
                    f"  關鍵字:   {', '.join(triggers.get('keywords', []))}",
                    f"  正則:     {', '.join(triggers.get('regex', []))}",
                    f"  意圖:     {', '.join(triggers.get('intent', []))}",
                    "",
                    "  ── 決策規則 ──",
                    f"  優先級:   {decision.get('priority', '?')}",
                    f"  互斥:     {', '.join(decision.get('conflicts_with', []))}",
                    f"  降級:     {decision.get('fallback_to', '?')}",
                    "",
                    "  ── 治理 ──",
                    f"  風險等級: {governance.get('risk_level', '?')}",
                    f"  需審批:   {'是' if governance.get('requires_approval') else '否'}",
                ])

            elif self.current_kind == "policy":
                rules = frontmatter.get("rules", [])
                lines.extend([
                    "",
                    f"  範圍:     {frontmatter.get('scope', 'global')}",
                    f"  執行模式: {frontmatter.get('enforcement', 'coaching')}",
                    f"  規則數:   {len(rules)}",
                ])
                for rule in rules[:5]:  # Show first 5 rules
                    lines.append(f"    • [{rule.get('severity', '?')}] {rule.get('id', '?')}")

            elif self.current_kind == "workflow":
                steps = frontmatter.get("steps", [])
                flow = frontmatter.get("flow", {})
                lines.extend([
                    "",
                    f"  步驟數:   {len(steps)}",
                    f"  失敗策略: {flow.get('on_gate_fail', '?')}",
                    f"  最大重試: {flow.get('max_retries', '?')}",
                    "",
                    "  ── 步驟 ──",
                ])
                for step in steps:
                    lines.append(f"    {step.get('id', '?')} → {step.get('name', '?')}")
                    gate = step.get("gate", "")
                    if gate:
                        lines.append(f"         Gate: {gate}")

            self.preview_text.insert("1.0", "\n".join(lines))
        else:
            self.preview_text.insert("1.0", "（無法解析 Frontmatter）")

        self.preview_text.config(state=tk.DISABLED)

    def _select_in_tree(self, name: str) -> None:
        """在 Treeview 中選中指定名稱的項目"""
        for item_id in self.tree.get_children():
            item = self.tree.item(item_id)
            if item["values"][0] == name:
                self.tree.selection_set(item_id)
                self.tree.see(item_id)
                return

    def _refresh_audit(self) -> None:
        """刷新審計日誌"""
        self.audit_tree.delete(*self.audit_tree.get_children())
        entries = self.audit.get_recent(50)
        for entry in reversed(entries):  # 最新在前
            self.audit_tree.insert("", tk.END, values=(
                entry.get("timestamp", "?")[:19],
                entry.get("action", "?"),
                entry.get("kind", "?"),
                entry.get("name", "?"),
                entry.get("detail", ""),
            ))

    def _set_status(self, text: str) -> None:
        """更新狀態列"""
        self.lbl_status.config(text=text)


# ═══════════════════════════════════════════
# Create Definition Dialog
# ═══════════════════════════════════════════

class CreateDefinitionDialog(tk.Toplevel):
    """建立新定義的對話框（含模板選擇）"""

    def __init__(self, parent: tk.Widget, kind: str, manager: DefinitionManager):
        super().__init__(parent)
        self.kind = kind
        self.manager = manager
        self.result: Optional[Dict[str, Any]] = None

        self.title(f"建立新的 {kind.capitalize()}")
        self.geometry("500x400")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self._setup_ui()

    def _setup_ui(self) -> None:
        frame = ttk.Frame(self, padding=15)
        frame.pack(fill=tk.BOTH, expand=True)

        # Name
        ttk.Label(frame, text="名稱 (snake_case):").pack(anchor=tk.W, pady=(0, 2))
        self.var_name = tk.StringVar()
        ttk.Entry(frame, textvariable=self.var_name, width=40).pack(fill=tk.X, pady=(0, 10))

        # Display name
        ttk.Label(frame, text="顯示名稱:").pack(anchor=tk.W, pady=(0, 2))
        self.var_display_name = tk.StringVar()
        ttk.Entry(frame, textvariable=self.var_display_name, width=40).pack(fill=tk.X, pady=(0, 10))

        # Description
        ttk.Label(frame, text="描述:").pack(anchor=tk.W, pady=(0, 2))
        self.var_description = tk.StringVar()
        ttk.Entry(frame, textvariable=self.var_description, width=40).pack(fill=tk.X, pady=(0, 10))

        # Template selection
        ttk.Label(frame, text="模板:").pack(anchor=tk.W, pady=(0, 2))

        templates = ALL_TEMPLATES.get(self.kind, {})
        template_frame = ttk.Frame(frame)
        template_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        self.var_template = tk.StringVar(value="blank")
        for key, tmpl in templates.items():
            rb_frame = ttk.Frame(template_frame)
            rb_frame.pack(fill=tk.X, pady=1)
            ttk.Radiobutton(
                rb_frame,
                text=f"{tmpl['display_name']}",
                variable=self.var_template,
                value=key,
            ).pack(side=tk.LEFT)
            ttk.Label(rb_frame, text=f"— {tmpl['description']}", foreground="gray").pack(side=tk.LEFT, padx=5)

        # Buttons
        btn_frame = ttk.Frame(frame)
        btn_frame.pack(fill=tk.X)
        ttk.Button(btn_frame, text="建立", command=self._on_create).pack(side=tk.RIGHT, padx=5)
        ttk.Button(btn_frame, text="取消", command=self.destroy).pack(side=tk.RIGHT)

    def _on_create(self) -> None:
        name = self.var_name.get().strip()
        if not name:
            messagebox.showwarning("名稱必填", "請輸入定義名稱（snake_case）")
            return

        # Validate snake_case
        if not re.match(r"^[a-z][a-z0-9_]*$", name):
            messagebox.showwarning("名稱格式錯誤", "名稱必須是 snake_case（小寫字母、數字、底線）")
            return

        result = self.manager.create_from_template(
            kind=self.kind,
            name=name,
            template_key=self.var_template.get(),
            display_name=self.var_display_name.get().strip(),
            description=self.var_description.get().strip(),
        )

        if result.get("created"):
            self.result = {
                "name": name,
                "template": self.var_template.get(),
                "path": result["path"],
            }
            self.destroy()
        else:
            messagebox.showerror("建立失敗", result.get("error", "未知錯誤"))
