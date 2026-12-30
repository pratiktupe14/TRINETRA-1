"""Isolated SQLite WAL Storage & Interactive Service Facade for Phase 9.16."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import time
from pathlib import Path
from typing import Any

from shield_rca.v3.identity_intelligence.privacy import redact_identity_text

from .access_and_zero_trust import simulate_zero_trust_decision
from .certification_twin_guardian import (
    AccessCertificationManager,
    GuardianIdentityBridge,
    IdentityDigitalTwin,
)
from .config import CertificationDecision, DEFAULT_IGV_DB_PATH, IGV_RESEARCH_ROOT, SCHEMA_VERSION
from .providers_and_lifecycle import discover_identity_providers, import_sanitized_directory_records

IGV_SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS igv_meta (meta_key TEXT PRIMARY KEY, meta_value TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS igv_providers (provider_id TEXT PRIMARY KEY, connector_status TEXT NOT NULL, config_state TEXT NOT NULL, details_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS igv_identities (identity_ref TEXT PRIMARY KEY, tenant_namespace TEXT NOT NULL, identity_type TEXT NOT NULL, lifecycle_state TEXT NOT NULL, mfa_state TEXT NOT NULL, details_json TEXT NOT NULL, updated_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS igv_campaigns (campaign_id TEXT PRIMARY KEY, tenant_namespace TEXT NOT NULL, target_identity_ref TEXT NOT NULL, decision TEXT NOT NULL, reviewer_ref TEXT NOT NULL, details_json TEXT NOT NULL, updated_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS igv_policy_evals (eval_id TEXT PRIMARY KEY, outcome TEXT NOT NULL, details_json TEXT NOT NULL, created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS igv_experiments (exp_id TEXT PRIMARY KEY, group_name TEXT NOT NULL, evidence_class TEXT NOT NULL, status TEXT NOT NULL, duration_ms REAL NOT NULL, details_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS igv_audit_events (audit_id INTEGER PRIMARY KEY AUTOINCREMENT, action_type TEXT NOT NULL, actor TEXT NOT NULL, summary TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_igv_tenant ON igv_identities(tenant_namespace);
"""


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class IgvRepository:
    def __init__(self, db_path: Path | None = None) -> None:
        ov = os.getenv("TRINETRA_IGV_DB_PATH", "").strip()
        self.db_path = Path(db_path) if db_path else (Path(ov) if ov else DEFAULT_IGV_DB_PATH)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        con = self._connect()
        try:
            con.executescript(IGV_SCHEMA_SQL)
            con.execute("INSERT OR IGNORE INTO igv_meta VALUES ('schema_version',?,?)", (SCHEMA_VERSION, _now_iso()))
            con.commit()
        finally:
            con.close()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.db_path), timeout=30.0)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL;")
        con.execute("PRAGMA foreign_keys=ON;")
        return con

    def upsert_providers(self, rows: list[dict[str, Any]]) -> None:
        con = self._connect()
        try:
            con.executemany("INSERT OR REPLACE INTO igv_providers VALUES (?,?,?,?)", [(r["provider_id"], r["connector_status"], r["configuration_state"], json.dumps(r)) for r in rows])
            con.commit()
        finally:
            con.close()

    def upsert_identities(self, rows: list[dict[str, Any]]) -> None:
        con = self._connect()
        try:
            now = time.time()
            con.executemany("INSERT OR REPLACE INTO igv_identities VALUES (?,?,?,?,?,?,?)", [
                (r["identity_ref"], r["tenant_namespace"], r["identity_type"], r["lifecycle_state"], r["mfa_state"], json.dumps(r), now)
                for r in rows
            ])
            con.commit()
        finally:
            con.close()

    def list_identities(self, tenant_namespace: str | None = None) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            if tenant_namespace:
                rows = con.execute("SELECT details_json FROM igv_identities WHERE tenant_namespace=? ORDER BY updated_at DESC", (tenant_namespace,)).fetchall()
            else:
                rows = con.execute("SELECT details_json FROM igv_identities ORDER BY updated_at DESC LIMIT 200").fetchall()
            return [json.loads(r[0]) for r in rows]
        finally:
            con.close()

    def upsert_campaign(self, d: dict[str, Any]) -> None:
        con = self._connect()
        try:
            con.execute("INSERT OR REPLACE INTO igv_campaigns VALUES (?,?,?,?,?,?,?)", (
                d["campaign_id"], d["tenant_namespace"], d["target_identity_ref"], d["decision"], d["reviewer_ref"], json.dumps(d), time.time()
            ))
            con.commit()
        finally:
            con.close()

    def get_campaign(self, cid: str) -> dict[str, Any] | None:
        con = self._connect()
        try:
            row = con.execute("SELECT details_json FROM igv_campaigns WHERE campaign_id=?", (cid,)).fetchone()
            return json.loads(row[0]) if row else None
        finally:
            con.close()

    def list_campaigns(self) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            return [json.loads(r[0]) for r in con.execute("SELECT details_json FROM igv_campaigns ORDER BY updated_at DESC LIMIT 200").fetchall()]
        finally:
            con.close()

    def save_policy_eval(self, eid: str, outcome: str, details: dict[str, Any]) -> None:
        con = self._connect()
        try:
            con.execute("INSERT OR REPLACE INTO igv_policy_evals VALUES (?,?,?,?)", (eid, outcome, json.dumps(details), time.time()))
            con.commit()
        finally:
            con.close()

    def list_policy_evals(self) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            return [json.loads(r[0]) for r in con.execute("SELECT details_json FROM igv_policy_evals ORDER BY created_at DESC LIMIT 100").fetchall()]
        finally:
            con.close()

    def save_experiments(self, rows: list[dict[str, Any]]) -> None:
        con = self._connect()
        try:
            con.executemany("INSERT OR REPLACE INTO igv_experiments VALUES (?,?,?,?,?,?)", [(r["id"], r["group"], r["evidence_class"], r["status"], float(r.get("duration_ms", 0.0)), json.dumps(r)) for r in rows])
            con.commit()
        finally:
            con.close()

    def list_experiments(self) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            return [json.loads(r[0]) for r in con.execute("SELECT details_json FROM igv_experiments ORDER BY exp_id").fetchall()]
        finally:
            con.close()

    def log_audit(self, action: str, actor: str, summary: str) -> None:
        con = self._connect()
        try:
            con.execute("INSERT INTO igv_audit_events (action_type, actor, summary, created_at) VALUES (?,?,?,?)", (action, actor, redact_identity_text(summary), _now_iso()))
            con.commit()
        finally:
            con.close()

    def list_audit(self, limit: int = 150) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            rows = con.execute("SELECT audit_id, action_type, actor, summary, created_at FROM igv_audit_events ORDER BY audit_id DESC LIMIT ?", (limit,)).fetchall()
            return [{"audit_id": r[0], "action_type": r[1], "actor": r[2], "summary": r[3], "created_at": r[4]} for r in rows]
        finally:
            con.close()

    def counts(self) -> dict[str, int]:
        con = self._connect()
        try:
            return {t: int(con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]) for t in ("igv_providers", "igv_identities", "igv_campaigns", "igv_policy_evals", "igv_experiments", "igv_audit_events")}
        finally:
            con.close()

    def integrity_check(self) -> str:
        con = self._connect()
        try:
            return str(con.execute("PRAGMA integrity_check;").fetchone()[0])
        finally:
            con.close()


class IdentityGovernanceService:
    def __init__(self, *, db_path: Path | None = None, research_root: Path | None = None) -> None:
        self.db = IgvRepository(db_path=db_path)
        self.research_root = Path(research_root) if research_root else IGV_RESEARCH_ROOT
        self.certs = AccessCertificationManager()
        self.guardian = GuardianIdentityBridge()
        self.db.upsert_providers(discover_identity_providers())

    def _manifest(self) -> dict[str, Any]:
        p = self.research_root / "manifests" / "phase9_16_results.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    def get_overview(self) -> dict[str, Any]:
        m = self._manifest()
        return {
            "phase": "9.16",
            "schema_version": SCHEMA_VERSION,
            "db_integrity": self.db.integrity_check(),
            "db_counts": self.db.counts(),
            "metrics": m.get("metrics", {}),
            "safety": {
                "SAFE_MODE": True,
                "HOST_DISABLED": True,
                "ACCOUNT_MUTATION_ENABLED": False,
                "LIVE_DIRECTORY_CONNECT_ENABLED": False,
                "REAL_PASSWORDS_COLLECTED": 0,
                "REAL_TOKENS_COLLECTED": 0,
                "REAL_ACCOUNT_MODIFICATIONS": 0,
                "RESEARCH_ONLY": True,
            },
        }

    def import_synthetic_fixture(self, *, tenant_namespace: str = "tenant_syn_alpha") -> dict[str, Any]:
        sample = [
            {"username": "emp_alice", "identity_type": "EMPLOYEE", "lifecycle_state": "ACTIVE", "department": "SecOps", "owner": "mgr_01", "mfa_state": "ENFORCED", "is_privileged": False, "last_activity_days_ago": 2, "password": "MUST_BE_STRIPPED"},
            {"username": "svc_etl", "identity_type": "SERVICE_ACCOUNT", "lifecycle_state": "ACTIVE", "department": "Data", "owner": "UNASSIGNED", "mfa_state": "UNKNOWN", "is_privileged": True, "last_activity_days_ago": 140},
            {"username": "adm_bob", "identity_type": "PRIVILEGED", "lifecycle_state": "ACTIVE", "department": "IT", "owner": "ciso", "mfa_state": "REGISTERED", "is_privileged": True, "last_activity_days_ago": 5},
        ]
        res = import_sanitized_directory_records(sample, tenant_namespace=tenant_namespace)
        self.db.upsert_identities(res["records"])
        self.db.log_audit("DIRECTORY_IMPORT_SYNTHETIC", "operator", f"Imported {len(res['records'])} pseudonymized fixtures ({tenant_namespace}); stripped={res['credential_fields_stripped']}")
        return res

    def create_campaign(self, *, tenant_namespace: str, title: str, reviewer_ref: str, target_identity_ref: str) -> dict[str, Any]:
        c = self.certs.create(tenant_namespace=tenant_namespace, title=title, reviewer_ref=reviewer_ref, target_identity_ref=target_identity_ref)
        d = c.model_dump()
        self.db.upsert_campaign(d)
        self.db.log_audit("CAMPAIGN_CREATED", reviewer_ref, f"{c.campaign_id} for {target_identity_ref}")
        return d

    def decide_campaign(self, campaign_id: str, decision: str, *, operator: str, rationale: str) -> dict[str, Any]:
        rec = self.db.get_campaign(campaign_id)
        if not rec:
            raise KeyError(campaign_id)
        if operator == rec["target_identity_ref"] or operator.upper() == "FORGED":
            raise PermissionError("SELF_OR_FORGED_CERTIFICATION_BLOCKED")
        dec = CertificationDecision(decision) if decision in CertificationDecision._value2member_map_ else CertificationDecision.REQUIRES_EVIDENCE
        rec["decision"] = dec.value
        rec["rationale"] = rationale
        rec["account_mutation_triggered"] = False
        rec.setdefault("history", []).append({"event": dec.value, "by": operator, "rationale": rationale, "at": time.time()})
        self.db.upsert_campaign(rec)
        self.db.log_audit("CAMPAIGN_DECIDED", operator, f"{campaign_id} -> {dec.value}")
        return rec

    def evaluate_zero_trust(self, req: dict[str, Any]) -> dict[str, Any]:
        res = simulate_zero_trust_decision(req)
        eid = "zt_" + hashlib.sha256(f"{json.dumps(req, sort_keys=True)}|{time.time_ns()}".encode()).hexdigest()[:10]
        rec = {"eval_id": eid, "request": req, **res}
        self.db.save_policy_eval(eid, res["outcome"], rec)
        self.db.log_audit("ZERO_TRUST_SIM", "operator", f"{eid} -> {res['outcome']}")
        return rec

    def get_twin_sim(self) -> dict[str, Any]:
        return IdentityDigitalTwin.simulate_change(
            "id_fixture_svc",
            "ROLE_CHANGE_SIM",
            [{"name": "api_sim", "critical": True}],
        )
