"""
Tests for src/runtime/parser.py — MarkdownBehaviorParser
========================================================
驗證 .md 解析引擎的正確性。
"""

import json
import tempfile
from pathlib import Path

import pytest

from src.runtime.models import (
    AgentDefinition,
    DefinitionKind,
    PolicyDefinition,
    WorkflowDefinition,
    RuntimeManifest,
)
from src.runtime.parser import MarkdownBehaviorParser, ParseError, ValidationError


# ═══════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════

SAMPLE_AGENT_MD = """---
kind: agent
name: test_agent
display_name: 測試 Agent
description: A test agent for unit testing
version: "4.0"
tags: [test, unit]

triggers:
  keywords: [test, 測試]
  regex:
    - "(?i)test.*agent"
  intent: ["testing"]

decision_rules:
  priority: 50
  conditions:
    - "this is a test"
  conflicts_with: []
  fallback_to: null

governance:
  invariants:
    - "must test everything"
  checklist:
    - "did I test?"
  risk_level: low
  requires_approval: false

capabilities:
  tools_allowed:
    - search_tool
  tools_denied:
    - browser_tool
  max_iterations: 5

output:
  format: markdown
  language: zh-TW
---
# Test Agent

This is the body of the test agent.
"""

SAMPLE_POLICY_MD = """---
kind: policy
name: test_policy
display_name: 測試策略
description: A test policy
version: "4.0"
scope: global
enforcement: coaching
tags: [test]

rules:
  - id: rule-1
    description: Test rule
    pattern: "test"
    condition: "always"
    severity: warning
    coaching:
      reason: "Because test"
      standard: "Test standard"
      suggestion: "Do the test"
---
# Test Policy

Body of the test policy.
"""

SAMPLE_WORKFLOW_MD = """---
kind: workflow
name: test_workflow
display_name: 測試流程
description: A test workflow
version: "4.0"
tags: [test]

steps:
  - id: step-1
    name: "Step One"
    description: First step
    actions:
      - "Do something"
    tools: [search_tool]
    gate: "Step 1 passed"

flow:
  on_gate_fail: "retry"
  max_retries: 2
  timeout_minutes: 10
---
# Test Workflow

Body of the test workflow.
"""


@pytest.fixture
def tmp_runtime(tmp_path):
    """建立臨時 runtime/ 目錄結構"""
    agents_dir = tmp_path / "agents"
    policies_dir = tmp_path / "policies"
    workflows_dir = tmp_path / "workflows"
    agents_dir.mkdir()
    policies_dir.mkdir()
    workflows_dir.mkdir()

    (agents_dir / "test_agent.md").write_text(SAMPLE_AGENT_MD, encoding="utf-8")
    (policies_dir / "test_policy.md").write_text(SAMPLE_POLICY_MD, encoding="utf-8")
    (workflows_dir / "test_workflow.md").write_text(SAMPLE_WORKFLOW_MD, encoding="utf-8")

    return tmp_path


@pytest.fixture
def parser(tmp_runtime):
    return MarkdownBehaviorParser(runtime_dir=tmp_runtime)


# ═══════════════════════════════════════════
# Test: parse_file
# ═══════════════════════════════════════════

class TestParseFile:

    def test_parse_agent(self, parser, tmp_runtime):
        agent = parser.parse_file(tmp_runtime / "agents" / "test_agent.md")
        assert isinstance(agent, AgentDefinition)
        assert agent.name == "test_agent"
        assert agent.display_name == "測試 Agent"
        assert agent.kind == DefinitionKind.agent
        assert agent.version == "4.0"
        assert "test" in agent.tags
        assert agent.triggers.keywords == ["test", "測試"]
        assert agent.decision_rules.priority == 50
        assert agent.governance.invariants == ["must test everything"]
        assert agent.capabilities.tools_allowed == ["search_tool"]
        assert agent.capabilities.tools_denied == ["browser_tool"]
        assert agent.body.startswith("# Test Agent")
        assert agent.content_hash  # Non-empty hash
        assert agent.loaded_at is not None

    def test_parse_policy(self, parser, tmp_runtime):
        policy = parser.parse_file(tmp_runtime / "policies" / "test_policy.md")
        assert isinstance(policy, PolicyDefinition)
        assert policy.name == "test_policy"
        assert policy.scope == "global"
        assert len(policy.rules) == 1
        assert policy.rules[0].id == "rule-1"
        assert policy.rules[0].coaching is not None
        assert policy.rules[0].coaching.reason == "Because test"

    def test_parse_workflow(self, parser, tmp_runtime):
        wf = parser.parse_file(tmp_runtime / "workflows" / "test_workflow.md")
        assert isinstance(wf, WorkflowDefinition)
        assert wf.name == "test_workflow"
        assert len(wf.steps) == 1
        assert wf.steps[0].id == "step-1"
        assert wf.flow.max_retries == 2

    def test_file_not_found(self, parser):
        with pytest.raises(ParseError, match="File not found"):
            parser.parse_file("/nonexistent/file.md")

    def test_not_md_file(self, parser, tmp_runtime):
        txt_file = tmp_runtime / "test.txt"
        txt_file.write_text("hello")
        with pytest.raises(ParseError, match="Not a .md file"):
            parser.parse_file(txt_file)

    def test_no_frontmatter(self, parser, tmp_runtime):
        bad_file = tmp_runtime / "agents" / "bad.md"
        bad_file.write_text("# No frontmatter here\n\nJust body.", encoding="utf-8")
        with pytest.raises(ParseError, match="No YAML frontmatter"):
            parser.parse_file(bad_file)

    def test_invalid_yaml(self, parser, tmp_runtime):
        bad_file = tmp_runtime / "agents" / "bad_yaml.md"
        bad_file.write_text("---\n[invalid: yaml: :\n---\nBody", encoding="utf-8")
        with pytest.raises(ParseError, match="Invalid YAML"):
            parser.parse_file(bad_file)


# ═══════════════════════════════════════════
# Test: parse_content
# ═══════════════════════════════════════════

class TestParseContent:

    def test_parse_agent_content(self, parser):
        agent = parser.parse_content(SAMPLE_AGENT_MD)
        assert isinstance(agent, AgentDefinition)
        assert agent.name == "test_agent"

    def test_kind_hint(self, parser):
        """When kind is missing from frontmatter, kind_hint should be used"""
        content = """---
name: no_kind_agent
display_name: No Kind
description: Missing kind field
version: "4.0"
tags: []
triggers:
  keywords: []
governance:
  invariants: []
  checklist: []
capabilities:
  tools_allowed: []
output:
  format: markdown
---
Body here.
"""
        agent = parser.parse_content(content, kind_hint="agent")
        assert isinstance(agent, AgentDefinition)
        assert agent.name == "no_kind_agent"

    def test_missing_kind_no_hint(self, parser):
        content = """---
name: orphan
---
Body
"""
        with pytest.raises(ParseError, match="Missing 'kind'"):
            parser.parse_content(content)


# ═══════════════════════════════════════════
# Test: scan_all
# ═══════════════════════════════════════════

class TestScanAll:

    def test_scan_all(self, parser):
        manifest = parser.scan_all()
        assert isinstance(manifest, RuntimeManifest)
        assert len(manifest.agents) == 1
        assert len(manifest.policies) == 1
        assert len(manifest.workflows) == 1
        assert manifest.total_definitions == 3

    def test_scan_skips_underscore_files(self, parser, tmp_runtime):
        """Files starting with _ should be skipped"""
        (tmp_runtime / "agents" / "_draft.md").write_text(SAMPLE_AGENT_MD)
        manifest = parser.scan_all()
        assert "_draft" not in manifest.agents

    def test_scan_skips_invalid_files(self, parser, tmp_runtime):
        """Invalid .md files should be skipped with a warning"""
        (tmp_runtime / "agents" / "broken.md").write_text("no frontmatter", encoding="utf-8")
        manifest = parser.scan_all()
        assert "broken" not in manifest.agents
        assert len(manifest.agents) == 1  # Only the valid one

    def test_manifest_summary(self, parser):
        manifest = parser.scan_all()
        summary = manifest.to_summary()
        assert summary["counts"]["agents"] == 1
        assert summary["counts"]["total"] == 3

    def test_get_definition(self, parser):
        manifest = parser.scan_all()
        agent = manifest.get_definition("agent", "test_agent")
        assert agent is not None
        assert agent.name == "test_agent"

        missing = manifest.get_definition("agent", "nonexistent")
        assert missing is None


# ═══════════════════════════════════════════
# Test: validate_file
# ═══════════════════════════════════════════

class TestValidateFile:

    def test_valid_agent(self, parser, tmp_runtime):
        result = parser.validate_file(tmp_runtime / "agents" / "test_agent.md")
        assert result["valid"] is True
        assert result["errors"] == []

    def test_invalid_file(self, parser, tmp_runtime):
        bad = tmp_runtime / "agents" / "bad.md"
        bad.write_text("no frontmatter", encoding="utf-8")
        result = parser.validate_file(bad)
        assert result["valid"] is False
        assert len(result["errors"]) > 0

    def test_agent_without_triggers_warns(self, parser, tmp_runtime):
        content = """---
kind: agent
name: empty_triggers
display_name: Empty
description: No triggers
version: "4.0"
triggers:
  keywords: []
  regex: []
governance:
  invariants: []
  checklist: []
capabilities:
  tools_allowed: []
output:
  format: markdown
---
Body
"""
        no_trigger = tmp_runtime / "agents" / "empty_triggers.md"
        no_trigger.write_text(content, encoding="utf-8")
        result = parser.validate_file(no_trigger)
        assert result["valid"] is True
        assert any("triggers" in w.lower() for w in result["warnings"])


# ═══════════════════════════════════════════
# Test: generate_manifest_json
# ═══════════════════════════════════════════

class TestGenerateManifest:

    def test_generate_json(self, parser, tmp_runtime):
        json_str = parser.generate_manifest_json()
        data = json.loads(json_str)
        assert data["version"] == "4.0"
        assert len(data["agents"]) == 1
        assert data["agents"][0]["name"] == "test_agent"

    def test_write_to_file(self, parser, tmp_runtime):
        output = tmp_runtime / "manifest.json"
        parser.generate_manifest_json(output_path=output)
        assert output.exists()
        data = json.loads(output.read_text())
        assert len(data["agents"]) == 1


# ═══════════════════════════════════════════
# Test: Real runtime/ directory
# ═══════════════════════════════════════════

class TestRealRuntime:
    """Test against the actual runtime/ directory in the project"""

    @pytest.fixture
    def real_parser(self):
        runtime_dir = Path(__file__).parent.parent / "runtime"
        if not runtime_dir.exists():
            pytest.skip("runtime/ directory not found")
        return MarkdownBehaviorParser(runtime_dir=runtime_dir)

    def test_parse_all_real_agents(self, real_parser):
        manifest = real_parser.scan_all()
        assert len(manifest.agents) >= 6, f"Expected ≥6 agents, got {len(manifest.agents)}"
        expected_names = {"architect", "debugging", "feature_dev", "git_ops", "optimization", "security_auditor"}
        assert expected_names.issubset(set(manifest.agents.keys()))

    def test_parse_all_real_policies(self, real_parser):
        manifest = real_parser.scan_all()
        assert len(manifest.policies) >= 3

    def test_parse_all_real_workflows(self, real_parser):
        manifest = real_parser.scan_all()
        assert len(manifest.workflows) >= 2

    def test_all_agents_have_triggers(self, real_parser):
        manifest = real_parser.scan_all()
        for name, agent in manifest.agents.items():
            assert agent.triggers.keywords, f"Agent {name} has no trigger keywords"

    def test_all_agents_have_governance(self, real_parser):
        manifest = real_parser.scan_all()
        for name, agent in manifest.agents.items():
            assert agent.governance.invariants, f"Agent {name} has no invariants"
            assert agent.governance.checklist, f"Agent {name} has no checklist"

    def test_validate_all_real_files(self, real_parser):
        manifest = real_parser.scan_all()
        for agent in manifest.agents.values():
            result = real_parser.validate_file(agent.source_path)
            assert result["valid"], f"Agent {agent.name} failed validation: {result['errors']}"
