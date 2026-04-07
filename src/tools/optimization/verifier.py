"""
L5-OPT Verifier
===============
Runs acceptance gates and compliance checks via static analysis.
No tools are invoked — all checks are performed by inspecting AST nodes and type hints.
"""
import ast
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.utils import get_logger
from src.utils.shared_helpers import get_project_root

logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

async def verify_project(scope: Dict[str, Any], checks: List[str]) -> Dict[str, Any]:
    """
    Runs the L5 verification suite using static analysis only.

    Scans Python files under the path specified in ``scope["path"]`` and
    reports violations for each requested check.  No tool is ever invoked at
    runtime — analysis is performed purely on AST nodes and return-type hints.

    Args:
        scope: Must contain key ``"path"`` (str) — directory or file to scan,
               relative to the project root.
        checks: List of check identifiers to run.  Supported values:
                ``"responseContract"`` — every ``@tool``-decorated function must
                annotate its return type as ``str``.
                ``"safetyBoundaries"`` — tool files must not use unsafe
                subprocess/shell execution.

    Returns:
        Dict with keys:
            ok (bool): True when zero violations were found.
            level (str): Always "l5".
            checksRun (List[str]): The requested check identifiers.
            violations (List[Dict]): One entry per violation found.
            recommendations (List[str]): Human-readable remediation hints.
    """
    results: Dict[str, Any] = {
        "ok": True,
        "level": "l5",
        "checksRun": checks,
        "violations": [],
        "recommendations": [],
    }

    scope_path = scope.get("path", ".")
    python_files = _collect_python_files(scope_path)

    for file_path in python_files:
        source = _read_source(file_path)
        if source is None:
            continue

        tree = _parse_ast(file_path, source)
        if tree is None:
            continue

        if "responseContract" in checks:
            violations = _check_response_contract(tree, file_path)
            results["violations"].extend(violations)

        if "safetyBoundaries" in checks:
            violations = _check_safety_boundaries(tree, file_path)
            results["violations"].extend(violations)

    if results["violations"]:
        results["ok"] = False
        results["recommendations"] = _build_recommendations(results["violations"])

    logger.info(
        "verify_project completed",
        extra={
            "scope_path": scope_path,
            "checks": checks,
            "files_scanned": len(python_files),
            "violation_count": len(results["violations"]),
        },
    )
    return results


# ---------------------------------------------------------------------------
# Check 1: responseContract — tool functions must annotate return type as str
# ---------------------------------------------------------------------------

def _check_response_contract(
    tree: ast.AST, file_path: Path
) -> List[Dict[str, Any]]:
    """
    Inspects every function decorated with ``@*.tool()`` or ``@tool`` and
    verifies that its return annotation is ``str``.

    A missing annotation is reported as a warning-level violation (the tool
    may still be correct, but the contract is unverifiable).  A present
    annotation that is not ``str`` is reported as an error.
    """
    violations: List[Dict[str, Any]] = []
    project_root = _get_safe_project_root()

    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if not _has_tool_decorator(node):
            continue

        return_annotation = node.returns
        relative_path = _relative_path(file_path, project_root)

        if return_annotation is None:
            violations.append(
                _make_violation(
                    check="responseContract",
                    severity="warning",
                    file=relative_path,
                    line=node.lineno,
                    function=node.name,
                    message=(
                        f"Tool '{node.name}' has no return type annotation. "
                        "Expected '-> str' (serialised JSON envelope)."
                    ),
                )
            )
        elif not _annotation_is_str(return_annotation):
            actual = ast.unparse(return_annotation)
            violations.append(
                _make_violation(
                    check="responseContract",
                    severity="error",
                    file=relative_path,
                    line=node.lineno,
                    function=node.name,
                    message=(
                        f"Tool '{node.name}' returns '{actual}' instead of 'str'. "
                        "All tool functions must return a serialised JSON envelope (str)."
                    ),
                )
            )

    return violations


# ---------------------------------------------------------------------------
# Check 2: safetyBoundaries — forbid unsafe subprocess/shell calls in tool files
# ---------------------------------------------------------------------------

_UNSAFE_CALL_PATTERNS: List[Dict[str, Any]] = [
    {"module": "os",         "attr": "system",        "risk": "shell injection"},
    {"module": "os",         "attr": "popen",         "risk": "shell injection"},
    {"module": "subprocess", "attr": "call",          "risk": "unsafe subprocess"},
    {"module": "subprocess", "attr": "run",           "risk": "unsafe subprocess"},
    {"module": "subprocess", "attr": "Popen",         "risk": "unsafe subprocess"},
    {"module": "subprocess", "attr": "check_output",  "risk": "unsafe subprocess"},
    {"module": "subprocess", "attr": "check_call",    "risk": "unsafe subprocess"},
]

def _check_safety_boundaries(
    tree: ast.AST, file_path: Path
) -> List[Dict[str, Any]]:
    """
    Walks the AST looking for calls that are known to execute arbitrary shell
    commands (``os.system``, ``subprocess.*``).  These are forbidden inside
    tool files per the L5 ``strict_validation`` invariant.
    """
    violations: List[Dict[str, Any]] = []
    project_root = _get_safe_project_root()
    relative_path = _relative_path(file_path, project_root)

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue

        matched_risk = _match_unsafe_call(node)
        if matched_risk is None:
            continue

        violations.append(
            _make_violation(
                check="safetyBoundaries",
                severity="error",
                file=relative_path,
                line=node.lineno,
                function=None,
                message=(
                    f"Detected unsafe execution ({matched_risk}) at line "
                    f"{node.lineno}. Use sandboxed helpers or remove this call."
                ),
            )
        )

    return violations


def _match_unsafe_call(node: ast.Call) -> Optional[str]:
    """Returns the risk description if ``node`` matches a forbidden call, else None."""
    func = node.func

    # Pattern: attribute access — e.g. os.system(...) or subprocess.run(...)
    if isinstance(func, ast.Attribute):
        for pattern in _UNSAFE_CALL_PATTERNS:
            attr_matches = func.attr == pattern["attr"]
            value_matches = (
                isinstance(func.value, ast.Name) and func.value.id == pattern["module"]
            )
            if attr_matches and value_matches:
                return pattern["risk"]

    # Pattern: direct name call after ``from subprocess import run`` style imports
    if isinstance(func, ast.Name):
        for pattern in _UNSAFE_CALL_PATTERNS:
            if func.id == pattern["attr"]:
                return pattern["risk"]

    return None


# ---------------------------------------------------------------------------
# Helpers — AST utilities
# ---------------------------------------------------------------------------

def _has_tool_decorator(node: ast.FunctionDef) -> bool:
    """Returns True if the function has a ``@*.tool()`` or ``@tool`` decorator."""
    for decorator in node.decorator_list:
        # @mcp_server.tool()  →  Call(func=Attribute(attr='tool'))
        if isinstance(decorator, ast.Call):
            inner = decorator.func
            if isinstance(inner, ast.Attribute) and inner.attr == "tool":
                return True
            if isinstance(inner, ast.Name) and inner.id == "tool":
                return True
        # @tool  (bare name)
        if isinstance(decorator, ast.Attribute) and decorator.attr == "tool":
            return True
        if isinstance(decorator, ast.Name) and decorator.id == "tool":
            return True
    return False


def _annotation_is_str(node: ast.expr) -> bool:
    """Returns True if the AST annotation node represents the built-in ``str`` type."""
    # -> str
    if isinstance(node, ast.Name) and node.id == "str":
        return True
    # -> "str"  (string-quoted forward reference)
    if isinstance(node, ast.Constant) and node.value == "str":
        return True
    return False


# ---------------------------------------------------------------------------
# Helpers — file I/O
# ---------------------------------------------------------------------------

def _collect_python_files(scope_path: str) -> List[Path]:
    """Returns all .py files under scope_path, resolved relative to project root."""
    try:
        root = get_project_root()
        target = (root / scope_path).resolve()
        if target.is_file() and target.suffix == ".py":
            return [target]
        if target.is_dir():
            return sorted(target.rglob("*.py"))
        logger.warning(
            "verify_project: scope path does not exist or is not a Python file/directory",
            extra={"scope_path": scope_path, "resolved": str(target)},
        )
        return []
    except Exception as exc:
        logger.error(
            "verify_project: failed to collect Python files",
            extra={"scope_path": scope_path, "error": str(exc)},
        )
        return []


def _read_source(file_path: Path) -> Optional[str]:
    """Reads file source, returning None on I/O error."""
    try:
        return file_path.read_text(encoding="utf-8", errors="ignore")
    except Exception as exc:
        logger.warning(
            "verify_project: could not read file",
            extra={"file": str(file_path), "error": str(exc)},
        )
        return None


def _parse_ast(file_path: Path, source: str) -> Optional[ast.AST]:
    """Parses source into an AST, returning None on syntax error."""
    try:
        return ast.parse(source, filename=str(file_path))
    except SyntaxError as exc:
        logger.warning(
            "verify_project: AST parse failed",
            extra={"file": str(file_path), "error": str(exc)},
        )
        return None


def _get_safe_project_root() -> Optional[Path]:
    """Returns project root or None if unavailable."""
    try:
        return get_project_root()
    except Exception:
        return None


def _relative_path(file_path: Path, project_root: Optional[Path]) -> str:
    """Returns a project-relative path string, falling back to the absolute path."""
    if project_root is None:
        return str(file_path)
    try:
        return str(file_path.relative_to(project_root))
    except ValueError:
        return str(file_path)


# ---------------------------------------------------------------------------
# Helpers — output construction
# ---------------------------------------------------------------------------

def _make_violation(
    *,
    check: str,
    severity: str,
    file: str,
    line: int,
    function: Optional[str],
    message: str,
) -> Dict[str, Any]:
    violation: Dict[str, Any] = {
        "check": check,
        "severity": severity,
        "file": file,
        "line": line,
        "message": message,
    }
    if function is not None:
        violation["function"] = function
    return violation


def _build_recommendations(violations: List[Dict[str, Any]]) -> List[str]:
    """Derives a deduplicated set of human-readable remediation hints from violations."""
    hints: List[str] = []
    checks_seen = set()

    for violation in violations:
        check = violation["check"]
        if check in checks_seen:
            continue
        checks_seen.add(check)

        if check == "responseContract":
            hints.append(
                "responseContract: Ensure all @tool functions declare '-> str' and "
                "wrap their return value in format_tool_response() or an equivalent "
                "JSON envelope helper."
            )
        elif check == "safetyBoundaries":
            hints.append(
                "safetyBoundaries: Remove or sandbox all os.system / subprocess calls. "
                "Use approved internal helpers instead of direct shell execution."
            )

    return hints
