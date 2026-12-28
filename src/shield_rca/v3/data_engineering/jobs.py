"""SQLite-backed processing job metadata & checkpoint/resume store (Phase 9.0D)."""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any

from shield_rca.v2.protected_guard import is_protected_artifact_path
from shield_rca.v3.core.exceptions import V3ProtectedPathError


_DDL = """
CREATE TABLE IF NOT EXISTS de_jobs (
    job_id TEXT PRIMARY KEY,
    adapter_id TEXT NOT NULL,
    status TEXT NOT NULL,
    checkpoint_row INTEGER NOT NULL DEFAULT 0,
    total_rows INTEGER NOT NULL DEFAULT 0,
    provenance_json TEXT,
    error TEXT,
    updated_at TEXT NOT NULL
);
"""


class ProcessingJobStore:
    def __init__(self, db_path: Path):
        resolved = Path(db_path).resolve()
        if is_protected_artifact_path(resolved):
            raise V3ProtectedPathError("Refusing to write data engineering job DB to protected artifact.")
        self.db_path = resolved

    def initialize(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(str(self.db_path)) as con:
            con.executescript(_DDL)
            con.commit()

    def upsert_job(
        self,
        *,
        job_id: str,
        adapter_id: str,
        status: str,
        checkpoint_row: int = 0,
        total_rows: int = 0,
        provenance: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> None:
        self.initialize()
        with sqlite3.connect(str(self.db_path)) as con:
            con.execute(
                """INSERT INTO de_jobs (job_id, adapter_id, status, checkpoint_row, total_rows, provenance_json, error, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(job_id) DO UPDATE SET
                     status=excluded.status,
                     checkpoint_row=excluded.checkpoint_row,
                     total_rows=excluded.total_rows,
                     provenance_json=excluded.provenance_json,
                     error=excluded.error,
                     updated_at=excluded.updated_at""",
                (
                    job_id,
                    adapter_id,
                    status,
                    checkpoint_row,
                    total_rows,
                    json.dumps(provenance) if provenance else None,
                    error,
                    time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                ),
            )
            con.commit()

    def list_jobs(self, limit: int = 50) -> list[dict[str, Any]]:
        if not self.db_path.exists():
            return []
        with sqlite3.connect(f"file:{self.db_path.as_posix()}?mode=ro", uri=True) as con:
            con.row_factory = sqlite3.Row
            rows = con.execute("SELECT * FROM de_jobs ORDER BY updated_at DESC LIMIT ?", (max(1, min(limit, 200)),)).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                if d.get("provenance_json"):
                    try:
                        d["provenance"] = json.loads(d["provenance_json"])
                    except Exception:
                        d["provenance"] = None
                out.append(d)
            return out
