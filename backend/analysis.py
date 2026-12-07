"""Evidence-only rules. Evidence consists of fixed descriptions and source locations."""

import ast
import re
from dataclasses import dataclass
from pathlib import PurePosixPath

from backend.github import DEPLOYMENT, Snapshot, is_manifest

WEIGHTS = {
    "security": 24,
    "quality": 16,
    "testing": 18,
    "deployment": 14,
    "documentation": 9,
    "dependencies": 11,
    "reliability": 8,
}
PENALTIES = {"high": 36, "medium": 20, "low": 9}


@dataclass(frozen=True)
class Rule:
    category: str
    severity: str
    title: str
    evidence: str
    remediation: str
    explanation: str
    guidance: str


RULES = {
    "SEC001": Rule(
        "security",
        "high",
        "Credential-like literal",
        "A non-placeholder string is assigned to a credential-like name. Value redacted.",
        "Review the assignment, rotate any exposed credential, and read it from the environment.",
        "A real credential can remain accessible to anyone who has a copy of the Git history.",
        "secrets",
    ),
    "SEC002": Rule(
        "security",
        "medium",
        "Debug mode enabled",
        "A DEBUG assignment or debug keyword explicitly uses True.",
        "Disable debug mode by default and validate environment-specific settings.",
        "If the production process uses this setting, debug behavior can expose internal diagnostics.",
        "api",
    ),
    "QLT001": Rule(
        "quality",
        "low",
        "Large function",
        "A function spans more than 50 source lines.",
        "Extract cohesive responsibilities and cover the existing behavior with tests.",
        "A long function can be harder to review and test in isolation.",
        "python",
    ),
    "QLT002": Rule(
        "quality",
        "medium",
        "Source does not parse",
        "The scanner could not parse this Python file.",
        "Check the file syntax and declare the project’s supported Python version.",
        "The file’s syntax may be invalid or require a newer Python version than the scanner uses.",
        "python",
    ),
    "TST001": Rule(
        "testing",
        "medium",
        "No conventional test path",
        "The repository index contains no conventional Python test path.",
        "Add automated tests and run them in CI.",
        "The scan found no tests in conventional locations to review for regression coverage.",
        "testing",
    ),
    "DPL001": Rule(
        "deployment",
        "medium",
        "No recognized deployment file",
        "The repository root has no recognized deployment file.",
        "Add a versioned runtime definition with a clear start command.",
        "Without a recognizable runtime definition, readers have fewer clues about how to reproduce a release.",
        "docker",
    ),
    "DPL002": Rule(
        "deployment",
        "low",
        "No GitHub Actions workflow",
        "The repository index has no YAML workflow in .github/workflows/.",
        "Run tests and a build on pull requests.",
        "The scan found no GitHub Actions definition for repeatable checks on this platform.",
        "ci",
    ),
    "DOC001": Rule(
        "documentation",
        "low",
        "No root README",
        "The repository index has no root README.",
        "Document setup, configuration, tests, and deployment.",
        "Readers may need to infer how to set up and verify the repository.",
        "docs",
    ),
    "DEP001": Rule(
        "dependencies",
        "medium",
        "No recognized dependency manifest",
        "The index has no recognized Python dependency manifest.",
        "Declare direct dependencies and commit a reproducible resolution.",
        "A manifest makes it possible to review direct dependencies and reproduce installation.",
        "dependencies",
    ),
    "DEP002": Rule(
        "dependencies",
        "low",
        "Unbounded requirements entry",
        "A requirements entry lists a package without any version constraint.",
        "Record supported versions and use a lockfile for deployment.",
        "Installations can resolve to different versions as packages release updates.",
        "dependencies",
    ),
    "REL001": Rule(
        "reliability",
        "medium",
        "Exception handler silently passes",
        "An exception handler’s only statement is pass.",
        "Handle expected exceptions explicitly and record actionable failure context.",
        "Ignoring an exception can hide a failed operation from callers and logs.",
        "logging",
    ),
}
SECRET_NAME = re.compile(
    r"(?:^|_)(?:password|passwd|secret|token|api_key|private_key)(?:_|$)", re.IGNORECASE
)
BARE_REQUIREMENT = re.compile(r"^\s*[A-Za-z0-9][A-Za-z0-9._-]*(?:\[[\w.,-]+\])?\s*(?:#.*)?$")


@dataclass(frozen=True)
class Finding:
    rule_id: str
    category: str
    severity: str
    title: str
    path: str
    line: int | None
    evidence: str
    explanation: str
    remediation: str


def finding(rule_id: str, path: str = ".", line: int | None = None) -> Finding:
    rule = RULES[rule_id]
    return Finding(
        rule_id,
        rule.category,
        rule.severity,
        rule.title,
        path,
        line,
        rule.evidence,
        rule.explanation,
        rule.remediation,
    )


def assignment_names(node: ast.Assign | ast.AnnAssign) -> list[str]:
    targets = node.targets if isinstance(node, ast.Assign) else [node.target]
    return [
        target.id if isinstance(target, ast.Name) else target.attr
        for target in targets
        if isinstance(target, (ast.Name, ast.Attribute))
    ]


def python_findings(path: str, source: str) -> list[Finding]:
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError) as exc:
        return [finding("QLT002", path, getattr(exc, "lineno", None))]
    found = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Assign, ast.AnnAssign)) and isinstance(node.value, ast.Constant):
            names = assignment_names(node)
            value = node.value.value
            if (
                isinstance(value, str)
                and len(value.strip()) >= 8
                and value.strip().lower()
                not in {
                    "changeme",
                    "change-me",
                    "placeholder",
                    "your-token",
                    "your_password",
                }
                and any(SECRET_NAME.search(name) for name in names)
            ):
                found.append(finding("SEC001", path, node.lineno))
            if value is True and any(name.lower() == "debug" for name in names):
                found.append(finding("SEC002", path, node.lineno))
        if (
            isinstance(node, ast.keyword)
            and node.arg == "debug"
            and (isinstance(node.value, ast.Constant) and node.value.value is True)
        ):
            found.append(finding("SEC002", path, node.lineno))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and (
            node.end_lineno is not None and node.end_lineno - node.lineno + 1 > 50
        ):
            found.append(finding("QLT001", path, node.lineno))
        if (
            isinstance(node, ast.ExceptHandler)
            and len(node.body) == 1
            and isinstance(node.body[0], ast.Pass)
        ):
            found.append(finding("REL001", path, node.lineno))
    return found


def analyze(snapshot: Snapshot) -> list[Finding]:
    found = []
    for path, source in snapshot.files.items():
        name = PurePosixPath(path).name.lower()
        if path.endswith(".py"):
            found.extend(python_findings(path, source))
        if name.startswith("requirements") and name.endswith(".txt"):
            for line, entry in enumerate(source.splitlines(), 1):
                if BARE_REQUIREMENT.fullmatch(entry):
                    found.append(finding("DEP002", path, line))

    if snapshot.tree_complete:
        paths = tuple(path.lower() for path in snapshot.indexed_paths)
        roots = {path for path in paths if "/" not in path}
        checks = {
            "TST001": any(
                re.search(r"(?:^|/)(?:test_[^/]+|[^/]+_test)\.py$", path)
                or ("tests" in path.split("/") and path.endswith(".py"))
                for path in paths
            ),
            "DPL001": bool(roots & DEPLOYMENT),
            "DPL002": any(path.startswith(".github/workflows/") for path in paths),
            "DOC001": any(path.startswith("readme") for path in roots),
            "DEP001": any(is_manifest(path) for path in paths),
        }
        found.extend(finding(rule_id) for rule_id, observed in checks.items() if not observed)

    return sorted(
        set(found),
        key=lambda item: (-PENALTIES[item.severity], item.rule_id, item.path, item.line or 0),
    )


def score(findings: list[Finding]) -> dict:
    categories = {}
    for category, weight in WEIGHTS.items():
        seen = set()
        deductions = 0
        for item in findings:
            key = (item.rule_id, item.path)
            if item.category == category and key not in seen:
                seen.add(key)
                deductions += PENALTIES[item.severity]
        categories[category] = {"score": max(0, 100 - deductions), "weight": weight}
    weighted = sum(item["score"] * item["weight"] for item in categories.values())
    return {"overall": (weighted + 50) // 100, "categories": categories, "version": 1}
