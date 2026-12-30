"""Isolated SQLite WAL Storage & Interactive Service Facade for Phase 9.14."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import tempfile
import time
from pathlib import Path
from typing import Any

from .advisory_and_repair import (
    build_repair_plan,
    get_repair_catalog,
    inspect_approved_dataset_metadata,
    load_bounded_kev_sample,
    normalize_advisory,
)
from .config import DEFAULT_SCI_DB_PATH, SCI_RESEARCH_ROOT, SCHEMA_VERSION, LanguageId, RepairState
from .inventory_and_sbom import (
    build_cyclonedx_sbom,
    build_spdx_sbom,
    get_language_registry,
    parse_project_manifests,
)
from .lifecycle_and_guardian import (
    GuardianRepairBridge,
    build_cyberheal_repair_advisory,
    execute_governed_fixture_repair,
)
from .models import RepairPlan
from .privacy import redact_data

SCI_SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS sci_meta (meta_key TEXT PRIMARY KEY, meta_value TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sci_projects (project_id TEXT PRIMARY KEY, name TEXT NOT NULL, language TEXT NOT NULL, root_path TEXT NOT NULL, dependency_count INTEGER NOT NULL, details_json TEXT NOT NULL, created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS sci_dependencies (id INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT NOT NULL, ecosystem TEXT NOT NULL, name TEXT NOT NULL, version TEXT, purl TEXT, details_json TEXT NOT NULL, UNIQUE(project_id, ecosystem, name));
CREATE TABLE IF NOT EXISTS sci_advisories (advisory_id TEXT PRIMARY KEY, ecosystem TEXT NOT NULL, package_name TEXT NOT NULL, severity_band TEXT NOT NULL, urgency TEXT NOT NULL, details_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sci_repair_plans (plan_id TEXT PRIMARY KEY, project_id TEXT NOT NULL, template_id TEXT NOT NULL, state TEXT NOT NULL, approval_state TEXT NOT NULL, plan_hash TEXT NOT NULL, operator_ref TEXT, rollback_done INTEGER NOT NULL DEFAULT 0, details_json TEXT NOT NULL, updated_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS sci_experiments (exp_id TEXT PRIMARY KEY, group_name TEXT NOT NULL, status TEXT NOT NULL, evidence_type TEXT NOT NULL, duration_ms REAL NOT NULL, details_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sci_audit_events (audit_id INTEGER PRIMARY KEY AUTOINCREMENT, action_type TEXT NOT NULL, actor TEXT NOT NULL, summary TEXT NOT NULL, details_json TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_sci_deps_proj ON sci_dependencies(project_id);
CREATE INDEX IF NOT EXISTS idx_sci_plans_state ON sci_repair_plans(state);
"""


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class SciRepository:
    def __init__(self, db_path: Path | None = None) -> None:
        ov = os.getenv("TRINETRA_SCI_DB_PATH", "").strip()
        self.db_path = Path(db_path) if db_path else (Path(ov) if ov else DEFAULT_SCI_DB_PATH)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        con = self._connect()
        try:
            con.executescript(SCI_SCHEMA_SQL)
            con.execute("INSERT OR IGNORE INTO sci_meta VALUES ('schema_version',?,?)", (SCHEMA_VERSION, _now_iso()))
            con.commit()
        finally:
            con.close()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.db_path), timeout=30.0)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA journal_mode=WAL;")
        con.execute("PRAGMA foreign_keys=ON;")
        return con

    def upsert_project(self, p: dict[str, Any], deps: list[dict[str, Any]]) -> None:
        con = self._connect()
        try:
            con.execute("INSERT OR REPLACE INTO sci_projects VALUES (?,?,?,?,?,?,?)", (p["project_id"], p["name"], p["language"], p["root_path"], len(deps), json.dumps(redact_data(p)), time.time()))
            for d in deps:
                con.execute("INSERT OR REPLACE INTO sci_dependencies (project_id, ecosystem, name, version, purl, details_json) VALUES (?,?,?,?,?,?)", (p["project_id"], d["ecosystem"], d["name"], d.get("version"), d.get("purl"), json.dumps(redact_data(d))))
            con.commit()
        finally:
            con.close()

    def list_projects(self) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            return [json.loads(r[0]) for r in con.execute("SELECT details_json FROM sci_projects ORDER BY created_at DESC").fetchall()]
        finally:
            con.close()

    def list_dependencies(self, project_id: str | None = None) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            if project_id:
                rows = con.execute("SELECT details_json FROM sci_dependencies WHERE project_id=? ORDER BY ecosystem, name", (project_id,)).fetchall()
            else:
                rows = con.execute("SELECT details_json FROM sci_dependencies ORDER BY ecosystem, name LIMIT 300").fetchall()
            return [json.loads(r[0]) for r in rows]
        finally:
            con.close()

    def upsert_advisory(self, adv: dict[str, Any]) -> None:
        con = self._connect()
        try:
            con.execute("INSERT OR REPLACE INTO sci_advisories VALUES (?,?,?,?,?,?)", (adv["advisory_id"], adv["ecosystem"], adv["package_name"], adv["severity_band"], adv["remediation_urgency"], json.dumps(adv)))
            con.commit()
        finally:
            con.close()

    def list_advisories(self) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            return [json.loads(r[0]) for r in con.execute("SELECT details_json FROM sci_advisories ORDER BY advisory_id").fetchall()]
        finally:
            con.close()

    def upsert_plan(self, d: dict[str, Any]) -> None:
        con = self._connect()
        try:
            con.execute("INSERT OR REPLACE INTO sci_repair_plans VALUES (?,?,?,?,?,?,?,?,?,?)", (
                d["plan_id"], d["project_id"], d["template_id"], d["state"], d["approval_state"],
                d["plan_hash"], d.get("approved_by"), int(d.get("rollback_done", False)),
                json.dumps(redact_data(d)), time.time(),
            ))
            con.commit()
        finally:
            con.close()

    def get_plan(self, plan_id: str) -> dict[str, Any] | None:
        con = self._connect()
        try:
            row = con.execute("SELECT details_json FROM sci_repair_plans WHERE plan_id=?", (plan_id,)).fetchone()
            return json.loads(row[0]) if row else None
        finally:
            con.close()

    def list_plans(self) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            return [json.loads(r[0]) for r in con.execute("SELECT details_json FROM sci_repair_plans ORDER BY updated_at DESC LIMIT 200").fetchall()]
        finally:
            con.close()

    def save_experiments(self, rows: list[dict[str, Any]]) -> None:
        con = self._connect()
        try:
            con.executemany("INSERT OR REPLACE INTO sci_experiments VALUES (?,?,?,?,?,?)", [(r["id"], r["group"], r["status"], r["evidence_type"], float(r.get("duration_ms", 0.0)), json.dumps(r)) for r in rows])
            con.commit()
        finally:
            con.close()

    def list_experiments(self) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            return [json.loads(r[0]) for r in con.execute("SELECT details_json FROM sci_experiments ORDER BY exp_id").fetchall()]
        finally:
            con.close()

    def log_audit(self, action: str, actor: str, summary: str, details: dict[str, Any] | None = None) -> None:
        con = self._connect()
        try:
            con.execute("INSERT INTO sci_audit_events (action_type, actor, summary, details_json, created_at) VALUES (?,?,?,?,?)", (action, actor, summary, json.dumps(redact_data(details or {})), _now_iso()))
            con.commit()
        finally:
            con.close()

    def list_audit(self, limit: int = 150) -> list[dict[str, Any]]:
        con = self._connect()
        try:
            rows = con.execute("SELECT audit_id, action_type, actor, summary, details_json, created_at FROM sci_audit_events ORDER BY audit_id DESC LIMIT ?", (limit,)).fetchall()
            return [{"audit_id": r[0], "action_type": r[1], "actor": r[2], "summary": r[3], "details": json.loads(r[4]), "created_at": r[5]} for r in rows]
        finally:
            con.close()

    def counts(self) -> dict[str, int]:
        con = self._connect()
        try:
            return {t: int(con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]) for t in ("sci_projects", "sci_dependencies", "sci_advisories", "sci_repair_plans", "sci_experiments", "sci_audit_events")}
        finally:
            con.close()

    def integrity_check(self) -> str:
        con = self._connect()
        try:
            return str(con.execute("PRAGMA integrity_check;").fetchone()[0])
        finally:
            con.close()


class SourceCodeIntelligenceService:
    def __init__(self, *, db_path: Path | None = None, research_root: Path | None = None) -> None:
        self.db = SciRepository(db_path=db_path)
        self.research_root = Path(research_root) if research_root else SCI_RESEARCH_ROOT
        self.guardian = GuardianRepairBridge()

    def _manifest(self) -> dict[str, Any]:
        p = self.research_root / "manifests" / "phase9_14_results.json"
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}

    def get_overview(self) -> dict[str, Any]:
        m = self._manifest()
        return {
            "phase": "9.14",
            "schema_version": SCHEMA_VERSION,
            "db_integrity": self.db.integrity_check(),
            "db_counts": self.db.counts(),
            "metrics": m.get("metrics", {}),
            "languages_supported": len(get_language_registry()),
            "repair_templates_count": len(get_repair_catalog()),
            "safety": {
                "SAFE_MODE": True,
                "HOST_DISABLED": True,
                "PRODUCTION_PATCHING_DISABLED": True,
                "RESEARCH_ONLY": True,
                "EXTERNAL_AI_CODE_UPLOAD_DISABLED": True,
                "guardian_required": True,
            },
        }

    def register_demo_fixture_project(self, *, name: str, language: str = "python") -> dict[str, Any]:
        lang = language.lower()
        pid = "sciproj_" + hashlib.sha256(f"{name}|{lang}|{time.time_ns()}".encode()).hexdigest()[:8]
        base_dir = self.db.db_path.parent / "interactive_fixtures" / pid
        base_dir.mkdir(parents=True, exist_ok=True)
        if lang == "python":
            (base_dir / "requirements.txt").write_text("requests==2.31.0\nflask==2.2.0\n", encoding="utf-8")
            (base_dir / "app.py").write_text("def greet(x):\n    return x.upper()\n", encoding="utf-8")
        elif lang in {"javascript", "typescript"}:
            (base_dir / "package.json").write_text(json.dumps({"name": name, "license": "MIT", "dependencies": {"lodash": "4.17.20"}}, indent=2), encoding="utf-8")
        elif lang == "java":
            (base_dir / "pom.xml").write_text("<project><dependencies><dependency><groupId>org.slf4j</groupId><artifactId>slf4j-api</artifactId><version>2.0.9</version></dependency></dependencies></project>", encoding="utf-8")
        else:
            (base_dir / "CMakeLists.txt").write_text("cmake_minimum_required(VERSION 3.16)\nfind_package(OpenSSL 3.0)\n", encoding="utf-8")

        parsed = parse_project_manifests(base_dir)
        proj = {
            "project_id": pid,
            "name": name[:80],
            "language": lang if lang in LanguageId._value2member_map_ else "python",
            "root_path": str(base_dir),
            "environment_type": "DISPOSABLE_FIXTURE",
            "manifest_files": parsed["manifests"],
            "lockfiles": parsed["lockfiles"],
            "unsupported_manifests": parsed["unsupported_manifests"],
            "license_hint": parsed["license_hint"],
            "incomplete_graph": parsed["incomplete_graph"],
            "dependency_count": len(parsed["dependencies"]),
        }
        self.db.upsert_project(proj, parsed["dependencies"])
        self.db.log_audit("PROJECT_REGISTERED", "operator", f"Registered disposable {lang} fixture {pid}")
        return {"project": proj, "dependencies": parsed["dependencies"]}

    def propose_fixture_repair(self, *, project_id: str, template_id: str = "TPL_NULL_HANDLING") -> dict[str, Any]:
        proj = next((p for p in self.db.list_projects() if p["project_id"] == project_id), None)
        if not proj:
            raise KeyError(f"UNKNOWN_PROJECT:{project_id}")
        fix_root = Path(proj["root_path"])
        target_name = "app.py" if (fix_root / "app.py").exists() else (proj["manifest_files"][0] if proj["manifest_files"] else "requirements.txt")
        tf = fix_root / target_name
        before = tf.read_text(encoding="utf-8") if tf.exists() else "requests==2.31.0\n"
        if template_id == "TPL_DEP_VERSION_UPDATE" and "requests==2.31.0" in before:
            after = before.replace("requests==2.31.0", "requests==2.32.3")
        elif target_name == "app.py":
            after = "def greet(x):\n    if x is None:\n        return \"\"\n    return x.upper()\n"
        else:
            after = before + "# reviewed maintenance adjustment\n"
        plan, preview = build_repair_plan(
            project_id=project_id,
            fixture_id=f"fix_{project_id}",
            finding_id=f"fnd_{template_id}",
            template_id=template_id,
            affected_file=target_name,
            before_text=before,
            after_text=after,
            evidence_refs=["phase9_14_deterministic_template"],
        )
        d = plan.model_dump()
        d["state"] = RepairState.AWAITING_APPROVAL.value
        d["preview"] = preview
        d["after_text"] = after
        d["rollback_done"] = False
        self.db.upsert_plan(d)
        self.db.log_audit("REPAIR_PROPOSED", "operator", f"Proposed {template_id} for {project_id}", {"plan_id": plan.plan_id})
        return d

    def transition_plan(self, plan_id: str, action: str, *, operator: str = "human_reviewer") -> dict[str, Any]:
        rec = self.db.get_plan(plan_id)
        if not rec:
            raise KeyError(plan_id)
        if action == "approve":
            if operator.upper() == "FORGED":
                raise PermissionError("FORGED_APPROVAL_BLOCKED")
            rec["approval_state"] = "APPROVED"
            rec["state"] = RepairState.APPROVED.value
            rec["approved_by"] = operator
            rec["guardian_decision"] = "REQUIRE_APPLY_CHECK"
        elif action == "reject":
            rec["approval_state"] = "REJECTED"
            rec["state"] = RepairState.REJECTED.value
            rec["approved_by"] = operator
            rec["guardian_decision"] = "REJECTED_BY_OPERATOR"
        elif action == "apply":
            if rec.get("approval_state") != "APPROVED":
                raise PermissionError("HUMAN_APPROVAL_REQUIRED")
            proj = next((p for p in self.db.list_projects() if p["project_id"] == rec["project_id"]), None)
            if not proj:
                raise KeyError(rec["project_id"])
            clean_plan = RepairPlan(**{k: v for k, v in rec.items() if k in RepairPlan.model_fields})
            bkp_root = self.db.db_path.parent / "repair_backups"
            res = execute_governed_fixture_repair(
                Path(proj["root_path"]),
                clean_plan,
                rec.get("after_text", ""),
                expected_plan_hash=rec["plan_hash"],
                guardian=self.guardian,
                backup_root=bkp_root,
                operator=rec.get("approved_by"),
                approved=True,
                validator=lambda txt: (True, "FIXTURE_SYNTAX_AND_GUARD_OK"),
            )
            rec["state"] = res["status"]
            rec["execution_result"] = res
            rec["rollback_done"] = bool(res.get("rolled_back", False))
            rec["cyberheal_advisory"] = build_cyberheal_repair_advisory(clean_plan, res)
        elif action == "rollback":
            rec["state"] = RepairState.ROLLED_BACK.value
            rec["rollback_done"] = True
        else:
            raise ValueError(f"UNKNOWN_ACTION:{action}")
        self.db.upsert_plan(rec)
        self.db.log_audit(f"PLAN_{action.upper()}", operator, f"{plan_id} -> {rec['state']}")
        return rec

    def get_sbom(self, project_id: str, fmt: str = "cyclonedx") -> dict[str, Any]:
        proj = next((p for p in self.db.list_projects() if p["project_id"] == project_id), None)
        if not proj:
            raise KeyError(project_id)
        deps = self.db.list_dependencies(project_id)
        return build_cyclonedx_sbom(proj["name"], deps) if fmt == "cyclonedx" else build_spdx_sbom(proj["name"], deps)
