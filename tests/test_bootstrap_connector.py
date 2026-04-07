"""
Tests for Bootstrap & Connector (Phase 6)
==========================================
測試 RuntimeInitializer (bootstrap.py) 和 ConnectionConfigGenerator (connector.py)。

涵蓋：
- RuntimeInitializer.boot() 全流程
- 首次啟動自動建立 runtime/ 預設定義
- 健康檢查
- BootReport 結構
- Claude Desktop 設定產生
- VS Code 設定產生
- 連接資訊
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict
from unittest import mock

import pytest

from src.bootstrap import (
    BootReport,
    DEFAULT_DEFINITIONS,
    HealthCheckResult,
    REQUIRED_DIRS,
    RuntimeInitializer,
)
from src.connector import (
    ConnectionConfigGenerator,
    generate_claude_desktop_config,
    generate_claude_desktop_entry,
    generate_vscode_config,
    generate_vscode_mcp_entry,
    get_connection_info,
)


# ═══════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════

@pytest.fixture
def tmp_app_root(tmp_path: Path) -> Path:
    """建立臨時 app root"""
    return tmp_path


@pytest.fixture
def initializer(tmp_app_root: Path) -> RuntimeInitializer:
    """建立 RuntimeInitializer"""
    return RuntimeInitializer(app_root=tmp_app_root)


# ═══════════════════════════════════════════
# BootReport Tests
# ═══════════════════════════════════════════

class TestBootReport:
    """測試 BootReport 結構"""

    def test_empty_report(self) -> None:
        """空報告應為 healthy"""
        report = BootReport()
        report.finalize()
        assert report.healthy is True
        assert report.total_checks == 0
        assert report.passed_checks == 0

    def test_all_passed(self) -> None:
        """全部通過的報告"""
        report = BootReport()
        report.checks.append(HealthCheckResult("test1", True, "ok"))
        report.checks.append(HealthCheckResult("test2", True, "ok"))
        report.finalize()
        assert report.healthy is True
        assert report.passed_checks == 2

    def test_critical_failure(self) -> None:
        """關鍵檢查失敗應為 unhealthy"""
        report = BootReport()
        report.checks.append(HealthCheckResult("good", True, "ok"))
        report.checks.append(HealthCheckResult("bad", False, "fail", critical=True))
        report.finalize()
        assert report.healthy is False

    def test_non_critical_failure(self) -> None:
        """非關鍵檢查失敗不影響 healthy"""
        report = BootReport()
        report.checks.append(HealthCheckResult("good", True, "ok"))
        report.checks.append(HealthCheckResult("optional", False, "missing", critical=False))
        report.finalize()
        assert report.healthy is True

    def test_to_dict(self) -> None:
        """to_dict 應回傳正確結構"""
        report = BootReport()
        report.checks.append(HealthCheckResult("test", True, "ok"))
        report.actions.append("did something")
        report.warnings.append("a warning")
        report.finalize()
        d = report.to_dict()
        assert "healthy" in d
        assert "boot_time_ms" in d
        assert "checks" in d
        assert "actions_taken" in d
        assert d["actions_taken"] == ["did something"]

    def test_to_summary(self) -> None:
        """to_summary 應包含關鍵資訊"""
        report = BootReport()
        report.checks.append(HealthCheckResult("test", True, "ok"))
        report.finalize()
        summary = report.to_summary()
        assert "HEALTHY" in summary
        assert "1/1" in summary


# ═══════════════════════════════════════════
# RuntimeInitializer.boot() Tests
# ═══════════════════════════════════════════

class TestBoot:
    """測試完整 boot() 流程"""

    def test_boot_fresh_environment(self, initializer: RuntimeInitializer) -> None:
        """全新環境的 boot() 應成功"""
        report = initializer.boot()
        assert report.healthy is True
        assert report.boot_time_ms > 0

    def test_boot_creates_directories(self, initializer: RuntimeInitializer, tmp_app_root: Path) -> None:
        """boot() 應建立所有必要目錄"""
        initializer.boot()
        for rel_path in REQUIRED_DIRS:
            assert (tmp_app_root / rel_path).exists(), f"目錄未建立: {rel_path}"

    def test_boot_creates_default_definitions(self, initializer: RuntimeInitializer, tmp_app_root: Path) -> None:
        """boot() 應建立預設 .md 定義"""
        initializer.boot()
        for rel_path in DEFAULT_DEFINITIONS:
            full_path = tmp_app_root / "runtime" / rel_path
            assert full_path.exists(), f"預設定義未建立: {rel_path}"
            content = full_path.read_text(encoding="utf-8")
            assert "---" in content  # Has frontmatter

    def test_boot_idempotent(self, initializer: RuntimeInitializer) -> None:
        """多次 boot() 應保持冪等"""
        report1 = initializer.boot()
        report2 = initializer.boot()
        assert report1.healthy is True
        assert report2.healthy is True
        # Second boot should have fewer actions
        assert len(report2.actions) <= len(report1.actions)

    def test_boot_preserves_existing_files(self, initializer: RuntimeInitializer, tmp_app_root: Path) -> None:
        """boot() 不應覆蓋已有的定義"""
        # Pre-create a custom agent
        runtime_dir = tmp_app_root / "runtime" / "agents"
        runtime_dir.mkdir(parents=True, exist_ok=True)
        custom = runtime_dir / "feature_dev.md"
        custom.write_text("---\nkind: agent\nname: feature_dev\n---\ncustom body\n", encoding="utf-8")

        initializer.boot()

        # Should NOT be overwritten
        content = custom.read_text(encoding="utf-8")
        assert "custom body" in content

    def test_boot_time_under_5_seconds(self, initializer: RuntimeInitializer) -> None:
        """boot() 應在 5 秒內完成"""
        report = initializer.boot()
        assert report.boot_time_ms < 5000, f"啟動耗時 {report.boot_time_ms}ms，超過 5 秒"

    def test_boot_report_has_all_check_types(self, initializer: RuntimeInitializer) -> None:
        """boot report 應涵蓋所有檢查類型"""
        report = initializer.boot()
        check_names = [c.name for c in report.checks]
        assert "目錄結構" in check_names
        assert "Runtime 定義" in check_names
        assert "Python 版本" in check_names
        assert "核心依賴" in check_names
        assert "Runtime 結構完整性" in check_names
        assert "Parser 載入" in check_names


class TestHealthCheck:
    """測試健康檢查"""

    def test_health_check_only(self, initializer: RuntimeInitializer) -> None:
        """health_check() 不應建立目錄"""
        initializer.boot()  # First boot to create dirs
        report = initializer.health_check()
        assert report.healthy is True
        assert len(report.actions) == 0  # No actions in health_check

    def test_python_version_check(self, initializer: RuntimeInitializer) -> None:
        """Python 版本檢查"""
        report = initializer.boot()
        python_check = next(c for c in report.checks if c.name == "Python 版本")
        assert python_check.passed is True


# ═══════════════════════════════════════════
# Connector: Claude Desktop Config Tests
# ═══════════════════════════════════════════

class TestClaudeDesktopConfig:
    """測試 Claude Desktop 設定產生"""

    def test_generate_entry(self) -> None:
        """entry 應包含 command 和 args"""
        entry = generate_claude_desktop_entry()
        assert "command" in entry
        assert "args" in entry
        assert "--stdio" in entry["args"]

    def test_generate_config(self, tmp_path: Path) -> None:
        """應產生有效的 JSON 設定"""
        output = tmp_path / "claude_desktop_config.json"
        config = generate_claude_desktop_config(output_path=output)
        assert "mcpServers" in config
        assert "agent-runtime-mcp" in config["mcpServers"]
        assert output.exists()

        # Verify JSON validity
        loaded = json.loads(output.read_text())
        assert loaded == config

    def test_merge_existing_config(self, tmp_path: Path) -> None:
        """應合併（不覆蓋）已有的 Server 設定"""
        output = tmp_path / "config.json"
        existing = {"mcpServers": {"other-server": {"command": "node", "args": ["index.js"]}}}
        output.write_text(json.dumps(existing))

        config = generate_claude_desktop_config(output_path=output)
        assert "other-server" in config["mcpServers"]
        assert "agent-runtime-mcp" in config["mcpServers"]

    def test_env_variables(self) -> None:
        """entry 應包含環境變數"""
        entry = generate_claude_desktop_entry()
        assert "env" in entry
        assert entry["env"]["MCP_SERVER_MODE"] == "production"


# ═══════════════════════════════════════════
# Connector: VS Code Config Tests
# ═══════════════════════════════════════════

class TestVSCodeConfig:
    """測試 VS Code 設定產生"""

    def test_generate_entry(self) -> None:
        """entry 應包含 type, command, args"""
        entry = generate_vscode_mcp_entry()
        assert entry["type"] == "stdio"
        assert "command" in entry
        assert "--stdio" in entry["args"]

    def test_generate_config(self, tmp_path: Path) -> None:
        """應產生有效的 JSON 設定"""
        output = tmp_path / "mcp.json"
        config = generate_vscode_config(output_path=output)
        assert "servers" in config
        assert "agent-runtime-mcp" in config["servers"]
        assert output.exists()

    def test_merge_existing_config(self, tmp_path: Path) -> None:
        """應合併已有設定"""
        output = tmp_path / "mcp.json"
        existing = {"servers": {"other": {"type": "stdio", "command": "node"}}}
        output.write_text(json.dumps(existing))

        config = generate_vscode_config(output_path=output)
        assert "other" in config["servers"]
        assert "agent-runtime-mcp" in config["servers"]


# ═══════════════════════════════════════════
# Connector: Connection Info Tests
# ═══════════════════════════════════════════

class TestConnectionInfo:
    """測試連接資訊"""

    def test_get_connection_info(self) -> None:
        """應回傳完整連接資訊"""
        info = get_connection_info()
        assert "server" in info
        assert info["server"]["name"] == "Agent Runtime MCP"
        assert info["server"]["runtime_version"] == "4.0"
        assert "command" in info
        assert "platform" in info
        assert "paths" in info

    def test_connection_info_has_full_command(self) -> None:
        """full command 應包含 --stdio"""
        info = get_connection_info()
        assert "--stdio" in info["command"]["full"]


# ═══════════════════════════════════════════
# ConnectionConfigGenerator Tests
# ═══════════════════════════════════════════

class TestConnectionConfigGenerator:
    """測試統一設定生成器"""

    def test_generate_claude_desktop(self, tmp_path: Path) -> None:
        """應產生 Claude Desktop 設定"""
        gen = ConnectionConfigGenerator(project_root=tmp_path)
        output = tmp_path / "claude.json"
        result = gen.generate_claude_desktop(output_path=output)
        assert "mcpServers" in result

    def test_generate_vscode(self, tmp_path: Path) -> None:
        """應產生 VS Code 設定"""
        gen = ConnectionConfigGenerator(project_root=tmp_path)
        result = gen.generate_vscode(output_path=tmp_path / "mcp.json")
        assert "servers" in result

    def test_generate_all(self, tmp_path: Path) -> None:
        """generate_all 應產生所有設定"""
        gen = ConnectionConfigGenerator(project_root=tmp_path)
        results = gen.generate_all()
        assert "claude_desktop_status" in results
        assert "vscode_status" in results
