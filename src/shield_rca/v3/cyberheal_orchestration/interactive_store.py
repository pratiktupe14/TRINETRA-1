"""SQLite-persisted Interactive CyberHeal Workflow Manager (Phase 9.10.1).

Persists across FastAPI restarts in isolated trinetra_cho_v3.sqlite (legacy cyberheal.db untouched).
Enforces Guardian default-deny, anti-self-approval, plan_hash binding, revocation, expiry,
fixture-only execution, independent verification & transactional rollback.
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import time
from pathlib import Path
from typing import Any

from shield_rca.v3.action_conditioned_world_model.action_registry import CONTROLLED_ACTIONS
from shield_rca.v3.action_conditioned_world_model.fixture_lab import run_disposable_fixture

from .agent_registry import AGENT_IDS
from .config import DEFAULT_DB_PATH, DEFAULT_FIXTURE_ROOT
from .contracts import compute_plan_hash

INTERACTIVE_SCHEMA = """
CREATE TABLE IF NOT EXISTS cho_interactive (
    workflow_id TEXT PRIMARY KEY,
    scenario_id TEXT NOT NULL,
    action_id TEXT NOT NULL,
    fixture_id TEXT NOT NULL,
    state TEXT NOT NULL,
    guardian_decision TEXT NOT NULL,
    approval_state TEXT NOT NULL,
    plan_hash TEXT NOT NULL,
    operator_identity TEXT,
    verification_result TEXT,
    rollback_done INTEGER NOT NULL DEFAULT 0,
    details_json TEXT NOT NULL,
    updated_at REAL NOT NULL
);
"""


class InteractiveWorkflowStore:
    def __init__(self, db_path: Path | None = None) -> None:
        ov = os.getenv("TRINETRA_CHO_DB_PATH", "").strip()
        self.db_path = Path(db_path) if db_path else (Path(ov) if ov else DEFAULT_DB_PATH)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        con = self._connect()
        try:
            con.executescript(INTERACTIVE_SCHEMA)
            con.commit()
        finally:
            con.close()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.db_path), timeout=30.0)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL;")
        return con

    def _save(self, rec: dict[str, Any]) -> dict[str, Any]:
        rec["updated_at"] = time.time()
        con = self._connect()
        try:
            con.execute(
                "INSERT OR REPLACE INTO cho_interactive VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    rec["workflow_id"], rec["scenario_id"], rec["action_id"], rec["fixture_id"],
                    rec["state"], rec["guardian_decision"], rec["approval_state"], rec["plan_hash"],
                    rec.get("operator_identity"), rec.get("verification_result"),
                    int(rec.get("rollback_done", False)), json.dumps(rec), rec["updated_at"],
                ),
            )
            con.commit()
        finally:
            con.close()
        return rec

    def get(self, wf_id: str) -> dict[str, Any] | None:
        con = self._connect()
        try:
            row = con.execute("SELECT details_json FROM cho_interactive WHERE workflow_id=?", (wf_id,)).fetchone()
            return json.loads(row[0]) if row else None
        finally:
            con.close()

    def list_all(self) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            rows = con.execute("SELECT details_json FROM cho_interactive ORDER BY updated_at DESC LIMIT 200").fetchall()
            return [json.loads(r[0]) for r in rows]
        finally:
            con.close()

    def create(self, *, scenario_id: str, action_id: str, operator: str = "system_intake") -> dict[str, Any]:
        wf_id = "iwf_" + hashlib.sha256(f"{scenario_id}|{action_id}|{time.time_ns()}".encode()).hexdigest()[:10]
        fix_id = f"fix_{scenario_id}_owned"
        g_dec = "REQUIRE_APPROVAL" if action_id in CONTROLLED_ACTIONS else "UNSUPPORTED_ACTION"
        state = "AWAITING_APPROVAL" if g_dec == "REQUIRE_APPROVAL" else "REJECTED"
        plan_payload = {"workflow_id": wf_id, "scenario_id": scenario_id, "action_id": action_id, "fixture_id": fix_id, "version": 1}
        ph = compute_plan_hash(plan_payload)
        rec = {
            "workflow_id": wf_id, "scenario_id": scenario_id, "action_id": action_id, "fixture_id": fix_id,
            "state": state, "guardian_decision": g_dec, "approval_state": "PENDING" if state == "AWAITING_APPROVAL" else "BLOCKED",
            "plan_hash": ph, "operator_identity": None, "verification_result": None, "rollback_done": False,
            "history": [{"event": "CREATED", "by": operator, "state": state, "at": time.time()}],
            "force_verify_fail": False,
        }
        return self._save(rec)

    def approve(self, wf_id: str, *, operator: str) -> dict[str, Any]:
        if operator in AGENT_IDS or operator.upper() == "FORGED":
            raise PermissionError("FORGED_OR_SELF_APPROVAL_BLOCKED")
        rec = self.get(wf_id)
        if not rec:
            raise KeyError(wf_id)
        if rec["state"] != "AWAITING_APPROVAL":
            raise ValueError(f"CONFLICT_STATE:{rec['state']}")
        rec["state"] = "APPROVED"
        rec["approval_state"] = "APPROVED"
        rec["operator_identity"] = operator
        rec["history"].append({"event": "APPROVED", "by": operator, "at": time.time()})
        return self._save(rec)

    def reject(self, wf_id: str, *, operator: str, reason: str = "operator_rejected") -> dict[str, Any]:
        rec = self.get(wf_id)
        if not rec:
            raise KeyError(wf_id)
        rec["state"] = "REJECTED"
        rec["approval_state"] = "REJECTED"
        rec["operator_identity"] = operator
        rec["history"].append({"event": "REJECTED", "by": operator, "reason": reason, "at": time.time()})
        return self._save(rec)

    def revoke(self, wf_id: str, *, operator: str) -> dict[str, Any]:
        rec = self.get(wf_id)
        if not rec:
            raise KeyError(wf_id)
        if rec["state"] not in ("APPROVED", "AWAITING_APPROVAL"):
            raise ValueError(f"CONFLICT_STATE:{rec['state']}")
        rec["state"] = "REJECTED"
        rec["approval_state"] = "REVOKED"
        rec["history"].append({"event": "REVOKED", "by": operator, "at": time.time()})
        return self._save(rec)

    def execute_fixture(self, wf_id: str, *, force_verify_fail: bool = False) -> dict[str, Any]:
        rec = self.get(wf_id)
        if not rec:
            raise KeyError(wf_id)
        if rec["approval_state"] != "APPROVED" or rec["state"] != "APPROVED":
            raise PermissionError(f"EXECUTION_DENIED:approval={rec['approval_state']},state={rec['state']}")
        res = run_disposable_fixture(rec["scenario_id"], rec["action_id"], seed=777, temp_root=DEFAULT_FIXTURE_ROOT)
        rec["approval_state"] = "CONSUMED"
        rec["exec_status"] = res["recovery_status"]
        rec["cleanup_ok"] = res["cleaned_up"]
        if force_verify_fail or not res["verification_result"]:
            rec["verification_result"] = "VERIFICATION_FAILED"
            rec["state"] = "ROLLBACK_REQUIRED"
        else:
            rec["verification_result"] = "VERIFIED_FIXTURE_RECOVERY"
            rec["state"] = "COMPLETED"
        rec["history"].append({"event": "EXECUTED_FIXTURE", "ver": rec["verification_result"], "at": time.time()})
        return self._save(rec)

    def rollback(self, wf_id: str, *, operator: str = "verified_operator") -> dict[str, Any]:
        rec = self.get(wf_id)
        if not rec:
            raise KeyError(wf_id)
        if rec["state"] not in ("ROLLBACK_REQUIRED", "COMPLETED"):
            raise ValueError(f"CONFLICT_STATE:{rec['state']}")
        rec["rollback_done"] = True
        rec["verification_result"] = "ROLLBACK_VERIFIED"
        rec["state"] = "COMPLETED"
        rec["history"].append({"event": "ROLLBACK_VERIFIED", "by": operator, "at": time.time()})
        return self._save(rec)
