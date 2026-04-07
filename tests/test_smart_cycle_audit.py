"""
AuditEngine 單元測試
====================
覆蓋 _count_findings_by_category、_calculate_scorecard、_generate_summary
以及 AuditEngine 整合行為。
"""

###
# [Imports]
###
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from src.tools.smart_cycle.audit_engine import AuditEngine
from src.tools.smart_cycle.models import (
    CheckCategory,
    Evidence,
    Finding,
    FindingSeverity,
    Location,
    Recommendation,
    RiskLevel,
)


###
# [Test Helpers]
###

def _make_finding(
    category: CheckCategory,
    severity: FindingSeverity = FindingSeverity.MEDIUM,
) -> Finding:
    """Build a minimal valid Finding for a given category and severity."""
    return Finding(
        findingId=str(uuid.uuid4()),
        category=category,
        severity=severity,
        riskLevel=RiskLevel.P2,
        title="Test Finding",
        description="Synthetic finding for unit tests.",
        locations=[Location(file="src/test_file.py")],
        evidence=[Evidence(kind="static", data={})],
        recommendations=[
            Recommendation(
                title="Fix it",
                rationale="Because tests require it.",
                approach=["Apply the fix."],
                riskLevel=RiskLevel.P2,
            )
        ],
        reproducibility={"steps": ["run audit"], "commands": []},
    )


###
# [_count_findings_by_category Tests]
###

class TestCountFindingsByCategory:
    """Unit tests for AuditEngine._count_findings_by_category."""

    def setup_method(self):
        self.engine = AuditEngine(root_path=Path("."))

    def test_empty_findings_returns_empty_dict(self):
        result = self.engine._count_findings_by_category([])

        assert result == {}

    def test_single_category_single_finding(self):
        findings = [_make_finding(CheckCategory.STYLE)]

        result = self.engine._count_findings_by_category(findings)

        assert result == {CheckCategory.STYLE.value: 1}

    def test_single_category_multiple_findings(self):
        findings = [
            _make_finding(CheckCategory.STYLE),
            _make_finding(CheckCategory.STYLE),
            _make_finding(CheckCategory.STYLE),
        ]

        result = self.engine._count_findings_by_category(findings)

        assert result == {CheckCategory.STYLE.value: 3}

    def test_multiple_categories_counted_separately(self):
        findings = [
            _make_finding(CheckCategory.STYLE),
            _make_finding(CheckCategory.STYLE),
            _make_finding(CheckCategory.TESTS),
            _make_finding(CheckCategory.SECURITY),
        ]

        result = self.engine._count_findings_by_category(findings)

        assert result[CheckCategory.STYLE.value] == 2
        assert result[CheckCategory.TESTS.value] == 1
        assert result[CheckCategory.SECURITY.value] == 1
        assert len(result) == 3

    def test_all_check_category_values_are_handled(self):
        """Every member of CheckCategory must survive a round-trip through the counter."""
        findings = [_make_finding(cat) for cat in CheckCategory]

        result = self.engine._count_findings_by_category(findings)

        for cat in CheckCategory:
            assert cat.value in result
            assert result[cat.value] == 1

    def test_result_values_are_integers(self):
        findings = [_make_finding(CheckCategory.QUALITY)]

        result = self.engine._count_findings_by_category(findings)

        for value in result.values():
            assert isinstance(value, int)


###
# [_calculate_scorecard Tests]
###

class TestCalculateScorecard:
    """Unit tests for AuditEngine._calculate_scorecard."""

    def setup_method(self):
        self.engine = AuditEngine(root_path=Path("."))

    def test_no_findings_produces_perfect_score(self):
        scorecard = self.engine._calculate_scorecard(findings=[], total_files=10)

        assert scorecard.overallScore == 100
        assert scorecard.grade == "l5"

    def test_by_category_populated_correctly(self):
        findings = [
            _make_finding(CheckCategory.STYLE),
            _make_finding(CheckCategory.STYLE),
            _make_finding(CheckCategory.TESTS),
        ]

        scorecard = self.engine._calculate_scorecard(findings, total_files=5)

        assert scorecard.byCategory[CheckCategory.STYLE.value] == 2
        assert scorecard.byCategory[CheckCategory.TESTS.value] == 1

    def test_by_category_empty_when_no_findings(self):
        scorecard = self.engine._calculate_scorecard(findings=[], total_files=5)

        assert scorecard.byCategory == {}

    def test_score_decreases_with_more_findings(self):
        few_findings = [_make_finding(CheckCategory.STYLE)]
        many_findings = [_make_finding(CheckCategory.STYLE) for _ in range(10)]

        scorecard_few = self.engine._calculate_scorecard(few_findings, total_files=5)
        scorecard_many = self.engine._calculate_scorecard(many_findings, total_files=5)

        assert scorecard_few.overallScore > scorecard_many.overallScore

    def test_score_never_goes_below_zero(self):
        # 25 findings × 5 deduction each = 125 > 100; score must floor at 0
        findings = [_make_finding(CheckCategory.QUALITY) for _ in range(25)]

        scorecard = self.engine._calculate_scorecard(findings, total_files=5)

        assert scorecard.overallScore == 0

    def test_grade_degrades_at_expected_thresholds(self):
        # 2 findings → score 90 → grade l5 boundary
        findings_l5 = [_make_finding(CheckCategory.STYLE) for _ in range(2)]
        # 3 findings → score 85 → grade l4
        findings_l4 = [_make_finding(CheckCategory.STYLE) for _ in range(3)]
        # 7 findings → score 65 → grade l3
        findings_l3 = [_make_finding(CheckCategory.STYLE) for _ in range(7)]
        # 11 findings → score 45 → grade l2
        findings_l2 = [_make_finding(CheckCategory.STYLE) for _ in range(11)]

        assert self.engine._calculate_scorecard(findings_l5, 5).grade == "l5"
        assert self.engine._calculate_scorecard(findings_l4, 5).grade == "l4"
        assert self.engine._calculate_scorecard(findings_l3, 5).grade == "l3"
        assert self.engine._calculate_scorecard(findings_l2, 5).grade == "l2"


###
# [_generate_summary Tests]
###

class TestGenerateSummary:
    """Unit tests for AuditEngine._generate_summary."""

    def setup_method(self):
        self.engine = AuditEngine(root_path=Path("."))

    def test_empty_findings_produces_zero_total(self):
        summary = self.engine._generate_summary([])

        assert summary["totalFindings"] == 0
        assert summary["bySeverity"] == {}
        assert summary["byCategory"] == {}
        assert summary["topRisks"] == []

    def test_by_severity_populated(self):
        findings = [
            _make_finding(CheckCategory.STYLE, FindingSeverity.HIGH),
            _make_finding(CheckCategory.TESTS, FindingSeverity.HIGH),
            _make_finding(CheckCategory.SECURITY, FindingSeverity.CRITICAL),
        ]

        summary = self.engine._generate_summary(findings)

        assert summary["bySeverity"][FindingSeverity.HIGH.value] == 2
        assert summary["bySeverity"][FindingSeverity.CRITICAL.value] == 1

    def test_by_category_populated(self):
        findings = [
            _make_finding(CheckCategory.STYLE),
            _make_finding(CheckCategory.STYLE),
            _make_finding(CheckCategory.DEPENDENCIES),
        ]

        summary = self.engine._generate_summary(findings)

        assert summary["byCategory"][CheckCategory.STYLE.value] == 2
        assert summary["byCategory"][CheckCategory.DEPENDENCIES.value] == 1

    def test_top_risks_capped_at_three(self):
        findings = [
            _make_finding(CheckCategory.STYLE),
            _make_finding(CheckCategory.TESTS),
            _make_finding(CheckCategory.SECURITY),
            _make_finding(CheckCategory.QUALITY),
        ]

        summary = self.engine._generate_summary(findings)

        assert len(summary["topRisks"]) == 3

    def test_total_findings_matches_input_length(self):
        findings = [_make_finding(CheckCategory.STYLE) for _ in range(7)]

        summary = self.engine._generate_summary(findings)

        assert summary["totalFindings"] == 7


###
# [AuditEngine Integration Tests]
###

class TestAuditEngineIntegration:
    """
    Integration tests that run start_audit against a temporary project tree.
    External tool calls (validate_code_style_logic, run_tests_logic,
    analyze_dependencies_logic) are mocked to keep tests fast and hermetic.
    """

    @pytest.fixture
    def project_dir(self, tmp_path: Path) -> Path:
        """Create a minimal Python project layout."""
        src_dir = tmp_path / "src"
        src_dir.mkdir()
        (src_dir / "main.py").write_text("# placeholder\n")
        tests_dir = tmp_path / "tests"
        tests_dir.mkdir()
        (tests_dir / "test_main.py").write_text("# placeholder\n")
        return tmp_path

    @pytest.fixture
    def style_only_profile(self):
        """AuditProfile with only STYLE checks enabled."""
        from src.tools.smart_cycle.models import AuditLevel, AuditProfile

        return AuditProfile(
            profileId="test-profile",
            name="Style Only",
            level=AuditLevel.L5,
            enabledCategories=[CheckCategory.STYLE],
        )

    async def test_report_structure_contains_required_keys(
        self, project_dir: Path, style_only_profile
    ):
        """start_audit must return an AuditReport with all expected top-level fields."""
        engine = AuditEngine(root_path=project_dir)

        with patch(
            "src.tools.smart_cycle.audit_engine.validate_code_style_logic",
            new=AsyncMock(return_value={"status": "passed"}),
        ):
            report = await engine.start_audit(style_only_profile)

        assert report.runId
        assert report.generatedAt is not None
        assert isinstance(report.findings, list)
        assert "totalFindings" in report.summary
        assert "byCategory" in report.summary
        assert "bySeverity" in report.summary
        assert isinstance(report.nextActions, list)

    async def test_scorecard_by_category_reflects_style_findings(
        self, project_dir: Path, style_only_profile
    ):
        """When style checks fail, scorecard.byCategory must include the STYLE key."""
        engine = AuditEngine(root_path=project_dir)

        with patch(
            "src.tools.smart_cycle.audit_engine.validate_code_style_logic",
            new=AsyncMock(return_value={"status": "failed", "message": "missing header"}),
        ):
            report = await engine.start_audit(style_only_profile)

        assert CheckCategory.STYLE.value in report.scorecard.byCategory
        assert report.scorecard.byCategory[CheckCategory.STYLE.value] >= 1

    async def test_no_findings_when_all_checks_pass(
        self, project_dir: Path, style_only_profile
    ):
        """A clean project should produce zero findings and a perfect score."""
        engine = AuditEngine(root_path=project_dir)

        with patch(
            "src.tools.smart_cycle.audit_engine.validate_code_style_logic",
            new=AsyncMock(return_value={"status": "passed"}),
        ):
            report = await engine.start_audit(style_only_profile)

        assert report.findings == []
        assert report.scorecard.overallScore == 100
        assert report.scorecard.byCategory == {}

    async def test_summary_by_category_matches_scorecard_by_category(
        self, project_dir: Path, style_only_profile
    ):
        """summary.byCategory and scorecard.byCategory must be consistent."""
        engine = AuditEngine(root_path=project_dir)

        with patch(
            "src.tools.smart_cycle.audit_engine.validate_code_style_logic",
            new=AsyncMock(return_value={"status": "failed", "message": "error"}),
        ):
            report = await engine.start_audit(style_only_profile)

        assert report.summary["byCategory"] == report.scorecard.byCategory
