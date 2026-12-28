"""STRICTLY READ-ONLY compatibility adapter for legacy operational cyberheal.db.

Opens SQLite with URI `?mode=ro` so it can NEVER modify records, expire pending
approvals, or alter the approved SHA-256 baseline.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any


class LegacySqliteReadOnlyAdapter:
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)

    def _connect(self) -> sqlite3.Connection:
        if not self.db_path.exists():
            raise FileNotFoundError(f"Legacy SQLite database not found: {self.db_path.name}")
        return sqlite3.connect(f"file:{self.db_path.resolve().as_posix()}?mode=ro", uri=True)

    def summary(self) -> dict[str, Any]:
        if not self.db_path.exists():
            return {"status": "MISSING", "read_only": True, "tables": 0, "incidents": 0}
        con = self._connect()
        try:
            integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
            fk_violations = len(con.execute("PRAGMA foreign_key_check").fetchall())
            tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()]
            counts: dict[str, int] = {}
            for t in tables:
                counts[t] = int(con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0])
            sm_cols = {r[1] for r in con.execute("PRAGMA table_info(schema_migrations)").fetchall()}
            desc_col = "name" if "name" in sm_cols else ("description" if "description" in sm_cols else None)
            if desc_col:
                migrations = con.execute(f"SELECT version, {desc_col} FROM schema_migrations ORDER BY version").fetchall()
            else:
                migrations = [(r[0], "") for r in con.execute("SELECT version FROM schema_migrations ORDER BY version").fetchall()]
            approvals = dict(con.execute("SELECT decision, COUNT(*) FROM human_approvals GROUP BY decision").fetchall())
            rows = con.execute("SELECT seq, prev_event_hash, event_hash FROM audit_events ORDER BY seq").fetchall()
            broken = sum(1 for i in range(1, len(rows)) if rows[i][1] != rows[i - 1][2])
            return {
                "status": "HEALTHY" if integrity == "ok" and fk_violations == 0 and broken == 0 else "DEGRADED",
                "read_only": True,
                "size_bytes": self.db_path.stat().st_size,
                "integrity_check": integrity,
                "fk_violations": fk_violations,
                "physical_tables_count": len(tables),
                "table_counts": counts,
                "schema_migrations": [{"version": v, "description": d} for v, d in migrations],
                "approval_counts_without_expiry": approvals,
                "audit_events_count": len(rows),
                "audit_chain_broken_links": broken,
            }
        finally:
            con.close()

    def read_incidents(self, *, limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
        con = self._connect()
        con.row_factory = sqlite3.Row
        try:
            cur = con.execute(
                "SELECT * FROM incidents ORDER BY rowid DESC LIMIT ? OFFSET ?",
                (max(1, min(limit, 500)), max(0, offset)),
            )
            return [dict(r) for r in cur.fetchall()]
        finally:
            con.close()

    def read_audit_events(self, *, limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
        con = self._connect()
        con.row_factory = sqlite3.Row
        try:
            cur = con.execute(
                "SELECT * FROM audit_events ORDER BY seq DESC LIMIT ? OFFSET ?",
                (max(1, min(limit, 500)), max(0, offset)),
            )
            return [dict(r) for r in cur.fetchall()]
        finally:
            con.close()

    def read_approvals(self, *, limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
        con = self._connect()
        con.row_factory = sqlite3.Row
        try:
            cur = con.execute(
                "SELECT approval_id, proposal_id, incident_id, decision, expires_ts, decided_ts FROM human_approvals ORDER BY rowid DESC LIMIT ? OFFSET ?",
                (max(1, min(limit, 500)), max(0, offset)),
            )
            return [dict(r) for r in cur.fetchall()]
        finally:
            con.close()
