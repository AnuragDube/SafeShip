"""Recognize repository conventions from paths without interpreting repository code."""

import re
from pathlib import PurePosixPath

EXCLUDED = {".venv", "venv", "vendor", "node_modules", "site-packages", "__pycache__"}
LANGUAGES = {
    ".c": "C",
    ".cc": "C++",
    ".cpp": "C++",
    ".cxx": "C++",
    ".cs": "C#",
    ".dart": "Dart",
    ".ex": "Elixir",
    ".exs": "Elixir",
    ".fs": "F#",
    ".go": "Go",
    ".hs": "Haskell",
    ".java": "Java",
    ".jl": "Julia",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".kt": "Kotlin",
    ".kts": "Kotlin",
    ".lua": "Lua",
    ".php": "PHP",
    ".ps1": "PowerShell",
    ".py": "Python",
    ".r": "R",
    ".rb": "Ruby",
    ".rs": "Rust",
    ".scala": "Scala",
    ".sh": "Shell",
    ".sql": "SQL",
    ".swift": "Swift",
    ".tf": "Terraform",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".mts": "TypeScript",
    ".cts": "TypeScript",
    ".vue": "Vue",
    ".svelte": "Svelte",
    ".zig": "Zig",
}
MANIFEST_LANGUAGES = {
    "C#",
    "Dart",
    "Elixir",
    "F#",
    "Go",
    "Haskell",
    "Java",
    "JavaScript",
    "Julia",
    "Kotlin",
    "PHP",
    "Python",
    "Ruby",
    "Rust",
    "Scala",
    "Swift",
    "TypeScript",
    "Vue",
    "Svelte",
    "Zig",
}
MANIFESTS = {
    "pyproject.toml",
    "pipfile",
    "pipfile.lock",
    "poetry.lock",
    "uv.lock",
    "setup.py",
    "setup.cfg",
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
    "gradle.lockfile",
    "libs.versions.toml",
    "build.sbt",
    "package.json",
    "package-lock.json",
    "npm-shrinkwrap.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "bun.lock",
    "deno.json",
    "deno.jsonc",
    "deno.lock",
    "go.mod",
    "go.sum",
    "cargo.toml",
    "cargo.lock",
    "gemfile",
    "gemfile.lock",
    "composer.json",
    "composer.lock",
    "packages.config",
    "pubspec.yaml",
    "pubspec.lock",
    "package.swift",
    "package.resolved",
    "mix.exs",
    "mix.lock",
    "project.toml",
    "manifest.toml",
    "cabal.project",
    "stack.yaml",
    "cmakelists.txt",
    "conanfile.txt",
    "conanfile.py",
    "vcpkg.json",
    "build.zig",
    "build.zig.zon",
}
DEPLOYMENT = {
    "dockerfile",
    "containerfile",
    "procfile",
    "railway.json",
    "railway.toml",
    "render.yaml",
    "compose.yaml",
    "compose.yml",
    "docker-compose.yml",
    "docker-compose.yaml",
    "vercel.json",
    "netlify.toml",
    "fly.toml",
    "app.yaml",
}
CI_FILES = {
    ".gitlab-ci.yml",
    ".gitlab-ci.yaml",
    ".circleci/config.yml",
    ".circleci/config.yaml",
    "azure-pipelines.yml",
    "azure-pipelines.yaml",
    "bitbucket-pipelines.yml",
    "jenkinsfile",
}
TEST_FILE = re.compile(r"(?:^test_|_test$|[._-](?:test|spec)s?$)", re.IGNORECASE)
JVM_TEST_FILE = re.compile(r"(?:Test|Tests|TestCase|IT)$|^Test[A-Z]")
TEST_DIRS = {"test", "tests", "spec", "specs", "__tests__"}


def safe_path(path: str) -> bool:
    return all(
        part not in {"", ".", ".."}
        and "\\" not in part
        and part.lower() not in EXCLUDED
        and part.isprintable()
        for part in path.split("/")
    )


def is_requirements(name: str) -> bool:
    return name.startswith("requirements") and name.endswith(".txt")


def content_candidate(path: str) -> bool:
    name = PurePosixPath(path).name.lower()
    return name.endswith(".py") or is_requirements(name)


def classify_path(path: str) -> tuple[str | None, tuple[str, ...]]:
    """Return the source language and evidence kinds recognized from a safe path."""
    location = PurePosixPath(path)
    name, suffix = location.name.lower(), location.suffix.lower()
    language = LANGUAGES.get(suffix)
    evidence = []
    if len(location.parts) == 1 and re.fullmatch(r"readme(?:\.[^/]+)?", name):
        evidence.append("documentation")
    if (
        name in MANIFESTS
        or is_requirements(name)
        or suffix in {".csproj", ".fsproj", ".vbproj", ".cabal", ".gemspec"}
    ):
        evidence.append("dependencies")
    if (
        name in DEPLOYMENT or name.startswith(("dockerfile.", "containerfile."))
    ) and ".devcontainer" not in path.lower().split("/"):
        evidence.append("deployment")
    lower_path = path.lower()
    if lower_path in CI_FILES or (
        lower_path.startswith(".github/workflows/") and suffix in {".yml", ".yaml"}
    ):
        evidence.append("ci")
    if language or suffix == ".feature":
        test_name = TEST_FILE.search(location.stem)
        jvm_test = suffix in {".java", ".kt", ".scala"} and JVM_TEST_FILE.search(location.stem)
        if (
            test_name
            or jvm_test
            or TEST_DIRS.intersection(part.lower() for part in location.parts[:-1])
        ):
            evidence.append("testing")
    if (name == ".env" or name.startswith(".env.")) and not (
        {"example", "sample", "template", "dist"} & set(name.split("."))
    ):
        evidence.append("environment")
    return language, tuple(evidence)
