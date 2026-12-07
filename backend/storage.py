"""Bounded SQLite storage for derived audit reports."""

import json
import sqlite3
import time
from contextlib import closing
from pathlib import Path

MAX_REPORTS = 1000
MAX_AGE_SECONDS = 7 * 24 * 60 * 60


class ReportStore:
    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS reports "
                "(id TEXT PRIMARY KEY, created REAL NOT NULL, payload TEXT NOT NULL)"
            )
            db.execute("CREATE INDEX IF NOT EXISTS reports_created ON reports (created DESC)")

    def connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=3)

    def put(self, report: dict) -> None:
        now = time.time()
        with closing(self.connect()) as db, db:
            db.execute(
                "INSERT INTO reports (id, created, payload) VALUES (?, ?, ?)",
                (report["id"], now, json.dumps(report)),
            )
            db.execute("DELETE FROM reports WHERE created < ?", (now - MAX_AGE_SECONDS,))
            db.execute(
                "DELETE FROM reports WHERE id IN "
                "(SELECT id FROM reports ORDER BY created DESC LIMIT -1 OFFSET ?)",
                (MAX_REPORTS,),
            )

    def get(self, report_id: str) -> dict | None:
        with closing(self.connect()) as db:
            row = db.execute(
                "SELECT payload FROM reports WHERE id = ? AND created >= ?",
                (report_id, time.time() - MAX_AGE_SECONDS),
            ).fetchone()
        return json.loads(row[0]) if row else None
