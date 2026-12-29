"""Isolated SQLite WAL repository for TRINETRA v3.0 Phase 9.3 Detection Engineering.

Stored under D:\\TRINETRA\\dataset\\12_processed\\detection_engineering\\trinetra_detection_v3.sqlite
(or TRINETRA_DETECTION_DB_PATH override for isolated tests).
NEVER modifies operational cyberheal.db or Phase 9.2 Knowledge Graph snapshots.
Uses explicit try/finally connection closing to prevent Windows WinError 32 file locks.
"""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from typing import Any


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS detection_sources (
    source_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    rule_format TEXT NOT NULL,
    source_path TEXT NOT NULL,
    license TEXT NOT NULL,
    commercial_use_status TEXT NOT NULL,
    integrity_status TEXT NOT NULL,
    sha256_or_tree_hash TEXT NOT NULL,
    archive_size_bytes INTEGER NOT NULL DEFAULT 0,
    rule_files_total INTEGER NOT NULL DEFAULT 0,
    unique_rule_count INTEGER NOT NULL DEFAULT 0,
    duplicate_count INTEGER NOT NULL DEFAULT 0,
    compiled_count INTEGER NOT NULL DEFAULT 0,
    skipped_unsupported_count INTEGER NOT NULL DEFAULT 0,
    engine_name TEXT NOT NULL DEFAULT '',
    engine_version TEXT NOT NULL DEFAULT '',
    snapshot_info TEXT NOT NULL DEFAULT '',
    safety_notes TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS detection_rules (
    rule_uid TEXT PRIMARY KEY,
    source_id TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    title TEXT NOT NULL,
    rule_format TEXT NOT NULL,
    severity TEXT NOT NULL,
    status TEXT NOT NULL,
    os_targets TEXT NOT NULL,
    logsource_product TEXT NOT NULL,
    logsource_category TEXT NOT NULL,
    logsource_service TEXT NOT NULL,
    attack_techniques TEXT NOT NULL,
    attack_tactics TEXT NOT NULL,
    tags TEXT NOT NULL,
    folder_bucket TEXT NOT NULL,
    relative_path TEXT NOT NULL,
    license TEXT NOT NULL,
    is_duplicate INTEGER NOT NULL DEFAULT 0,
    is_deprecated INTEGER NOT NULL DEFAULT 0,
    has_sequence_logic INTEGER NOT NULL DEFAULT 0,
    action_suppressed_count INTEGER NOT NULL DEFAULT 0,
    compile_status TEXT NOT NULL,
    raw_snippet TEXT NOT NULL,
    metadata_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_de_rules_source ON detection_rules(source_id);
CREATE INDEX IF NOT EXISTS idx_de_rules_format ON detection_rules(rule_format);
CREATE INDEX IF NOT EXISTS idx_de_rules_sev ON detection_rules(severity);
CREATE INDEX IF NOT EXISTS idx_de_rules_prod ON detection_rules(logsource_product);
CREATE INDEX IF NOT EXISTS idx_de_rules_cat ON detection_rules(logsource_category);

CREATE TABLE IF NOT EXISTS rule_attack_links (
    rule_uid TEXT NOT NULL,
    technique_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    rule_format TEXT NOT NULL,
    PRIMARY KEY (rule_uid, technique_id)
);
CREATE INDEX IF NOT EXISTS idx_de_attack_tech ON rule_attack_links(technique_id);

CREATE TABLE IF NOT EXISTS replay_runs (
    run_id TEXT PRIMARY KEY,
    started_at TEXT NOT NULL,
    completed_at TEXT NOT NULL,
    replay_mode TEXT NOT NULL,
    events_evaluated INTEGER NOT NULL,
    malicious_events INTEGER NOT NULL,
    benign_events INTEGER NOT NULL,
    rules_evaluated INTEGER NOT NULL,
    raw_matches INTEGER NOT NULL,
    alerts_created INTEGER NOT NULL,
    alerts_deduplicated INTEGER NOT NULL,
    true_positives INTEGER NOT NULL,
    false_positives INTEGER NOT NULL,
    false_negatives INTEGER NOT NULL,
    true_negatives INTEGER NOT NULL,
    yara_rules_compiled INTEGER NOT NULL DEFAULT 0,
    yara_fixtures_scanned INTEGER NOT NULL DEFAULT 0,
    yara_fixture_hits INTEGER NOT NULL DEFAULT 0,
    latency_ms REAL NOT NULL,
    details_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS detection_alerts (
    alert_id TEXT PRIMARY KEY,
    fingerprint TEXT UNIQUE NOT NULL,
    run_id TEXT NOT NULL,
    rule_uid TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    rule_title TEXT NOT NULL,
    source_id TEXT NOT NULL,
    rule_format TEXT NOT NULL,
    severity TEXT NOT NULL,
    confidence REAL NOT NULL,
    state TEXT NOT NULL,
    host TEXT NOT NULL,
    scenario_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    is_malicious_ground_truth INTEGER,
    attack_techniques TEXT NOT NULL,
    evidence_json TEXT NOT NULL,
    hit_count INTEGER NOT NULL DEFAULT 1,
    first_seen_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    suppressed_by TEXT
);
CREATE INDEX IF NOT EXISTS idx_de_alerts_state ON detection_alerts(state);
CREATE INDEX IF NOT EXISTS idx_de_alerts_sev ON detection_alerts(severity);

CREATE TABLE IF NOT EXISTS alert_transitions (
    transition_id INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_id TEXT NOT NULL,
    from_state TEXT NOT NULL,
    to_state TEXT NOT NULL,
    actor TEXT NOT NULL,
    rationale TEXT NOT NULL,
    transitioned_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_de_trans_alert ON alert_transitions(alert_id);

CREATE TABLE IF NOT EXISTS tuning_suppressions (
    suppression_id TEXT PRIMARY KEY,
    rule_id TEXT NOT NULL,
    host_pattern TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT,
    active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS custom_rules (
    custom_rule_id TEXT PRIMARY KEY,
    rule_format TEXT NOT NULL,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    validation_status TEXT NOT NULL,
    validation_message TEXT NOT NULL,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cyberheal_packets (
    packet_id TEXT PRIMARY KEY,
    alert_id TEXT NOT NULL,
    target_agent_context TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS catalog_meta (
    meta_key TEXT PRIMARY KEY,
    meta_value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


def _now_utc() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class DetectionRepository:
    """Thread-safe SQLite repository with explicit handle closure on Windows."""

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
            con.commit()
        finally:
            con.close()

    def upsert_sources(self, sources: list[dict[str, Any]]) -> None:
        con = self._connect()
        try:
            con.executemany(
                """
                INSERT INTO detection_sources (
                    source_id, display_name, rule_format, source_path, license,
                    commercial_use_status, integrity_status, sha256_or_tree_hash,
                    archive_size_bytes, rule_files_total, unique_rule_count,
                    duplicate_count, compiled_count, skipped_unsupported_count,
                    engine_name, engine_version, snapshot_info, safety_notes, updated_at
                ) VALUES (
                    :source_id, :display_name, :rule_format, :source_path, :license,
                    :commercial_use_status, :integrity_status, :sha256_or_tree_hash,
                    :archive_size_bytes, :rule_files_total, :unique_rule_count,
                    :duplicate_count, :compiled_count, :skipped_unsupported_count,
                    :engine_name, :engine_version, :snapshot_info, :safety_notes, :updated_at
                )
                ON CONFLICT(source_id) DO UPDATE SET
                    display_name=excluded.display_name,
                    integrity_status=excluded.integrity_status,
                    sha256_or_tree_hash=excluded.sha256_or_tree_hash,
                    archive_size_bytes=excluded.archive_size_bytes,
                    rule_files_total=excluded.rule_files_total,
                    unique_rule_count=excluded.unique_rule_count,
                    duplicate_count=excluded.duplicate_count,
                    compiled_count=excluded.compiled_count,
                    skipped_unsupported_count=excluded.skipped_unsupported_count,
                    engine_name=excluded.engine_name,
                    engine_version=excluded.engine_version,
                    snapshot_info=excluded.snapshot_info,
                    safety_notes=excluded.safety_notes,
                    updated_at=excluded.updated_at
                """,
                sources,
            )
            con.commit()
        finally:
            con.close()

    def replace_rules(self, rules: list[dict[str, Any]], attack_links: list[tuple[str, str, str, str]]) -> None:
        con = self._connect()
        try:
            con.execute("DELETE FROM detection_rules")
            con.execute("DELETE FROM rule_attack_links")
            con.executemany(
                """
                INSERT OR REPLACE INTO detection_rules (
                    rule_uid, source_id, rule_id, title, rule_format, severity, status,
                    os_targets, logsource_product, logsource_category, logsource_service,
                    attack_techniques, attack_tactics, tags, folder_bucket, relative_path,
                    license, is_duplicate, is_deprecated, has_sequence_logic,
                    action_suppressed_count, compile_status, raw_snippet, metadata_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        r["rule_uid"], r["source_id"], r["rule_id"], r["title"],
                        r["rule_format"], r["severity"], r["status"],
                        json.dumps(r["os_targets"]), r["logsource_product"],
                        r["logsource_category"], r["logsource_service"],
                        json.dumps(r["attack_techniques"]), json.dumps(r["attack_tactics"]),
                        json.dumps(r["tags"]), r["folder_bucket"], r["relative_path"],
                        r["license"], int(r["is_duplicate"]), int(r["is_deprecated"]),
                        int(r["has_sequence_logic"]), int(r["action_suppressed_count"]),
                        r["compile_status"], r["raw_snippet"][:8000],
                        json.dumps(r["metadata_json"]),
                    )
                    for r in rules
                ],
            )
            con.executemany(
                "INSERT OR IGNORE INTO rule_attack_links (rule_uid, technique_id, source_id, rule_format) VALUES (?, ?, ?, ?)",
                attack_links,
            )
            con.execute(
                "INSERT OR REPLACE INTO catalog_meta (meta_key, meta_value, updated_at) VALUES (?, ?, ?)",
                ("last_catalog_build", _now_utc(), _now_utc()),
            )
            con.commit()
        finally:
            con.close()

    def set_meta(self, key: str, value: str) -> None:
        con = self._connect()
        try:
            con.execute(
                "INSERT OR REPLACE INTO catalog_meta (meta_key, meta_value, updated_at) VALUES (?, ?, ?)",
                (key, value, _now_utc()),
            )
            con.commit()
        finally:
            con.close()

    def get_meta(self, key: str) -> str | None:
        con = self._connect()
        try:
            row = con.execute("SELECT meta_value FROM catalog_meta WHERE meta_key=?", (key,)).fetchone()
            return str(row[0]) if row else None
        finally:
            con.close()

    def list_sources(self) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            rows = con.execute("SELECT * FROM detection_sources ORDER BY source_id").fetchall()
            return [dict(r) for r in rows]
        finally:
            con.close()

    def query_rules(
        self,
        *,
        search: str = "",
        source_id: str = "",
        rule_format: str = "",
        severity: str = "",
        product: str = "",
        technique: str = "",
        limit: int = 40,
        offset: int = 0,
    ) -> dict[str, Any]:
        con = self._connect()
        try:
            where = ["1=1"]
            params: list[Any] = []
            if search.strip():
                like = f"%{search.strip()}%"
                where.append("(title LIKE ? OR rule_id LIKE ? OR attack_techniques LIKE ? OR logsource_category LIKE ?)")
                params.extend([like, like, like, like])
            if source_id.strip():
                where.append("source_id = ?")
                params.append(source_id.strip())
            if rule_format.strip():
                where.append("rule_format = ?")
                params.append(rule_format.strip().upper())
            if severity.strip():
                where.append("severity = ?")
                params.append(severity.strip().upper())
            if product.strip():
                where.append("LOWER(logsource_product) = ?")
                params.append(product.strip().lower())
            if technique.strip():
                where.append("UPPER(attack_techniques) LIKE ?")
                params.append(f"%{technique.strip().upper()}%")
            clause = " AND ".join(where)
            total = con.execute(f"SELECT COUNT(*) FROM detection_rules WHERE {clause}", params).fetchone()[0]
            rows = con.execute(
                f"""
                SELECT rule_uid, source_id, rule_id, title, rule_format, severity, status,
                       os_targets, logsource_product, logsource_category, logsource_service,
                       attack_techniques, attack_tactics, folder_bucket, relative_path,
                       license, is_duplicate, is_deprecated, has_sequence_logic,
                       action_suppressed_count, compile_status
                FROM detection_rules
                WHERE {clause}
                ORDER BY is_deprecated ASC, source_id ASC, title ASC
                LIMIT ? OFFSET ?
                """,
                [*params, limit, offset],
            ).fetchall()
            items = []
            for r in rows:
                d = dict(r)
                for col in ("os_targets", "attack_techniques", "attack_tactics"):
                    d[col] = json.loads(d[col])
                d["is_duplicate"] = bool(d["is_duplicate"])
                d["is_deprecated"] = bool(d["is_deprecated"])
                d["has_sequence_logic"] = bool(d["has_sequence_logic"])
                items.append(d)
            return {"items": items, "total": total, "limit": limit, "offset": offset}
        finally:
            con.close()

    def get_rule(self, rule_uid: str) -> dict[str, Any] | None:
        con = self._connect()
        try:
            row = con.execute(
                "SELECT * FROM detection_rules WHERE rule_uid = ? OR rule_id = ? LIMIT 1",
                (rule_uid, rule_uid),
            ).fetchone()
            if not row:
                return None
            d = dict(row)
            for col in ("os_targets", "attack_techniques", "attack_tactics", "tags", "metadata_json"):
                d[col] = json.loads(d[col])
            d["is_duplicate"] = bool(d["is_duplicate"])
            d["is_deprecated"] = bool(d["is_deprecated"])
            d["has_sequence_logic"] = bool(d["has_sequence_logic"])
            return d
        finally:
            con.close()

    def get_rule_aggregates(self) -> dict[str, Any]:
        con = self._connect()
        try:
            total = con.execute("SELECT COUNT(*) FROM detection_rules").fetchone()[0]
            by_source = {r[0]: r[1] for r in con.execute("SELECT source_id, COUNT(*) FROM detection_rules GROUP BY source_id").fetchall()}
            by_format = {r[0]: r[1] for r in con.execute("SELECT rule_format, COUNT(*) FROM detection_rules GROUP BY rule_format").fetchall()}
            by_sev = {r[0]: r[1] for r in con.execute("SELECT severity, COUNT(*) FROM detection_rules GROUP BY severity").fetchall()}
            by_compile = {r[0]: r[1] for r in con.execute("SELECT compile_status, COUNT(*) FROM detection_rules GROUP BY compile_status").fetchall()}
            by_product = {r[0]: r[1] for r in con.execute("SELECT logsource_product, COUNT(*) FROM detection_rules WHERE logsource_product != '' GROUP BY logsource_product ORDER BY COUNT(*) DESC LIMIT 12").fetchall()}
            by_category = {r[0]: r[1] for r in con.execute("SELECT logsource_category, COUNT(*) FROM detection_rules WHERE logsource_category != '' GROUP BY logsource_category ORDER BY COUNT(*) DESC LIMIT 12").fetchall()}
            seq_count = con.execute("SELECT COUNT(*) FROM detection_rules WHERE has_sequence_logic=1").fetchone()[0]
            dup_count = con.execute("SELECT COUNT(*) FROM detection_rules WHERE is_duplicate=1").fetchone()[0]
            dep_count = con.execute("SELECT COUNT(*) FROM detection_rules WHERE is_deprecated=1").fetchone()[0]
            kill_sup = con.execute("SELECT COALESCE(SUM(action_suppressed_count), 0) FROM detection_rules").fetchone()[0]
            uniq_techs = con.execute("SELECT COUNT(DISTINCT technique_id) FROM rule_attack_links").fetchone()[0]
            return {
                "total_rules": total,
                "by_source": by_source,
                "by_format": by_format,
                "by_severity": by_sev,
                "by_compile_status": by_compile,
                "top_products": by_product,
                "top_categories": by_category,
                "sequence_rules": seq_count,
                "duplicate_flagged_rules": dup_count,
                "deprecated_rules": dep_count,
                "kill_process_actions_suppressed": kill_sup,
                "unique_attack_techniques_covered": uniq_techs,
            }
        finally:
            con.close()

    def get_covered_techniques(self) -> dict[str, dict[str, Any]]:
        con = self._connect()
        try:
            rows = con.execute(
                "SELECT technique_id, source_id, COUNT(DISTINCT rule_uid) FROM rule_attack_links GROUP BY technique_id, source_id"
            ).fetchall()
            out: dict[str, dict[str, Any]] = {}
            for tech, src, cnt in rows:
                entry = out.setdefault(tech, {"technique_id": tech, "total_rules": 0, "sources": {}})
                entry["total_rules"] += cnt
                entry["sources"][src] = cnt
            return out
        finally:
            con.close()

    def insert_replay_run(self, rec: dict[str, Any]) -> None:
        con = self._connect()
        try:
            con.execute(
                """
                INSERT INTO replay_runs (
                    run_id, started_at, completed_at, replay_mode, events_evaluated,
                    malicious_events, benign_events, rules_evaluated, raw_matches,
                    alerts_created, alerts_deduplicated, true_positives, false_positives,
                    false_negatives, true_negatives, yara_rules_compiled,
                    yara_fixtures_scanned, yara_fixture_hits, latency_ms, details_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rec["run_id"], rec["started_at"], rec["completed_at"], rec["replay_mode"],
                    rec["events_evaluated"], rec["malicious_events"], rec["benign_events"],
                    rec["rules_evaluated"], rec["raw_matches"], rec["alerts_created"],
                    rec["alerts_deduplicated"], rec["true_positives"], rec["false_positives"],
                    rec["false_negatives"], rec["true_negatives"], rec["yara_rules_compiled"],
                    rec["yara_fixtures_scanned"], rec["yara_fixture_hits"], rec["latency_ms"],
                    json.dumps(rec["details_json"]),
                ),
            )
            con.commit()
        finally:
            con.close()

    def list_replay_runs(self, limit: int = 20) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            rows = con.execute("SELECT * FROM replay_runs ORDER BY completed_at DESC LIMIT ?", (limit,)).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["details_json"] = json.loads(d["details_json"])
                out.append(d)
            return out
        finally:
            con.close()

    def upsert_alert(self, alert: dict[str, Any]) -> tuple[bool, str]:
        """Returns (created_new, alert_id)."""
        con = self._connect()
        try:
            existing = con.execute(
                "SELECT alert_id, hit_count FROM detection_alerts WHERE fingerprint=?",
                (alert["fingerprint"],),
            ).fetchone()
            if existing:
                con.execute(
                    "UPDATE detection_alerts SET hit_count=?, last_seen_at=? WHERE alert_id=?",
                    (existing[1] + 1, alert["last_seen_at"], existing[0]),
                )
                con.commit()
                return False, str(existing[0])
            con.execute(
                """
                INSERT INTO detection_alerts (
                    alert_id, fingerprint, run_id, rule_uid, rule_id, rule_title,
                    source_id, rule_format, severity, confidence, state, host,
                    scenario_id, event_id, is_malicious_ground_truth, attack_techniques,
                    evidence_json, hit_count, first_seen_at, last_seen_at, suppressed_by
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)
                """,
                (
                    alert["alert_id"], alert["fingerprint"], alert["run_id"],
                    alert["rule_uid"], alert["rule_id"], alert["rule_title"],
                    alert["source_id"], alert["rule_format"], alert["severity"],
                    alert["confidence"], alert["state"], alert["host"],
                    alert["scenario_id"], alert["event_id"],
                    None if alert.get("is_malicious_ground_truth") is None else int(bool(alert["is_malicious_ground_truth"])),
                    json.dumps(alert["attack_techniques"]),
                    json.dumps(alert["evidence_json"]),
                    alert["first_seen_at"], alert["last_seen_at"], alert.get("suppressed_by"),
                ),
            )
            con.execute(
                "INSERT INTO alert_transitions (alert_id, from_state, to_state, actor, rationale, transitioned_at) VALUES (?, ?, ?, ?, ?, ?)",
                (alert["alert_id"], "NONE", alert["state"], "replay_engine", "Initial offline detection alert", alert["first_seen_at"]),
            )
            con.commit()
            return True, str(alert["alert_id"])
        finally:
            con.close()

    def list_alerts(self, *, state: str = "", severity: str = "", search: str = "", limit: int = 50) -> dict[str, Any]:
        con = self._connect()
        try:
            where = ["1=1"]
            params: list[Any] = []
            if state.strip():
                where.append("state = ?")
                params.append(state.strip().upper())
            if severity.strip():
                where.append("severity = ?")
                params.append(severity.strip().upper())
            if search.strip():
                like = f"%{search.strip()}%"
                where.append("(rule_title LIKE ? OR host LIKE ? OR scenario_id LIKE ? OR attack_techniques LIKE ?)")
                params.extend([like, like, like, like])
            clause = " AND ".join(where)
            total = con.execute(f"SELECT COUNT(*) FROM detection_alerts WHERE {clause}", params).fetchone()[0]
            rows = con.execute(
                f"SELECT * FROM detection_alerts WHERE {clause} ORDER BY last_seen_at DESC LIMIT ?",
                [*params, limit],
            ).fetchall()
            items = []
            for r in rows:
                d = dict(r)
                d["attack_techniques"] = json.loads(d["attack_techniques"])
                d["evidence_json"] = json.loads(d["evidence_json"])
                d["is_malicious_ground_truth"] = None if d["is_malicious_ground_truth"] is None else bool(d["is_malicious_ground_truth"])
                items.append(d)
            counts_by_state = {r[0]: r[1] for r in con.execute("SELECT state, COUNT(*) FROM detection_alerts GROUP BY state").fetchall()}
            return {"items": items, "total": total, "counts_by_state": counts_by_state}
        finally:
            con.close()

    def get_alert(self, alert_id: str) -> dict[str, Any] | None:
        con = self._connect()
        try:
            row = con.execute("SELECT * FROM detection_alerts WHERE alert_id=?", (alert_id,)).fetchone()
            if not row:
                return None
            d = dict(row)
            d["attack_techniques"] = json.loads(d["attack_techniques"])
            d["evidence_json"] = json.loads(d["evidence_json"])
            d["is_malicious_ground_truth"] = None if d["is_malicious_ground_truth"] is None else bool(d["is_malicious_ground_truth"])
            trans = con.execute(
                "SELECT from_state, to_state, actor, rationale, transitioned_at FROM alert_transitions WHERE alert_id=? ORDER BY transition_id ASC",
                (alert_id,),
            ).fetchall()
            d["transitions"] = [dict(t) for t in trans]
            return d
        finally:
            con.close()

    def update_alert_state(self, alert_id: str, from_state: str, to_state: str, actor: str, rationale: str) -> None:
        now = _now_utc()
        con = self._connect()
        try:
            con.execute("UPDATE detection_alerts SET state=?, last_seen_at=? WHERE alert_id=?", (to_state, now, alert_id))
            con.execute(
                "INSERT INTO alert_transitions (alert_id, from_state, to_state, actor, rationale, transitioned_at) VALUES (?, ?, ?, ?, ?, ?)",
                (alert_id, from_state, to_state, actor, rationale, now),
            )
            con.commit()
        finally:
            con.close()

    def add_suppression(self, rec: dict[str, Any]) -> None:
        con = self._connect()
        try:
            con.execute(
                "INSERT INTO tuning_suppressions (suppression_id, rule_id, host_pattern, reason, created_by, created_at, expires_at, active) VALUES (?, ?, ?, ?, ?, ?, ?, 1)",
                (rec["suppression_id"], rec["rule_id"], rec["host_pattern"], rec["reason"], rec["created_by"], rec["created_at"], rec.get("expires_at")),
            )
            con.commit()
        finally:
            con.close()

    def list_suppressions(self, active_only: bool = False) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            q = "SELECT * FROM tuning_suppressions WHERE active=1 ORDER BY created_at DESC" if active_only else "SELECT * FROM tuning_suppressions ORDER BY created_at DESC"
            return [dict(r) for r in con.execute(q).fetchall()]
        finally:
            con.close()

    def deactivate_suppression(self, suppression_id: str) -> bool:
        con = self._connect()
        try:
            cur = con.execute("UPDATE tuning_suppressions SET active=0 WHERE suppression_id=?", (suppression_id,))
            con.commit()
            return cur.rowcount > 0
        finally:
            con.close()

    def add_custom_rule(self, rec: dict[str, Any]) -> None:
        con = self._connect()
        try:
            con.execute(
                "INSERT INTO custom_rules (custom_rule_id, rule_format, title, content, validation_status, validation_message, created_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (rec["custom_rule_id"], rec["rule_format"], rec["title"], rec["content"], rec["validation_status"], rec["validation_message"], rec["created_by"], rec["created_at"]),
            )
            con.commit()
        finally:
            con.close()

    def list_custom_rules(self) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            return [dict(r) for r in con.execute("SELECT * FROM custom_rules ORDER BY created_at DESC").fetchall()]
        finally:
            con.close()

    def save_cyberheal_packet(self, packet: dict[str, Any]) -> None:
        con = self._connect()
        try:
            con.execute(
                "INSERT OR REPLACE INTO cyberheal_packets (packet_id, alert_id, target_agent_context, payload_json, created_at) VALUES (?, ?, ?, ?, ?)",
                (packet["packet_id"], packet["alert_id"], packet["target_agent_context"], json.dumps(packet), packet["created_at"]),
            )
            con.commit()
        finally:
            con.close()

    def list_cyberheal_packets(self, limit: int = 50) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            rows = con.execute("SELECT payload_json FROM cyberheal_packets ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
            return [json.loads(r[0]) for r in rows]
        finally:
            con.close()
