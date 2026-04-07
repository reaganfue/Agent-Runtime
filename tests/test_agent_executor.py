"""
AgentExecutor 執行框架測試
=========================
Phase 3 T3.5.3 — TRC-V-M 完整鏈路整合測試。
"""

from __future__ import annotations

import pytest

from src.agents.executor import AgentExecutor, get_agent_executor, reset_agent_executor
from src.agents.models import (
    AgentResponse,
    AgentStatus,
    CognitivePlan,
    DeliveryTier,
    TrcVmPhase,
)
from src.runtime.models import (
    AgentDefinition,
    CapabilitiesConfig,
    DecisionRules,
    GovernanceConfig,
    RuntimeManifest,
    TriggerConfig,
)


# ═══════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════

@pytest.fixture
def test_manifest():
    agents = {
        "architect": AgentDefinition(
            name="architect",
            display_name="首席架構師",
            description="系統架構設計",
            triggers=TriggerConfig(keywords=["架構", "設計", "design"]),
            decision_rules=DecisionRules(priority=80),
            governance=GovernanceConfig(
                invariants=["最小變更原則"],
                checklist=["通過所有測試"],
            ),
            capabilities=CapabilitiesConfig(tools_allowed=["search_tool"]),
        ),
        "debugging": AgentDefinition(
            name="debugging",
            display_name="調試專家",
            description="Bug 修復",
            triggers=TriggerConfig(keywords=["bug", "error", "debug"]),
            decision_rules=DecisionRules(priority=90),
            governance=GovernanceConfig(checklist=["Bug 已修復"]),
        ),
        "feature_dev": AgentDefinition(
            name="feature_dev",
            display_name="功能開發者",
            description="新功能開發",
            triggers=TriggerConfig(keywords=["新功能", "feature"]),
            decision_rules=DecisionRules(priority=60),
        ),
    }
    return RuntimeManifest(agents=agents)


@pytest.fixture
def executor(test_manifest):
    reset_agent_executor()
    return AgentExecutor(manifest=test_manifest)


# ═══════════════════════════════════════════
# Full TRC-V-M Execution
# ═══════════════════════════════════════════

class TestFullExecution:
    """完整 TRC-V-M 鏈路測試"""

    def test_execute_basic(self, executor):
        response = executor.execute("設計一個新的 API 端點")
        assert isinstance(response, AgentResponse)
        assert response.status == AgentStatus.COMPLETED
        assert response.agent_name == "architect"
        assert len(response.phase_records) == 5  # T,R,C,V,M
        assert response.duration_seconds is not None
        assert response.duration_seconds >= 0

    def test_execute_routes_correctly(self, executor):
        """路由到正確的 Agent"""
        r1 = executor.execute("有 bug 需要 debug")
        assert r1.agent_name == "debugging"

        r2 = executor.execute("設計新架構")
        assert r2.agent_name == "architect"

    def test_execute_specified_agent(self, executor):
        """直接指定 Agent 跳過路由"""
        response = executor.execute(
            "任意請求",
            agent_name="feature_dev",
        )
        assert response.agent_name == "feature_dev"
        assert response.status == AgentStatus.COMPLETED

    def test_execute_nonexistent_agent(self, executor):
        """指定不存在的 Agent"""
        response = executor.execute("test", agent_name="nonexistent")
        # 會 fallback 到路由
        assert response.is_success

    def test_execute_phase_records(self, executor):
        """檢查 phase records 完整性"""
        response = executor.execute("設計")
        phases = [p.phase for p in response.phase_records]
        assert TrcVmPhase.TASK in phases
        assert TrcVmPhase.REFERENCE in phases
        assert TrcVmPhase.CODE in phases
        assert TrcVmPhase.VERIFY in phases
        assert TrcVmPhase.MERGE in phases

    def test_execute_evidence_chain(self, executor):
        """檢查 evidence chain"""
        response = executor.execute("設計")
        assert len(response.evidence_chain) >= 4  # route + persona + R + C + V + governance + M

    def test_execute_delivery_tier(self, executor):
        """P1 → Tier 1, P3 → Tier 2"""
        r1 = executor.execute("緊急修復", priority="P1")
        assert r1.delivery_tier == DeliveryTier.TIER_1

        r3 = executor.execute("一般開發", priority="P3")
        assert r3.delivery_tier == DeliveryTier.TIER_2

    def test_execute_with_affected_files(self, executor):
        response = executor.execute(
            "修改中介層",
            affected_files=["src/middleware/core.py", "src/middleware/policy.py"],
        )
        assert response.is_success
        assert response.plan is not None


# ═══════════════════════════════════════════
# Plan-Only Mode
# ═══════════════════════════════════════════

class TestPlanOnly:
    """僅規劃模式測試"""

    def test_plan_only(self, executor):
        plan = executor.plan_only("新增一個功能")
        assert isinstance(plan, CognitivePlan)
        assert plan.objective == "新增一個功能"
        assert plan.task_breakdown.step_count == 5

    def test_plan_only_with_agent(self, executor):
        plan = executor.plan_only("task", agent_name="debugging")
        assert plan.agent_name == "debugging"

    def test_plan_only_nonexistent_agent(self, executor):
        """不存在的 Agent 走路由"""
        plan = executor.plan_only("task", agent_name="nonexistent")
        # 會路由到某個 agent 或回傳基本 plan
        assert isinstance(plan, CognitivePlan)


# ═══════════════════════════════════════════
# Verify-Only Mode
# ═══════════════════════════════════════════

class TestVerifyOnly:
    """僅驗收模式測試"""

    def test_verify_only(self, executor):
        plan = executor.plan_only("task", agent_name="architect")
        result = executor.verify_only(
            plan=plan,
            results={"all_criteria_passed": True, "tests_passed": True},
        )
        assert result["passed"] is True
        assert result["gate_decision"] == "pass"

    def test_verify_only_fail(self, executor):
        plan = executor.plan_only("task", agent_name="architect")
        result = executor.verify_only(plan=plan, results={
            "all_criteria_passed": False,
            "violated_constraints": ["最小變更原則"],
        })
        assert result["passed"] is False

    def test_verify_nonexistent_agent(self, executor):
        plan = CognitivePlan(objective="test", agent_name="nonexistent")
        result = executor.verify_only(plan=plan)
        assert result["passed"] is False
        assert "error" in result


# ═══════════════════════════════════════════
# Error Handling
# ═══════════════════════════════════════════

class TestErrorHandling:
    """錯誤處理與降級測試"""

    def test_graceful_degradation(self):
        """空 manifest → 降級但不 crash"""
        executor = AgentExecutor(manifest=RuntimeManifest())
        response = executor.execute("test")
        # 沒有 agents，會產生錯誤或降級
        assert response.status in (AgentStatus.FAILED, AgentStatus.DEGRADED)

    def test_response_summary(self, executor):
        response = executor.execute("設計")
        summary = response.to_summary()
        assert "response_id" in summary
        assert "status" in summary
        assert "duration" in summary

    def test_response_full(self, executor):
        response = executor.execute("設計", priority="P1")
        full = response.to_full()
        assert "evidence_chain" in full
        assert "phase_records" in full
        # Tier 1 應包含完整交付
        assert "evidence" in response.result


# ═══════════════════════════════════════════
# Manifest Update
# ═══════════════════════════════════════════

class TestManifestUpdate:
    """Manifest 更新測試"""

    def test_update_manifest(self, executor):
        new_agent = AgentDefinition(
            name="new_agent",
            triggers=TriggerConfig(keywords=["新工具"]),
        )
        new_manifest = RuntimeManifest(agents={"new_agent": new_agent})
        executor.update_manifest(new_manifest)

        response = executor.execute("新工具")
        assert response.agent_name == "new_agent"


# ═══════════════════════════════════════════
# Singleton
# ═══════════════════════════════════════════

class TestSingleton:
    """單例管理測試"""

    def test_get_and_reset(self):
        reset_agent_executor()
        e1 = get_agent_executor()
        reset_agent_executor()
        e2 = get_agent_executor()
        assert e1 is not e2
