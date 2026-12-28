"""Persistent SQLite job queue, leases, checkpoints & lineage repository (Phase 9.0E).

Strictly refuses protected artifact paths (such as operational cyberheal.db).
Uses atomic `BEGIN IMMEDIATE` claiming to prevent duplicate worker ownership.
"""

from __future__ import annotations

import json
import sqlite3
import time
import uuid
from pathlib import Path
from typing import Any

from shield_rca.v2.protected_guard import is_protected_artifact_path
from shield_rca.v3.core.exceptions import V3ProtectedPathError
from shield_rca.v3.data_engineering.job_lifecycle import JobState, validate_transition

_DDL = """
CREATE TABLE IF NOT EXISTS de_jobs_v2 (
    job_id TEXT PRIMARY KEY,
    idempotency_key TEXT UNIQUE,
    adapter_id TEXT NOT NULL,
    processing_scope TEXT NOT NULL,
    max_rows INTEGER NOT NULL DEFAULT 2000,
    config_json TEXT,
    status TEXT NOT NULL,
    stage TEXT NOT NULL DEFAULT 'INIT',
    worker_id TEXT,
    lease_expires_at REAL,
    heartbeat_at REAL,
    attempts INTEGER NOT NULL DEFAULT 0,
    max_attempts INTEGER NOT NULL DEFAULT 3,
    committed_rows INTEGER NOT NULL DEFAULT 0,
    output_refs_json TEXT,
    failure_reason TEXT,
    created_at TEXT NOT NULL,
    started_at TEXT,
    completed_at TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS de_checkpoints (
    checkpoint_id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL,
    source_dataset TEXT NOT NULL,
    source_fingerprint TEXT NOT NULL,
    adapter_version TEXT NOT NULL,
    schema_version TEXT NOT NULL,
    config_fingerprint TEXT NOT NULL,
    committed_batches_json TEXT NOT NULL,
    committed_rows INTEGER NOT NULL DEFAULT 0,
    output_partitions_json TEXT,
    last_stage TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS de_lineage (
    lineage_id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL,
    dataset_id TEXT NOT NULL,
    source_identifier TEXT NOT NULL,
    source_sha256 TEXT,
    source_bytes_total INTEGER,
    source_bytes_consumed INTEGER,
    source_schema TEXT,
    source_version TEXT,
    adapter_version TEXT NOT NULL,
    transformation_version TEXT NOT NULL,
    processing_scope TEXT NOT NULL,
    input_rows INTEGER NOT NULL,
    rejected_rows INTEGER NOT NULL,
    output_rows INTEGER NOT NULL,
    output_rel_path TEXT,
    output_sha256 TEXT,
    output_bytes INTEGER,
    validation_json TEXT,
    terminal_status TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def _utc() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class JobRepository:
    def __init__(self, db_path: Path):
        resolved = Path(db_path).resolve()
        if is_protected_artifact_path(resolved):
            raise V3ProtectedPathError("Refusing to use protected artifact as job repository DB.")
        self.db_path = resolved

    def initialize(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(str(self.db_path), timeout=15.0)
        try:
            con.executescript(_DDL)
            con.commit()
        finally:
            con.close()

    def _connect(self) -> sqlite3.Connection:
        self.initialize()
        con = sqlite3.connect(str(self.db_path), timeout=15.0, isolation_level=None)
        con.row_factory = sqlite3.Row
        return con

    def create_job(
        self,
        *,
        adapter_id: str,
        processing_scope: str = "BOUNDED_SAMPLE",
        max_rows: int = 2000,
        idempotency_key: str | None = None,
        config: dict[str, Any] | None = None,
        max_attempts: int = 3,
        queue_immediately: bool = True,
    ) -> dict[str, Any]:
        con = self._connect()
        try:
            if idempotency_key:
                existing = con.execute("SELECT * FROM de_jobs_v2 WHERE idempotency_key = ?", (idempotency_key,)).fetchone()
                if existing:
                    return self._row_to_dict(existing)
            job_id = f"job_{adapter_id}_{uuid.uuid4().hex[:8]}"
            now = _utc()
            status = JobState.QUEUED.value if queue_immediately else JobState.CREATED.value
            con.execute(
                """INSERT INTO de_jobs_v2
                   (job_id, idempotency_key, adapter_id, processing_scope, max_rows, config_json,
                    status, stage, max_attempts, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (job_id, idempotency_key, adapter_id, processing_scope, max_rows, json.dumps(config or {}), status, "QUEUED" if queue_immediately else "CREATED", max_attempts, now, now),
            )
            row = con.execute("SELECT * FROM de_jobs_v2 WHERE job_id = ?", (job_id,)).fetchone()
            return self._row_to_dict(row)
        finally:
            con.close()

    def claim_next_job(self, *, worker_id: str, lease_seconds: float = 60.0) -> dict[str, Any] | None:
        """Atomically acquire the oldest QUEUED job using SQLite BEGIN IMMEDIATE."""
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE")
            row = con.execute(
                "SELECT * FROM de_jobs_v2 WHERE status = ? ORDER BY created_at ASC LIMIT 1",
                (JobState.QUEUED.value,),
            ).fetchone()
            if not row:
                con.execute("COMMIT")
                return None
            now_ep = time.time()
            now_utc = _utc()
            cur = con.execute(
                """UPDATE de_jobs_v2
                   SET status = ?, stage = ?, worker_id = ?, lease_expires_at = ?, heartbeat_at = ?,
                       attempts = attempts + 1, started_at = COALESCE(started_at, ?), updated_at = ?
                   WHERE job_id = ? AND status = ?""",
                (JobState.RUNNING.value, "CLAIMED", worker_id, now_ep + lease_seconds, now_ep, now_utc, now_utc, row["job_id"], JobState.QUEUED.value),
            )
            con.execute("COMMIT")
            if cur.rowcount != 1:
                return None
            updated = con.execute("SELECT * FROM de_jobs_v2 WHERE job_id = ?", (row["job_id"],)).fetchone()
            return self._row_to_dict(updated)
        except Exception:
            try:
                con.execute("ROLLBACK")
            except Exception:
                pass
            raise
        finally:
            con.close()

    def transition(
        self,
        job_id: str,
        target_state: JobState | str,
        *,
        stage: str | None = None,
        worker_id: str | None = None,
        clear_lease: bool = False,
        committed_rows: int | None = None,
        output_refs: list[dict[str, Any]] | None = None,
        failure_reason: str | None = None,
    ) -> dict[str, Any]:
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE")
            row = con.execute("SELECT * FROM de_jobs_v2 WHERE job_id = ?", (job_id,)).fetchone()
            if not row:
                con.execute("ROLLBACK")
                raise KeyError(f"Job not found: {job_id}")
            tgt = validate_transition(row["status"], target_state)
            now_utc = _utc()
            sets = ["status = ?", "updated_at = ?"]
            params: list[Any] = [tgt.value, now_utc]
            if stage is not None:
                sets.append("stage = ?")
                params.append(stage)
            if worker_id is not None:
                sets.append("worker_id = ?")
                params.append(worker_id)
            if clear_lease:
                sets.extend(["worker_id = NULL", "lease_expires_at = NULL"])
            if committed_rows is not None:
                sets.append("committed_rows = ?")
                params.append(committed_rows)
            if output_refs is not None:
                sets.append("output_refs_json = ?")
                params.append(json.dumps(output_refs))
            if failure_reason is not None:
                sets.append("failure_reason = ?")
                params.append(failure_reason)
            if tgt in {JobState.COMPLETED, JobState.CANCELLED, JobState.FAILED}:
                sets.append("completed_at = ?")
                params.append(now_utc)
            params.append(job_id)
            con.execute(f"UPDATE de_jobs_v2 SET {', '.join(sets)} WHERE job_id = ?", params)
            con.execute("COMMIT")
            updated = con.execute("SELECT * FROM de_jobs_v2 WHERE job_id = ?", (job_id,)).fetchone()
            return self._row_to_dict(updated)
        except Exception:
            try:
                con.execute("ROLLBACK")
            except Exception:
                pass
            raise
        finally:
            con.close()

    def heartbeat(self, job_id: str, worker_id: str, *, lease_seconds: float = 60.0, stage: str | None = None) -> None:
        con = self._connect()
        try:
            now_ep = time.time()
            if stage:
                con.execute(
                    "UPDATE de_jobs_v2 SET heartbeat_at = ?, lease_expires_at = ?, stage = ?, updated_at = ? WHERE job_id = ? AND worker_id = ?",
                    (now_ep, now_ep + lease_seconds, stage, _utc(), job_id, worker_id),
                )
            else:
                con.execute(
                    "UPDATE de_jobs_v2 SET heartbeat_at = ?, lease_expires_at = ?, updated_at = ? WHERE job_id = ? AND worker_id = ?",
                    (now_ep, now_ep + lease_seconds, _utc(), job_id, worker_id),
                )
        finally:
            con.close()

    def recover_stale_jobs(self, *, now_epoch: float | None = None) -> list[str]:
        """Re-queue or fail jobs whose worker lease expired (bounded retry policy)."""
        now = now_epoch if now_epoch is not None else time.time()
        recovered: list[str] = []
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE")
            stale = con.execute(
                "SELECT * FROM de_jobs_v2 WHERE status IN (?, ?) AND lease_expires_at IS NOT NULL AND lease_expires_at < ?",
                (JobState.RUNNING.value, JobState.PAUSE_REQUESTED.value, now),
            ).fetchall()
            for r in stale:
                if r["attempts"] < r["max_attempts"]:
                    con.execute(
                        "UPDATE de_jobs_v2 SET status = ?, stage = ?, worker_id = NULL, lease_expires_at = NULL, failure_reason = ?, updated_at = ? WHERE job_id = ?",
                        (JobState.QUEUED.value, "RECOVERED_REQUEUED", "STALE_WORKER_LEASE_EXPIRED", _utc(), r["job_id"]),
                    )
                else:
                    con.execute(
                        "UPDATE de_jobs_v2 SET status = ?, stage = ?, worker_id = NULL, lease_expires_at = NULL, failure_reason = ?, completed_at = ?, updated_at = ? WHERE job_id = ?",
                        (JobState.FAILED.value, "MAX_RETRIES_EXCEEDED", "STALE_WORKER_MAX_ATTEMPTS", _utc(), _utc(), r["job_id"]),
                    )
                recovered.append(r["job_id"])
            con.execute("COMMIT")
            return recovered
        finally:
            con.close()

    def save_checkpoint(
        self,
        *,
        job_id: str,
        source_dataset: str,
        source_fingerprint: str,
        adapter_version: str,
        schema_version: str,
        config_fingerprint: str,
        committed_batches: list[str],
        committed_rows: int,
        output_partitions: list[str],
        last_stage: str,
    ) -> str:
        con = self._connect()
        try:
            cid = f"cp_{uuid.uuid4().hex[:12]}"
            con.execute(
                """INSERT INTO de_checkpoints
                   (checkpoint_id, job_id, source_dataset, source_fingerprint, adapter_version, schema_version,
                    config_fingerprint, committed_batches_json, committed_rows, output_partitions_json, last_stage, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    cid, job_id, source_dataset, source_fingerprint, adapter_version, schema_version,
                    config_fingerprint, json.dumps(committed_batches), committed_rows,
                    json.dumps(output_partitions), last_stage, _utc(),
                ),
            )
            return cid
        finally:
            con.close()

    def get_latest_checkpoint(self, job_id: str) -> dict[str, Any] | None:
        if not self.db_path.exists():
            return None
        con = sqlite3.connect(f"file:{self.db_path.as_posix()}?mode=ro", uri=True)
        try:
            con.row_factory = sqlite3.Row
            row = con.execute("SELECT * FROM de_checkpoints WHERE job_id = ? ORDER BY created_at DESC LIMIT 1", (job_id,)).fetchone()
            if not row:
                return None
            d = dict(row)
            d["committed_batches"] = json.loads(d.pop("committed_batches_json") or "[]")
            d["output_partitions"] = json.loads(d.pop("output_partitions_json") or "[]")
            return d
        finally:
            con.close()

    def record_lineage(self, entry: dict[str, Any]) -> str:
        con = self._connect()
        try:
            lid = entry.get("lineage_id") or f"lin_{uuid.uuid4().hex[:12]}"
            con.execute(
                """INSERT INTO de_lineage
                   (lineage_id, job_id, dataset_id, source_identifier, source_sha256, source_bytes_total,
                    source_bytes_consumed, source_schema, source_version, adapter_version, transformation_version,
                    processing_scope, input_rows, rejected_rows, output_rows, output_rel_path, output_sha256,
                    output_bytes, validation_json, terminal_status, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    lid, entry["job_id"], entry["dataset_id"], entry["source_identifier"],
                    entry.get("source_sha256"), entry.get("source_bytes_total"), entry.get("source_bytes_consumed"),
                    entry.get("source_schema"), entry.get("source_version"), entry["adapter_version"],
                    entry["transformation_version"], entry["processing_scope"], entry["input_rows"],
                    entry["rejected_rows"], entry["output_rows"], entry.get("output_rel_path"),
                    entry.get("output_sha256"), entry.get("output_bytes"),
                    json.dumps(entry.get("validation") or {}), entry["terminal_status"], _utc(),
                ),
            )
            return lid
        finally:
            con.close()

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        if not self.db_path.exists():
            return None
        con = sqlite3.connect(f"file:{self.db_path.as_posix()}?mode=ro", uri=True)
        try:
            con.row_factory = sqlite3.Row
            row = con.execute("SELECT * FROM de_jobs_v2 WHERE job_id = ?", (job_id,)).fetchone()
            return self._row_to_dict(row) if row else None
        finally:
            con.close()

    def list_jobs(self, *, status: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        if not self.db_path.exists():
            return []
        con = sqlite3.connect(f"file:{self.db_path.as_posix()}?mode=ro", uri=True)
        try:
            con.row_factory = sqlite3.Row
            if status:
                rows = con.execute("SELECT * FROM de_jobs_v2 WHERE status = ? ORDER BY created_at DESC LIMIT ?", (status, max(1, min(limit, 200)))).fetchall()
            else:
                rows = con.execute("SELECT * FROM de_jobs_v2 ORDER BY created_at DESC LIMIT ?", (max(1, min(limit, 200)),)).fetchall()
            return [self._row_to_dict(r) for r in rows]
        finally:
            con.close()

    def list_lineage(self, *, dataset_id: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        if not self.db_path.exists():
            return []
        con = sqlite3.connect(f"file:{self.db_path.as_posix()}?mode=ro", uri=True)
        try:
            con.row_factory = sqlite3.Row
            if dataset_id:
                rows = con.execute("SELECT * FROM de_lineage WHERE dataset_id = ? ORDER BY created_at DESC LIMIT ?", (dataset_id, max(1, min(limit, 200)))).fetchall()
            else:
                rows = con.execute("SELECT * FROM de_lineage ORDER BY created_at DESC LIMIT ?", (max(1, min(limit, 200)),)).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["validation"] = json.loads(d.pop("validation_json") or "{}")
                out.append(d)
            return out
        finally:
            con.close()

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        d["config"] = json.loads(d.pop("config_json") or "{}")
        d["output_refs"] = json.loads(d.pop("output_refs_json") or "[]")
        return d
