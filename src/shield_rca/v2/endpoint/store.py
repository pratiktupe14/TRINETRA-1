"""Isolated WAL SQLite Store for Endpoint Telemetry (Phase 7.1).

Strictly separate from `artifacts/incidents/cyberheal.db` so protected v1.0
operational records remain untouched.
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

DEFAULT_ENDPOINT_DB = Path("artifacts/endpoint/endpoint_telemetry.db")

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS devices (
    device_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    hostname_hash TEXT NOT NULL,
    os_family TEXT,
    os_version TEXT,
    architecture TEXT,
    logical_cpus INTEGER,
    physical_cpus INTEGER,
    total_ram_gb REAL,
    health_status TEXT,
    authorized_scope TEXT,
    registered_ts REAL,
    last_seen_ts REAL,
    capabilities_json TEXT
);
CREATE TABLE IF NOT EXISTS resource_telemetry (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id TEXT NOT NULL,
    cpu_percent REAL,
    ram_used_percent REAL,
    ram_available_gb REAL,
    disk_c_free_gb REAL,
    disk_d_free_gb REAL,
    payload_json TEXT NOT NULL,
    observed_ts REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_res_ts ON resource_telemetry(observed_ts DESC);
CREATE TABLE IF NOT EXISTS fim_events (
    event_id TEXT PRIMARY KEY,
    device_id TEXT NOT NULL,
    path_ref TEXT NOT NULL,
    event_type TEXT NOT NULL,
    expected_sha256 TEXT,
    observed_sha256 TEXT,
    severity TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    observed_ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS security_events (
    event_id TEXT PRIMARY KEY,
    device_id TEXT NOT NULL,
    source TEXT NOT NULL,
    severity TEXT NOT NULL,
    category TEXT NOT NULL,
    summary TEXT NOT NULL,
    observed_ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS endpoint_anomalies (
    anomaly_id TEXT PRIMARY KEY,
    device_id TEXT NOT NULL,
    metric_name TEXT NOT NULL,
    score REAL NOT NULL,
    severity TEXT NOT NULL,
    classification TEXT NOT NULL,
    detail TEXT NOT NULL,
    observed_ts REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS posture_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id TEXT NOT NULL,
    posture_type TEXT NOT NULL,
    status TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    observed_ts REAL NOT NULL
);
"""


class EndpointTelemetryStore:
    """Thread-safe bounded SQLite store for read-only endpoint telemetry."""

    def __init__(self, db_path: str | Path | None = None, max_resource_rows: int = 2000) -> None:
        env_p = os.getenv("TRINETRA_ENDPOINT_DB_PATH")
        self.db_path = Path(db_path or env_p or DEFAULT_ENDPOINT_DB)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.max_resource_rows = max_resource_rows
        self._lock = threading.RLock()
        self._init_schema()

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

    def _init_schema(self) -> None:
        with self._lock, self._conn() as con:
            con.executescript(SCHEMA_SQL)

    def register_device(self, dev: dict[str, Any], capabilities: dict[str, Any] | None = None) -> dict[str, Any]:
        now = time.time()
        with self._lock, self._conn() as con:
            existing = con.execute("SELECT registered_ts FROM devices WHERE device_id=?", (dev["device_id"],)).fetchone()
            reg_ts = float(existing["registered_ts"]) if existing else now
            con.execute(
                """INSERT INTO devices (
                    device_id, display_name, hostname_hash, os_family, os_version, architecture,
                    logical_cpus, physical_cpus, total_ram_gb, health_status, authorized_scope,
                    registered_ts, last_seen_ts, capabilities_json
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(device_id) DO UPDATE SET
                    last_seen_ts=excluded.last_seen_ts,
                    health_status=excluded.health_status,
                    capabilities_json=excluded.capabilities_json""",
                (
                    dev["device_id"], dev.get("display_name", "Local Endpoint"), dev["hostname_hash"],
                    dev.get("os_family"), dev.get("os_version"), dev.get("architecture"),
                    dev.get("logical_cpus", 0), dev.get("physical_cpus", 0), dev.get("total_ram_gb", 0.0),
                    dev.get("health_status", "HEALTHY"), dev.get("authorized_scope", "AUTHORIZED_LOCAL_READ_ONLY"),
                    reg_ts, now, json.dumps(capabilities or {}),
                ),
            )
            row = con.execute("SELECT * FROM devices WHERE device_id=?", (dev["device_id"],)).fetchone()
            out = dict(row)
            out["duplicate_handled"] = existing is not None
            return out

    def list_devices(self) -> list[dict[str, Any]]:
        with self._lock, self._conn() as con:
            rows = con.execute("SELECT * FROM devices ORDER BY last_seen_ts DESC").fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["capabilities"] = json.loads(d.pop("capabilities_json") or "{}")
                out.append(d)
            return out

    def record_resources(self, device_id: str, res: dict[str, Any]) -> None:
        now = time.time()
        with self._lock, self._conn() as con:
            con.execute(
                """INSERT INTO resource_telemetry (device_id, cpu_percent, ram_used_percent, ram_available_gb, disk_c_free_gb, disk_d_free_gb, payload_json, observed_ts)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (device_id, res.get("cpu_percent"), res.get("ram_used_percent"), res.get("ram_available_gb"),
                 res.get("disk_c_free_gb"), res.get("disk_d_free_gb"), json.dumps(res), now),
            )
            con.execute(
                "DELETE FROM resource_telemetry WHERE id NOT IN (SELECT id FROM resource_telemetry ORDER BY id DESC LIMIT ?)",
                (self.max_resource_rows,),
            )

    def get_resource_history(self, limit: int = 60) -> list[dict[str, Any]]:
        with self._lock, self._conn() as con:
            rows = con.execute("SELECT payload_json, observed_ts FROM resource_telemetry ORDER BY id DESC LIMIT ?", (max(1, min(limit, 500)),)).fetchall()
            return [{**json.loads(r["payload_json"]), "observed_ts": r["observed_ts"]} for r in reversed(rows)]

    def record_fim_events(self, device_id: str, events: list[dict[str, Any]]) -> None:
        if not events:
            return
        with self._lock, self._conn() as con:
            for ev in events:
                con.execute(
                    """INSERT OR IGNORE INTO fim_events (event_id, device_id, path_ref, event_type, expected_sha256, observed_sha256, severity, payload_json, observed_ts)
                       VALUES (?,?,?,?,?,?,?,?,?)""",
                    (ev["event_id"], device_id, ev["path_ref"], ev["event_type"], ev.get("expected_sha256"),
                     ev.get("observed_sha256"), ev.get("severity", "INFO"), json.dumps(ev), float(ev.get("observed_ts", time.time()))),
                )

    def list_fim_events(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock, self._conn() as con:
            rows = con.execute("SELECT payload_json FROM fim_events ORDER BY observed_ts DESC LIMIT ?", (max(1, min(limit, 500)),)).fetchall()
            return [json.loads(r["payload_json"]) for r in rows]

    def record_security_events(self, device_id: str, events: list[dict[str, Any]]) -> None:
        if not events:
            return
        with self._lock, self._conn() as con:
            for ev in events:
                eid = f"{ev['event_id']}-{int(ev.get('observed_ts', time.time()))}"
                con.execute(
                    """INSERT OR IGNORE INTO security_events (event_id, device_id, source, severity, category, summary, observed_ts)
                       VALUES (?,?,?,?,?,?,?)""",
                    (eid, device_id, ev["source"], ev["severity"], ev.get("category", "GENERAL"), ev["summary"], float(ev.get("observed_ts", time.time()))),
                )

    def list_security_events(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock, self._conn() as con:
            rows = con.execute("SELECT * FROM security_events ORDER BY observed_ts DESC LIMIT ?", (max(1, min(limit, 500)),)).fetchall()
            return [dict(r) for r in rows]

    def record_anomaly(self, device_id: str, anom: dict[str, Any]) -> None:
        with self._lock, self._conn() as con:
            con.execute(
                """INSERT OR IGNORE INTO endpoint_anomalies (anomaly_id, device_id, metric_name, score, severity, classification, detail, observed_ts)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (anom["anomaly_id"], device_id, anom["metric_name"], float(anom["score"]),
                 anom["severity"], anom["classification"], anom["detail"], float(anom["observed_ts"])),
            )

    def list_anomalies(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock, self._conn() as con:
            rows = con.execute("SELECT * FROM endpoint_anomalies ORDER BY observed_ts DESC LIMIT ?", (max(1, min(limit, 500)),)).fetchall()
            return [dict(r) for r in rows]

    def integrity_check(self) -> str:
        with self._lock, self._conn() as con:
            return str(con.execute("PRAGMA integrity_check").fetchone()[0])
