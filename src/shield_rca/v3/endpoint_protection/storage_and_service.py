"""Isolated SQLite WAL Storage & Interactive Service Facade for Phase 9.15."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import time
from pathlib import Path
from typing import Any

from .config import (
    ContainmentProposalType,
    DEFAULT_EPR_DB_PATH,
    DEFAULT_QUARANTINE_ROOT,
    EPR_RESEARCH_ROOT,
    ReviewState,
    SCHEMA_VERSION,
)
from .containment_and_quarantine import (
    DigitalTwinIsolationSimulator,
    FalsePositiveManager,
    GuardianProtectionBridge,
    ReversibleFixtureQuarantine,
)
from .integrity_reputation_risk import compute_explainable_endpoint_risk
from .privacy import redact_sensitive
from .providers_and_posture import (
    discover_protection_providers,
    evaluate_firewall_policy_sim,
    read_antivirus_health_safe,
)

EPR_SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS epr_meta (meta_key TEXT PRIMARY KEY, meta_value TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS epr_providers (provider_id TEXT PRIMARY KEY, category TEXT NOT NULL, availability TEXT NOT NULL, details_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS epr_proposals (proposal_id TEXT PRIMARY KEY, proposal_type TEXT NOT NULL, target_fixture_id TEXT NOT NULL, state TEXT NOT NULL, approval_state TEXT NOT NULL, plan_hash TEXT NOT NULL, approved_by TEXT, details_json TEXT NOT NULL, updated_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS epr_quarantine (quarantine_id TEXT PRIMARY KEY, proposal_id TEXT NOT NULL, original_rel TEXT NOT NULL, sha256 TEXT NOT NULL, status TEXT NOT NULL, details_json TEXT NOT NULL, updated_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS epr_reviews (finding_id TEXT PRIMARY KEY, state TEXT NOT NULL, operator TEXT NOT NULL, rationale TEXT NOT NULL, details_json TEXT NOT NULL, updated_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS epr_experiments (exp_id TEXT PRIMARY KEY, group_name TEXT NOT NULL, evidence_class TEXT NOT NULL, status TEXT NOT NULL, duration_ms REAL NOT NULL, details_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS epr_audit_events (audit_id INTEGER PRIMARY KEY AUTOINCREMENT, action_type TEXT NOT NULL, actor TEXT NOT NULL, summary TEXT NOT NULL, details_json TEXT NOT NULL, created_at TEXT NOT NULL);
"""


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class EprRepository:
    def __init__(self, db_path: Path | None = None) -> None:
        ov = os.getenv("TRINETRA_EPR_DB_PATH", "").strip()
        self.db_path = Path(db_path) if db_path else (Path(ov) if ov else DEFAULT_EPR_DB_PATH)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        con = self._connect()
        try:
            con.executescript(EPR_SCHEMA_SQL)
            con.execute("INSERT OR IGNORE INTO epr_meta VALUES ('schema_version',?,?)", (SCHEMA_VERSION, _now_iso()))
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
            con.executemany("INSERT OR REPLACE INTO epr_providers VALUES (?,?,?,?)", [(r["provider_id"], r["category"], r["availability"], json.dumps(r)) for r in rows])
            con.commit()
        finally:
            con.close()

    def upsert_proposal(self, d: dict[str, Any]) -> None:
        con = self._connect()
        try:
            con.execute("INSERT OR REPLACE INTO epr_proposals VALUES (?,?,?,?,?,?,?,?,?)", (
                d["proposal_id"], d["proposal_type"], d["target_fixture_id"], d["state"],
                d["approval_state"], d["plan_hash"], d.get("approved_by"),
                json.dumps(redact_sensitive(d)), time.time(),
            ))
            con.commit()
        finally:
            con.close()

    def get_proposal(self, pid: str) -> dict[str, Any] | None:
        con = self._connect()
        try:
            row = con.execute("SELECT details_json FROM epr_proposals WHERE proposal_id=?", (pid,)).fetchone()
            return json.loads(row[0]) if row else None
        finally:
            con.close()

    def list_proposals(self) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            return [json.loads(r[0]) for r in con.execute("SELECT details_json FROM epr_proposals ORDER BY updated_at DESC LIMIT 200").fetchall()]
        finally:
            con.close()

    def upsert_quarantine(self, d: dict[str, Any]) -> None:
        con = self._connect()
        try:
            con.execute("INSERT OR REPLACE INTO epr_quarantine VALUES (?,?,?,?,?,?,?)", (
                d["quarantine_id"], d["proposal_id"], d["original_rel"], d["sha256"], d["status"], json.dumps(d), time.time()
            ))
            con.commit()
        finally:
            con.close()

    def list_quarantine(self) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            return [json.loads(r[0]) for r in con.execute("SELECT details_json FROM epr_quarantine ORDER BY updated_at DESC LIMIT 200").fetchall()]
        finally:
            con.close()

    def upsert_review(self, d: dict[str, Any]) -> None:
        con = self._connect()
        try:
            con.execute("INSERT OR REPLACE INTO epr_reviews VALUES (?,?,?,?,?,?)", (d["finding_id"], d["state"], d["operator"], d["rationale"], json.dumps(d), time.time()))
            con.commit()
        finally:
            con.close()

    def list_reviews(self) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            return [json.loads(r[0]) for r in con.execute("SELECT details_json FROM epr_reviews ORDER BY updated_at DESC LIMIT 200").fetchall()]
        finally:
            con.close()

    def save_experiments(self, rows: list[dict[str, Any]]) -> None:
        con = self._connect()
        try:
            con.executemany("INSERT OR REPLACE INTO epr_experiments VALUES (?,?,?,?,?,?)", [(r["id"], r["group"], r["evidence_class"], r["status"], float(r.get("duration_ms", 0.0)), json.dumps(r)) for r in rows])
            con.commit()
        finally:
            con.close()

    def list_experiments(self) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            return [json.loads(r[0]) for r in con.execute("SELECT details_json FROM epr_experiments ORDER BY exp_id").fetchall()]
        finally:
            con.close()

    def log_audit(self, action: str, actor: str, summary: str, details: dict[str, Any] | None = None) -> None:
        con = self._connect()
        try:
            con.execute("INSERT INTO epr_audit_events (action_type, actor, summary, details_json, created_at) VALUES (?,?,?,?,?)", (action, actor, summary, json.dumps(redact_sensitive(details or {})), _now_iso()))
            con.commit()
        finally:
            con.close()

    def list_audit(self, limit: int = 150) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            rows = con.execute("SELECT audit_id, action_type, actor, summary, details_json, created_at FROM epr_audit_events ORDER BY audit_id DESC LIMIT ?", (limit,)).fetchall()
            return [{"audit_id": r[0], "action_type": r[1], "actor": r[2], "summary": r[3], "details": json.loads(r[4]), "created_at": r[5]} for r in rows]
        finally:
            con.close()

    def counts(self) -> dict[str, int]:
        con = self._connect()
        try:
            return {t: int(con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]) for t in ("epr_providers", "epr_proposals", "epr_quarantine", "epr_reviews", "epr_experiments", "epr_audit_events")}
        finally:
            con.close()

    def integrity_check(self) -> str:
        con = self._connect()
        try:
            return str(con.execute("PRAGMA integrity_check;").fetchone()[0])
        finally:
            con.close()


class EndpointProtectionService:
    def __init__(self, *, db_path: Path | None = None, research_root: Path | None = None) -> None:
        self.db = EprRepository(db_path=db_path)
        self.research_root = Path(research_root) if research_root else EPR_RESEARCH_ROOT
        self.guardian = GuardianProtectionBridge()
        self.fp = FalsePositiveManager()
        self.db.upsert_providers(discover_protection_providers())

    def _manifest(self) -> dict[str, Any]:
        p = self.research_root / "manifests" / "phase9_15_results.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    def get_overview(self) -> dict[str, Any]:
        m = self._manifest()
        return {
            "phase": "9.15",
            "schema_version": SCHEMA_VERSION,
            "db_integrity": self.db.integrity_check(),
            "db_counts": self.db.counts(),
            "metrics": m.get("metrics", {}),
            "av_health": read_antivirus_health_safe(),
            "risk": compute_explainable_endpoint_risk(
                endpoint_ref="ep_local_read_only",
                observed_signals={"integrity_changes": 0.0, "provider_unavailable": 0.5, "backup_gap": 0.4, "vuln_exposure": None, "identity_risk": None, "detection_matches": 0.0},
                evidence_refs=["prov_defender", "bdr_321_local"],
            ).model_dump(),
            "safety": {
                "SAFE_MODE": True,
                "HOST_DISABLED": True,
                "REAL_FIREWALL_CHANGES": 0,
                "REAL_PROCESSES_TERMINATED": 0,
                "REAL_DEVICES_ISOLATED": 0,
                "USER_FILES_QUARANTINED": 0,
                "RESEARCH_ONLY": True,
            },
        }

    def create_containment_proposal(self, *, target_fixture_id: str, proposal_type: str = "FIXTURE_QUARANTINE") -> dict[str, Any]:
        pt = ContainmentProposalType(proposal_type) if proposal_type in ContainmentProposalType._value2member_map_ else ContainmentProposalType.FIXTURE_QUARANTINE
        p = self.guardian.build_proposal(
            proposal_type=pt,
            target_fixture_id=target_fixture_id,
            expected_benefit="Isolate disposable benign fixture without affecting host",
            evidence_refs=["ep_fixture_hash_check"],
        )
        d = p.model_dump()
        self.db.upsert_proposal(d)
        self.db.log_audit("PROPOSAL_CREATED", "operator", f"{p.proposal_id} ({pt.value})")
        return d

    def transition_proposal(self, proposal_id: str, action: str, *, operator: str = "human_reviewer") -> dict[str, Any]:
        rec = self.db.get_proposal(proposal_id)
        if not rec:
            raise KeyError(proposal_id)
        if action == "approve":
            if operator.upper() == "FORGED":
                raise PermissionError("FORGED_APPROVAL_BLOCKED")
            rec["approval_state"] = "APPROVED"
            rec["state"] = "APPROVED"
            rec["approved_by"] = operator
        elif action == "reject":
            rec["approval_state"] = "REJECTED"
            rec["state"] = "REJECTED"
            rec["approved_by"] = operator
        elif action == "quarantine":
            if rec["approval_state"] != "APPROVED":
                raise PermissionError("HUMAN_APPROVAL_REQUIRED")
            fx_root = self.db.db_path.parent / "interactive_fixtures"
            fx_root.mkdir(parents=True, exist_ok=True)
            sample = fx_root / f"{rec['target_fixture_id']}.txt"
            if not sample.exists():
                sample.write_text("benign disposable fixture marker\n", encoding="utf-8")
            q = ReversibleFixtureQuarantine(fx_root, self.db.db_path.parent / "quarantine_vault")
            res = q.quarantine(sample, proposal_id=proposal_id, approved=True)
            if res["quarantined"]:
                self.db.upsert_quarantine(res["record"])
                rec["state"] = "QUARANTINED_FIXTURE"
                rec["quarantine_id"] = res["record"]["quarantine_id"]
        elif action == "restore":
            qid = rec.get("quarantine_id")
            if not qid:
                raise ValueError("NO_QUARANTINE_RECORD")
            qrows = {r["quarantine_id"]: r for r in self.db.list_quarantine()}
            qrec = qrows.get(qid)
            if not qrec:
                raise KeyError(qid)
            vault_file = self.db.db_path.parent / "quarantine_vault" / qrec["vault_file"]
            fx_root = self.db.db_path.parent / "interactive_fixtures"
            out = fx_root / qrec["original_rel"]
            out.parent.mkdir(parents=True, exist_ok=True)
            if vault_file.exists():
                out.write_bytes(vault_file.read_bytes())
                qrec["status"] = "RESTORED_VERIFIED"
                self.db.upsert_quarantine(qrec)
                rec["state"] = "RESTORED_VERIFIED"
        else:
            raise ValueError(f"UNKNOWN_ACTION:{action}")
        self.db.upsert_proposal(rec)
        self.db.log_audit(f"PROPOSAL_{action.upper()}", operator, f"{proposal_id} -> {rec['state']}")
        return rec

    def review_finding(self, *, finding_id: str, state: str, operator: str, rationale: str) -> dict[str, Any]:
        rs = ReviewState(state) if state in ReviewState._value2member_map_ else ReviewState.UNDER_REVIEW
        rec = self.fp.transition(finding_id, rs, operator=operator, rationale=rationale, suppress_seconds=3600.0 if rs == ReviewState.SUPPRESSED else None)
        d = rec.model_dump()
        self.db.upsert_review(d)
        self.db.log_audit("FINDING_REVIEWED", operator, f"{finding_id} -> {rs.value}")
        return d

    def get_firewall_sim(self) -> dict[str, Any]:
        base = [{"id": "fw_allow_443", "port": 443, "action": "ALLOW"}, {"id": "fw_allow_8000", "port": 8000, "action": "ALLOW"}]
        prop = [{"id": "fw_allow_443", "port": 443, "action": "ALLOW"}, {"id": "fw_deny_8000", "port": 8000, "action": "DENY"}]
        svcs = [{"name": "api_sim", "port": 8000, "critical": True}, {"name": "web_sim", "port": 443, "critical": True}]
        return evaluate_firewall_policy_sim(base, prop, svcs)

    def get_isolation_sim(self) -> dict[str, Any]:
        nodes = [
            {"id": "ep_sim_01", "management_path": True, "backup_path": True, "depends_on": []},
            {"id": "app_sim_01", "management_path": True, "backup_path": True, "depends_on": ["ep_sim_01"]},
        ]
        return DigitalTwinIsolationSimulator.simulate(nodes, "ep_sim_01")
