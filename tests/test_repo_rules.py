"""Enforce reference-repository isolation and attribution comments."""

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _is_sys_path(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Attribute) and node.attr == "path"
        and isinstance(node.value, ast.Name) and node.value.id == "sys"
    )


# Built from parts so this file's own source never matches the string-literal rule.
FORBIDDEN_STRINGS = ("UT-DOM" + "_Project", "PYTHON" + "PATH")


def _violations(source: str) -> list[int]:
    violations = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [alias.name for alias in node.names]
            if isinstance(node, ast.ImportFrom):
                names.append(node.module or "")
                if node.module == "sys" and "path" in names:
                    violations.append(node.lineno)
            if any(token in name.lower() for name in names
                   for token in ("egks", "fgdn", "ut-dom", "ut_dom")):
                violations.append(node.lineno)
        if isinstance(node, ast.Call):
            if any(_is_sys_path(n) for n in ast.walk(node.func)):
                violations.append(node.lineno)
            func = node.func
            if isinstance(func, ast.Attribute) and func.attr == "addsitedir":
                violations.append(node.lineno)
        if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(_is_sys_path(n) for target in targets for n in ast.walk(target)):
                violations.append(node.lineno)
        if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                and any(token in node.value for token in FORBIDDEN_STRINGS)):
            violations.append(node.lineno)
    return violations


def test_no_ut_dom_imports() -> None:
    violations = {
        str(path.relative_to(ROOT)): lines
        for folder in ("src", "scripts", "tests") for path in (ROOT / folder).rglob("*.py")
        if (lines := _violations(path.read_text(encoding="utf-8")))
    }
    assert not violations, violations


@pytest.mark.parametrize("source", [
    "import knowledge.egks.contracts", "from memory.fgdn import core",
    "import ut_dom", "from package import egks", "from ut_dom.contracts import Record",
    "sys.path.append('x')", "sys.path.clear()", "sys.path = []",
    "sys.path[0] = 'x'", "sys.path += ['x']", "sys.path: list[str] = []",
    "from sys import path", "import site; site.addsitedir('x')",
    "spec_from_file_location('m', r'C:/AI Model/" + "UT-DOM" + "_Project/x.py')",
    "os.environ['PYTHON" + "PATH'] = 'x'",
])
def test_repo_rule_scanner_rejects_forbidden_code(source: str) -> None:
    assert _violations(source)


def test_contract_citations() -> None:
    source = (ROOT / "src/unwrapathon/contracts.py").read_text(encoding="utf-8")
    for comment in (
        "# Shape borrowed from UT-DOM src/knowledge/egks/contracts.py:97–135 (EvidenceRecord).",
        "# Names borrowed from UT-DOM src/knowledge/egks/contracts.py:59–75 (TrustBreakdown).",
        "# Shape borrowed from UT-DOM src/knowledge/egks/contracts.py:39, 413–430 (VerificationVerdict, VerificationResult).",
        "# Shape borrowed from UT-DOM src/knowledge/egks/contracts.py:413–430 (VerificationResult).",
    ):
        assert comment in source
