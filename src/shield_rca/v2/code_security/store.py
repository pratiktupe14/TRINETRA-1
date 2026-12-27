"""Isolated WAL SQLite Store for Code Security & Secure Code Healing (Phase 7.4).

Strictly separate from `artifacts/incidents/cyberheal.db`.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

DEFAULT_CODESEC_DB = Path("artifacts/code_security/code_security.db")

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS repositories (
    repo_id TEXT PRIMARY KEY,
    authorized_path TEXT UNIQUE NOT NULL,
    payload_json TEXT NOT NULL,
    updated_ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS findings (
    finding_id TEXT PRIMARY KEY,
    dedup_key TEXT UNIQUE NOT NULL,
    repo_id TEXT NOT NULL,
    severity TEXT NOT NULL,
    status TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    detected_ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS secrets (
    secret_id TEXT PRIMARY KEY,
    fingerprint_sha256 TEXT NOT NULL,
    repo_id TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    detected_ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS dependencies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    repo_id TEXT NOT NULL,
    name TEXT NOT NULL,
    ecosystem TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    updated_ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS sboms (
    sbom_id TEXT PRIMARY KEY,
    repo_id TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS patches (
    patch_id TEXT PRIMARY KEY,
    repo_id TEXT NOT NULL,
    state TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS repair_runs (
    run_id TEXT PRIMARY KEY,
    patch_id TEXT NOT NULL,
    status TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS rollbacks (
    rollback_id TEXT PRIMARY KEY,
    patch_id TEXT NOT NULL,
    status TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_events (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT NOT NULL,
    entity_id TEXT,
    detail TEXT NOT NULL,
    created_ts REAL NOT NULL
);
"""


class CodeSecurityStore:
    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = Path(db_path or os.getenv("TRINETRA_CODESEC_DB_PATH") or DEFAULT_CODESEC_DB)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        with self._conn() as con:
            con.executescript(SCHEMA_SQL)

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        con = sqlite3.connect(str(self.db_path), timeout=10.0)
        con.row_factory = sqlite3.Row
        try:
            con.execute("PRAGMA journal_mode=WAL;")
            yield con
            con.commit()
        finally:
            con.close()

    def audit(self, event_type: str, entity_id: str | None, detail: str) -> None:
        with self._lock, self._conn() as con:
            con.execute(
                "INSERT INTO audit_events (event_type, entity_id, detail, created_ts) VALUES (?,?,?,?)",
                (event_type, entity_id, detail[:500], time.time()),
            )

    def save_repository(self, repo: dict[str, Any]) -> None:
        with self._lock, self._conn() as con:
            con.execute(
                "INSERT INTO repositories (repo_id, authorized_path, payload_json, updated_ts) VALUES (?,?,?,?) "
                "ON CONFLICT(authorized_path) DO UPDATE SET payload_json=excluded.payload_json, updated_ts=excluded.updated_ts",
                (repo["repo_id"], repo["authorized_path"], json.dumps(repo), time.time()),
            )

    def list_repositories(self) -> list[dict[str, Any]]:
        with self._lock, self._conn() as con:
            return [json.loads(r["payload_json"]) for r in con.execute("SELECT payload_json FROM repositories ORDER BY updated_ts DESC").fetchall()]

    def get_repository(self, repo_id: str) -> dict[str, Any] | None:
        with self._lock, self._conn() as con:
            row = con.execute("SELECT payload_json FROM repositories WHERE repo_id=?", (repo_id,)).fetchone()
            return json.loads(row["payload_json"]) if row else None

    def save_finding(self, f: dict[str, Any]) -> tuple[dict[str, Any], bool]:
        dkey = f["dedup_key"]
        with self._lock, self._conn() as con:
            ex = con.execute("SELECT payload_json FROM findings WHERE dedup_key=?", (dkey,)).fetchone()
            if ex:
                return json.loads(ex["payload_json"]), True
            con.execute(
                "INSERT INTO findings (finding_id, dedup_key, repo_id, severity, status, payload_json, detected_ts) VALUES (?,?,?,?,?,?,?)",
                (f["finding_id"], dkey, f["repo_id"], f["severity"], f["status"], json.dumps(f), float(f["detected_ts"])),
            )
            return f, False

    def list_findings(self, limit: int = 200) -> list[dict[str, Any]]:
        with self._lock, self._conn() as con:
            return [json.loads(r["payload_json"]) for r in con.execute("SELECT payload_json FROM findings ORDER BY detected_ts DESC LIMIT ?", (limit,)).fetchall()]

    def get_finding(self, finding_id: str) -> dict[str, Any] | None:
        with self._lock, self._conn() as con:
            row = con.execute("SELECT payload_json FROM findings WHERE finding_id=?", (finding_id,)).fetchone()
            return json.loads(row["payload_json"]) if row else None

    def save_secret(self, s: dict[str, Any]) -> None:
        with self._lock, self._conn() as con:
            ex = con.execute("SELECT 1 FROM secrets WHERE fingerprint_sha256=? AND repo_id=?", (s["fingerprint_sha256"], s["repo_id"])).fetchone()
            if ex:
                return
            con.execute(
                "INSERT INTO secrets (secret_id, fingerprint_sha256, repo_id, payload_json, detected_ts) VALUES (?,?,?,?,?)",
                (s["secret_id"], s["fingerprint_sha256"], s["repo_id"], json.dumps(s), float(s["detected_ts"])),
            )

    def list_secrets(self, limit: int = 200) -> list[dict[str, Any]]:
        with self._lock, self._conn() as con:
            return [json.loads(r["payload_json"]) for r in con.execute("SELECT payload_json FROM secrets ORDER BY detected_ts DESC LIMIT ?", (limit,)).fetchall()]

    def replace_dependencies(self, repo_id: str, deps: list[dict[str, Any]]) -> None:
        now = time.time()
        with self._lock, self._conn() as con:
            con.execute("DELETE FROM dependencies WHERE repo_id=?", (repo_id,))
            for d in deps:
                con.execute(
                    "INSERT INTO dependencies (repo_id, name, ecosystem, payload_json, updated_ts) VALUES (?,?,?,?,?)",
                    (repo_id, d["name"], d["ecosystem"], json.dumps(d), now),
                )

    def list_dependencies(self, limit: int = 300) -> list[dict[str, Any]]:
        with self._lock, self._conn() as con:
            return [json.loads(r["payload_json"]) for r in con.execute("SELECT payload_json FROM dependencies ORDER BY id DESC LIMIT ?", (limit,)).fetchall()]

    def save_sbom(self, sbom: dict[str, Any]) -> None:
        with self._lock, self._conn() as con:
            con.execute(
                "INSERT INTO sboms (sbom_id, repo_id, payload_json, created_ts) VALUES (?,?,?,?)",
                (sbom["sbom_id"], sbom["repo_id"], json.dumps(sbom), time.time()),
            )

    def list_sboms(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock, self._conn() as con:
            return [json.loads(r["payload_json"]) for r in con.execute("SELECT payload_json FROM sboms ORDER BY created_ts DESC LIMIT ?", (limit,)).fetchall()]

    def save_patch(self, patch: dict[str, Any]) -> None:
        with self._lock, self._conn() as con:
            con.execute(
                "INSERT INTO patches (patch_id, repo_id, state, payload_json, created_ts) VALUES (?,?,?,?,?) "
                "ON CONFLICT(patch_id) DO UPDATE SET state=excluded.state, payload_json=excluded.payload_json",
                (patch["patch_id"], patch["repo_id"], patch["state"], json.dumps(patch), float(patch["created_ts"])),
            )

    def get_patch(self, patch_id: str) -> dict[str, Any] | None:
        with self._lock, self._conn() as con:
            row = con.execute("SELECT payload_json FROM patches WHERE patch_id=?", (patch_id,)).fetchone()
            return json.loads(row["payload_json"]) if row else None

    def list_patches(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock, self._conn() as con:
            return [json.loads(r["payload_json"]) for r in con.execute("SELECT payload_json FROM patches ORDER BY created_ts DESC LIMIT ?", (limit,)).fetchall()]

    def save_repair_run(self, run: dict[str, Any]) -> None:
        with self._lock, self._conn() as con:
            con.execute(
                "INSERT INTO repair_runs (run_id, patch_id, status, payload_json, created_ts) VALUES (?,?,?,?,?)",
                (run["run_id"], run["patch_id"], run["status"], json.dumps(run), time.time()),
            )

    def list_repair_runs(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock, self._conn() as con:
            return [json.loads(r["payload_json"]) for r in con.execute("SELECT payload_json FROM repair_runs ORDER BY created_ts DESC LIMIT ?", (limit,)).fetchall()]

    def save_rollback(self, rb: dict[str, Any]) -> None:
        with self._lock, self._conn() as con:
            con.execute(
                "INSERT INTO rollbacks (rollback_id, patch_id, status, payload_json, created_ts) VALUES (?,?,?,?,?)",
                (rb["rollback_id"], rb["patch_id"], rb["status"], json.dumps(rb), time.time()),
            )

    def list_rollbacks(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock, self._conn() as con:
            return [json.loads(r["payload_json"]) for r in con.execute("SELECT payload_json FROM rollbacks ORDER BY created_ts DESC LIMIT ?", (limit,)).fetchall()]

    def list_audit(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock, self._conn() as con:
            return [dict(r) for r in con.execute("SELECT * FROM audit_events ORDER BY seq DESC LIMIT ?", (limit,)).fetchall()]

    def integrity_check(self) -> str:
        with self._lock, self._conn() as con:
            return str(con.execute("PRAGMA integrity_check").fetchone()[0])
