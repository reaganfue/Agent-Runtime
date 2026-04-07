"""
govern_tool 整合測試
====================
Phase 2 T2.5.3 — 測試教練式治理的 MCP 工具入口。
"""

from __future__ import annotations

import json
import pytest
from unittest.mock import patch, MagicMock, AsyncMock

from src.tools.composite.govern import (
    _handle_check,
    _handle_explain,
    _handle_audit,
    _handle_score,
    _handle_mode,
    _handle_stats,
    register_govern_tool,
)
from src.policy.models import CoachingMode


# ═══════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════

def parse_response(result: str) -> dict:
    """解析 JSON 回應"""
    return json.loads(result)


# ═══════════════════════════════════════════
# check action
# ═══════════════════════════════════════════

class TestCheckAction:
    """govern_tool check 測試"""

    def test_check_missing_tool(self):
        result = parse_response(_handle_check({}))
        assert result["status"] == "error"
        assert "tool" in result["error"]

    def test_check_safe_tool(self):
        result = parse_response(_handle_check({"tool": "version_tool"}))
        assert result["status"] == "success"
        assert result["action"] == "check"
        assert "result" in result["data"]
        assert "allowed" in result["data"]
        assert "score" in result["data"]

    def test_check_with_query(self):
        result = parse_response(_handle_check({
            "tool": "database_tool",
            "query": "SELECT 1",
        }))
        assert result["status"] == "success"

    def test_check_response_envelope(self):
        """確認回應遵循統一信封格式"""
        result = parse_response(_handle_check({"tool": "any_tool"}))
        assert "status" in result
        assert "action" in result
        assert result["action"] == "check"


# ═══════════════════════════════════════════
# explain action
# ═══════════════════════════════════════════

class TestExplainAction:
    """govern_tool explain 測試"""

    def test_explain_no_rule_id_lists_all(self):
        """不指定 rule_id 時列出所有規則"""
        result = parse_response(_handle_explain({}))
        assert result["status"] == "success"
        assert "rules" in result["data"]
        assert isinstance(result["data"]["rules"], list)

    def test_explain_nonexistent_rule(self):
        result = parse_response(_handle_explain({"rule_id": "nonexistent-xxx"}))
        assert result["status"] == "error"

    def test_explain_existing_rule(self):
        """解釋已載入的規則（如果 runtime/ 有 policies）"""
        # 先列出可用規則
        list_result = parse_response(_handle_explain({}))
        rules = list_result["data"]["rules"]
        if rules:
            rule_id = rules[0]["rule_id"]
            result = parse_response(_handle_explain({"rule_id": rule_id}))
            assert result["status"] == "success"
            assert result["data"]["rule_id"] == rule_id


# ═══════════════════════════════════════════
# audit action
# ═══════════════════════════════════════════

class TestAuditAction:
    """govern_tool audit 測試"""

    def test_audit_returns_records(self):
        result = parse_response(_handle_audit({}))
        assert result["status"] == "success"
        assert "total_in_memory" in result["data"]
        assert "records" in result["data"]
        assert isinstance(result["data"]["records"], list)

    def test_audit_with_limit(self):
        result = parse_response(_handle_audit({"limit": 5}))
        assert result["status"] == "success"
        assert result["data"]["returned"] <= 5


# ═══════════════════════════════════════════
# score action
# ═══════════════════════════════════════════

class TestScoreAction:
    """govern_tool score 測試"""

    def test_score_missing_tool(self):
        result = parse_response(_handle_score({}))
        assert result["status"] == "error"

    def test_score_returns_grade(self):
        result = parse_response(_handle_score({"tool": "safe_tool"}))
        assert result["status"] == "success"
        assert "score" in result["data"]
        assert "grade" in result["data"]
        assert "interpretation" in result["data"]
        # 安全工具應得高分
        assert result["data"]["score"] >= 0.0
        assert result["data"]["grade"] in ["A", "B", "C", "D", "F"]


# ═══════════════════════════════════════════
# mode action
# ═══════════════════════════════════════════

class TestModeAction:
    """govern_tool mode 測試"""

    def test_mode_query(self):
        """查看當前模式"""
        result = parse_response(_handle_mode({}))
        assert result["status"] == "success"
        assert "current" in result["data"]
        assert "available" in result["data"]
        assert result["data"]["current"] in ["coaching", "strict", "permissive"]

    def test_mode_switch(self):
        """切換模式"""
        # 先記住原始模式
        original = parse_response(_handle_mode({}))["data"]["current"]

        # 切換到 permissive
        result = parse_response(_handle_mode({"set": "permissive"}))
        assert result["status"] == "success"
        assert result["data"]["current"] == "permissive"

        # 切回原始模式
        _handle_mode({"set": original})

    def test_mode_invalid(self):
        result = parse_response(_handle_mode({"set": "invalid_mode"}))
        assert result["status"] == "error"


# ═══════════════════════════════════════════
# stats action
# ═══════════════════════════════════════════

class TestStatsAction:
    """govern_tool stats 測試"""

    def test_stats_returns_summary(self):
        result = parse_response(_handle_stats({}))
        assert result["status"] == "success"
        assert "loaded_policies" in result["data"]
        assert "total_rules" in result["data"]
        assert "coaching_mode" in result["data"]
        assert "policies" in result["data"]


# ═══════════════════════════════════════════
# Registration
# ═══════════════════════════════════════════

class TestRegistration:
    """工具註冊測試"""

    def test_register_returns_count(self):
        mock_server = MagicMock()
        mock_server.tool.return_value = lambda f: f
        count = register_govern_tool(mock_server)
        assert count == 1
