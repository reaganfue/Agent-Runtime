"""
Tests for Runtime Editor UI (Phase 5)
======================================
測試 runtime_editor.py 的非 GUI 邏輯：
- DefinitionManager（CRUD 操作）
- TemplateManager（模板系統）
- AuditLog（審計日誌）

注意：tkinter GUI 元件在 headless 環境不可用，
因此使用 unittest.mock 跳過 tkinter 匯入。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict
from unittest import mock

import pytest
import yaml

# Mock tkinter before importing runtime_editor (headless CI compatibility)
if "tkinter" not in sys.modules:
    sys.modules["tkinter"] = mock.MagicMock()
    sys.modules["tkinter.ttk"] = mock.MagicMock()
    sys.modules["tkinter.filedialog"] = mock.MagicMock()
    sys.modules["tkinter.messagebox"] = mock.MagicMock()
    sys.modules["tkinter.scrolledtext"] = mock.MagicMock()

from src.ui.runtime_editor import (
    ALL_TEMPLATES,
    AGENT_TEMPLATES,
    AuditLog,
    DefinitionManager,
    KIND_DIR_MAP,
    KINDS,
    POLICY_TEMPLATES,
    WORKFLOW_TEMPLATES,
)


# ═══════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════

@pytest.fixture
def tmp_runtime(tmp_path: Path) -> Path:
    """建立臨時 runtime 目錄結構"""
    for subdir in KIND_DIR_MAP.values():
        (tmp_path / subdir).mkdir(parents=True)
        (tmp_path / subdir / "_custom").mkdir(parents=True)
    return tmp_path


@pytest.fixture
def sample_agent_md() -> str:
    """範例 Agent .md 內容"""
    return '''---
kind: agent
name: test_agent
display_name: "測試 Agent"
description: "用於測試"
version: "4.0"
tags: [test]

triggers:
  keywords: [測試, test]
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

這是測試用的 Agent。
'''


@pytest.fixture
def sample_policy_md() -> str:
    """範例 Policy .md 內容"""
    return '''---
kind: policy
name: test_policy
display_name: "測試策略"
description: "用於測試的策略"
version: "4.0"
scope: global
enforcement: coaching
tags: [test]

rules:
  - id: test-rule
    severity: warning
    coaching:
      reason: "測試原因"
      standard: "測試標準"
      suggestion: "測試建議"
      example: "測試範例"
---

## 策略說明

測試策略。
'''


@pytest.fixture
def sample_workflow_md() -> str:
    """範例 Workflow .md 內容"""
    return '''---
kind: workflow
name: test_workflow
display_name: "測試流程"
description: "用於測試的工作流程"
version: "4.0"
tags: [test]

steps:
  - id: step_1
    name: "步驟 1"
    actions: ["動作 A"]
    gate: "步驟 1 完成"

flow:
  on_gate_fail: "回退"
  max_retries: 3
---

## 流程說明

測試流程。
'''


@pytest.fixture
def manager(tmp_runtime: Path) -> DefinitionManager:
    """建立 DefinitionManager 實例"""
    return DefinitionManager(runtime_dir=tmp_runtime)


@pytest.fixture
def populated_manager(
    manager: DefinitionManager,
    tmp_runtime: Path,
    sample_agent_md: str,
    sample_policy_md: str,
    sample_workflow_md: str,
) -> DefinitionManager:
    """帶有預設資料的 manager"""
    (tmp_runtime / "agents" / "test_agent.md").write_text(sample_agent_md, encoding="utf-8")
    (tmp_runtime / "policies" / "test_policy.md").write_text(sample_policy_md, encoding="utf-8")
    (tmp_runtime / "workflows" / "test_workflow.md").write_text(sample_workflow_md, encoding="utf-8")
    return manager


@pytest.fixture
def audit_log(tmp_path: Path) -> AuditLog:
    """建立 AuditLog 實例"""
    return AuditLog(log_path=tmp_path / "test_audit.jsonl")


# ═══════════════════════════════════════════
# DefinitionManager Tests
# ═══════════════════════════════════════════

class TestDefinitionManagerList:
    """測試列表功能"""

    def test_list_empty(self, manager: DefinitionManager) -> None:
        """空目錄應回傳空列表"""
        result = manager.list_definitions("agent")
        assert result == []

    def test_list_agents(self, populated_manager: DefinitionManager) -> None:
        """應列出所有 Agent"""
        result = populated_manager.list_definitions("agent")
        assert len(result) == 1
        assert result[0]["name"] == "test_agent"
        assert result[0]["display_name"] == "測試 Agent"
        assert result[0]["version"] == "4.0"

    def test_list_policies(self, populated_manager: DefinitionManager) -> None:
        """應列出所有 Policy"""
        result = populated_manager.list_definitions("policy")
        assert len(result) == 1
        assert result[0]["name"] == "test_policy"

    def test_list_workflows(self, populated_manager: DefinitionManager) -> None:
        """應列出所有 Workflow"""
        result = populated_manager.list_definitions("workflow")
        assert len(result) == 1
        assert result[0]["name"] == "test_workflow"

    def test_list_skips_underscore_files(self, tmp_runtime: Path, manager: DefinitionManager) -> None:
        """以 _ 開頭的檔案應被跳過"""
        (tmp_runtime / "agents" / "_internal.md").write_text("---\nkind: agent\nname: x\n---\n")
        result = manager.list_definitions("agent")
        assert len(result) == 0


class TestDefinitionManagerCRUD:
    """測試 CRUD 操作"""

    def test_read_definition(self, populated_manager: DefinitionManager) -> None:
        """應正確讀取 .md 內容"""
        content = populated_manager.read_definition("agent", "test_agent")
        assert "kind: agent" in content
        assert "test_agent" in content

    def test_read_nonexistent(self, manager: DefinitionManager) -> None:
        """讀取不存在的定義應拋出 FileNotFoundError"""
        with pytest.raises(FileNotFoundError):
            manager.read_definition("agent", "nonexistent")

    def test_save_definition(self, populated_manager: DefinitionManager) -> None:
        """應儲存修改後的內容"""
        content = populated_manager.read_definition("agent", "test_agent")
        modified = content.replace("用於測試", "已修改的描述")
        result = populated_manager.save_definition("agent", "test_agent", modified)
        assert result["saved"] is True

        # Verify persisted
        reloaded = populated_manager.read_definition("agent", "test_agent")
        assert "已修改的描述" in reloaded

    def test_save_invalid_content(self, manager: DefinitionManager) -> None:
        """無效內容應儲存失敗"""
        result = manager.save_definition("agent", "bad", "no frontmatter here")
        assert result["saved"] is False
        assert len(result["errors"]) > 0

    def test_save_kind_mismatch(self, manager: DefinitionManager) -> None:
        """kind 不匹配應儲存失敗"""
        content = "---\nkind: policy\nname: wrong\n---\nbody\n"
        result = manager.save_definition("agent", "wrong", content)
        assert result["saved"] is False

    def test_delete_definition(self, populated_manager: DefinitionManager) -> None:
        """應成功刪除定義"""
        assert populated_manager.delete_definition("agent", "test_agent") is True
        result = populated_manager.list_definitions("agent")
        assert len(result) == 0

    def test_delete_nonexistent(self, manager: DefinitionManager) -> None:
        """刪除不存在的定義應回傳 False"""
        assert manager.delete_definition("agent", "ghost") is False


class TestDefinitionManagerTemplates:
    """測試模板建立功能"""

    def test_create_from_blank_template(self, manager: DefinitionManager) -> None:
        """從空白模板建立 Agent"""
        result = manager.create_from_template(
            kind="agent",
            name="new_agent",
            template_key="blank",
            display_name="新 Agent",
            description="從模板建立",
        )
        assert result["created"] is True

        # Verify content
        content = manager.read_definition("agent", "new_agent")
        assert "name: new_agent" in content
        assert "新 Agent" in content

    def test_create_duplicate(self, populated_manager: DefinitionManager) -> None:
        """重複名稱應建立失敗"""
        result = populated_manager.create_from_template(
            kind="agent",
            name="test_agent",
            template_key="blank",
        )
        assert result["created"] is False
        assert "已存在" in result["error"]

    def test_create_unknown_template(self, manager: DefinitionManager) -> None:
        """未知模板應建立失敗"""
        result = manager.create_from_template(
            kind="agent",
            name="x",
            template_key="nonexistent_template",
        )
        assert result["created"] is False

    def test_create_from_all_agent_templates(self, manager: DefinitionManager) -> None:
        """所有 Agent 模板都應可成功建立"""
        for i, key in enumerate(AGENT_TEMPLATES):
            result = manager.create_from_template(
                kind="agent",
                name=f"agent_{key}_{i}",
                template_key=key,
            )
            assert result["created"] is True, f"模板 '{key}' 建立失敗: {result}"

    def test_create_from_all_policy_templates(self, manager: DefinitionManager) -> None:
        """所有 Policy 模板都應可成功建立"""
        for i, key in enumerate(POLICY_TEMPLATES):
            result = manager.create_from_template(
                kind="policy",
                name=f"policy_{key}_{i}",
                template_key=key,
            )
            assert result["created"] is True, f"模板 '{key}' 建立失敗: {result}"

    def test_create_from_all_workflow_templates(self, manager: DefinitionManager) -> None:
        """所有 Workflow 模板都應可成功建立"""
        for i, key in enumerate(WORKFLOW_TEMPLATES):
            result = manager.create_from_template(
                kind="workflow",
                name=f"workflow_{key}_{i}",
                template_key=key,
            )
            assert result["created"] is True, f"模板 '{key}' 建立失敗: {result}"


class TestDefinitionManagerImportExport:
    """測試匯入匯出功能"""

    def test_export_and_import(
        self, populated_manager: DefinitionManager, tmp_path: Path
    ) -> None:
        """匯出再匯入應保持一致"""
        export_path = tmp_path / "exported.md"
        populated_manager.export_definition("agent", "test_agent", export_path)
        assert export_path.exists()

        # 清除原始檔
        populated_manager.delete_definition("agent", "test_agent")
        assert len(populated_manager.list_definitions("agent")) == 0

        # 匯入
        result = populated_manager.import_definition("agent", export_path)
        assert result["imported"] is True
        assert result["name"] == "test_agent"

        # 驗證
        agents = populated_manager.list_definitions("agent")
        assert len(agents) == 1

    def test_import_nonexistent_file(self, manager: DefinitionManager) -> None:
        """匯入不存在的檔案應失敗"""
        result = manager.import_definition("agent", Path("/nonexistent.md"))
        assert result["imported"] is False

    def test_import_invalid_content(
        self, manager: DefinitionManager, tmp_path: Path
    ) -> None:
        """匯入無效內容應失敗"""
        bad_file = tmp_path / "bad.md"
        bad_file.write_text("no frontmatter", encoding="utf-8")
        result = manager.import_definition("agent", bad_file)
        assert result["imported"] is False


# ═══════════════════════════════════════════
# Template Validation Tests
# ═══════════════════════════════════════════

class TestTemplateIntegrity:
    """驗證所有內建模板的格式正確性"""

    @pytest.mark.parametrize("kind", KINDS)
    def test_all_templates_have_valid_yaml(self, kind: str) -> None:
        """所有模板的 YAML frontmatter 都應可解析"""
        templates = ALL_TEMPLATES[kind]
        for key, tmpl in templates.items():
            content = tmpl["content"].format(
                name=f"test_{key}",
                display_name=f"Test {key}",
                description=f"Test description for {key}",
            )
            # Extract YAML
            import re
            match = re.match(r"^---\s*\n(.*?)\n---", content, re.DOTALL)
            assert match is not None, f"模板 {kind}/{key} 缺少 YAML frontmatter"
            frontmatter = yaml.safe_load(match.group(1))
            assert frontmatter is not None, f"模板 {kind}/{key} YAML 解析失敗"
            assert frontmatter.get("kind") == kind, f"模板 {kind}/{key} kind 不匹配"
            assert frontmatter.get("name"), f"模板 {kind}/{key} 缺少 name"

    def test_agent_template_count(self) -> None:
        """Agent 模板至少 6 個"""
        assert len(AGENT_TEMPLATES) >= 6

    def test_policy_template_count(self) -> None:
        """Policy 模板至少 3 個"""
        assert len(POLICY_TEMPLATES) >= 3

    def test_workflow_template_count(self) -> None:
        """Workflow 模板至少 3 個"""
        assert len(WORKFLOW_TEMPLATES) >= 3

    def test_total_template_count(self) -> None:
        """總模板數 >= 12"""
        total = sum(len(t) for t in ALL_TEMPLATES.values())
        assert total >= 12


# ═══════════════════════════════════════════
# AuditLog Tests
# ═══════════════════════════════════════════

class TestAuditLog:
    """測試審計日誌"""

    def test_record_and_retrieve(self, audit_log: AuditLog) -> None:
        """應記錄並取回操作"""
        audit_log.record("save", "agent", "test_agent", "手動儲存")
        entries = audit_log.get_recent()
        assert len(entries) == 1
        assert entries[0]["action"] == "save"
        assert entries[0]["name"] == "test_agent"

    def test_multiple_records(self, audit_log: AuditLog) -> None:
        """應保持記錄順序"""
        audit_log.record("create", "agent", "a1")
        audit_log.record("save", "policy", "p1")
        audit_log.record("delete", "workflow", "w1")
        entries = audit_log.get_recent()
        assert len(entries) == 3
        assert entries[0]["action"] == "create"
        assert entries[2]["action"] == "delete"

    def test_recent_limit(self, audit_log: AuditLog) -> None:
        """limit 應限制回傳筆數"""
        for i in range(20):
            audit_log.record("save", "agent", f"agent_{i}")
        entries = audit_log.get_recent(limit=5)
        assert len(entries) == 5
        # 最後 5 筆
        assert entries[0]["name"] == "agent_15"

    def test_empty_log(self, audit_log: AuditLog) -> None:
        """空日誌應回傳空列表"""
        entries = audit_log.get_recent()
        assert entries == []

    def test_timestamp_format(self, audit_log: AuditLog) -> None:
        """timestamp 應為 ISO 格式"""
        audit_log.record("test", "agent", "x")
        entry = audit_log.get_recent()[0]
        assert "T" in entry["timestamp"]  # ISO format has T separator


# ═══════════════════════════════════════════
# Validation Tests
# ═══════════════════════════════════════════

class TestValidation:
    """測試內容驗證"""

    def test_valid_agent(self, manager: DefinitionManager, sample_agent_md: str) -> None:
        """有效 Agent 應通過驗證"""
        result = manager._validate_content(sample_agent_md, "agent")
        assert result["valid"] is True

    def test_missing_frontmatter(self, manager: DefinitionManager) -> None:
        """缺少 frontmatter 應失敗"""
        result = manager._validate_content("just body text", "agent")
        assert result["valid"] is False

    def test_empty_frontmatter(self, manager: DefinitionManager) -> None:
        """空 frontmatter 應失敗"""
        result = manager._validate_content("---\n---\nbody", "agent")
        assert result["valid"] is False

    def test_kind_mismatch(self, manager: DefinitionManager) -> None:
        """kind 不匹配應失敗"""
        content = "---\nkind: policy\nname: test\n---\n"
        result = manager._validate_content(content, "agent")
        assert result["valid"] is False

    def test_missing_name(self, manager: DefinitionManager) -> None:
        """缺少 name 應失敗"""
        content = "---\nkind: agent\n---\n"
        result = manager._validate_content(content, "agent")
        assert result["valid"] is False


# ═══════════════════════════════════════════
# Constants & Structure Tests
# ═══════════════════════════════════════════

class TestConstants:
    """測試常數定義"""

    def test_kinds(self) -> None:
        """KINDS 應包含三種類型"""
        assert set(KINDS) == {"agent", "policy", "workflow"}

    def test_kind_dir_map(self) -> None:
        """KIND_DIR_MAP 應對應正確目錄"""
        assert KIND_DIR_MAP["agent"] == "agents"
        assert KIND_DIR_MAP["policy"] == "policies"
        assert KIND_DIR_MAP["workflow"] == "workflows"

    def test_all_templates_keys(self) -> None:
        """ALL_TEMPLATES 應覆蓋所有 kinds"""
        for kind in KINDS:
            assert kind in ALL_TEMPLATES
            assert "blank" in ALL_TEMPLATES[kind], f"{kind} 缺少 blank 模板"
