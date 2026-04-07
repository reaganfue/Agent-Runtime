"""
Unit tests for src/tools/optimization/verifier.py
==================================================
All tests use static AST analysis only — no network calls, no tool invocations,
no server startup required.

Strategy:
- _check_response_contract / _check_safety_boundaries are tested directly by
  parsing synthesised source strings into AST trees and passing them in.
- verify_project is tested by writing real .py files to tmp_path and
  monkeypatching _collect_python_files so the function under test never touches
  get_project_root() (which requires a live project tree).
"""

from __future__ import annotations

import ast
import textwrap
from pathlib import Path
from typing import List
from unittest.mock import patch

import pytest

from src.tools.optimization.verifier import (
    _check_response_contract,
    _check_safety_boundaries,
    verify_project,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse(source: str, path: Path) -> ast.AST:
    """Parse source text into an AST, using path only for error context."""
    return ast.parse(textwrap.dedent(source), filename=str(path))


def _violation_severities(violations: List[dict]) -> List[str]:
    return [v["severity"] for v in violations]


def _violation_checks(violations: List[dict]) -> List[str]:
    return [v["check"] for v in violations]


# ---------------------------------------------------------------------------
# _check_response_contract — responseContract tests
# ---------------------------------------------------------------------------

class TestCheckResponseContract:
    """Unit tests for the responseContract static check."""

    def test_tool_with_str_return_produces_no_violations(self, tmp_path: Path):
        """A @tool function annotated '-> str' must produce zero violations."""
        source = """
            @tool
            def fetch_data(query: str) -> str:
                return '{}'
        """
        tree = _parse(source, tmp_path / "good.py")
        violations = _check_response_contract(tree, tmp_path / "good.py")
        assert violations == []

    def test_tool_with_dict_return_produces_error(self, tmp_path: Path):
        """A @tool function annotated '-> dict' must produce one error violation."""
        source = """
            @tool
            def fetch_data(query: str) -> dict:
                return {}
        """
        tree = _parse(source, tmp_path / "bad_dict.py")
        violations = _check_response_contract(tree, tmp_path / "bad_dict.py")
        assert len(violations) == 1
        assert violations[0]["severity"] == "error"
        assert violations[0]["check"] == "responseContract"
        assert violations[0]["function"] == "fetch_data"

    def test_tool_without_return_annotation_produces_warning(self, tmp_path: Path):
        """A @tool function with no return annotation must produce one warning violation."""
        source = """
            @tool
            def fetch_data(query: str):
                return '{}'
        """
        tree = _parse(source, tmp_path / "no_annotation.py")
        violations = _check_response_contract(tree, tmp_path / "no_annotation.py")
        assert len(violations) == 1
        assert violations[0]["severity"] == "warning"
        assert violations[0]["check"] == "responseContract"
        assert violations[0]["function"] == "fetch_data"

    def test_non_tool_function_without_annotation_is_ignored(self, tmp_path: Path):
        """Functions without @tool decorator must never trigger responseContract."""
        source = """
            def helper(x):
                return x
        """
        tree = _parse(source, tmp_path / "helper.py")
        violations = _check_response_contract(tree, tmp_path / "helper.py")
        assert violations == []

    def test_async_tool_with_str_return_is_accepted(self, tmp_path: Path):
        """An async @tool function annotated '-> str' must produce zero violations."""
        source = """
            @mcp_server.tool()
            async def async_fetch(query: str) -> str:
                return '{}'
        """
        tree = _parse(source, tmp_path / "async_tool.py")
        violations = _check_response_contract(tree, tmp_path / "async_tool.py")
        assert violations == []

    def test_async_tool_with_wrong_return_produces_error(self, tmp_path: Path):
        """An async @tool function annotated '-> list' must produce one error."""
        source = """
            @mcp_server.tool()
            async def async_fetch(query: str) -> list:
                return []
        """
        tree = _parse(source, tmp_path / "async_bad.py")
        violations = _check_response_contract(tree, tmp_path / "async_bad.py")
        assert len(violations) == 1
        assert violations[0]["severity"] == "error"
        assert violations[0]["function"] == "async_fetch"

    def test_multiple_tools_multiple_violations(self, tmp_path: Path):
        """Multiple @tool functions with wrong types each generate their own violation."""
        source = """
            @tool
            def tool_a() -> dict:
                return {}

            @tool
            def tool_b():
                return '{}'

            @tool
            def tool_c() -> str:
                return '{}'
        """
        tree = _parse(source, tmp_path / "multi.py")
        violations = _check_response_contract(tree, tmp_path / "multi.py")
        assert len(violations) == 2
        functions = {v["function"] for v in violations}
        assert functions == {"tool_a", "tool_b"}

    def test_tool_with_string_quoted_str_annotation_is_accepted(self, tmp_path: Path):
        """A forward-reference '-> \"str\"' annotation must also be accepted."""
        source = '''
            @tool
            def fetch_data(query: str) -> "str":
                return '{}'
        '''
        tree = _parse(source, tmp_path / "quoted_str.py")
        violations = _check_response_contract(tree, tmp_path / "quoted_str.py")
        assert violations == []


# ---------------------------------------------------------------------------
# _check_safety_boundaries — safetyBoundaries tests
# ---------------------------------------------------------------------------

class TestCheckSafetyBoundaries:
    """Unit tests for the safetyBoundaries static check."""

    def test_clean_code_produces_no_violations(self, tmp_path: Path):
        """Code with no unsafe calls must produce zero violations."""
        source = """
            import pathlib

            def read_file(path: str) -> str:
                return pathlib.Path(path).read_text()
        """
        tree = _parse(source, tmp_path / "clean.py")
        violations = _check_safety_boundaries(tree, tmp_path / "clean.py")
        assert violations == []

    def test_os_system_call_produces_error(self, tmp_path: Path):
        """A call to os.system() must produce one error violation."""
        source = """
            import os

            def run_cmd(cmd: str):
                os.system(cmd)
        """
        tree = _parse(source, tmp_path / "os_system.py")
        violations = _check_safety_boundaries(tree, tmp_path / "os_system.py")
        assert len(violations) == 1
        assert violations[0]["severity"] == "error"
        assert violations[0]["check"] == "safetyBoundaries"

    def test_subprocess_run_call_produces_error(self, tmp_path: Path):
        """A call to subprocess.run() must produce one error violation."""
        source = """
            import subprocess

            def run_cmd(cmd: str):
                subprocess.run(cmd, shell=True)
        """
        tree = _parse(source, tmp_path / "subprocess_run.py")
        violations = _check_safety_boundaries(tree, tmp_path / "subprocess_run.py")
        assert len(violations) == 1
        assert violations[0]["severity"] == "error"

    def test_subprocess_popen_call_produces_error(self, tmp_path: Path):
        """A call to subprocess.Popen() must produce one error violation."""
        source = """
            import subprocess

            def run_cmd(cmd: str):
                proc = subprocess.Popen(cmd)
        """
        tree = _parse(source, tmp_path / "subprocess_popen.py")
        violations = _check_safety_boundaries(tree, tmp_path / "subprocess_popen.py")
        assert len(violations) == 1
        assert violations[0]["severity"] == "error"

    def test_direct_name_import_subprocess_run_produces_error(self, tmp_path: Path):
        """A direct-name call after 'from subprocess import run' is also detected."""
        source = """
            from subprocess import run

            def run_cmd(cmd):
                run(cmd, shell=True)
        """
        tree = _parse(source, tmp_path / "direct_import.py")
        violations = _check_safety_boundaries(tree, tmp_path / "direct_import.py")
        assert len(violations) == 1
        assert violations[0]["severity"] == "error"

    def test_multiple_unsafe_calls_produce_multiple_violations(self, tmp_path: Path):
        """Two distinct unsafe calls in the same file produce two violations."""
        source = """
            import os
            import subprocess

            def bad_a():
                os.system("ls")

            def bad_b():
                subprocess.Popen(["ls"])
        """
        tree = _parse(source, tmp_path / "multi_unsafe.py")
        violations = _check_safety_boundaries(tree, tmp_path / "multi_unsafe.py")
        assert len(violations) == 2
        assert all(v["severity"] == "error" for v in violations)
        assert all(v["check"] == "safetyBoundaries" for v in violations)


# ---------------------------------------------------------------------------
# verify_project — integration tests
# ---------------------------------------------------------------------------

class TestVerifyProject:
    """Integration tests for verify_project using tmp_path real files."""

    @pytest.mark.asyncio
    async def test_empty_directory_produces_no_violations(self, tmp_path: Path):
        """An empty directory scanned with all checks produces ok=True, no violations."""
        with patch(
            "src.tools.optimization.verifier._collect_python_files",
            return_value=[],
        ):
            result = await verify_project(
                scope={"path": str(tmp_path)},
                checks=["responseContract", "safetyBoundaries"],
            )

        assert result["ok"] is True
        assert result["violations"] == []
        assert result["recommendations"] == []
        assert result["level"] == "l5"

    @pytest.mark.asyncio
    async def test_clean_file_produces_ok_true(self, tmp_path: Path):
        """A file with a correct @tool -> str function produces ok=True."""
        clean_file = tmp_path / "clean_tool.py"
        clean_file.write_text(
            textwrap.dedent("""
                @tool
                def my_tool(query: str) -> str:
                    return '{}'
            """),
            encoding="utf-8",
        )

        with patch(
            "src.tools.optimization.verifier._collect_python_files",
            return_value=[clean_file],
        ):
            result = await verify_project(
                scope={"path": str(tmp_path)},
                checks=["responseContract", "safetyBoundaries"],
            )

        assert result["ok"] is True
        assert result["violations"] == []

    @pytest.mark.asyncio
    async def test_mixed_files_aggregate_violations_correctly(self, tmp_path: Path):
        """Mixed good and bad files: violations are aggregated from all bad files."""
        good_file = tmp_path / "good.py"
        good_file.write_text(
            textwrap.dedent("""
                @tool
                def good_tool() -> str:
                    return '{}'
            """),
            encoding="utf-8",
        )

        bad_contract_file = tmp_path / "bad_contract.py"
        bad_contract_file.write_text(
            textwrap.dedent("""
                @tool
                def bad_tool() -> dict:
                    return {}
            """),
            encoding="utf-8",
        )

        bad_safety_file = tmp_path / "bad_safety.py"
        bad_safety_file.write_text(
            textwrap.dedent("""
                import os

                def unsafe():
                    os.system("rm -rf /")
            """),
            encoding="utf-8",
        )

        with patch(
            "src.tools.optimization.verifier._collect_python_files",
            return_value=[good_file, bad_contract_file, bad_safety_file],
        ):
            result = await verify_project(
                scope={"path": str(tmp_path)},
                checks=["responseContract", "safetyBoundaries"],
            )

        assert result["ok"] is False
        assert len(result["violations"]) == 2

        checks_found = {v["check"] for v in result["violations"]}
        assert "responseContract" in checks_found
        assert "safetyBoundaries" in checks_found

        assert len(result["recommendations"]) == 2

    @pytest.mark.asyncio
    async def test_syntax_error_file_is_skipped_without_crash(self, tmp_path: Path):
        """A file with a syntax error must be silently skipped — verify_project must not raise."""
        invalid_file = tmp_path / "broken.py"
        invalid_file.write_text(
            "def broken(:\n    pass\n",
            encoding="utf-8",
        )

        clean_file = tmp_path / "clean.py"
        clean_file.write_text(
            textwrap.dedent("""
                @tool
                def valid_tool() -> str:
                    return '{}'
            """),
            encoding="utf-8",
        )

        with patch(
            "src.tools.optimization.verifier._collect_python_files",
            return_value=[invalid_file, clean_file],
        ):
            result = await verify_project(
                scope={"path": str(tmp_path)},
                checks=["responseContract", "safetyBoundaries"],
            )

        # The clean file produces no violations; broken file is skipped
        assert result["ok"] is True
        assert result["violations"] == []

    @pytest.mark.asyncio
    async def test_checks_run_field_reflects_requested_checks(self, tmp_path: Path):
        """The checksRun field in the result must match the checks argument exactly."""
        with patch(
            "src.tools.optimization.verifier._collect_python_files",
            return_value=[],
        ):
            result = await verify_project(
                scope={"path": str(tmp_path)},
                checks=["responseContract"],
            )

        assert result["checksRun"] == ["responseContract"]

    @pytest.mark.asyncio
    async def test_only_requested_check_runs(self, tmp_path: Path):
        """When only safetyBoundaries is requested, responseContract violations are not reported."""
        file_with_bad_contract = tmp_path / "bad_contract.py"
        file_with_bad_contract.write_text(
            textwrap.dedent("""
                @tool
                def bad_tool() -> dict:
                    return {}
            """),
            encoding="utf-8",
        )

        with patch(
            "src.tools.optimization.verifier._collect_python_files",
            return_value=[file_with_bad_contract],
        ):
            result = await verify_project(
                scope={"path": str(tmp_path)},
                checks=["safetyBoundaries"],
            )

        # safetyBoundaries passes; responseContract was not requested
        assert result["ok"] is True
        assert result["violations"] == []
