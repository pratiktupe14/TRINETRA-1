"""Isolated SQLite WAL + atomic Parquet/DuckDB storage for Phase 9.6 Identity Intelligence.

18 isolated relational tables. Zero writes to legacy cyberheal.db.
Explicit `try/finally: con.close()` on every Windows SQLite handle.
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
    PARQUET_OK = True
except Exception:
    PARQUET_OK = False

try:
    import duckdb
    DUCKDB_OK = True
except Exception:
    DUCKDB_OK = False

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS id_meta (meta_key TEXT PRIMARY KEY, meta_value TEXT NOT NULL, updated_at TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS id_sources (
    source_id TEXT PRIMARY KEY, display_name TEXT NOT NULL, namespace TEXT NOT NULL,
    classification TEXT NOT NULL, relative_path TEXT NOT NULL, format TEXT NOT NULL,
    size_bytes INTEGER NOT NULL, integrity_status TEXT NOT NULL,
    timestamp_semantics TEXT NOT NULL, has_labels INTEGER NOT NULL,
    supported_purposes TEXT NOT NULL, unsupported_purposes TEXT NOT NULL,
    details_json TEXT NOT NULL, updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS id_authorizations (
    authorization_id TEXT PRIMARY KEY, operator TEXT NOT NULL, approved_source TEXT NOT NULL,
    scope TEXT NOT NULL, categories_json TEXT NOT NULL, purpose TEXT NOT NULL,
    state TEXT NOT NULL, created_at TEXT NOT NULL, expires_at TEXT NOT NULL,
    revoked_at TEXT, stop_reason TEXT, updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS id_identities (
    identity_id TEXT PRIMARY KEY, source_namespace TEXT NOT NULL, classification TEXT NOT NULL,
    first_seen_label TEXT, last_seen_label TEXT, auth_total INTEGER NOT NULL DEFAULT 0,
    auth_success INTEGER NOT NULL DEFAULT 0, auth_failure INTEGER NOT NULL DEFAULT 0,
    unique_devices INTEGER NOT NULL DEFAULT 0, management_status TEXT NOT NULL,
    confidence TEXT NOT NULL, health_state TEXT NOT NULL, metadata_json TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_id_ident_ns ON id_identities(source_namespace, classification);

CREATE TABLE IF NOT EXISTS id_auth_events (
    event_id TEXT PRIMARY KEY, source_namespace TEXT NOT NULL, relative_timestamp_s REAL,
    event_timestamp_iso TEXT, identity_id TEXT NOT NULL, src_device_id TEXT, dst_device_id TEXT,
    auth_category TEXT NOT NULL, logon_category TEXT NOT NULL, outcome TEXT NOT NULL,
    data_quality TEXT NOT NULL, missing_fields_json TEXT NOT NULL, ingested_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_id_ev_ident ON id_auth_events(identity_id, source_namespace);

CREATE TABLE IF NOT EXISTS id_auth_windows (
    window_id TEXT PRIMARY KEY, source_namespace TEXT NOT NULL, window_label TEXT NOT NULL,
    window_start_s REAL, total_events INTEGER NOT NULL, success_count INTEGER NOT NULL,
    failure_count INTEGER NOT NULL, unknown_count INTEGER NOT NULL,
    unique_identities INTEGER NOT NULL, unique_devices INTEGER NOT NULL, created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS id_sessions (
    session_id TEXT PRIMARY KEY, source_namespace TEXT NOT NULL, status TEXT NOT NULL,
    identity_id TEXT, reason TEXT NOT NULL, details_json TEXT NOT NULL, created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS id_account_health (
    health_id TEXT PRIMARY KEY, identity_id TEXT NOT NULL, source_namespace TEXT NOT NULL,
    state TEXT NOT NULL, activity_status TEXT NOT NULL, mfa_status TEXT NOT NULL,
    owner_assigned INTEGER NOT NULL, stale_entitlements INTEGER NOT NULL,
    findings_json TEXT NOT NULL, observed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS id_access_reviews (
    review_id TEXT PRIMARY KEY, identity_id TEXT NOT NULL, role_category TEXT NOT NULL,
    review_status TEXT NOT NULL, owner_ref TEXT, sod_conflict INTEGER NOT NULL,
    overdue INTEGER NOT NULL, expires_at TEXT, recommendation TEXT NOT NULL, created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS id_baselines (
    baseline_id TEXT PRIMARY KEY, scope_type TEXT NOT NULL, scope_id TEXT NOT NULL,
    metric_name TEXT NOT NULL, median_val REAL, mad_val REAL, ewma_val REAL, p95_val REAL,
    samples_count INTEGER NOT NULL, status TEXT NOT NULL, frozen INTEGER NOT NULL, updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS id_anomalies (
    evidence_id TEXT PRIMARY KEY, identity_id TEXT NOT NULL, source_namespace TEXT NOT NULL,
    window_label TEXT NOT NULL, metric_name TEXT NOT NULL, observed_value REAL,
    reference_value REAL, deviation REAL, status TEXT NOT NULL, severity TEXT NOT NULL,
    confidence TEXT NOT NULL, benign_alternatives_json TEXT NOT NULL,
    missing_evidence TEXT NOT NULL, recommendation TEXT NOT NULL, created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS id_risks (
    risk_id TEXT PRIMARY KEY, identity_id TEXT NOT NULL, source_namespace TEXT NOT NULL,
    risk_level TEXT NOT NULL, confidence TEXT NOT NULL, severity TEXT NOT NULL,
    completeness REAL NOT NULL, contributions_json TEXT NOT NULL,
    account_mutation_authorized INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS id_relationships (
    edge_id TEXT PRIMARY KEY, source_namespace TEXT NOT NULL, src_node TEXT NOT NULL,
    dst_node TEXT NOT NULL, rel_type TEXT NOT NULL, observation_count INTEGER NOT NULL,
    confidence TEXT NOT NULL, provenance TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS id_correlations (
    correlation_id TEXT PRIMARY KEY, identity_id TEXT NOT NULL, domain TEXT NOT NULL,
    source_namespace TEXT NOT NULL, association_status TEXT NOT NULL,
    evidence_refs_json TEXT NOT NULL, conflicts_json TEXT NOT NULL, created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS id_twin_snapshots (
    snapshot_id TEXT PRIMARY KEY, source_namespace TEXT NOT NULL,
    state_origin TEXT NOT NULL, payload_json TEXT NOT NULL, created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS id_advisories (
    advisory_id TEXT PRIMARY KEY, identity_id TEXT NOT NULL, title TEXT NOT NULL,
    category TEXT NOT NULL, severity TEXT NOT NULL, guardian_required INTEGER NOT NULL,
    remediation_authorized INTEGER NOT NULL, host_execution_enabled INTEGER NOT NULL,
    account_mutation_enabled INTEGER NOT NULL, recommendation TEXT NOT NULL, created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS id_replay_runs (
    run_id TEXT PRIMARY KEY, source_id TEXT NOT NULL, records_processed INTEGER NOT NULL,
    accepted INTEGER NOT NULL, rejected INTEGER NOT NULL, duplicates_ignored INTEGER NOT NULL,
    out_of_order INTEGER NOT NULL, elapsed_ms REAL NOT NULL, details_json TEXT NOT NULL, created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS id_export_history (
    export_id TEXT PRIMARY KEY, format TEXT NOT NULL, row_count INTEGER NOT NULL,
    size_bytes INTEGER NOT NULL, output_sha256 TEXT NOT NULL, operator TEXT NOT NULL,
    redacted INTEGER NOT NULL, created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS id_audit_log (
    audit_id INTEGER PRIMARY KEY AUTOINCREMENT, action_type TEXT NOT NULL,
    actor TEXT NOT NULL, summary TEXT NOT NULL, details_json TEXT NOT NULL, created_at TEXT NOT NULL
);
"""


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class IdentityV3Repository:
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.db_path), timeout=30.0)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL;")
        con.execute("PRAGMA synchronous=NORMAL;")
        con.execute("PRAGMA foreign_keys=ON;")
        return con

    def _init_schema(self) -> None:
        con = self._connect()
        try:
            con.executescript(SCHEMA_SQL)
            con.execute("INSERT OR IGNORE INTO id_meta VALUES ('schema_version','identity-db-v3.0',?)", (_now(),))
            con.commit()
        finally:
            con.close()

    def record_audit(self, action_type: str, actor: str, summary: str, details: dict[str, Any] | None = None) -> None:
        con = self._connect()
        try:
            con.execute(
                "INSERT INTO id_audit_log (action_type, actor, summary, details_json, created_at) VALUES (?,?,?,?,?)",
                (action_type, actor, summary[:400], json.dumps(details or {}), _now()),
            )
            con.commit()
        finally:
            con.close()

    def save_rows(self, table: str, cols: tuple[str, ...], rows: list[tuple[Any, ...]]) -> None:
        if not rows:
            return
        allowed = {
            "id_sources", "id_authorizations", "id_identities", "id_auth_events", "id_auth_windows",
            "id_sessions", "id_account_health", "id_access_reviews", "id_baselines", "id_anomalies",
            "id_risks", "id_relationships", "id_correlations", "id_twin_snapshots", "id_advisories",
            "id_replay_runs", "id_export_history",
        }
        if table not in allowed:
            raise ValueError(f"Disallowed table: {table}")
        ph = ",".join("?" for _ in cols)
        con = self._connect()
        try:
            con.executemany(f"INSERT OR REPLACE INTO {table} ({','.join(cols)}) VALUES ({ph})", rows)
            con.commit()
        finally:
            con.close()

    def list_rows(self, table: str, order_col: str, limit: int = 100, where_col: str = "", where_val: str = "") -> list[dict[str, Any]]:
        allowed = {
            "id_sources", "id_authorizations", "id_identities", "id_auth_events", "id_auth_windows",
            "id_sessions", "id_account_health", "id_access_reviews", "id_baselines", "id_anomalies",
            "id_risks", "id_relationships", "id_correlations", "id_twin_snapshots", "id_advisories",
            "id_replay_runs", "id_export_history", "id_audit_log",
        }
        if table not in allowed:
            raise ValueError(f"Disallowed table: {table}")
        con = self._connect()
        try:
            lim = max(1, min(int(limit), 500))
            if where_col and where_val:
                if not where_col.replace("_", "").isalnum():
                    raise ValueError("Invalid filter column")
                rows = con.execute(f"SELECT * FROM {table} WHERE {where_col}=? ORDER BY {order_col} DESC LIMIT ?", (where_val, lim)).fetchall()
            else:
                rows = con.execute(f"SELECT * FROM {table} ORDER BY {order_col} DESC LIMIT ?", (lim,)).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                for k in list(d.keys()):
                    if k.endswith("_json"):
                        d[k[:-5]] = json.loads(d.pop(k))
                out.append(d)
            return out
        finally:
            con.close()

    def get_counts(self) -> dict[str, int]:
        tables = (
            "id_sources", "id_authorizations", "id_identities", "id_auth_events", "id_auth_windows",
            "id_sessions", "id_account_health", "id_access_reviews", "id_baselines", "id_anomalies",
            "id_risks", "id_relationships", "id_correlations", "id_twin_snapshots", "id_advisories",
            "id_replay_runs", "id_export_history", "id_audit_log",
        )
        con = self._connect()
        try:
            return {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables}
        finally:
            con.close()

    def export_parquet_atomic(self, rows: list[dict[str, Any]], out_path: Path) -> dict[str, Any]:
        if not PARQUET_OK or not rows:
            return {"exported": False, "rows": len(rows)}
        out_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = out_path.with_suffix(".parquet.tmp")
        pq.write_table(pa.Table.from_pylist(rows), str(tmp))
        tmp.replace(out_path)
        duck_rows = None
        if DUCKDB_OK:
            dcon = duckdb.connect(":memory:")
            try:
                duck_rows = dcon.execute("SELECT COUNT(*) FROM read_parquet(?)", [str(out_path)]).fetchone()[0]
            finally:
                dcon.close()
        return {"exported": True, "rows": len(rows), "duckdb_verified_rows": duck_rows, "size_bytes": out_path.stat().st_size}
