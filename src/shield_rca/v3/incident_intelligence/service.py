"""Thread-safe facade service for TRINETRA v3.0 Phase 9.8 Incident Intelligence."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from pathlib import Path
from typing import Any

from shield_rca.v3.incident_intelligence.config import (
    AUTO_RETRAIN_ENABLED,
    COLLECTION_DEFAULT_STATE,
    CYBERHEAL_14_ROLES,
    DEFAULT_DB_PATH,
    GUARDIAN_REQUIRED,
    HOST_DISABLED,
    PRODUCTION_PROMOTION_ENABLED,
    REMEDIATION_AUTHORIZED,
    SAFE_MODE,
    SCHEMA_VERSION,
    SHADOW_DEFAULT_STATE,
)
from shield_rca.v3.incident_intelligence.correlation_engine import correlate_events
from shield_rca.v3.incident_intelligence.deduplication import compute_idempotency_key
from shield_rca.v3.incident_intelligence.domain_bridges import (
    build_advisory_response_plan,
    build_cyberheal_investigation_handoff,
    probe_domain_bridges,
)
from shield_rca.v3.incident_intelligence.evidence_contracts import (
    EvidenceRecord,
    normalize_event,
    utc_now_iso,
)
from shield_rca.v3.incident_intelligence.incident_engine import (
    build_incident_envelope,
    validate_lifecycle_transition,
)
from shield_rca.v3.incident_intelligence.privacy import redact_mapping
from shield_rca.v3.incident_intelligence.root_cause_graph import (
    build_incident_timeline,
    build_incident_twin_state,
    build_private_incident_graph,
    generate_root_cause_hypotheses,
)
from shield_rca.v3.incident_intelligence.storage import IncidentIntelligenceRepository


def _dict_to_ev(d: dict[str, Any]) -> EvidenceRecord:
    return EvidenceRecord(**d)


class IncidentIntelligenceV3Service:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path else Path(DEFAULT_DB_PATH)
        self.repo = IncidentIntelligenceRepository(self.db_path)

    def get_overview(self) -> dict[str, Any]:
        bridges = probe_domain_bridges()
        return {
            "phase": "9.8",
            "schema_version": SCHEMA_VERSION,
            "safe_mode": SAFE_MODE,
            "host_disabled": HOST_DISABLED,
            "collection_default_state": COLLECTION_DEFAULT_STATE,
            "shadow_default_state": SHADOW_DEFAULT_STATE,
            "production_promotion_enabled": PRODUCTION_PROMOTION_ENABLED,
            "guardian_required": GUARDIAN_REQUIRED,
            "remediation_authorized": REMEDIATION_AUTHORIZED,
            "auto_retrain_enabled": AUTO_RETRAIN_ENABLED,
            "cyberheal_roles_count": len(CYBERHEAL_14_ROLES),
            "domains_available": sum(1 for b in bridges if b["status"] == "AVAILABLE_READ_ONLY"),
            "domains_total": len(bridges),
            "counts": self.repo.get_counts(),
            "db_integrity": self.repo.integrity_check(),
        }

    def get_capabilities(self) -> dict[str, Any]:
        return {
            "schema_version": SCHEMA_VERSION,
            "bridges": probe_domain_bridges(),
            "cyberheal_roles": CYBERHEAL_14_ROLES,
            "advisory_only": True,
        }

    def ingest_replay_batch(
        self,
        raw_events: list[dict[str, Any]],
        *,
        namespace: str = "controlled_fixture",
        window_key: str = "5m",
        actor: str = "local_operator",
    ) -> dict[str, Any]:
        """Deterministic, idempotent replay batch ingestion -> correlate -> build incident envelope."""
        input_hash = hashlib.sha256(json.dumps(raw_events, sort_keys=True, default=str).encode("utf-8")).hexdigest()
        accepted_evs: list[EvidenceRecord] = []
        dups = 0
        for raw in raw_events:
            ev = normalize_event(raw, default_namespace=namespace)
            ikey = compute_idempotency_key(ev)
            inserted, _ = self.repo.insert_evidence_idempotent(ev.to_dict(), ikey)
            if inserted:
                accepted_evs.append(ev)
            else:
                dups += 1

        corrs = correlate_events(accepted_evs, window_key=window_key)
        if corrs:
            self.repo.save_generic(
                "ii_correlations",
                ("correlation_id", "source_namespace", "entity_ref", "evidence_a_id", "evidence_b_id", "window_key", "outcome", "confidence", "details_json", "created_at"),
                [(c["correlation_id"], c["source_namespace"], c["entity_ref"], c["evidence_a_id"], c["evidence_b_id"], c["window_key"], c["outcome"], c["confidence"], json.dumps(c), utc_now_iso()) for c in corrs],
            )

        incidents_created = 0
        if accepted_evs:
            # Group connected correlated components by entity
            inc = build_incident_envelope(
                title=f"[{namespace}] Correlated investigation ({len(accepted_evs)} obs)",
                category="CROSS_DOMAIN_CORRELATION" if len({e.source_domain for e in accepted_evs}) > 1 else "SINGLE_DOMAIN_REVIEW",
                evidence_items=accepted_evs,
                correlations=corrs,
                namespace=namespace,
                owner=actor,
            )
            self.repo.save_incident(inc)
            hyps = generate_root_cause_hypotheses(inc["incident_id"], accepted_evs)
            self.repo.save_generic(
                "ii_hypotheses",
                ("hypothesis_id", "incident_id", "category", "status", "confidence", "details_json", "created_at"),
                [(h["hypothesis_id"], h["incident_id"], h["category"], h["status"], h["confidence"], json.dumps(h), utc_now_iso()) for h in hyps],
            )
            plan = build_advisory_response_plan(inc, hyps)
            self.repo.save_generic(
                "ii_response_plans",
                ("plan_id", "incident_id", "guardian_required", "remediation_authorized", "details_json", "created_at"),
                [(plan["plan_id"], plan["incident_id"], 1, 0, json.dumps(plan), plan["created_at"])],
            )
            twin = build_incident_twin_state(inc, accepted_evs)
            self.repo.save_generic(
                "ii_twin_snapshots",
                ("twin_snapshot_id", "incident_id", "incident_version", "details_json", "created_at"),
                [(twin["twin_snapshot_id"], twin["incident_id"], twin["incident_version"], json.dumps(twin), twin["captured_at_utc"])],
            )
            incidents_created = 1

        replay_id = f"rpl_{input_hash[:12]}"
        rec = {
            "replay_id": replay_id,
            "namespace": namespace,
            "input_hash": input_hash,
            "status": "COMPLETED",
            "records_processed": len(raw_events),
            "accepted_new": len(accepted_evs),
            "duplicates_suppressed": dups,
            "correlations_created": len(corrs),
            "incidents_created": incidents_created,
        }
        self.repo.save_generic(
            "ii_replay_runs",
            ("replay_id", "namespace", "input_hash", "status", "records_processed", "duplicates_suppressed", "incidents_created", "details_json", "created_at"),
            [(replay_id, namespace, input_hash, "COMPLETED", len(raw_events), dups, incidents_created, json.dumps(rec), utc_now_iso())],
        )
        self.repo.record_audit("REPLAY_INGEST", actor, f"Replay {replay_id}: {len(accepted_evs)} new, {dups} dup suppressed, {incidents_created} inc")
        return rec

    def transition_incident(self, incident_id: str, target_state: str, *, operator_id: str, rationale: str) -> dict[str, Any]:
        inc = self.repo.get_incident(incident_id)
        if inc is None:
            raise KeyError(f"Incident not found: {incident_id}")
        evs = [_dict_to_ev(d) for d in self.repo.get_evidence_by_ids(inc["evidence_ids"])]
        ok, msg = validate_lifecycle_transition(
            inc["state"], target_state, operator_id=operator_id, rationale=rationale,
            evidence_classes=[e.evidence_class for e in evs],
        )
        if not ok:
            raise ValueError(msg)
        old_state = inc["state"]
        inc["state"] = target_state.upper()
        inc["incident_version"] = int(inc["incident_version"]) + 1
        inc["updated_at"] = utc_now_iso()
        inc["owner"] = operator_id
        self.repo.save_incident(inc)
        self.repo.save_generic(
            "ii_incident_lifecycle",
            ("incident_id", "from_state", "to_state", "operator_id", "rationale", "created_at"),
            [(incident_id, old_state, inc["state"], operator_id, rationale[:400], inc["updated_at"])],
        )
        self.repo.record_audit("LIFECYCLE_TRANSITION", operator_id, f"{incident_id}: {old_state} -> {inc['state']}")
        return inc

    def get_incident_bundle(self, incident_id: str) -> dict[str, Any] | None:
        inc = self.repo.get_incident(incident_id)
        if inc is None:
            return None
        evs = [_dict_to_ev(d) for d in self.repo.get_evidence_by_ids(inc["evidence_ids"])]
        lc = self.repo.get_lifecycle(incident_id)
        hyps = generate_root_cause_hypotheses(incident_id, evs)
        return {
            "incident": inc,
            "evidence": [e.to_dict() for e in evs],
            "timeline": build_incident_timeline(evs, lifecycle_events=lc),
            "graph": build_private_incident_graph(inc, evs, hyps),
            "hypotheses": hyps,
            "cyberheal_handoff": build_cyberheal_investigation_handoff(inc, hyps),
            "response_plan": build_advisory_response_plan(inc, hyps),
            "digital_twin": build_incident_twin_state(inc, evs),
            "lifecycle_history": lc,
        }

    def export_incidents(self, fmt: str, *, actor: str, redacted: bool = True) -> tuple[bytes, str, str]:
        """Export sanitized incident inventory in JSON/JSONL/CSV/TSV/TXT/HTML/PDF."""
        fmt_l = fmt.lower().strip()
        rows = self.repo.list_table("ii_incidents", "updated_at", limit=200)
        safe_rows = [redact_mapping(r, redact_ips=redacted) for r in rows]
        exp_id = "exp_" + hashlib.sha256(f"{fmt_l}|{len(safe_rows)}|{utc_now_iso()}".encode()).hexdigest()[:12]
        self.repo.save_generic(
            "ii_export_log",
            ("export_id", "export_format", "row_count", "redacted", "actor", "created_at"),
            [(exp_id, fmt_l, len(safe_rows), 1 if redacted else 0, actor, utc_now_iso())],
        )
        self.repo.record_audit("EXPORT_INCIDENTS", actor, f"Export {exp_id} fmt={fmt_l} rows={len(safe_rows)} redacted={redacted}")

        if fmt_l == "json":
            return json.dumps({"export_id": exp_id, "redacted": redacted, "items": safe_rows}, indent=2).encode("utf-8"), "application/json", f"{exp_id}.json"
        if fmt_l == "jsonl":
            body = "\n".join(json.dumps(r) for r in safe_rows).encode("utf-8")
            return body, "application/x-ndjson", f"{exp_id}.jsonl"
        if fmt_l in {"csv", "tsv"}:
            delim = "\t" if fmt_l == "tsv" else ","
            buf = io.StringIO()
            wr = csv.writer(buf, delimiter=delim)
            wr.writerow(["incident_id", "source_namespace", "title", "category", "state", "severity", "priority", "confidence"])
            for r in safe_rows:
                wr.writerow([r.get("incident_id"), r.get("source_namespace"), r.get("title"), r.get("category"), r.get("state"), r.get("severity"), r.get("priority"), r.get("confidence")])
            return buf.getvalue().encode("utf-8"), ("text/tab-separated-values" if fmt_l == "tsv" else "text/csv"), f"{exp_id}.{fmt_l}"
        if fmt_l == "pdf":
            from reportlab.lib.pagesizes import letter
            from reportlab.pdfgen import canvas
            pdf_buf = io.BytesIO()
            c = canvas.Canvas(pdf_buf, pagesize=letter)
            c.setFont("Helvetica-Bold", 14)
            c.drawString(48, 750, "TRINETRA v3.0 — Incident Intelligence Report (Redacted)")
            c.setFont("Helvetica", 9)
            c.drawString(48, 732, f"Export ID: {exp_id} | Rows: {len(safe_rows)} | SAFE_MODE=True | Advisory-Only")
            y = 708
            for r in safe_rows[:28]:
                c.drawString(48, y, f"{r.get('incident_id')} | {r.get('severity')} | {r.get('state')} | {str(r.get('title'))[:60]}")
                y -= 16
                if y < 60:
                    c.showPage()
                    y = 740
            c.save()
            return pdf_buf.getvalue(), "application/pdf", f"{exp_id}.pdf"
        if fmt_l == "html":
            trs = "".join(f"<tr><td>{r.get('incident_id')}</td><td>{r.get('severity')}</td><td>{r.get('state')}</td><td>{r.get('title')}</td></tr>" for r in safe_rows)
            html = f"<!doctype html><html><body><h1>TRINETRA Incident Report ({exp_id})</h1><table border='1'><tr><th>ID</th><th>Severity</th><th>State</th><th>Title</th></tr>{trs}</table></body></html>"
            return html.encode("utf-8"), "text/html", f"{exp_id}.html"
        txt = "\n".join(f"{r.get('incident_id')} | {r.get('severity')} | {r.get('state')} | {r.get('title')}" for r in safe_rows)
        return txt.encode("utf-8"), "text/plain", f"{exp_id}.txt"
