"""Inspectable paired demo snapshots, shared with the evaluation harness."""

import json
from pathlib import Path

from backend.github import Snapshot

FIXTURES = Path(__file__).resolve().parents[1] / "evaluation" / "fixtures.json"


def demo_snapshot(name: str) -> Snapshot:
    files = json.loads(FIXTURES.read_text(encoding="utf-8"))[name]["files"]
    return Snapshot(f"demo/python-{name}", "main", "", 0, files, tuple(sorted(files)), True, 0)
