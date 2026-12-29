"""Isolated SQLite WAL + atomic Parquet + DuckDB storage for Phase 9.5 Network Intelligence."""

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
CREATE TABLE IF NOT EXISTS net_meta (meta_key TEXT PRIMARY KEY, meta_value TEXT NOT NULL, updated_at TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS net_sources (
    source_id TEXT PRIMARY KEY, display_name TEXT NOT NULL, classification TEXT NOT NULL,
    relative_path TEXT NOT NULL, format TEXT NOT NULL, size_bytes INTEGER NOT NULL,
    integrity_status TEXT NOT NULL, supported_purposes TEXT NOT NULL,
    unsupported_purposes TEXT NOT NULL, details_json TEXT NOT NULL, updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS net_authorizations (
    authorization_id TEXT PRIMARY KEY, operator TEXT NOT NULL, mode TEXT NOT NULL,
    approved_source TEXT NOT NULL, scope TEXT NOT NULL, metadata_categories TEXT NOT NULL,
    purpose TEXT NOT NULL, state TEXT NOT NULL, created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL, revoked_at TEXT, stop_reason TEXT, updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS net_flow_windows (
    window_id TEXT PRIMARY KEY, source_id TEXT NOT NULL, window_seconds INTEGER NOT NULL,
    window_start_ts REAL, window_start_iso TEXT, flow_count INTEGER NOT NULL,
    total_packets INTEGER, total_bytes INTEGER, active_pairs INTEGER NOT NULL,
    failure_ratio REAL, protocol_dist_json TEXT NOT NULL, service_dist_json TEXT NOT NULL,
    metrics_json TEXT NOT NULL, ingested_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_nw_win_src ON net_flow_windows(source_id, window_seconds);

CREATE TABLE IF NOT EXISTS net_devices (
    device_id TEXT PRIMARY KEY, classification TEXT NOT NULL, source_id TEXT NOT NULL,
    first_seen_iso TEXT, last_seen_iso TEXT, flow_count INTEGER NOT NULL DEFAULT 0,
    bytes_total INTEGER NOT NULL DEFAULT 0, device_category TEXT NOT NULL,
    confidence TEXT NOT NULL, endpoint_ref TEXT, metadata_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS net_topology_edges (
    edge_id TEXT PRIMARY KEY, src_id TEXT NOT NULL, dst_id TEXT NOT NULL,
    service_category TEXT NOT NULL, source_id TEXT NOT NULL, flow_count INTEGER NOT NULL,
    bytes_total INTEGER NOT NULL, first_seen_iso TEXT, last_seen_iso TEXT,
    relationship_type TEXT NOT NULL, confidence TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS net_dns_aggregates (
    agg_id TEXT PRIMARY KEY, source_id TEXT NOT NULL, window_label TEXT NOT NULL,
    query_count INTEGER NOT NULL, unique_sources INTEGER NOT NULL,
    unique_resolved_targets INTEGER NOT NULL, failure_ratio REAL,
    details_json TEXT NOT NULL, created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS net_health_snapshots (
    snapshot_id TEXT PRIMARY KEY, source_id TEXT NOT NULL, state TEXT NOT NULL,
    category TEXT NOT NULL, metrics_json TEXT NOT NULL, findings_json TEXT NOT NULL,
    observed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS net_baselines (
    baseline_id TEXT PRIMARY KEY, metric_name TEXT NOT NULL, scope_id TEXT NOT NULL,
    version TEXT NOT NULL, median_val REAL, mad_val REAL, ewma_val REAL, p95_val REAL,
    samples_count INTEGER NOT NULL, frozen INTEGER NOT NULL, updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS net_anomalies (
    evidence_id TEXT PRIMARY KEY, scope_id TEXT NOT NULL, metric_name TEXT NOT NULL,
    window_label TEXT NOT NULL, measured_value REAL, reference_value REAL,
    deviation_magnitude REAL, status TEXT NOT NULL, severity TEXT NOT NULL,
    confidence TEXT NOT NULL, benign_alternatives_json TEXT NOT NULL,
    missing_evidence TEXT NOT NULL, recommendation TEXT NOT NULL, created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS net_risk_assessments (
    risk_id TEXT PRIMARY KEY, asset_id TEXT NOT NULL, risk_level TEXT NOT NULL,
    likelihood TEXT NOT NULL, impact TEXT NOT NULL, confidence TEXT NOT NULL,
    contributions_json TEXT NOT NULL, remediation_authorized INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS net_correlations (
    correlation_id TEXT PRIMARY KEY, device_id TEXT NOT NULL, endpoint_ref TEXT,
    association_type TEXT NOT NULL, window_label TEXT NOT NULL,
    evidence_refs_json TEXT NOT NULL, conflicting_evidence_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS net_twin_snapshots (
    snapshot_id TEXT PRIMARY KEY, window_seconds INTEGER NOT NULL,
    state_origin TEXT NOT NULL, payload_json TEXT NOT NULL, created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS net_replay_runs (
    run_id TEXT PRIMARY KEY, source_id TEXT NOT NULL, flows_processed INTEGER NOT NULL,
    duplicates_ignored INTEGER NOT NULL, out_of_order_count INTEGER NOT NULL,
    windows_emitted INTEGER NOT NULL, elapsed_ms REAL NOT NULL,
    details_json TEXT NOT NULL, created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS net_export_history (
    export_id TEXT PRIMARY KEY, format TEXT NOT NULL, row_count INTEGER NOT NULL,
    size_bytes INTEGER NOT NULL, output_sha256 TEXT NOT NULL, operator TEXT NOT NULL,
    redacted INTEGER NOT NULL, created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS net_audit_log (
    audit_id INTEGER PRIMARY KEY AUTOINCREMENT, action_type TEXT NOT NULL,
    actor TEXT NOT NULL, summary TEXT NOT NULL, details_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class NetworkV3Repository:
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.db_path), timeout=30.0)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL;")
        con.execute("PRAGMA synchronous=NORMAL;")
        return con

    def _init_schema(self) -> None:
        con = self._connect()
        try:
            con.executescript(SCHEMA_SQL)
            con.execute("INSERT OR IGNORE INTO net_meta VALUES ('schema_version','network-db-v3.0',?)", (_now(),))
            con.commit()
        finally:
            con.close()

    def record_audit(self, action_type: str, actor: str, summary: str, details: dict[str, Any] | None = None) -> None:
        con = self._connect()
        try:
            con.execute(
                "INSERT INTO net_audit_log (action_type, actor, summary, details_json, created_at) VALUES (?,?,?,?,?)",
                (action_type, actor, summary[:400], json.dumps(details or {}), _now()),
            )
            con.commit()
        finally:
            con.close()

    def list_audit(self, limit: int = 50) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            rows = con.execute("SELECT * FROM net_audit_log ORDER BY audit_id DESC LIMIT ?", (limit,)).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["details"] = json.loads(d.pop("details_json"))
                out.append(d)
            return out
        finally:
            con.close()

    def upsert_sources(self, items: list[dict[str, Any]]) -> None:
        con = self._connect()
        try:
            con.executemany(
                """
                INSERT OR REPLACE INTO net_sources (
                    source_id, display_name, classification, relative_path, format, size_bytes,
                    integrity_status, supported_purposes, unsupported_purposes, details_json, updated_at
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?)
                """,
                [
                    (
                        x["source_id"], x["display_name"], x["classification"], x["relative_path"],
                        x["format"], x["size_bytes"], x["integrity_status"],
                        json.dumps(x["supported_purposes"]), json.dumps(x["unsupported_purposes"]),
                        json.dumps(x.get("details", {})), _now(),
                    )
                    for x in items
                ],
            )
            con.commit()
        finally:
            con.close()

    def list_sources(self) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            out = []
            for r in con.execute("SELECT * FROM net_sources ORDER BY source_id").fetchall():
                d = dict(r)
                d["supported_purposes"] = json.loads(d["supported_purposes"])
                d["unsupported_purposes"] = json.loads(d["unsupported_purposes"])
                d["details"] = json.loads(d.pop("details_json"))
                out.append(d)
            return out
        finally:
            con.close()

    def save_authorization(self, rec: dict[str, Any]) -> None:
        con = self._connect()
        try:
            con.execute(
                """
                INSERT INTO net_authorizations VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(authorization_id) DO UPDATE SET
                    state=excluded.state, revoked_at=excluded.revoked_at,
                    stop_reason=excluded.stop_reason, updated_at=excluded.updated_at
                """,
                (
                    rec["authorization_id"], rec["operator"], rec["mode"], rec["approved_source"],
                    rec["scope"], json.dumps(rec["metadata_categories"]), rec["purpose"], rec["state"],
                    rec["created_at"], rec["expires_at"], rec.get("revoked_at"), rec.get("stop_reason"), rec["updated_at"],
                ),
            )
            con.commit()
        finally:
            con.close()

    def get_authorization(self, aid: str) -> dict[str, Any] | None:
        con = self._connect()
        try:
            r = con.execute("SELECT * FROM net_authorizations WHERE authorization_id=?", (aid,)).fetchone()
            if not r:
                return None
            d = dict(r)
            d["metadata_categories"] = json.loads(d["metadata_categories"])
            return d
        finally:
            con.close()

    def list_authorizations(self) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            out = []
            for r in con.execute("SELECT * FROM net_authorizations ORDER BY created_at DESC").fetchall():
                d = dict(r)
                d["metadata_categories"] = json.loads(d["metadata_categories"])
                out.append(d)
            return out
        finally:
            con.close()

    def save_flow_windows(self, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        con = self._connect()
        try:
            con.executemany(
                "INSERT OR REPLACE INTO net_flow_windows VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                [
                    (
                        r["window_id"], r["source_id"], r["window_seconds"], r.get("window_start_ts"),
                        r.get("window_start_iso"), r["flow_count"], r.get("total_packets"),
                        r.get("total_bytes"), r["active_pairs"], r.get("failure_ratio"),
                        json.dumps(r.get("protocol_dist", {})), json.dumps(r.get("service_dist", {})),
                        json.dumps(r.get("metrics", {})), _now(),
                    )
                    for r in rows
                ],
            )
            con.commit()
        finally:
            con.close()

    def list_flow_windows(self, *, source_id: str = "", window_seconds: int | None = None, limit: int = 50) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            where, params = ["1=1"], []
            if source_id:
                where.append("source_id=?"); params.append(source_id)
            if window_seconds is not None:
                where.append("window_seconds=?"); params.append(window_seconds)
            rows = con.execute(f"SELECT * FROM net_flow_windows WHERE {' AND '.join(where)} ORDER BY window_start_ts ASC LIMIT ?", [*params, limit]).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["protocol_dist"] = json.loads(d.pop("protocol_dist_json"))
                d["service_dist"] = json.loads(d.pop("service_dist_json"))
                d["metrics"] = json.loads(d.pop("metrics_json"))
                out.append(d)
            return out
        finally:
            con.close()

    def upsert_devices(self, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        con = self._connect()
        try:
            con.executemany(
                "INSERT OR REPLACE INTO net_devices VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                [
                    (
                        r["device_id"], r["classification"], r["source_id"], r.get("first_seen_iso"),
                        r.get("last_seen_iso"), r["flow_count"], r["bytes_total"], r["device_category"],
                        r["confidence"], r.get("endpoint_ref"), json.dumps(r.get("metadata", {})),
                    )
                    for r in rows
                ],
            )
            con.commit()
        finally:
            con.close()

    def list_devices(self, *, search: str = "", classification: str = "", limit: int = 60) -> dict[str, Any]:
        con = self._connect()
        try:
            where, params = ["1=1"], []
            if search.strip():
                where.append("(device_id LIKE ? OR device_category LIKE ?)"); like = f"%{search.strip()}%"; params.extend([like, like])
            if classification.strip():
                where.append("classification=?"); params.append(classification.strip().upper())
            total = con.execute(f"SELECT COUNT(*) FROM net_devices WHERE {' AND '.join(where)}", params).fetchone()[0]
            rows = con.execute(f"SELECT * FROM net_devices WHERE {' AND '.join(where)} ORDER BY bytes_total DESC LIMIT ?", [*params, limit]).fetchall()
            out = []
            for r in rows:
                d = dict(r); d["metadata"] = json.loads(d.pop("metadata_json")); out.append(d)
            return {"items": out, "total": total}
        finally:
            con.close()

    def upsert_edges(self, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        con = self._connect()
        try:
            con.executemany(
                "INSERT OR REPLACE INTO net_topology_edges VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                [
                    (
                        r["edge_id"], r["src_id"], r["dst_id"], r["service_category"], r["source_id"],
                        r["flow_count"], r["bytes_total"], r.get("first_seen_iso"), r.get("last_seen_iso"),
                        r["relationship_type"], r["confidence"],
                    )
                    for r in rows
                ],
            )
            con.commit()
        finally:
            con.close()

    def list_edges(self, limit: int = 80) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            return [dict(r) for r in con.execute("SELECT * FROM net_topology_edges ORDER BY bytes_total DESC LIMIT ?", (limit,)).fetchall()]
        finally:
            con.close()

    def save_simple(self, table: str, cols: tuple[str, ...], rows: list[tuple[Any, ...]]) -> None:
        if not rows:
            return
        ph = ",".join("?" for _ in cols)
        con = self._connect()
        try:
            con.executemany(f"INSERT OR REPLACE INTO {table} ({','.join(cols)}) VALUES ({ph})", rows)
            con.commit()
        finally:
            con.close()

    def list_table(self, table: str, order_col: str, limit: int = 50) -> list[dict[str, Any]]:
        allowed = {
            "net_dns_aggregates", "net_health_snapshots", "net_baselines", "net_anomalies",
            "net_risk_assessments", "net_correlations", "net_twin_snapshots", "net_replay_runs",
            "net_export_history",
        }
        if table not in allowed:
            raise ValueError(f"Disallowed table: {table}")
        con = self._connect()
        try:
            rows = con.execute(f"SELECT * FROM {table} ORDER BY {order_col} DESC LIMIT ?", (limit,)).fetchall()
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

    def get_counts(self) -> dict[str, int]:
        tables = (
            "net_sources", "net_authorizations", "net_flow_windows", "net_devices",
            "net_topology_edges", "net_dns_aggregates", "net_health_snapshots",
            "net_baselines", "net_anomalies", "net_risk_assessments", "net_correlations",
            "net_twin_snapshots", "net_replay_runs", "net_export_history", "net_audit_log",
        )
        con = self._connect()
        try:
            return {t: con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables}
        finally:
            con.close()
