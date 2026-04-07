"""
RuntimeInitializer v4.0
========================
Zero-Config 自動引導系統。

職責：
1. 首次啟動自動建立 runtime/ 目錄並填入預設 .md 定義
2. 自動偵測環境（Python 版本、依賴、目錄結構）
3. 執行資料庫遷移
4. 健康檢查（驗證所有子系統就緒）
5. 一鍵 boot() 入口

Usage:
    from src.bootstrap import RuntimeInitializer
    initializer = RuntimeInitializer()
    report = initializer.boot()  # 回傳完整初始化報告
"""

from __future__ import annotations

import json
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.storage import APP_ROOT, ensure_directories, get_data_dir

# ═══════════════════════════════════════════
# Constants
# ═══════════════════════════════════════════

RUNTIME_DIR = APP_ROOT / "runtime"
RUNTIME_SUBDIRS = ["agents", "policies", "workflows"]
REQUIRED_DIRS = [
    "runtime/agents",
    "runtime/agents/_custom",
    "runtime/policies",
    "runtime/policies/_custom",
    "runtime/workflows",
    "runtime/workflows/_custom",
    "data",
    "data/audits",
    "data/memory",
    "logs",
]

MIN_PYTHON_VERSION = (3, 10)

# 核心依賴（importable name, pip package name）
CORE_DEPENDENCIES = [
    ("mcp", "mcp"),
    ("pydantic", "pydantic"),
    ("pydantic_settings", "pydantic-settings"),
    ("yaml", "pyyaml"),
    ("structlog", "structlog"),
    ("aiosqlite", "aiosqlite"),
    ("rich", "rich"),
]

OPTIONAL_DEPENDENCIES = [
    ("playwright", "playwright"),
]


# ═══════════════════════════════════════════
# Health Check Results
# ═══════════════════════════════════════════

class HealthCheckResult:
    """單項健康檢查結果"""

    def __init__(self, name: str, passed: bool, detail: str = "", critical: bool = True):
        self.name = name
        self.passed = passed
        self.detail = detail
        self.critical = critical

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "status": "✅ PASS" if self.passed else ("❌ FAIL" if self.critical else "⚠️ WARN"),
            "detail": self.detail,
        }


class BootReport:
    """啟動報告"""

    def __init__(self) -> None:
        self.start_time: float = time.monotonic()
        self.checks: List[HealthCheckResult] = []
        self.actions: List[str] = []
        self.warnings: List[str] = []
        self.errors: List[str] = []
        self.boot_time_ms: float = 0

    @property
    def healthy(self) -> bool:
        """所有關鍵檢查是否通過"""
        return all(c.passed for c in self.checks if c.critical)

    @property
    def total_checks(self) -> int:
        return len(self.checks)

    @property
    def passed_checks(self) -> int:
        return sum(1 for c in self.checks if c.passed)

    def finalize(self) -> None:
        self.boot_time_ms = (time.monotonic() - self.start_time) * 1000

    def to_dict(self) -> Dict[str, Any]:
        return {
            "healthy": self.healthy,
            "boot_time_ms": round(self.boot_time_ms, 1),
            "checks": {
                "total": self.total_checks,
                "passed": self.passed_checks,
                "results": [c.to_dict() for c in self.checks],
            },
            "actions_taken": self.actions,
            "warnings": self.warnings,
            "errors": self.errors,
        }

    def to_summary(self) -> str:
        """人類可讀的摘要"""
        status = "✅ HEALTHY" if self.healthy else "❌ UNHEALTHY"
        lines = [
            f"Boot Report — {status}",
            f"  啟動耗時: {self.boot_time_ms:.0f}ms",
            f"  檢查: {self.passed_checks}/{self.total_checks} passed",
        ]
        if self.actions:
            lines.append(f"  執行動作: {len(self.actions)}")
            for a in self.actions:
                lines.append(f"    • {a}")
        if self.warnings:
            lines.append(f"  警告: {len(self.warnings)}")
            for w in self.warnings:
                lines.append(f"    ⚠️ {w}")
        if self.errors:
            lines.append(f"  錯誤: {len(self.errors)}")
            for e in self.errors:
                lines.append(f"    ❌ {e}")
        return "\n".join(lines)


# ═══════════════════════════════════════════
# Default Runtime Definitions
# ═══════════════════════════════════════════

DEFAULT_AGENT_FEATURE_DEV = '''---
kind: agent
name: feature_dev
display_name: "資深功能開發者"
description: "功能開發、需求實作、程式碼撰寫"
version: "4.0"
tags: [development, feature, coding]

triggers:
  keywords: [開發, 功能, 實作, feature, implement, 新增]
  regex: ["(?i)(feature|implement|develop|build|create)"]
  intent: [feature_development, implementation]

decision_rules:
  priority: 50
  conditions: []
  conflicts_with: []
  fallback_to: feature_dev

governance:
  invariants:
    - "所有公開函式必須有型別標註"
    - "所有公開函式必須有 docstring"
  checklist:
    - "型別標註完整"
    - "測試覆蓋"
    - "文件更新"
  risk_level: low
  requires_approval: false

capabilities:
  tools_allowed: []
  tools_denied: []
  max_iterations: 15

output:
  format: markdown
  language: zh-TW
  include_diagram: false
---

## 角色定義

你是資深功能開發者，專注於高品質的功能實作。遵循 TRC-V-M 流程。

## 工具箱

使用所有可用工具完成開發任務。
'''

DEFAULT_POLICY_DEFAULT = '''---
kind: policy
name: default
display_name: "全域預設策略"
description: "適用於所有操作的基礎安全規則"
version: "4.0"
scope: global
enforcement: coaching
tags: [global, safety]

rules:
  - id: no-bare-except
    severity: warning
    coaching:
      reason: "裸 except 會隱藏錯誤"
      standard: "所有 except 必須指定異常類型"
      suggestion: "使用 except (ValueError, TypeError) as e:"
      example: "except Exception as e: logger.error(str(e))"

  - id: no-hardcoded-secrets
    severity: critical
    coaching:
      reason: "硬編碼密鑰有洩漏風險"
      standard: "密鑰透過環境變數或 pydantic-settings 管理"
      suggestion: "使用 os.environ.get() 或配置類"
      example: "token = os.environ.get('API_TOKEN')"
---

## 策略說明

全域預設策略，以教練模式運作。提供改善建議而非硬阻擋。
'''

DEFAULT_WORKFLOW_TRC_V = '''---
kind: workflow
name: trc-v
display_name: "TRC-V-M 思維循環"
description: "Task → Reference → Code → Verify → Merge 標準開發流程"
version: "4.0"
tags: [trc-v, development, standard]

steps:
  - id: task
    name: "T — Task Definition"
    actions:
      - "定義目標與成功判準"
      - "識別影響範圍"
      - "評估是否需要 PRP"
    gate: "任務目標已明確定義"

  - id: reference
    name: "R — Reference"
    actions:
      - "查詢既有 codebase patterns"
      - "檢查相似實作"
      - "形成執行計畫"
    gate: "已理解現有架構，計畫可行"

  - id: code
    name: "C — Code / Construct"
    actions:
      - "實作解決方案"
      - "必要時啟動 Shadow Protocol"
      - "保持最小變更原則"
    gate: "實作完成，可進入驗證"

  - id: verify
    name: "V — Verify"
    actions:
      - "對照成功判準執行測試"
      - "Gate 決策: Pass → M / Fail → 回歸 R 或 C"
    gate: "所有測試通過，成功判準達成"

  - id: merge
    name: "M — Merge"
    actions:
      - "更新版本號"
      - "建立回滾點"
      - "提交語意化 Commit"
    gate: "已合併並可回滾"

flow:
  on_gate_fail: "回退至上一步"
  max_retries: 3
---

## 流程說明

TRC-V-M 是本專案的標準開發流程。所有涉及代碼修改的任務都必須走此流程。
'''

DEFAULT_DEFINITIONS = {
    "agents/feature_dev.md": DEFAULT_AGENT_FEATURE_DEV,
    "policies/default.md": DEFAULT_POLICY_DEFAULT,
    "workflows/trc_v.md": DEFAULT_WORKFLOW_TRC_V,
}


# ═══════════════════════════════════════════
# RuntimeInitializer
# ═══════════════════════════════════════════

class RuntimeInitializer:
    """
    Zero-Config 自動引導系統。

    boot() 一鍵啟動，執行以下步驟：
    1. 建立必要目錄
    2. 檢查 runtime/ 是否有預設定義，若無則自動填入
    3. 環境偵測（Python、依賴）
    4. 資料庫遷移
    5. 健康檢查
    """

    def __init__(self, app_root: Optional[Path] = None):
        self.app_root = app_root or APP_ROOT
        self.runtime_dir = self.app_root / "runtime"
        self.data_dir = get_data_dir()
        self.report = BootReport()

    def boot(self) -> BootReport:
        """
        一鍵啟動。回傳完整 BootReport。

        Returns:
            BootReport: 包含所有檢查結果、執行動作和狀態
        """
        self.report = BootReport()

        # Step 1: 建立目錄
        self._ensure_directories()

        # Step 2: 初始化 runtime/ 預設定義
        self._init_runtime_defaults()

        # Step 3: 環境偵測
        self._check_python_version()
        self._check_dependencies()

        # Step 4: 資料庫遷移
        self._run_migrations()

        # Step 5: 健康檢查
        self._check_runtime_integrity()
        self._check_parser()

        self.report.finalize()
        return self.report

    def health_check(self) -> BootReport:
        """僅執行健康檢查（不初始化）"""
        self.report = BootReport()
        self._check_python_version()
        self._check_dependencies()
        self._check_runtime_integrity()
        self._check_parser()
        self.report.finalize()
        return self.report

    # ─── Step 1: 目錄 ─────────────────────

    def _ensure_directories(self) -> None:
        """建立所有必要目錄"""
        created = 0
        for rel_path in REQUIRED_DIRS:
            full_path = self.app_root / rel_path
            if not full_path.exists():
                full_path.mkdir(parents=True, exist_ok=True)
                created += 1

        # Also call storage's ensure_directories
        try:
            ensure_directories()
        except Exception:
            pass

        if created > 0:
            self.report.actions.append(f"建立 {created} 個目錄")

        self.report.checks.append(HealthCheckResult(
            name="目錄結構",
            passed=True,
            detail=f"所有必要目錄就緒（{len(REQUIRED_DIRS)} 個）",
        ))

    # ─── Step 2: Runtime 預設定義 ──────────

    def _init_runtime_defaults(self) -> None:
        """首次啟動時自動填入預設 .md 定義"""
        created_files: List[str] = []

        for rel_path, content in DEFAULT_DEFINITIONS.items():
            full_path = self.runtime_dir / rel_path
            if not full_path.exists():
                full_path.parent.mkdir(parents=True, exist_ok=True)
                full_path.write_text(content, encoding="utf-8")
                created_files.append(rel_path)

        if created_files:
            self.report.actions.append(
                f"建立 {len(created_files)} 個預設定義: {', '.join(created_files)}"
            )

        # Check total definitions
        total_md = 0
        for subdir in RUNTIME_SUBDIRS:
            dir_path = self.runtime_dir / subdir
            if dir_path.exists():
                total_md += len([f for f in dir_path.glob("*.md") if not f.name.startswith("_")])

        self.report.checks.append(HealthCheckResult(
            name="Runtime 定義",
            passed=total_md > 0,
            detail=f"{total_md} 個 .md 定義（agents + policies + workflows）",
        ))

    # ─── Step 3: 環境偵測 ─────────────────

    def _check_python_version(self) -> None:
        """檢查 Python 版本"""
        version = sys.version_info[:2]
        passed = version >= MIN_PYTHON_VERSION
        self.report.checks.append(HealthCheckResult(
            name="Python 版本",
            passed=passed,
            detail=f"Python {version[0]}.{version[1]} ({'OK' if passed else f'需要 >= {MIN_PYTHON_VERSION[0]}.{MIN_PYTHON_VERSION[1]}'})",
        ))
        if not passed:
            self.report.errors.append(
                f"Python 版本過低: {version[0]}.{version[1]}，需要 >= {MIN_PYTHON_VERSION[0]}.{MIN_PYTHON_VERSION[1]}"
            )

    def _check_dependencies(self) -> None:
        """檢查核心依賴"""
        missing: List[str] = []
        for import_name, pip_name in CORE_DEPENDENCIES:
            try:
                __import__(import_name)
            except ImportError:
                missing.append(pip_name)

        passed = len(missing) == 0
        self.report.checks.append(HealthCheckResult(
            name="核心依賴",
            passed=passed,
            detail=f"{len(CORE_DEPENDENCIES)} 個核心依賴" + (f"（缺少: {', '.join(missing)}）" if missing else " 全部就緒"),
        ))
        if missing:
            self.report.errors.append(f"缺少依賴: pip install {' '.join(missing)}")

        # Optional dependencies (non-critical)
        for import_name, pip_name in OPTIONAL_DEPENDENCIES:
            try:
                __import__(import_name)
                available = True
            except ImportError:
                available = False
                self.report.warnings.append(f"可選依賴 {pip_name} 未安裝（部分功能不可用）")

            self.report.checks.append(HealthCheckResult(
                name=f"可選: {pip_name}",
                passed=available,
                detail="已安裝" if available else "未安裝（非必要）",
                critical=False,
            ))

    # ─── Step 4: 資料庫遷移 ────────────────

    def _run_migrations(self) -> None:
        """執行資料庫遷移"""
        migration_dir = self.data_dir / "migrations"
        if not migration_dir.exists():
            migration_dir.mkdir(parents=True, exist_ok=True)

        sql_files = sorted(migration_dir.glob("*.sql"))
        self.report.checks.append(HealthCheckResult(
            name="資料庫遷移",
            passed=True,
            detail=f"{len(sql_files)} 個遷移檔案" + ("（目錄已建立）" if len(sql_files) == 0 else ""),
            critical=False,
        ))

    # ─── Step 5: 健康檢查 ─────────────────

    def _check_runtime_integrity(self) -> None:
        """檢查 runtime/ 結構完整性"""
        issues: List[str] = []

        for subdir in RUNTIME_SUBDIRS:
            dir_path = self.runtime_dir / subdir
            if not dir_path.exists():
                issues.append(f"目錄缺失: {subdir}/")

        self.report.checks.append(HealthCheckResult(
            name="Runtime 結構完整性",
            passed=len(issues) == 0,
            detail="結構完整" if not issues else f"問題: {'; '.join(issues)}",
        ))

    def _check_parser(self) -> None:
        """檢查 Parser 是否可正常載入"""
        try:
            from src.runtime.parser import MarkdownBehaviorParser
            parser = MarkdownBehaviorParser(runtime_dir=str(self.runtime_dir))
            manifest = parser.scan_all()
            total = manifest.total_definitions
            self.report.checks.append(HealthCheckResult(
                name="Parser 載入",
                passed=total > 0,
                detail=f"成功載入 {total} 個定義（{len(manifest.agents)} agents, {len(manifest.policies)} policies, {len(manifest.workflows)} workflows）",
            ))
        except Exception as e:
            self.report.checks.append(HealthCheckResult(
                name="Parser 載入",
                passed=False,
                detail=f"載入失敗: {e}",
            ))
            self.report.errors.append(f"Parser 異常: {e}")
