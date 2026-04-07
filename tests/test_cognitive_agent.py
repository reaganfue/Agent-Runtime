"""
CognitiveAgent 認知代理測試
===========================
Phase 3 T3.5.2 — plan/assess/compare/decompose/verify 輸出格式測試。
"""

from __future__ import annotations

import pytest

from src.agents.cognitive import (
    CognitiveAgent,
    PRP_FILE_THRESHOLD,
    SHADOW_PROTOCOL_PATHS,
)
from src.agents.models import (
    CognitivePlan,
    ComparisonResult,
    DeliveryTier,
    RiskAssessment,
    TaskBreakdown,
    TrcVmPhase,
    VerificationResult,
)
from src.runtime.models import (
    AgentDefinition,
    CapabilitiesConfig,
    DecisionRules,
    GovernanceConfig,
    TriggerConfig,
)


# ═══════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════

@pytest.fixture
def architect_agent():
    agent_def = AgentDefinition(
        name="architect",
        display_name="首席系統架構師",
        description="系統架構設計",
        governance=GovernanceConfig(
            invariants=["最小變更原則", "禁止 bare except"],
            checklist=["通過所有測試", "更新文件"],
            risk_level="medium",
        ),
        capabilities=CapabilitiesConfig(
            tools_allowed=["search_tool", "quality_tool", "git_tool"],
        ),
    )
    return CognitiveAgent(agent_def)


@pytest.fixture
def security_agent():
    agent_def = AgentDefinition(
        name="security_auditor",
        display_name="L5 安全審計員",
        governance=GovernanceConfig(
            invariants=["禁止明文密碼"],
            checklist=["漏洞掃描通過"],
            risk_level="high",
        ),
    )
    return CognitiveAgent(agent_def)


# ═══════════════════════════════════════════
# plan()
# ═══════════════════════════════════════════

class TestPlan:
    """plan() 測試"""

    def test_basic_plan(self, architect_agent):
        plan = architect_agent.plan("新增一個 API 端點")
        assert isinstance(plan, CognitivePlan)
        assert plan.agent_name == "architect"
        assert plan.objective == "新增一個 API 端點"
        assert len(plan.success_criteria) >= 1
        assert plan.task_breakdown.step_count == 5

    def test_plan_priority_tier(self, architect_agent):
        """P1 → Tier 1, P3 → Tier 2, P5 → Tier 3"""
        p1 = architect_agent.plan("緊急修復", priority="P1")
        assert p1.delivery_tier == DeliveryTier.TIER_1

        p3 = architect_agent.plan("一般開發", priority="P3")
        assert p3.delivery_tier == DeliveryTier.TIER_2

        p5 = architect_agent.plan("小改善", priority="P5")
        assert p5.delivery_tier == DeliveryTier.TIER_3

    def test_plan_with_affected_files(self, architect_agent):
        plan = architect_agent.plan(
            "重構 middleware",
            affected_files=[
                "src/middleware/core.py",
                "src/middleware/policy.py",
                "src/middleware/rules.py",
                "tests/test_middleware.py",
            ],
        )
        # 4 檔案 ≥ PRP 閾值
        assert plan.risk_assessment.requires_prp is True
        # middleware 路徑 → Shadow Protocol
        assert plan.risk_assessment.requires_shadow_protocol is True

    def test_plan_inherits_governance(self, architect_agent):
        plan = architect_agent.plan("any task")
        assert "最小變更原則" in plan.constraints
        assert "通過所有測試" in plan.success_criteria

    def test_plan_summary(self, architect_agent):
        plan = architect_agent.plan("test objective")
        summary = plan.to_summary()
        assert summary["plan_id"] == plan.plan_id
        assert summary["agent"] == "architect"
        assert "risk" in summary
        assert "steps" in summary


# ═══════════════════════════════════════════
# assess()
# ═══════════════════════════════════════════

class TestAssess:
    """assess() 風險評估測試"""

    def test_low_risk(self, architect_agent):
        risk = architect_agent.assess("修改一個 README", affected_files=["README.md"])
        assert isinstance(risk, RiskAssessment)
        assert risk.probability == "low"
        assert risk.reversibility == "reversible"
        assert risk.requires_prp is False
        assert risk.requires_shadow_protocol is False

    def test_high_risk_refactor(self, security_agent):
        risk = security_agent.assess(
            "重構核心認證模組",
            affected_files=[
                "src/core/auth.py",
                "src/core/session.py",
                "src/middleware/core.py",
                "src/server.py",
                "tests/test_auth.py",
            ],
        )
        assert risk.probability == "high"
        assert risk.requires_prp is True
        assert risk.requires_shadow_protocol is True
        assert risk.risk_score > 0.5

    def test_irreversible_operation(self, architect_agent):
        risk = architect_agent.assess("DROP TABLE users; migration")
        assert risk.reversibility == "irreversible"

    def test_prp_threshold(self, architect_agent):
        """影響 >= PRP_FILE_THRESHOLD 個檔案觸發 PRP"""
        files = [f"src/file_{i}.py" for i in range(PRP_FILE_THRESHOLD)]
        risk = architect_agent.assess("批量修改", affected_files=files)
        assert risk.requires_prp is True

    def test_prp_cross_module(self, architect_agent):
        """跨模組觸發 PRP"""
        risk = architect_agent.assess(
            "整合工作",
            affected_files=["src/a.py"],
            affected_modules=["module_a", "module_b"],
        )
        assert risk.requires_prp is True

    def test_prp_api_keyword(self, architect_agent):
        """描述中含 API 關鍵字觸發 PRP"""
        risk = architect_agent.assess("修改 API 接口", affected_files=["src/api.py"])
        assert risk.requires_prp is True

    def test_shadow_protocol_paths(self, architect_agent):
        """核心路徑觸發 Shadow Protocol"""
        for path in SHADOW_PROTOCOL_PATHS:
            risk = architect_agent.assess("修改", affected_files=[f"{path}test.py"])
            assert risk.requires_shadow_protocol is True, f"Shadow not triggered for {path}"

    def test_risk_summary(self, architect_agent):
        risk = architect_agent.assess("test")
        summary = risk.to_summary()
        assert "risk_score" in summary
        assert "probability" in summary


# ═══════════════════════════════════════════
# compare()
# ═══════════════════════════════════════════

class TestCompare:
    """compare() 方案比較測試"""

    def test_basic_comparison(self, architect_agent):
        result = architect_agent.compare(
            question="使用 SQLite 還是 PostgreSQL？",
            options=[
                {
                    "name": "SQLite",
                    "pros": ["簡單", "零配置", "輕量"],
                    "cons": ["單寫入者", "無網路支援"],
                    "effort": "low",
                },
                {
                    "name": "PostgreSQL",
                    "pros": ["高併發", "功能強大"],
                    "cons": ["需要部署", "配置複雜", "維護成本"],
                    "effort": "high",
                },
            ],
        )
        assert isinstance(result, ComparisonResult)
        assert len(result.options) == 2
        assert result.recommended != ""
        assert result.reasoning != ""

    def test_comparison_scores(self, architect_agent):
        result = architect_agent.compare(
            question="A vs B",
            options=[
                {"name": "A", "pros": ["好", "很好", "非常好"], "cons": [], "effort": "low"},
                {"name": "B", "pros": [], "cons": ["差", "很差"], "effort": "high"},
            ],
        )
        a = next(o for o in result.options if o.name == "A")
        b = next(o for o in result.options if o.name == "B")
        assert a.recommendation_score > b.recommendation_score
        assert result.recommended == "A"

    def test_empty_options(self, architect_agent):
        result = architect_agent.compare(question="?", options=[])
        assert result.recommended == ""


# ═══════════════════════════════════════════
# decompose()
# ═══════════════════════════════════════════

class TestDecompose:
    """decompose() 任務拆解測試"""

    def test_basic_decompose(self, architect_agent):
        breakdown = architect_agent.decompose("新增一個 MCP 工具")
        assert isinstance(breakdown, TaskBreakdown)
        assert breakdown.step_count == 5
        phases = breakdown.phases_covered
        assert "T" in phases
        assert "R" in phases
        assert "C" in phases
        assert "V" in phases
        assert "M" in phases

    def test_decompose_tier(self, architect_agent):
        t1 = architect_agent.decompose("task", priority="P1")
        assert t1.delivery_tier == DeliveryTier.TIER_1

        t3 = architect_agent.decompose("task", priority="P3")
        assert t3.delivery_tier == DeliveryTier.TIER_2

    def test_decompose_step_dependencies(self, architect_agent):
        breakdown = architect_agent.decompose("task")
        # R 階段依賴 T 階段
        r_step = next(s for s in breakdown.steps if s.phase == TrcVmPhase.REFERENCE)
        assert len(r_step.dependencies) > 0


# ═══════════════════════════════════════════
# verify()
# ═══════════════════════════════════════════

class TestVerify:
    """verify() 驗收測試"""

    def test_verify_all_pass(self, architect_agent):
        plan = architect_agent.plan("task")
        result = architect_agent.verify(plan, results={
            "all_criteria_passed": True,
            "tests_passed": True,
        })
        assert isinstance(result, VerificationResult)
        assert result.passed is True
        assert result.gate_decision == "pass"

    def test_verify_criteria_fail(self, architect_agent):
        plan = architect_agent.plan("task")
        result = architect_agent.verify(plan, results={
            "all_criteria_passed": False,
            "tests_passed": False,
            "test_failures": "3 failures",
        })
        assert result.passed is False
        assert len(result.gaps) > 0

    def test_verify_shadow_not_done(self, architect_agent):
        plan = architect_agent.plan(
            "修改 middleware",
            affected_files=["src/middleware/core.py"],
        )
        assert plan.risk_assessment.requires_shadow_protocol is True

        result = architect_agent.verify(plan, results={
            "all_criteria_passed": True,
            "tests_passed": True,
            "shadow_protocol_completed": False,
        })
        assert "Shadow Protocol" in str(result.gaps)

    def test_verify_gate_decisions(self, architect_agent):
        plan = architect_agent.plan("task")

        # pass
        r1 = architect_agent.verify(plan, {"all_criteria_passed": True, "tests_passed": True})
        assert r1.gate_decision == "pass"

        # fail (constraint violated)
        r2 = architect_agent.verify(plan, {
            "all_criteria_passed": False,
            "violated_constraints": ["最小變更原則"],
        })
        assert r2.gate_decision == "fail"
