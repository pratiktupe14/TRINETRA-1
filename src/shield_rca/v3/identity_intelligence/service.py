"""Thread-safe facade service for TRINETRA v3.0 Phase 9.6 Identity Intelligence."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

from shield_rca.v3.identity_intelligence.analytics_governance import (
    build_account_health_and_reviews,
    build_auth_windows_and_sessions,
    build_identity_inventory,
    evaluate_ueba_baselines,
)
from shield_rca.v3.identity_intelligence.authentication_events import (
    generate_synthetic_identity_fixture,
    parse_loghub_linux,
    parse_loghub_openssh,
    stream_lanl_auth,
    stream_lanl_redteam_labels,
)
from shield_rca.v3.identity_intelligence.authorization import (
    check_id_authorized,
    create_id_auth,
    transition_id_auth,
)
from shield_rca.v3.identity_intelligence.bridges_graph import (
    build_cross_domain_correlations,
    build_cyberheal_identity_advisories,
    build_identity_detection_compatibility,
    build_identity_graph,
    build_identity_twin_state,
)
from shield_rca.v3.identity_intelligence.config import (
    ACCOUNT_MUTATION_ENABLED,
    COLLECTION_DEFAULT_STATE,
    DEFAULT_DATASET_ROOT,
    DEFAULT_DB_SUBPATH,
    GUARDIAN_REQUIRED,
    HOST_DISABLED,
    SAFE_MODE,
)
from shield_rca.v3.identity_intelligence.models import DirectoryCapability
from shield_rca.v3.identity_intelligence.privacy import (
    generate_opaque_export_id,
    is_valid_opaque_id,
    validate_safe_export_path,
)
from shield_rca.v3.identity_intelligence.source_registry import audit_identity_sources
from shield_rca.v3.identity_intelligence.storage import IdentityV3Repository
from shield_rca.v3.network_intelligence.universal_viewer import (
    export_rows,
    get_supported_formats,
    paginate_and_filter,
)


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class IdentityIntelligenceV3Service:
    def __init__(self, dataset_root: Path | None = None, db_path: Path | None = None) -> None:
        self.dataset_root = Path(dataset_root) if dataset_root else None
        if db_path is not None:
            self.db_path = Path(db_path)
        elif self.dataset_root is not None:
            self.db_path = self.dataset_root / DEFAULT_DB_SUBPATH
        else:
            self.db_path = Path(DEFAULT_DATASET_ROOT) / DEFAULT_DB_SUBPATH
        self.export_dir = self.db_path.parent / "exports"
        self.repo = IdentityV3Repository(self.db_path)

    def refresh_sources(self) -> list[dict[str, Any]]:
        items = audit_identity_sources(self.dataset_root)
        self.repo.save_rows(
            "id_sources",
            ("source_id", "display_name", "namespace", "classification", "relative_path", "format", "size_bytes", "integrity_status", "timestamp_semantics", "has_labels", "supported_purposes", "unsupported_purposes", "details_json", "updated_at"),
            [
                (s["source_id"], s["display_name"], s["namespace"], s["classification"], s["relative_path"], s["format"], s["size_bytes"], s["integrity_status"], s["timestamp_semantics"], s["has_labels"], json.dumps(s["supported_purposes"]), json.dumps(s["unsupported_purposes"]), json.dumps(s["details"]), _now_iso())
                for s in items
            ],
        )
        return items

    def create_auth(self, **kwargs: Any) -> dict[str, Any]:
        return create_id_auth(self.repo, **kwargs)

    def transition_auth(self, authorization_id: str, target_state: str, operator: str, rationale: str = "") -> dict[str, Any]:
        return transition_id_auth(self.repo, authorization_id=authorization_id, target_state=target_state, operator=operator, rationale=rationale)

    def run_authorized_replay(self, *, source_id: str, operator: str = "authenticated_local_operator", max_lines: int = 10_000) -> dict[str, Any]:
        ok, reason, auth = check_id_authorized(self.repo, approved_source=source_id, category="dataset_replay")
        if not ok or auth is None:
            self.repo.record_audit("ID_REPLAY_DENIED", operator, f"Denied {source_id}: {reason}")
            return {"status": "DENIED", "reason": reason, "source_id": source_id}

        t0 = time.perf_counter()
        events = []
        class_map: dict[str, str] = {}
        stats: dict[str, Any] = {}
        ns = "synthetic_fixture"

        if source_id == "lanl_auth":
            res = stream_lanl_auth(self.dataset_root or Path("."), max_lines=max_lines, authorization_ref=auth["authorization_id"])
            events = res["events_sample"]
            class_map = res["class_map"]
            stats = res["stats"]
            ns = "lanl_unified"
        elif source_id == "loghub_openssh":
            res = parse_loghub_openssh(self.dataset_root or Path("."), max_lines=min(max_lines, 2000))
            events = res["events"]
            stats = res["stats"]
            ns = "loghub_openssh"
        elif source_id == "loghub_linux":
            res = parse_loghub_linux(self.dataset_root or Path("."), max_lines=min(max_lines, 2000))
            events = res["events"]
            stats = res["stats"]
            ns = "loghub_linux"
        elif source_id == "synthetic_fixture":
            fix = generate_synthetic_identity_fixture()
            h_rows, rv_rows, rk_rows = build_account_health_and_reviews(fix["items"])
            self.repo.save_rows("id_account_health", ("health_id", "identity_id", "source_namespace", "state", "activity_status", "mfa_status", "owner_assigned", "stale_entitlements", "findings_json", "observed_at"), [(h["health_id"], h["identity_id"], h["source_namespace"], h["state"], h["activity_status"], h["mfa_status"], h["owner_assigned"], h["stale_entitlements"], json.dumps(h["findings"]), h["observed_at"]) for h in h_rows])
            self.repo.save_rows("id_access_reviews", ("review_id", "identity_id", "role_category", "review_status", "owner_ref", "sod_conflict", "overdue", "expires_at", "recommendation", "created_at"), [(r["review_id"], r["identity_id"], r["role_category"], r["review_status"], r["owner_ref"], r["sod_conflict"], r["overdue"], r["expires_at"], r["recommendation"], r["created_at"]) for r in rv_rows])
            self.repo.save_rows("id_risks", ("risk_id", "identity_id", "source_namespace", "risk_level", "confidence", "severity", "completeness", "contributions_json", "account_mutation_authorized", "created_at"), [(r["risk_id"], r["identity_id"], r["source_namespace"], r["risk_level"], r["confidence"], r["severity"], r["completeness"], json.dumps(r["contributions"]), r["account_mutation_authorized"], r["created_at"]) for r in rk_rows])
            advs = build_cyberheal_identity_advisories(rv_rows, rk_rows)
            self.repo.save_rows("id_advisories", ("advisory_id", "identity_id", "title", "category", "severity", "guardian_required", "remediation_authorized", "host_execution_enabled", "account_mutation_enabled", "recommendation", "created_at"), [(a["advisory_id"], a["identity_id"], a["title"], a["category"], a["severity"], 1, 0, 0, 0, a["recommendation"], a["created_at"]) for a in advs])
            twin = build_identity_twin_state(source_namespace=ns, identities_count=len(fix["items"]), events_count=0, health_count=len(h_rows), risk_count=len(rk_rows), state_origin="SIMULATED")
            self.repo.save_rows("id_twin_snapshots", ("snapshot_id", "source_namespace", "state_origin", "payload_json", "created_at"), [(twin.snapshot_id, twin.source_namespace, twin.state_origin, twin.model_dump_json(), twin.created_at)])
            self.repo.record_audit("ID_FIXTURE_RUN", operator, f"Loaded {len(fix['items'])} synthetic identities")
            return {"status": "OK", "source_id": source_id, "identities": len(fix["items"]), "health_rows": len(h_rows), "advisories": len(advs), "twin_id": twin.snapshot_id}
        else:
            raise ValueError(f"Unsupported replay source: {source_id}")

        # Persist bounded event sample
        ing = _now_iso()
        self.repo.save_rows(
            "id_auth_events",
            ("event_id", "source_namespace", "relative_timestamp_s", "event_timestamp_iso", "identity_id", "src_device_id", "dst_device_id", "auth_category", "logon_category", "outcome", "data_quality", "missing_fields_json", "ingested_at"),
            [(e.event_id, e.source_namespace, e.relative_timestamp_s, e.event_timestamp_iso, e.identity_id, e.src_device_id, e.dst_device_id, e.auth_category, e.logon_category, e.outcome, e.data_quality, json.dumps(e.missing_fields), ing) for e in events[:500]],
        )
        idents = build_identity_inventory(events, class_map)
        self.repo.save_rows(
            "id_identities",
            ("identity_id", "source_namespace", "classification", "first_seen_label", "last_seen_label", "auth_total", "auth_success", "auth_failure", "unique_devices", "management_status", "confidence", "health_state", "metadata_json", "updated_at"),
            [(i["identity_id"], i["source_namespace"], i["classification"], i["first_seen_label"], i["last_seen_label"], i["auth_total"], i["auth_success"], i["auth_failure"], i["unique_devices"], i["management_status"], i["confidence"], i["health_state"], json.dumps(i["metadata"]), i["updated_at"]) for i in idents[:500]],
        )
        wins, sessions = build_auth_windows_and_sessions(events)
        self.repo.save_rows("id_auth_windows", ("window_id", "source_namespace", "window_label", "window_start_s", "total_events", "success_count", "failure_count", "unknown_count", "unique_identities", "unique_devices", "created_at"), [(w["window_id"], w["source_namespace"], w["window_label"], w["window_start_s"], w["total_events"], w["success_count"], w["failure_count"], w["unknown_count"], w["unique_identities"], w["unique_devices"], w["created_at"]) for w in wins])
        self.repo.save_rows("id_sessions", ("session_id", "source_namespace", "status", "identity_id", "reason", "details_json", "created_at"), [(s["session_id"], s["source_namespace"], s["status"], s["identity_id"], s["reason"], json.dumps(s["details"]), s["created_at"]) for s in sessions])

        baselines, anoms = evaluate_ueba_baselines(wins)
        self.repo.save_rows("id_baselines", ("baseline_id", "scope_type", "scope_id", "metric_name", "median_val", "mad_val", "ewma_val", "p95_val", "samples_count", "status", "frozen", "updated_at"), [(b["baseline_id"], b["scope_type"], b["scope_id"], b["metric_name"], b["median_val"], b["mad_val"], b["ewma_val"], b["p95_val"], b["samples_count"], b["status"], b["frozen"], b["updated_at"]) for b in baselines])
        self.repo.save_rows("id_anomalies", ("evidence_id", "identity_id", "source_namespace", "window_label", "metric_name", "observed_value", "reference_value", "deviation", "status", "severity", "confidence", "benign_alternatives_json", "missing_evidence", "recommendation", "created_at"), [(a["evidence_id"], a["identity_id"], a["source_namespace"], a["window_label"], a["metric_name"], a["observed_value"], a["reference_value"], a["deviation"], a["status"], a["severity"], a["confidence"], json.dumps(a["benign_alternatives"]), a["missing_evidence"], a["recommendation"], a["created_at"]) for a in anoms])

        edges = build_identity_graph(events)
        self.repo.save_rows("id_relationships", ("edge_id", "source_namespace", "src_node", "dst_node", "rel_type", "observation_count", "confidence", "provenance"), [(e["edge_id"], e["source_namespace"], e["src_node"], e["dst_node"], e["rel_type"], e["observation_count"], e["confidence"], e["provenance"]) for e in edges])

        corrs = build_cross_domain_correlations(idents)
        self.repo.save_rows("id_correlations", ("correlation_id", "identity_id", "domain", "source_namespace", "association_status", "evidence_refs_json", "conflicts_json", "created_at"), [(c["correlation_id"], c["identity_id"], c["domain"], c["source_namespace"], c["association_status"], json.dumps(c["evidence_refs"]), json.dumps(c["conflicts"]), c["created_at"]) for c in corrs])

        twin = build_identity_twin_state(source_namespace=ns, identities_count=len(idents), events_count=len(events), health_count=0, risk_count=0, state_origin="OBSERVED_OFFLINE")
        self.repo.save_rows("id_twin_snapshots", ("snapshot_id", "source_namespace", "state_origin", "payload_json", "created_at"), [(twin.snapshot_id, twin.source_namespace, twin.state_origin, twin.model_dump_json(), twin.created_at)])

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        rid = "irun_" + hashlib.sha256(f"{source_id}|{time.perf_counter_ns()}".encode()).hexdigest()[:12]
        self.repo.save_rows("id_replay_runs", ("run_id", "source_id", "records_processed", "accepted", "rejected", "duplicates_ignored", "out_of_order", "elapsed_ms", "details_json", "created_at"), [(rid, source_id, stats.get("lines_read", len(events)), stats.get("accepted", len(events)), stats.get("rejected", 0), stats.get("duplicates_ignored", 0), stats.get("out_of_order", 0), elapsed_ms, json.dumps(stats), _now_iso())])
        self.repo.record_audit("ID_REPLAY_COMPLETE", operator, f"Replayed {source_id}: {len(events)} sample events, {len(idents)} identities")
        return {"status": "OK", "run_id": rid, "source_id": source_id, "identities": len(idents), "windows": len(wins), "edges": len(edges), "anomalies": len(anoms), "twin_id": twin.snapshot_id, "elapsed_ms": elapsed_ms, "stats": stats}

    def get_overview(self) -> dict[str, Any]:
        counts = self.repo.get_counts()
        active_auths = sum(1 for a in self.repo.list_rows("id_authorizations", "created_at", limit=200) if a["state"] == "ACTIVE")
        return {
            "phase": "9.6",
            "schema_version": "identity-v3.0",
            "safe_mode": SAFE_MODE,
            "host_disabled": HOST_DISABLED,
            "collection_default": COLLECTION_DEFAULT_STATE,
            "account_mutation_enabled": ACCOUNT_MUTATION_ENABLED,
            "guardian_required": GUARDIAN_REQUIRED,
            "active_authorizations": active_auths,
            "directory_integration": DirectoryCapability.EXPORT_ONLY.value,
            "counts": counts,
            "export_formats": get_supported_formats(),
        }

    def get_detection_compatibility(self) -> list[dict[str, str]]:
        return build_identity_detection_compatibility()

    def get_privacy_policy(self) -> dict[str, Any]:
        return {
            "mode": "PSEUDONYMOUS_METADATA_ONLY",
            "credential_collection": "PROHIBITED",
            "mfa_code_collection": "PROHIBITED",
            "session_cookie_collection": "PROHIBITED",
            "account_mutation_enabled": False,
            "live_ad_connected": False,
            "namespace_isolation": True,
            "opaque_export_ids": True,
            "default_collection_state": COLLECTION_DEFAULT_STATE,
        }

    def get_viewer_rows(self, dataset: str) -> list[dict[str, Any]]:
        mapping = {
            "identities": ("id_identities", "updated_at"),
            "auth_events": ("id_auth_events", "ingested_at"),
            "windows": ("id_auth_windows", "created_at"),
            "health": ("id_account_health", "observed_at"),
            "reviews": ("id_access_reviews", "created_at"),
            "anomalies": ("id_anomalies", "created_at"),
            "risks": ("id_risks", "created_at"),
            "audit": ("id_audit_log", "audit_id"),
        }
        if dataset not in mapping:
            raise ValueError(f"Unsupported identity dataset: {dataset}")
        tbl, ord_col = mapping[dataset]
        return self.repo.list_rows(tbl, ord_col, limit=250)

    def export_dataset(self, *, dataset: str, fmt: str, operator: str, redact: bool = True) -> dict[str, Any]:
        rows = self.get_viewer_rows(dataset)
        eid = generate_opaque_export_id()
        out_p = self.export_dir / f"{eid}.{fmt.strip().lower()}"
        res = export_rows(rows, fmt=fmt, out_path=out_p, allowed_roots=[self.export_dir], redact=redact, title=f"TRINETRA Identity Intelligence — {dataset}", source_id=dataset, audit_ref=eid)
        if res.get("status") == "OK":
            self.repo.save_rows("id_export_history", ("export_id", "format", "row_count", "size_bytes", "output_sha256", "operator", "redacted", "created_at"), [(eid, fmt, res["row_count"], res["size_bytes"], res["output_sha256"], operator, 1 if redact else 0, _now_iso())])
            self.repo.record_audit("ID_EXPORT", operator, f"Exported {res['row_count']} rows of {dataset} as {fmt}", {"export_id": eid})
            pub = {k: v for k, v in res.items() if k != "path"}
            pub["export_id"] = eid
            return pub
        return res
