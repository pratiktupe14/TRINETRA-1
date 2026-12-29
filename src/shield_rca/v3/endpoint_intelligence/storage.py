"""Isolated SQLite WAL + Apache Parquet + DuckDB endpoint telemetry storage (Phase 9.4).

Default location: <DATASET_ROOT>/12_processed/endpoint_intelligence/trinetra_endpoint_v3.sqlite
NEVER writes into operational cyberheal.db! Explicit try/finally connection closing for Windows.
"""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any

try:
    import pyarrow as pa
    import pyarrow.parquet as pq
    PARQUET_AVAILABLE = True
except Exception:
    PARQUET_AVAILABLE = False

try:
    import duckdb
    DUCKDB_AVAILABLE = True
except Exception:
    DUCKDB_AVAILABLE = False

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS endpoint_meta (
    meta_key TEXT PRIMARY KEY,
    meta_value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS telemetry_authorizations (
    authorization_id TEXT PRIMARY KEY,
    endpoint_ref TEXT NOT NULL,
    operator TEXT NOT NULL,
    allowed_collectors TEXT NOT NULL,
    authorized_dirs TEXT NOT NULL,
    purpose TEXT NOT NULL,
    collection_interval_s INTEGER NOT NULL,
    retention_days INTEGER NOT NULL,
    state TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    revoked_at TEXT,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS endpoint_inventory (
    endpoint_ref TEXT NOT NULL,
    version INTEGER NOT NULL,
    os_family TEXT NOT NULL,
    os_version TEXT NOT NULL,
    os_build TEXT NOT NULL,
    architecture TEXT NOT NULL,
    cpu_model TEXT NOT NULL,
    cpu_cores_physical INTEGER,
    cpu_cores_logical INTEGER,
    ram_total_gb REAL,
    disk_summary_json TEXT NOT NULL,
    gpu_model TEXT NOT NULL,
    uptime_s REAL,
    capabilities_json TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    PRIMARY KEY (endpoint_ref, version)
);

CREATE TABLE IF NOT EXISTS resource_samples (
    sample_id INTEGER PRIMARY KEY AUTOINCREMENT,
    endpoint_ref TEXT NOT NULL,
    authorization_id TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    cpu_percent REAL,
    ram_used_percent REAL,
    ram_available_gb REAL,
    disk_c_free_gb REAL,
    disk_d_free_gb REAL,
    net_bytes_sent INTEGER,
    net_bytes_recv INTEGER,
    uptime_s REAL,
    battery_percent REAL,
    status TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_ep_res_ts ON resource_samples(endpoint_ref, observed_at);

CREATE TABLE IF NOT EXISTS process_observations (
    obs_id INTEGER PRIMARY KEY AUTOINCREMENT,
    endpoint_ref TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    process_key TEXT NOT NULL,
    pid INTEGER NOT NULL,
    ppid INTEGER,
    name TEXT NOT NULL,
    cpu_percent REAL,
    memory_mb REAL,
    num_threads INTEGER,
    status TEXT NOT NULL,
    create_time REAL
);
CREATE INDEX IF NOT EXISTS idx_ep_proc_ts ON process_observations(endpoint_ref, observed_at);

CREATE TABLE IF NOT EXISTS service_observations (
    obs_id INTEGER PRIMARY KEY AUTOINCREMENT,
    endpoint_ref TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    service_name TEXT NOT NULL,
    display_name TEXT NOT NULL,
    status TEXT NOT NULL,
    start_type TEXT NOT NULL,
    health_state TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS application_observations (
    obs_id INTEGER PRIMARY KEY AUTOINCREMENT,
    endpoint_ref TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    app_name TEXT NOT NULL,
    health_state TEXT NOT NULL,
    cpu_percent REAL,
    memory_mb REAL,
    details_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS fim_baselines (
    baseline_id TEXT PRIMARY KEY,
    endpoint_ref TEXT NOT NULL,
    root_path_hash TEXT NOT NULL,
    version INTEGER NOT NULL,
    file_count INTEGER NOT NULL,
    manifest_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS fim_events (
    fim_event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    endpoint_ref TEXT NOT NULL,
    baseline_id TEXT NOT NULL,
    change_type TEXT NOT NULL,
    rel_path TEXT NOT NULL,
    old_sha256 TEXT,
    new_sha256 TEXT,
    size_bytes INTEGER,
    observed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS software_inventory (
    endpoint_ref TEXT NOT NULL,
    name TEXT NOT NULL,
    version TEXT NOT NULL,
    ecosystem TEXT NOT NULL,
    source_provenance TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    PRIMARY KEY (endpoint_ref, name, ecosystem)
);

CREATE TABLE IF NOT EXISTS posture_snapshots (
    snapshot_id INTEGER PRIMARY KEY AUTOINCREMENT,
    endpoint_ref TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    antivirus_json TEXT NOT NULL,
    firewall_json TEXT NOT NULL,
    backup_json TEXT NOT NULL,
    findings_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS endpoint_events (
    event_id TEXT PRIMARY KEY,
    endpoint_ref TEXT NOT NULL,
    event_source TEXT NOT NULL,
    event_category TEXT NOT NULL,
    event_timestamp TEXT NOT NULL,
    collection_timestamp TEXT NOT NULL,
    authorization_id TEXT NOT NULL,
    missing_fields_json TEXT NOT NULL,
    redaction_applied INTEGER NOT NULL,
    payload_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_ep_ev_ts ON endpoint_events(endpoint_ref, event_timestamp);

CREATE TABLE IF NOT EXISTS anomaly_observations (
    observation_id TEXT PRIMARY KEY,
    endpoint_ref TEXT NOT NULL,
    metric_category TEXT NOT NULL,
    category TEXT NOT NULL,
    baseline_value REAL,
    observed_value REAL,
    deviation_magnitude REAL,
    evidence_json TEXT NOT NULL,
    missing_info TEXT NOT NULL,
    confidence_category TEXT NOT NULL,
    review_recommendation TEXT NOT NULL,
    observed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS collector_checkpoints (
    checkpoint_key TEXT PRIMARY KEY,
    last_record_id TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_log (
    audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
    action_type TEXT NOT NULL,
    actor TEXT NOT NULL,
    summary TEXT NOT NULL,
    details_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def _now_utc() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class EndpointV3Repository:
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.db_path), timeout=30.0)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL;")
        con.execute("PRAGMA synchronous=NORMAL;")
        return con

    def init_schema(self) -> None:
        con = self._connect()
        try:
            con.executescript(SCHEMA_SQL)
            con.execute(
                "INSERT OR IGNORE INTO endpoint_meta (meta_key, meta_value, updated_at) VALUES (?, ?, ?)",
                ("schema_version", "endpoint-db-v3.0", _now_utc()),
            )
            con.commit()
        finally:
            con.close()

    def record_audit(self, action_type: str, actor: str, summary: str, details: dict[str, Any] | None = None) -> None:
        con = self._connect()
        try:
            con.execute(
                "INSERT INTO audit_log (action_type, actor, summary, details_json, created_at) VALUES (?, ?, ?, ?, ?)",
                (action_type, actor, summary[:400], json.dumps(details or {}), _now_utc()),
            )
            con.commit()
        finally:
            con.close()

    def list_audit(self, limit: int = 50) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            rows = con.execute("SELECT * FROM audit_log ORDER BY audit_id DESC LIMIT ?", (limit,)).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["details_json"] = json.loads(d["details_json"])
                out.append(d)
            return out
        finally:
            con.close()

    def save_authorization(self, rec: dict[str, Any]) -> None:
        con = self._connect()
        try:
            con.execute(
                """
                INSERT INTO telemetry_authorizations (
                    authorization_id, endpoint_ref, operator, allowed_collectors, authorized_dirs,
                    purpose, collection_interval_s, retention_days, state, created_at, expires_at,
                    revoked_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(authorization_id) DO UPDATE SET
                    state=excluded.state, revoked_at=excluded.revoked_at, updated_at=excluded.updated_at
                """,
                (
                    rec["authorization_id"], rec["endpoint_ref"], rec["operator"],
                    json.dumps(rec["allowed_collectors"]), json.dumps(rec["authorized_dirs"]),
                    rec["purpose"], rec["collection_interval_s"], rec["retention_days"],
                    rec["state"], rec["created_at"], rec["expires_at"], rec["revoked_at"], rec["updated_at"],
                ),
            )
            con.commit()
        finally:
            con.close()

    def get_authorization(self, authorization_id: str) -> dict[str, Any] | None:
        con = self._connect()
        try:
            r = con.execute("SELECT * FROM telemetry_authorizations WHERE authorization_id=?", (authorization_id,)).fetchone()
            if not r:
                return None
            d = dict(r)
            d["allowed_collectors"] = json.loads(d["allowed_collectors"])
            d["authorized_dirs"] = json.loads(d["authorized_dirs"])
            return d
        finally:
            con.close()

    def list_authorizations(self) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            rows = con.execute("SELECT * FROM telemetry_authorizations ORDER BY created_at DESC").fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["allowed_collectors"] = json.loads(d["allowed_collectors"])
                d["authorized_dirs"] = json.loads(d["authorized_dirs"])
                out.append(d)
            return out
        finally:
            con.close()

    def save_inventory(self, rec: dict[str, Any]) -> int:
        con = self._connect()
        try:
            cur_v = con.execute("SELECT COALESCE(MAX(version), 0) FROM endpoint_inventory WHERE endpoint_ref=?", (rec["endpoint_ref"],)).fetchone()[0]
            nxt = int(cur_v) + 1
            con.execute(
                """
                INSERT INTO endpoint_inventory (
                    endpoint_ref, version, os_family, os_version, os_build, architecture,
                    cpu_model, cpu_cores_physical, cpu_cores_logical, ram_total_gb,
                    disk_summary_json, gpu_model, uptime_s, capabilities_json, observed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rec["endpoint_ref"], nxt, rec["os_family"], rec["os_version"], rec["os_build"],
                    rec["architecture"], rec["cpu_model"], rec.get("cpu_cores_physical"),
                    rec.get("cpu_cores_logical"), rec.get("ram_total_gb"),
                    json.dumps(rec.get("disk_summary", {})), rec.get("gpu_model", "UNKNOWN"),
                    rec.get("uptime_s"), json.dumps(rec.get("capabilities", {})), rec["observed_at"],
                ),
            )
            con.commit()
            return nxt
        finally:
            con.close()

    def list_inventory(self, endpoint_ref: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            if endpoint_ref:
                rows = con.execute("SELECT * FROM endpoint_inventory WHERE endpoint_ref=? ORDER BY version DESC LIMIT ?", (endpoint_ref, limit)).fetchall()
            else:
                rows = con.execute("SELECT * FROM endpoint_inventory ORDER BY observed_at DESC LIMIT ?", (limit,)).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["disk_summary"] = json.loads(d.pop("disk_summary_json"))
                d["capabilities"] = json.loads(d.pop("capabilities_json"))
                out.append(d)
            return out
        finally:
            con.close()

    def insert_resource_sample(self, rec: dict[str, Any]) -> None:
        con = self._connect()
        try:
            con.execute(
                """
                INSERT INTO resource_samples (
                    endpoint_ref, authorization_id, observed_at, cpu_percent, ram_used_percent,
                    ram_available_gb, disk_c_free_gb, disk_d_free_gb, net_bytes_sent,
                    net_bytes_recv, uptime_s, battery_percent, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rec["endpoint_ref"], rec["authorization_id"], rec["observed_at"],
                    rec.get("cpu_percent"), rec.get("ram_used_percent"), rec.get("ram_available_gb"),
                    rec.get("disk_c_free_gb"), rec.get("disk_d_free_gb"), rec.get("net_bytes_sent"),
                    rec.get("net_bytes_recv"), rec.get("uptime_s"), rec.get("battery_percent"), rec.get("status", "AVAILABLE"),
                ),
            )
            con.commit()
        finally:
            con.close()

    def list_resource_samples(self, limit: int = 60) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            return [dict(r) for r in con.execute("SELECT * FROM resource_samples ORDER BY sample_id DESC LIMIT ?", (limit,)).fetchall()]
        finally:
            con.close()

    def insert_processes(self, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        con = self._connect()
        try:
            con.executemany(
                """
                INSERT INTO process_observations (
                    endpoint_ref, observed_at, process_key, pid, ppid, name,
                    cpu_percent, memory_mb, num_threads, status, create_time
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [(r["endpoint_ref"], r["observed_at"], r["process_key"], r["pid"], r.get("ppid"), r["name"], r.get("cpu_percent"), r.get("memory_mb"), r.get("num_threads"), r.get("status", "unknown"), r.get("create_time")) for r in rows],
            )
            con.commit()
        finally:
            con.close()

    def list_processes(self, limit: int = 60) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            return [dict(r) for r in con.execute("SELECT * FROM process_observations ORDER BY obs_id DESC LIMIT ?", (limit,)).fetchall()]
        finally:
            con.close()

    def insert_services(self, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        con = self._connect()
        try:
            con.executemany(
                "INSERT INTO service_observations (endpoint_ref, observed_at, service_name, display_name, status, start_type, health_state) VALUES (?, ?, ?, ?, ?, ?, ?)",
                [(r["endpoint_ref"], r["observed_at"], r["service_name"], r["display_name"], r["status"], r["start_type"], r["health_state"]) for r in rows],
            )
            con.commit()
        finally:
            con.close()

    def list_services(self, limit: int = 60) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            return [dict(r) for r in con.execute("SELECT * FROM service_observations ORDER BY obs_id DESC LIMIT ?", (limit,)).fetchall()]
        finally:
            con.close()

    def insert_app_observation(self, rec: dict[str, Any]) -> None:
        con = self._connect()
        try:
            con.execute(
                "INSERT INTO application_observations (endpoint_ref, observed_at, app_name, health_state, cpu_percent, memory_mb, details_json) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (rec["endpoint_ref"], rec["observed_at"], rec["app_name"], rec["health_state"], rec.get("cpu_percent"), rec.get("memory_mb"), json.dumps(rec.get("details", {}))),
            )
            con.commit()
        finally:
            con.close()

    def list_app_observations(self, limit: int = 50) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            rows = con.execute("SELECT * FROM application_observations ORDER BY obs_id DESC LIMIT ?", (limit,)).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["details"] = json.loads(d.pop("details_json"))
                out.append(d)
            return out
        finally:
            con.close()

    def save_fim_baseline(self, rec: dict[str, Any]) -> None:
        con = self._connect()
        try:
            con.execute(
                "INSERT OR REPLACE INTO fim_baselines (baseline_id, endpoint_ref, root_path_hash, version, file_count, manifest_json, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (rec["baseline_id"], rec["endpoint_ref"], rec["root_path_hash"], rec["version"], rec["file_count"], json.dumps(rec["manifest"]), rec["created_at"]),
            )
            con.commit()
        finally:
            con.close()

    def list_fim_baselines(self, limit: int = 20) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            rows = con.execute("SELECT baseline_id, endpoint_ref, root_path_hash, version, file_count, created_at FROM fim_baselines ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
            return [dict(r) for r in rows]
        finally:
            con.close()

    def insert_fim_events(self, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        con = self._connect()
        try:
            con.executemany(
                "INSERT INTO fim_events (endpoint_ref, baseline_id, change_type, rel_path, old_sha256, new_sha256, size_bytes, observed_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [(r["endpoint_ref"], r["baseline_id"], r["change_type"], r["rel_path"], r.get("old_sha256"), r.get("new_sha256"), r.get("size_bytes"), r["observed_at"]) for r in rows],
            )
            con.commit()
        finally:
            con.close()

    def list_fim_events(self, limit: int = 50) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            return [dict(r) for r in con.execute("SELECT * FROM fim_events ORDER BY fim_event_id DESC LIMIT ?", (limit,)).fetchall()]
        finally:
            con.close()

    def upsert_software(self, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        con = self._connect()
        try:
            con.executemany(
                "INSERT OR REPLACE INTO software_inventory (endpoint_ref, name, version, ecosystem, source_provenance, observed_at) VALUES (?, ?, ?, ?, ?, ?)",
                [(r["endpoint_ref"], r["name"], r["version"], r["ecosystem"], r["source_provenance"], r["observed_at"]) for r in rows],
            )
            con.commit()
        finally:
            con.close()

    def list_software(self, search: str = "", limit: int = 60) -> dict[str, Any]:
        con = self._connect()
        try:
            if search.strip():
                like = f"%{search.strip()}%"
                total = con.execute("SELECT COUNT(*) FROM software_inventory WHERE name LIKE ?", (like,)).fetchone()[0]
                rows = con.execute("SELECT * FROM software_inventory WHERE name LIKE ? ORDER BY name ASC LIMIT ?", (like, limit)).fetchall()
            else:
                total = con.execute("SELECT COUNT(*) FROM software_inventory").fetchone()[0]
                rows = con.execute("SELECT * FROM software_inventory ORDER BY name ASC LIMIT ?", (limit,)).fetchall()
            return {"items": [dict(r) for r in rows], "total": total}
        finally:
            con.close()

    def insert_posture(self, rec: dict[str, Any]) -> None:
        con = self._connect()
        try:
            con.execute(
                "INSERT INTO posture_snapshots (endpoint_ref, observed_at, antivirus_json, firewall_json, backup_json, findings_json) VALUES (?, ?, ?, ?, ?, ?)",
                (rec["endpoint_ref"], rec["observed_at"], json.dumps(rec["antivirus"]), json.dumps(rec["firewall"]), json.dumps(rec["backup"]), json.dumps(rec["findings"])),
            )
            con.commit()
        finally:
            con.close()

    def get_latest_posture(self) -> dict[str, Any] | None:
        con = self._connect()
        try:
            r = con.execute("SELECT * FROM posture_snapshots ORDER BY snapshot_id DESC LIMIT 1").fetchone()
            if not r:
                return None
            return {
                "snapshot_id": r["snapshot_id"], "endpoint_ref": r["endpoint_ref"], "observed_at": r["observed_at"],
                "antivirus": json.loads(r["antivirus_json"]), "firewall": json.loads(r["firewall_json"]),
                "backup": json.loads(r["backup_json"]), "findings": json.loads(r["findings_json"]),
            }
        finally:
            con.close()

    def insert_event(self, ev: dict[str, Any]) -> bool:
        """Idempotent insertion returning True if inserted, False if duplicate."""
        con = self._connect()
        try:
            cur = con.execute(
                """
                INSERT OR IGNORE INTO endpoint_events (
                    event_id, endpoint_ref, event_source, event_category, event_timestamp,
                    collection_timestamp, authorization_id, missing_fields_json,
                    redaction_applied, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ev["event_id"], ev["endpoint_ref"], ev["event_source"], ev["event_category"],
                    ev["event_timestamp"], ev["collection_timestamp"], ev.get("authorization_id", ""),
                    json.dumps(ev.get("missing_fields", [])), int(bool(ev.get("redaction_applied", True))),
                    json.dumps(ev.get("payload", {})),
                ),
            )
            con.commit()
            return cur.rowcount > 0
        finally:
            con.close()

    def list_events(self, *, event_source: str = "", event_category: str = "", limit: int = 50) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            where = ["1=1"]
            params: list[Any] = []
            if event_source.strip():
                where.append("event_source=?")
                params.append(event_source.strip())
            if event_category.strip():
                where.append("event_category=?")
                params.append(event_category.strip())
            rows = con.execute(f"SELECT * FROM endpoint_events WHERE {' AND '.join(where)} ORDER BY event_timestamp DESC LIMIT ?", [*params, limit]).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["missing_fields"] = json.loads(d.pop("missing_fields_json"))
                d["payload"] = json.loads(d.pop("payload_json"))
                d["redaction_applied"] = bool(d["redaction_applied"])
                out.append(d)
            return out
        finally:
            con.close()

    def insert_anomaly(self, obs: dict[str, Any]) -> None:
        con = self._connect()
        try:
            con.execute(
                """
                INSERT OR REPLACE INTO anomaly_observations (
                    observation_id, endpoint_ref, metric_category, category, baseline_value,
                    observed_value, deviation_magnitude, evidence_json, missing_info,
                    confidence_category, review_recommendation, observed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    obs["observation_id"], obs["endpoint_ref"], obs["metric_category"], obs["category"],
                    obs.get("baseline_value"), obs.get("observed_value"), obs.get("deviation_magnitude"),
                    json.dumps(obs.get("evidence", {})), obs.get("missing_info", ""),
                    obs["confidence_category"], obs["review_recommendation"], obs["observed_at"],
                ),
            )
            con.commit()
        finally:
            con.close()

    def list_anomalies(self, limit: int = 50) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            rows = con.execute("SELECT * FROM anomaly_observations ORDER BY observed_at DESC LIMIT ?", (limit,)).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["evidence"] = json.loads(d.pop("evidence_json"))
                out.append(d)
            return out
        finally:
            con.close()

    def export_resources_parquet(self, parquet_path: Path) -> dict[str, Any]:
        """Archive resource summaries to Parquet and verify via DuckDB count."""
        rows = self.list_resource_samples(limit=5000)
        if not PARQUET_AVAILABLE or not rows:
            return {"exported": False, "rows": len(rows), "parquet_available": PARQUET_AVAILABLE}
        parquet_path.parent.mkdir(parents=True, exist_ok=True)
        table = pa.Table.from_pylist(rows)
        pq.write_table(table, str(parquet_path))
        duck_count = None
        if DUCKDB_AVAILABLE:
            dcon = duckdb.connect(":memory:")
            try:
                duck_count = dcon.execute("SELECT COUNT(*) FROM read_parquet(?)", [str(parquet_path)]).fetchone()[0]
            finally:
                dcon.close()
        return {"exported": True, "path": str(parquet_path), "rows": len(rows), "duckdb_verified_rows": duck_count}

    def get_counts(self) -> dict[str, int]:
        con = self._connect()
        try:
            tables = (
                "telemetry_authorizations", "endpoint_inventory", "resource_samples",
                "process_observations", "service_observations", "application_observations",
                "fim_baselines", "fim_events", "software_inventory",
                "posture_snapshots", "endpoint_events", "anomaly_observations", "audit_log",
            )
            return {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables}
        finally:
            con.close()
