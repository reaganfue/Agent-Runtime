"""
Audit Engine
============
Orchestrates checks to generate AuditReport.
"""

###
# [Imports]
###
import uuid
import asyncio
from datetime import datetime
from typing import List, Dict, Any, Optional
from pathlib import Path

from src.utils import get_logger
from src.tools.quality import (
    validate_code_style_logic,
    run_tests_logic,
    analyze_dependencies_logic
)
from src.tools.smart_cycle.models import (
    AuditReport, AuditProfile, AuditLevel, Scorecard,
    Finding, FindingSeverity, RiskLevel, CheckCategory,
    Location, Evidence, Recommendation
)

logger = get_logger(__name__)

class AuditEngine:
    def __init__(self, root_path: Path):
        self.root_path = root_path

    async def start_audit(self, profile: AuditProfile) -> AuditReport:
        """Run full audit based on profile."""
        run_id = str(uuid.uuid4())
        _ = datetime.now()  # timestamp reserved for report enrichment
        
        findings: List[Finding] = []
        
        # 1. Walk files
        # For simplicity, we scan src/ and tests/ python files for now
        # Ideally this should be configurable
        files_to_scan = list(self.root_path.glob("src/**/*.py")) + \
                        list(self.root_path.glob("tests/**/*.py")) + \
                        list(self.root_path.glob("scripts/**/*.py")) + \
                        list(self.root_path.glob("*.py"))
        
        tasks = []
        
        # 2. Schedule Checks
        if CheckCategory.STYLE in profile.enabledCategories:
            for f in files_to_scan:
                tasks.append(self._check_style(f, profile.level))
                
        if CheckCategory.DEPENDENCIES in profile.enabledCategories:
            for f in files_to_scan:
                tasks.append(self._check_deps(f))
                
        # Tests are run once globally usually, or per test file
        if CheckCategory.TESTS in profile.enabledCategories:
            tasks.append(self._check_tests())

        # ... other categories ...

        results = await asyncio.gather(*tasks)
        
        # Flatten findings
        for res in results:
            if res:
                if isinstance(res, list):
                    findings.extend(res)
                else:
                    findings.append(res)
                    
        # 3. Scorecard Calculation
        scorecard = self._calculate_scorecard(findings, len(files_to_scan))
        
        # 4. Summary & Next Actions
        summary = self._generate_summary(findings)
        next_actions = self._generate_next_actions(findings)
        
        report = AuditReport(
            runId=run_id,
            generatedAt=datetime.now(),
            scorecard=scorecard,
            findings=findings,
            summary=summary,
            nextActions=next_actions
        )
        
        return report

    async def _check_style(self, file_path: Path, level: AuditLevel) -> Optional[Finding]:
        """Wrap quality.validate_code_style_logic."""
        # Convert to relative path string for the tool
        rel_path = str(file_path.relative_to(self.root_path))
        
        # Run sync logic in thread if needed, but validate_code_style_logic is currently defined as async in our wrapper but logic is sync.
        # Actually in quality.py, validate_code_style_logic is async wrapper calling _validate_code_style_sync.
        res = await validate_code_style_logic(rel_path, auto_fix=False)
        
        if res.get("status") == "failed":
            # Map to Finding
            return Finding(
                findingId=str(uuid.uuid4()),
                category=CheckCategory.STYLE,
                severity=FindingSeverity.LOW if level == AuditLevel.L4 else FindingSeverity.MEDIUM,
                riskLevel=RiskLevel.P2,
                title="Style Violation",
                description=res.get("message", "Style check failed"),
                locations=[Location(file=rel_path)],
                evidence=[Evidence(kind="static", data=res)],
                recommendations=[
                    Recommendation(
                        title="Apply Standard Headers",
                        rationale="L5 Standard requires [Imports] and [Module Constants] sections.",
                        approach=["Run smart_cycle(action='fix') to auto-fix."],
                        riskLevel=RiskLevel.P2
                    )
                ],
                reproducibility={"steps": ["Run quality_tool.validate_code_style"], "commands": []}
            )
        return None

    async def _check_deps(self, file_path: Path) -> Optional[Finding]:
        rel_path = str(file_path.relative_to(self.root_path))
        res = analyze_dependencies_logic(rel_path)
        # Simple check: circular imports or too many imports? 
        # For now just informational or if error
        if res.get("status") == "error":
             return Finding(
                findingId=str(uuid.uuid4()),
                category=CheckCategory.DEPENDENCIES,
                severity=FindingSeverity.HIGH,
                riskLevel=RiskLevel.P1,
                title="Dependency Check Failed",
                description=str(res.get("error", {}).get("message")),
                locations=[Location(file=rel_path)],
                evidence=[Evidence(kind="static", data=res)],
                recommendations=[],
                reproducibility={"steps": ["Run quality_tool.analyze_dependencies"], "commands": []}
            )
        return None

    async def _check_tests(self) -> List[Finding]:
        # Run all tests
        res = run_tests_logic(target="tests", timeout_seconds=60)
        findings = []
        
        if res.get("status") != "passed":
            # Create a finding for test failure
            finding = Finding(
                findingId=str(uuid.uuid4()),
                category=CheckCategory.TESTS,
                severity=FindingSeverity.HIGH,
                riskLevel=RiskLevel.P0, # Test failures are critical
                title="Automated Tests Failed",
                description=res.get("summary", "Tests failed execution"),
                locations=[Location(file="tests/")],
                evidence=[Evidence(kind="test", snippet=res.get("raw_output"), data=res)],
                recommendations=[
                    Recommendation(
                        title="Fix Broken Tests",
                        rationale="A passing test suite is required for L5 compliance.",
                        approach=["Review failure logs", "Debug locally"],
                        riskLevel=RiskLevel.P1
                    )
                ],
                reproducibility={"steps": ["Run quality_tool.run_tests"], "commands": ["pytest tests/"]}
            )
            findings.append(finding)
            
        return findings

    def _calculate_scorecard(self, findings: List[Finding], total_files: int) -> Scorecard:
        # Simple scoring logic
        total_findings = len(findings)
        score = 100 - (total_findings * 5) # deduction per finding
        score = max(0, score)

        grade = "l5"
        if score < 90:
            grade = "l4"
        if score < 70:
            grade = "l3"
        if score < 50:
            grade = "l2"

        by_category = self._count_findings_by_category(findings)

        return Scorecard(
            overallScore=score,
            grade=grade,
            byCategory=by_category
        )

    def _count_findings_by_category(self, findings: List[Finding]) -> Dict[str, int]:
        """Count findings grouped by CheckCategory value.

        Returns a dict mapping category name to finding count.
        Returns an empty dict when there are no findings.
        """
        counts: Dict[str, int] = {}
        for finding in findings:
            category_key = finding.category.value
            counts[category_key] = counts.get(category_key, 0) + 1
        return counts

    def _generate_summary(self, findings: List[Finding]) -> Dict[str, Any]:
        by_severity: Dict[str, int] = {}
        for finding in findings:
            severity_key = finding.severity.value
            by_severity[severity_key] = by_severity.get(severity_key, 0) + 1

        return {
            "totalFindings": len(findings),
            "bySeverity": by_severity,
            "byCategory": self._count_findings_by_category(findings),
            "topRisks": [f.title for f in findings[:3]]
        }

    def _generate_next_actions(self, findings: List[Finding]) -> List[str]:
        if not findings:
            return ["No issues found. Ready for deployment."]
        return ["Review P0 findings", "Generate Iteration Plan"]
