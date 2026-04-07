"""
PolicyManager v4.0 單元測試
==========================
Phase 2 T2.5.2 — 測試 .md 驅動的教練式治理引擎。
"""

from __future__ import annotations

import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock

from src.policy.models import (
    PolicyAction,
    CoachingMode,
    CoachingResponse,
    MergedCoachingResponse,
)
from src.policy.manager import PolicyManager, reset_policy_manager, _sanitize_params
from src.runtime.models import (
    PolicyDefinition,
    PolicyEnforcement,
    PolicyRule as MdPolicyRule,
    CoachingDetail,
)


# ═══════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════

@pytest.fixture
def sample_policy_def():
    """建立一個範例 PolicyDefinition（模擬從 .md 載入）"""
    return PolicyDefinition(
        name="test-sql-safety",
        display_name="SQL 安全策略",
        scope="database",
        enforcement=PolicyEnforcement.coaching,
        rules=[
            MdPolicyRule(
                id="require-where-clause",
                description="UPDATE/DELETE 必須包含 WHERE",
                pattern="sql_query",
                condition="query is UPDATE or DELETE without WHERE clause",
                severity="critical",
                coaching=CoachingDetail(
                    reason="無 WHERE 子句會影響整個表",
                    standard="SQL Safety: 所有修改操作必須指定影響範圍",
                    suggestion="添加 WHERE 子句",
                    example="DELETE FROM users WHERE status = 'inactive'",
                ),
            ),
            MdPolicyRule(
                id="no-raw-sql",
                description="禁止 SQL 字串拼接",
                pattern="sql_construction",
                condition="SQL contains f-string",
                severity="critical",
                coaching=CoachingDetail(
                    reason="字串拼接是 SQL Injection 首要攻擊向量",
                    standard="Parameterized Query",
                    suggestion="使用參數化查詢",
                ),
            ),
        ],
    )


@pytest.fixture
def deny_policy_def():
    """建立一個 deny 模式的 PolicyDefinition"""
    return PolicyDefinition(
        name="test-security",
        display_name="安全策略",
        scope="security",
        enforcement=PolicyEnforcement.deny,
        rules=[
            MdPolicyRule(
                id="deny-dangerous-commands",
                description="阻擋危險指令",
                pattern="command_execution",
                condition="command matches rm -rf, DROP TABLE",
                severity="critical",
                coaching=CoachingDetail(
                    reason="不可逆的破壞性操作",
                    standard="Deny by Default",
                    suggestion="使用安全替代方案",
                ),
            ),
        ],
    )


@pytest.fixture
def manager_with_policies(sample_policy_def, deny_policy_def):
    """建立已載入測試規則的 PolicyManager"""
    manager = PolicyManager.__new__(PolicyManager)
    manager._policies = {
        "test-sql-safety": sample_policy_def,
        "test-security": deny_policy_def,
    }
    manager._coaching_mode = CoachingMode.COACHING
    manager._audit_log = []
    manager._max_audit_entries = 500
    manager._on_change_callbacks = []
    return manager


# ═══════════════════════════════════════════
# PolicyManager 載入
# ═══════════════════════════════════════════

class TestPolicyManagerLoading:
    """測試 PolicyManager 載入行為"""

    def test_load_from_runtime(self):
        """測試從 runtime/ 載入（需要實際檔案存在）"""
        manager = PolicyManager()
        # 如果 runtime/policies/ 存在，應該載入成功
        assert isinstance(manager.loaded_policies, dict)

    def test_reload(self):
        """測試手動重載"""
        manager = PolicyManager()
        count = manager.reload()
        assert isinstance(count, int)
        assert count >= 0


# ═══════════════════════════════════════════
# evaluate()
# ═══════════════════════════════════════════

class TestEvaluate:
    """測試核心評估邏輯"""

    def test_no_match_returns_allow(self, manager_with_policies):
        """無匹配規則時預設 ALLOW"""
        result = manager_with_policies.evaluate("unknown_tool", {"x": "y"})
        assert result.action == PolicyAction.ALLOW
        assert result.overall_score == 1.0
        assert result.total_rules_triggered == 0

    def test_sql_query_match(self, manager_with_policies):
        """SQL 查詢匹配 coaching 規則"""
        result = manager_with_policies.evaluate(
            "database_tool",
            {"query": "DELETE FROM users"},
            action_name="sql_query",
        )
        assert result.total_rules_triggered >= 1
        # coaching 模式下，匹配 → deny（帶建議）
        assert result.action == PolicyAction.DENY
        # 應包含 CoachingResponse
        assert len(result.responses) >= 1
        response = result.responses[0]
        assert response.rule_id in ["require-where-clause", "no-raw-sql"]
        assert response.reason != ""
        assert len(response.suggestions) >= 1

    def test_deny_enforcement(self, manager_with_policies):
        """deny 模式下的硬阻擋"""
        result = manager_with_policies.evaluate(
            "command_execution",
            {"command": "rm -rf /"},
        )
        assert result.action == PolicyAction.DENY
        assert result.total_rules_triggered >= 1

    def test_multiple_rules_merge(self, manager_with_policies):
        """多規則命中時正確合併"""
        # 觸發 sql_query 相關的規則
        result = manager_with_policies.evaluate(
            "sql_query",
            {"query": "sql_construction test f-string"},
        )
        # 可能匹配多條規則
        assert isinstance(result, MergedCoachingResponse)
        assert result.total_rules_checked > 0

    def test_coaching_response_has_suggestions(self, manager_with_policies):
        """coaching 回應包含完整建議"""
        result = manager_with_policies.evaluate(
            "database_tool",
            {"query": "DELETE FROM users"},
            action_name="sql_query",
        )
        if result.responses:
            r = result.responses[0]
            assert r.suggestions, "應包含修正建議"
            assert r.standard, "應包含合規標準"
            assert r.reasoning_chain, "應包含推理鏈"


# ═══════════════════════════════════════════
# Coaching Mode
# ═══════════════════════════════════════════

class TestCoachingModes:
    """測試三種治理模式"""

    def test_coaching_mode_default(self, manager_with_policies):
        assert manager_with_policies.coaching_mode == CoachingMode.COACHING

    def test_strict_mode_no_suggestions(self, manager_with_policies):
        """strict 模式下 deny 不給建議"""
        manager_with_policies.coaching_mode = CoachingMode.STRICT
        result = manager_with_policies.evaluate(
            "database_tool",
            {"query": "DELETE FROM users"},
            action_name="sql_query",
        )
        if result.responses:
            for r in result.responses:
                if r.is_denied:
                    assert r.suggestions == [], "strict 模式不應包含建議"

    def test_permissive_mode_always_allow(self, manager_with_policies):
        """permissive 模式全部 allow"""
        manager_with_policies.coaching_mode = CoachingMode.PERMISSIVE
        result = manager_with_policies.evaluate(
            "command_execution",
            {"command": "rm -rf /"},
        )
        assert result.action == PolicyAction.ALLOW
        assert result.overall_score == 1.0

    def test_mode_switch(self, manager_with_policies):
        """模式切換"""
        manager_with_policies.coaching_mode = CoachingMode.STRICT
        assert manager_with_policies.coaching_mode == CoachingMode.STRICT
        manager_with_policies.coaching_mode = CoachingMode.COACHING
        assert manager_with_policies.coaching_mode == CoachingMode.COACHING


# ═══════════════════════════════════════════
# check() 預檢
# ═══════════════════════════════════════════

class TestCheck:
    """測試預檢 API"""

    def test_check_allowed(self, manager_with_policies):
        response = manager_with_policies.check("safe_tool")
        assert response.is_allowed
        assert response.score == 1.0

    def test_check_denied(self, manager_with_policies):
        response = manager_with_policies.check(
            "command_execution",
            params={"command": "rm -rf /"},
        )
        assert response.is_denied
        assert response.score < 1.0

    def test_check_returns_single_response(self, manager_with_policies):
        """check() 回傳單一 CoachingResponse（非 Merged）"""
        response = manager_with_policies.check("safe_tool")
        assert isinstance(response, CoachingResponse)


# ═══════════════════════════════════════════
# explain_rule()
# ═══════════════════════════════════════════

class TestExplainRule:
    """測試規則解釋"""

    def test_explain_existing_rule(self, manager_with_policies):
        detail = manager_with_policies.explain_rule("require-where-clause")
        assert detail is not None
        assert detail["rule_id"] == "require-where-clause"
        assert detail["policy_name"] == "test-sql-safety"
        assert detail["coaching"]["reason"] != ""

    def test_explain_nonexistent_rule(self, manager_with_policies):
        detail = manager_with_policies.explain_rule("nonexistent")
        assert detail is None


# ═══════════════════════════════════════════
# score()
# ═══════════════════════════════════════════

class TestScore:
    """測試合規評分"""

    def test_score_safe_operation(self, manager_with_policies):
        s = manager_with_policies.score("safe_tool")
        assert s == 1.0

    def test_score_risky_operation(self, manager_with_policies):
        s = manager_with_policies.score(
            "command_execution",
            {"command": "rm -rf /"},
        )
        assert s < 1.0


# ═══════════════════════════════════════════
# 審計
# ═══════════════════════════════════════════

class TestAudit:
    """測試審計功能"""

    def test_audit_recorded_after_evaluate(self, manager_with_policies):
        """evaluate 後應記錄審計"""
        initial = manager_with_policies.audit_count
        manager_with_policies.evaluate("some_tool", {"x": 1})
        assert manager_with_policies.audit_count == initial + 1

    def test_audit_log_query(self, manager_with_policies):
        """查詢審計記錄"""
        manager_with_policies.evaluate("tool_a", {})
        manager_with_policies.evaluate("tool_b", {})
        records = manager_with_policies.get_audit_log(limit=10)
        assert len(records) >= 2

    def test_audit_log_filter(self, manager_with_policies):
        """篩選審計記錄"""
        manager_with_policies.evaluate("tool_a", {})
        manager_with_policies.evaluate("tool_b", {})
        records = manager_with_policies.get_audit_log(tool_filter="tool_a")
        assert all("tool_a" in r["tool_name"] for r in records)

    def test_audit_clear(self, manager_with_policies):
        """清除審計記錄"""
        manager_with_policies.evaluate("tool_a", {})
        assert manager_with_policies.audit_count > 0
        manager_with_policies.clear_audit_log()
        assert manager_with_policies.audit_count == 0

    def test_audit_max_entries(self, manager_with_policies):
        """審計記錄超過上限時自動裁剪"""
        manager_with_policies._max_audit_entries = 5
        for i in range(10):
            manager_with_policies.evaluate(f"tool_{i}", {})
        assert manager_with_policies.audit_count <= 5


# ═══════════════════════════════════════════
# 熱重載
# ═══════════════════════════════════════════

class TestHotReload:
    """測試規則熱重載"""

    def test_on_runtime_change_updates_policies(self, manager_with_policies):
        """RuntimeWatcher 變更 callback 應更新規則"""
        new_policy = PolicyDefinition(
            name="new-policy",
            scope="global",
            enforcement=PolicyEnforcement.coaching,
            rules=[],
        )
        # 模擬新的 manifest
        mock_manifest = MagicMock()
        mock_manifest.policies = {"new-policy": new_policy}

        # 模擬 policy 路徑變更事件
        mock_event = MagicMock()
        mock_event.path = "runtime/policies/new-policy.md"
        mock_event.kind = "policy"

        manager_with_policies.on_runtime_change([mock_event], mock_manifest)
        assert "new-policy" in manager_with_policies.loaded_policies


# ═══════════════════════════════════════════
# 工具函式
# ═══════════════════════════════════════════

class TestHelpers:
    """測試輔助函式"""

    def test_sanitize_params(self):
        params = {
            "query": "SELECT 1",
            "password": "secret123",
            "api_key": "sk-xxx",
            "normal": "value",
        }
        sanitized = _sanitize_params(params)
        assert sanitized["query"] == "SELECT 1"
        assert sanitized["password"] == "[REDACTED]"
        assert sanitized["api_key"] == "[REDACTED]"
        assert sanitized["normal"] == "value"

    def test_reset_policy_manager(self):
        """測試單例重置"""
        from src.policy.manager import get_policy_manager, reset_policy_manager
        m1 = get_policy_manager()
        reset_policy_manager()
        m2 = get_policy_manager()
        # 重置後應是不同實例
        assert m1 is not m2
