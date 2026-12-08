"""Evidence-only rules. Evidence consists of fixed descriptions and source locations."""

import ast
import re
from dataclasses import dataclass
from pathlib import PurePosixPath

from backend.github import Snapshot
from backend.repository import MANIFEST_LANGUAGES, classify_path, is_requirements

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
    "SEC003": Rule(
        "security",
        "medium",
        "Tracked environment file",
        "The repository index contains an environment file outside recognized template conventions.",
        "Review for secret API keys, tokens, or passwords. Rotate exposed credentials and keep secrets in the deployment secret store.",
        "Environment files often hold deployment settings. A tracked path warrants a review for secrets.",
        "secrets",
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
        "The repository index contains no recognized test file or source file under a test directory.",
        "Add automated tests and run them in CI.",
        "The scan found no tests in conventional locations to review for regression coverage.",
        "testing",
    ),
    "DPL001": Rule(
        "deployment",
        "medium",
        "No recognized deployment file",
        "The repository index has no recognized deployment file.",
        "Add a versioned runtime definition with a clear start command.",
        "Without a recognizable runtime definition, readers have fewer clues about how to reproduce a release.",
        "docker",
    ),
    "DPL002": Rule(
        "deployment",
        "low",
        "No recognized CI configuration",
        "The repository index contains no recognized automation workflow or CI configuration.",
        "Run tests and a build on pull requests.",
        "The scan found no versioned configuration for repeatable checks.",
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
        "The index has no dependency or build manifest among the checked ecosystem conventions.",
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


@dataclass(frozen=True)
class Analysis:
    findings: list[Finding]
    assessed: set[str]
    evidence: dict[str, list[str]]
    languages: tuple[str, ...]
    python_files: int
    parsed_python_files: int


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


def analyze(snapshot: Snapshot) -> Analysis:
    evidence = {
        kind: []
        for kind in ("documentation", "testing", "dependencies", "deployment", "ci", "environment")
    }
    languages = set()
    for path in snapshot.indexed_paths:
        language, kinds = classify_path(path)
        if language:
            languages.add(language)
        for kind in kinds:
            evidence[kind].append(path)

    found = []
    python_files = 0
    for path, source in snapshot.files.items():
        name = PurePosixPath(path).name.lower()
        if name.endswith(".py"):
            python_files += 1
            found.extend(python_findings(path, source))
        if is_requirements(name):
            for line, entry in enumerate(source.splitlines(), 1):
                if BARE_REQUIREMENT.fullmatch(entry):
                    found.append(finding("DEP002", path, line))

    parsed_python = python_files - sum(item.rule_id == "QLT002" for item in found)
    assessed = set()
    if python_files:
        assessed.add("quality")
    if parsed_python:
        assessed.update(("security", "reliability"))

    found.extend(finding("SEC003", path) for path in evidence["environment"])
    if snapshot.tree_complete:
        assessed.update(("security", "documentation"))
        checks = {"documentation": "DOC001"}
        if languages or evidence["dependencies"]:
            checks.update({"testing": "TST001", "deployment": "DPL001", "ci": "DPL002"})
        if languages & MANIFEST_LANGUAGES:
            checks["dependencies"] = "DEP001"
        found.extend(finding(rule_id) for kind, rule_id in checks.items() if not evidence[kind])
        assessed.update(RULES[rule_id].category for rule_id in checks.values())
        assessed.update(
            kind for kind in ("dependencies", "testing", "deployment") if evidence[kind]
        )
        if evidence["ci"]:
            assessed.add("deployment")

    assessed.update(item.category for item in found)
    return Analysis(
        sorted(
            set(found),
            key=lambda item: (-PENALTIES[item.severity], item.rule_id, item.path, item.line or 0),
        ),
        assessed,
        evidence,
        tuple(sorted(languages)),
        python_files,
        parsed_python,
    )


def score(analysis: Analysis) -> dict:
    distinct = {(item.rule_id, item.path) for item in analysis.findings}
    deductions = {category: 0 for category in WEIGHTS}
    for rule_id, _ in distinct:
        rule = RULES[rule_id]
        deductions[rule.category] += PENALTIES[rule.severity]

    categories = {}
    weighted = total_weight = 0
    for category, weight in WEIGHTS.items():
        value = None
        if category in analysis.assessed:
            value = max(0, 100 - deductions[category])
            weighted += value * weight
            total_weight += weight
        categories[category] = {"score": value, "weight": weight}
    overall = (weighted + total_weight // 2) // total_weight if total_weight else None
    return {"overall": overall, "categories": categories, "version": 2}
