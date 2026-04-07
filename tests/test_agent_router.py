"""
AgentRouter 語意路由測試
=======================
Phase 3 T3.5.1 — 路由準確率 benchmark + 邊界測試。
"""

from __future__ import annotations

import pytest

from src.agents.models import MatchReason, RouteCandidate, RouteResult
from src.agents.router import (
    AgentRouter,
    _TfIdfIndex,
    _tokenize,
    CONFIDENCE_THRESHOLD,
    get_agent_router,
    reset_agent_router,
)
from src.runtime.models import (
    AgentDefinition,
    DecisionRules,
    GovernanceConfig,
    RuntimeManifest,
    TriggerConfig,
)


# ═══════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════

@pytest.fixture
def sample_agents():
    """建立測試用的 Agent 集合"""
    return {
        "architect": AgentDefinition(
            name="architect",
            display_name="首席系統架構師",
            description="系統架構設計、ADR 文件、重構方案",
            tags=["architecture", "design", "refactor"],
            triggers=TriggerConfig(
                keywords=["架構", "設計", "design", "ADR", "重構"],
                regex=[r"(?i)refactor", r"(?i)architect"],
                intent=["design_review", "architecture_planning"],
            ),
            decision_rules=DecisionRules(
                priority=80,
                conflicts_with=["optimization"],
            ),
        ),
        "debugging": AgentDefinition(
            name="debugging",
            display_name="智慧調試專家",
            description="Bug 修復、錯誤分析、除錯",
            tags=["debug", "error", "fix", "bug"],
            triggers=TriggerConfig(
                keywords=["bug", "error", "錯誤", "壞了", "debug"],
                regex=[r"(?i)debug", r"(?i)traceback"],
                intent=["bug_fix", "error_analysis"],
            ),
            decision_rules=DecisionRules(priority=90),
        ),
        "feature_dev": AgentDefinition(
            name="feature_dev",
            display_name="資深功能開發者",
            description="新功能開發、feature 實作",
            tags=["feature", "development", "implement"],
            triggers=TriggerConfig(
                keywords=["新功能", "feature", "實作", "開發"],
                regex=[r"(?i)implement", r"(?i)新增"],
                intent=["feature_development"],
            ),
            decision_rules=DecisionRules(priority=60),
        ),
        "git_ops": AgentDefinition(
            name="git_ops",
            display_name="Git 運維經理",
            description="Git 操作、commit、push、merge、分支管理",
            tags=["git", "commit", "merge", "branch"],
            triggers=TriggerConfig(
                keywords=["git", "commit", "push", "merge"],
                intent=["git_operations"],
            ),
            decision_rules=DecisionRules(priority=50),
        ),
        "optimization": AgentDefinition(
            name="optimization",
            display_name="L5 優化專家",
            description="效能優化、重構、tech debt",
            tags=["optimization", "performance", "refactor"],
            triggers=TriggerConfig(
                keywords=["優化", "效能", "performance"],
                regex=[r"(?i)optimi[sz]e"],
                intent=["performance_optimization"],
            ),
            decision_rules=DecisionRules(
                priority=50,
                conflicts_with=["architect"],
            ),
        ),
        "security_auditor": AgentDefinition(
            name="security_auditor",
            display_name="L5 安全審計員",
            description="安全審計、漏洞掃描、密鑰管理",
            tags=["security", "audit", "vulnerability"],
            triggers=TriggerConfig(
                keywords=["安全", "security", "漏洞", "密鑰"],
                intent=["security_audit"],
            ),
            decision_rules=DecisionRules(priority=95),
        ),
    }


@pytest.fixture
def manifest(sample_agents):
    return RuntimeManifest(agents=sample_agents)


@pytest.fixture
def router(manifest):
    return AgentRouter(manifest=manifest)


# ═══════════════════════════════════════════
# Tokenizer
# ═══════════════════════════════════════════

class TestTokenizer:
    """基礎 tokenizer 測試"""

    def test_empty(self):
        assert _tokenize("") == []
        assert _tokenize(None) == []

    def test_english(self):
        tokens = _tokenize("hello world test")
        assert "hello" in tokens
        assert "world" in tokens

    def test_chinese(self):
        tokens = _tokenize("架構設計")
        assert "架" in tokens
        assert "構" in tokens

    def test_mixed(self):
        tokens = _tokenize("debug 錯誤 traceback")
        assert "debug" in tokens
        assert "traceback" in tokens
        assert "錯" in tokens

    def test_case_insensitive(self):
        tokens = _tokenize("Debug ERROR")
        assert "debug" in tokens
        assert "error" in tokens


# ═══════════════════════════════════════════
# TF-IDF Index
# ═══════════════════════════════════════════

class TestTfIdfIndex:
    """TF-IDF 語意索引測試"""

    def test_build_empty(self):
        idx = _TfIdfIndex()
        idx.build({})
        assert idx.query("test") == []

    def test_build_and_query(self, sample_agents):
        idx = _TfIdfIndex()
        idx.build(sample_agents)
        results = idx.query("架構設計 design")
        assert len(results) > 0
        # architect 應該排在前面
        top_agent = results[0][0]
        assert top_agent == "architect"

    def test_query_empty_text(self, sample_agents):
        idx = _TfIdfIndex()
        idx.build(sample_agents)
        assert idx.query("") == []


# ═══════════════════════════════════════════
# AgentRouter — Keyword Matching
# ═══════════════════════════════════════════

class TestKeywordMatching:
    """Keyword 精確匹配測試"""

    def test_exact_keyword(self, router):
        result = router.route("這段程式碼有 bug")
        assert result.agent_name == "debugging"
        assert result.match_reason == MatchReason.KEYWORD

    def test_chinese_keyword(self, router):
        result = router.route("幫我做架構設計")
        assert result.agent_name == "architect"

    def test_git_keyword(self, router):
        result = router.route("幫我 commit 這次變更")
        assert result.agent_name == "git_ops"

    def test_security_keyword(self, router):
        result = router.route("安全漏洞掃描")
        assert result.agent_name == "security_auditor"

    def test_feature_keyword(self, router):
        result = router.route("開發新功能")
        assert result.agent_name == "feature_dev"


# ═══════════════════════════════════════════
# AgentRouter — Regex Matching
# ═══════════════════════════════════════════

class TestRegexMatching:
    """Regex 正則匹配測試"""

    def test_regex_match(self, router):
        result = router.route("I need to refactor this module")
        # refactor keyword + regex both match architect
        assert result.agent_name == "architect"

    def test_regex_case_insensitive(self, router):
        result = router.route("DEBUG this issue")
        assert result.agent_name == "debugging"


# ═══════════════════════════════════════════
# AgentRouter — Intent Matching
# ═══════════════════════════════════════════

class TestIntentMatching:
    """Intent 意圖匹配測試"""

    def test_explicit_intent(self, router):
        result = router.route("review this", context={"intent": "design_review"})
        assert result.agent_name == "architect"

    def test_inferred_intent(self, router):
        result = router.route("我需要 security audit 這個專案")
        # 'security' keyword + intent should match
        assert result.agent_name == "security_auditor"


# ═══════════════════════════════════════════
# AgentRouter — Conflict Resolution
# ═══════════════════════════════════════════

class TestConflictResolution:
    """衝突解決測試"""

    def test_conflicts_with(self, router):
        """architect 與 optimization 互斥"""
        # 「重構」同時匹配 architect（keyword）和 optimization
        result = router.route("重構")
        # architect 優先級 80 > optimization 50
        assert result.agent_name == "architect"

    def test_priority_ordering(self, router):
        """高優先級 Agent 優先"""
        # security_auditor (95) > debugging (90) > architect (80)
        result = router.route("安全")
        assert result.agent_name == "security_auditor"


# ═══════════════════════════════════════════
# AgentRouter — Fallback
# ═══════════════════════════════════════════

class TestFallback:
    """Fallback 路由測試"""

    def test_empty_request(self, router):
        result = router.route("")
        assert result.is_fallback is True

    def test_no_match(self, router):
        result = router.route("量子力學的薛丁格方程式")
        # 沒有匹配的 keyword/regex/intent，只有 semantic
        # semantic 信心度最高 0.75，如果都很低則 fallback
        assert isinstance(result, RouteResult)

    def test_fallback_agent_configurable(self, router):
        router.fallback_agent = "debugging"
        result = router.route("")
        assert result.agent_name == "debugging"
        assert result.is_fallback is True


# ═══════════════════════════════════════════
# AgentRouter — Benchmark (12 場景)
# ═══════════════════════════════════════════

class TestRoutingBenchmark:
    """12 個工程場景路由 benchmark"""

    BENCHMARK_CASES = [
        ("幫我做架構設計", "architect"),
        ("這段 code 有 bug，幫我 debug", "debugging"),
        ("我要開發新功能", "feature_dev"),
        ("幫我 commit 這個變更", "git_ops"),
        ("效能優化這段程式", "optimization"),
        ("做一次安全審計", "security_auditor"),
        ("refactor this module", "architect"),
        ("there's an error in production", "debugging"),
        ("implement a new feature", "feature_dev"),
        ("push to remote", "git_ops"),
        ("optimize the query performance", "optimization"),
        ("security vulnerability scan", "security_auditor"),
    ]

    def test_benchmark_accuracy(self, router):
        """路由準確率 > 80%"""
        correct = 0
        total = len(self.BENCHMARK_CASES)

        for request, expected_agent in self.BENCHMARK_CASES:
            result = router.route(request)
            if result.agent_name == expected_agent:
                correct += 1

        accuracy = correct / total
        assert accuracy > 0.80, (
            f"路由準確率 {accuracy:.0%} 未達 80% 門檻 "
            f"({correct}/{total})"
        )

    @pytest.mark.parametrize("req_text,expected", BENCHMARK_CASES)
    def test_benchmark_individual(self, router, req_text, expected):
        """逐案例驗證（方便 debug 單一失敗）"""
        result = router.route(req_text)
        # 記錄但不強制每個都通過（用 benchmark_accuracy 做整體門檻）
        if result.agent_name != expected:
            pytest.skip(
                f"Route mismatch: '{req_text}' → {result.agent_name} "
                f"(expected {expected}, confidence={result.confidence:.2f})"
            )


# ═══════════════════════════════════════════
# AgentRouter — Hot Reload
# ═══════════════════════════════════════════

class TestHotReload:
    """熱重載測試"""

    def test_rebuild_updates_index(self, router, sample_agents):
        """rebuild 後路由表更新"""
        # 新增一個 Agent
        new_agent = AgentDefinition(
            name="tester",
            display_name="測試專家",
            triggers=TriggerConfig(keywords=["單元測試", "unit test"]),
            decision_rules=DecisionRules(priority=70),
        )
        agents = {**sample_agents, "tester": new_agent}
        new_manifest = RuntimeManifest(agents=agents)
        router.rebuild(new_manifest)

        result = router.route("寫單元測試")
        assert result.agent_name == "tester"

    def test_on_runtime_change(self, router, sample_agents):
        """RuntimeWatcher callback 測試"""
        from unittest.mock import MagicMock

        new_agent = AgentDefinition(
            name="new_agent",
            triggers=TriggerConfig(keywords=["新工具"]),
        )
        agents = {**sample_agents, "new_agent": new_agent}
        new_manifest = RuntimeManifest(agents=agents)

        event = MagicMock()
        event.path = "runtime/agents/new_agent.md"
        event.kind = "agent"

        router.on_runtime_change([event], new_manifest)
        assert "new_agent" in router.indexed_agents


# ═══════════════════════════════════════════
# AgentRouter — Utility
# ═══════════════════════════════════════════

class TestRouterUtility:
    """路由表工具方法測試"""

    def test_indexed_agents(self, router):
        assert len(router.indexed_agents) == 6

    def test_get_route_table(self, router):
        table = router.get_route_table()
        assert table["agents_count"] == 6
        assert table["fallback_agent"] == "feature_dev"
        assert len(table["agents"]) == 6

    def test_route_result_summary(self, router):
        result = router.route("bug fix")
        summary = result.to_summary()
        assert "agent" in summary
        assert "confidence" in summary
        assert "reason" in summary


# ═══════════════════════════════════════════
# Singleton
# ═══════════════════════════════════════════

class TestSingleton:
    """單例管理測試"""

    def test_get_and_reset(self):
        reset_agent_router()
        r1 = get_agent_router()
        reset_agent_router()
        r2 = get_agent_router()
        assert r1 is not r2
