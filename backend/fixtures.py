"""Inspectable paired demo snapshots, shared with the evaluation harness."""

import json
from pathlib import Path

from backend.github import Snapshot
from backend.repository import content_candidate

FIXTURES = Path(__file__).resolve().parents[1] / "evaluation" / "fixtures.json"


def demo_snapshot(name: str) -> Snapshot:
    definition = json.loads(FIXTURES.read_text(encoding="utf-8"))[name]
    snapshot = definition["files"]
    files = {path: source for path, source in snapshot.items() if content_candidate(path)}
    repository = definition.get("repository", f"demo/python-{name}")
    return Snapshot(repository, "main", "", 0, files, tuple(sorted(snapshot)), True, 0)
