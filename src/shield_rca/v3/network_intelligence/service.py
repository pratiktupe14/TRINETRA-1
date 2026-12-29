"""Thread-safe facade service for TRINETRA v3.0 Phase 9.5 / 9.5.1 Network Intelligence.

Strictly passive, metadata-only, privacy-preserving, and COLLECTION_DISABLED by default.
Zero import-time side effects, active probing, packet injection, or model training.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

from shield_rca.v3.network_intelligence.authorization import (
    check_source_authorized,
    create_network_authorization,
    transition_network_authorization,
)
from shield_rca.v3.network_intelligence.bridges import (
    assess_detection_compatibility,
    build_cross_domain_correlations,
    build_cyberheal_advisory,
    build_network_twin_state,
    build_ti_kg_context,
    get_world_model_compatibility,
)
from shield_rca.v3.network_intelligence.flow_engine import (
    build_devices_and_topology,
    build_multi_window_aggregates,
    generate_benign_fixture_flows,
    stream_ctu13_scenario1,
    stream_lanl_dns,
    stream_lanl_flows,
)
from shield_rca.v3.network_intelligence.health_baselines import (
    assess_network_risk,
    detect_causal_anomalies,
    evaluate_network_health,
)
from shield_rca.v3.network_intelligence.privacy import (
    generate_opaque_export_id,
    is_valid_opaque_id,
    validate_safe_export_path,
)
from shield_rca.v3.network_intelligence.scientific_validation import build_feature_compatibility_matrix
from shield_rca.v3.network_intelligence.source_registry import audit_network_sources
from shield_rca.v3.network_intelligence.storage import NetworkV3Repository
from shield_rca.v3.network_intelligence.universal_viewer import (
    build_conversion_matrix,
    compare_datasets,
    export_rows,
    get_supported_formats,
    paginate_and_filter,
)


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class NetworkIntelligenceV3Service:
    def __init__(self, dataset_root: Path | None = None, db_path: Path | None = None) -> None:
        self.dataset_root = Path(dataset_root) if dataset_root else None
        if db_path is not None:
            self.db_path = Path(db_path)
        elif self.dataset_root is not None:
            self.db_path = self.dataset_root / "12_processed" / "network_intelligence" / "trinetra_network_v3.sqlite"
        else:
            self.db_path = Path("D:/TRINETRA/dataset/12_processed/network_intelligence/trinetra_network_v3.sqlite")
        self.export_dir = self.db_path.parent / "exports"
        self.repo = NetworkV3Repository(self.db_path)

    def refresh_sources(self) -> list[dict[str, Any]]:
        sources = audit_network_sources(self.dataset_root)
        self.repo.upsert_sources(sources)
        return sources

    def create_auth(self, **kwargs: Any) -> dict[str, Any]:
        return create_network_authorization(self.repo, **kwargs)

    def transition_auth(self, authorization_id: str, target_state: str, operator: str, rationale: str = "") -> dict[str, Any]:
        return transition_network_authorization(
            self.repo, authorization_id=authorization_id, target_state=target_state, operator=operator, rationale=rationale
        )

    def run_authorized_replay(
        self,
        *,
        source_id: str,
        operator: str = "authenticated_local_operator",
        max_lines: int = 500,
    ) -> dict[str, Any]:
        """Run bounded offline/fixture replay ONLY when explicitly authorized."""
        allowed, reason, auth = check_source_authorized(self.repo, approved_source=source_id, category="dataset_replay")
        if not allowed or auth is None:
            self.repo.record_audit("NET_REPLAY_DENIED", operator, f"Denied {source_id}: {reason}")
            return {"status": "DENIED", "reason": reason, "source_id": source_id}

        t0 = time.perf_counter()
        if source_id == "lanl_flows":
            res = stream_lanl_flows(self.dataset_root or Path("."), max_lines=max_lines, authorization_id=auth["authorization_id"])
            records = res["records"]
            stats = res["stats"]
        elif source_id == "ctu13_scenario1":
            res = stream_ctu13_scenario1(self.dataset_root or Path("."), max_lines=max_lines, authorization_id=auth["authorization_id"])
            records = res["records"]
            stats = res["stats"]
        elif source_id == "benign_fixture":
            records = generate_benign_fixture_flows(min(max_lines, 120))
            stats = {"lines_read": len(records), "flows_normalized": len(records), "duplicates_ignored": 0, "out_of_order_count": 0}
        elif source_id == "lanl_dns":
            dns_res = stream_lanl_dns(self.dataset_root or Path("."), max_lines=max_lines)
            aggs = dns_res.get("aggregates", [])
            self.repo.save_simple(
                "net_dns_aggregates",
                ("agg_id", "source_id", "window_label", "query_count", "unique_sources", "unique_resolved_targets", "failure_ratio", "details_json", "created_at"),
                [
                    (a["agg_id"], a["source_id"], a["window_label"], a["query_count"], a["unique_sources"], a["unique_resolved_targets"], a["failure_ratio"], json.dumps(a["details"]), a["created_at"])
                    for a in aggs
                ],
            )
            self.repo.record_audit("NET_DNS_REPLAY", operator, f"Ingested {len(aggs)} DNS aggregate windows", dns_res.get("stats", {}))
            return {"status": dns_res["status"], "source_id": source_id, "dns_windows": len(aggs), "stats": dns_res.get("stats", {})}
        else:
            raise ValueError(f"Unsupported replay source: {source_id}")

        windows = build_multi_window_aggregates(records, source_id=source_id)
        self.repo.save_flow_windows(windows)
        devices, edges = build_devices_and_topology(records, source_id=source_id)
        self.repo.upsert_devices(devices)
        self.repo.upsert_edges(edges)

        w300 = [w for w in windows if w["window_seconds"] == 300] or [w for w in windows if w["window_seconds"] == 60] or windows
        health = evaluate_network_health(w300, source_id=source_id)
        self.repo.save_simple(
            "net_health_snapshots",
            ("snapshot_id", "source_id", "state", "category", "metrics_json", "findings_json", "observed_at"),
            [(h["snapshot_id"], h["source_id"], h["state"], h["category"], json.dumps(h["metrics"]), json.dumps(h["findings"]), h["observed_at"]) for h in health],
        )

        baseline, anomalies = detect_causal_anomalies(w300, metric_name="flow_count", scope_id=source_id, warmup_min=3 if len(w300) < 6 else 5)
        self.repo.save_simple(
            "net_baselines",
            ("baseline_id", "metric_name", "scope_id", "version", "median_val", "mad_val", "ewma_val", "p95_val", "samples_count", "frozen", "updated_at"),
            [(baseline["baseline_id"], baseline["metric_name"], baseline["scope_id"], baseline["version"], baseline["median_val"], baseline["mad_val"], baseline["ewma_val"], baseline["p95_val"], baseline["samples_count"], 1 if baseline["frozen"] else 0, baseline["updated_at"])],
        )
        self.repo.save_simple(
            "net_anomalies",
            ("evidence_id", "scope_id", "metric_name", "window_label", "measured_value", "reference_value", "deviation_magnitude", "status", "severity", "confidence", "benign_alternatives_json", "missing_evidence", "recommendation", "created_at"),
            [(a["evidence_id"], a["scope_id"], a["metric_name"], a["window_label"], a["measured_value"], a["reference_value"], a["deviation_magnitude"], a["status"], a["severity"], a["confidence"], json.dumps(a["benign_alternatives"]), a["missing_evidence"], a["recommendation"], a["created_at"]) for a in anomalies],
        )

        has_gt = source_id == "ctu13_scenario1"
        risk = assess_network_risk(asset_id=source_id, anomaly_count=len(anomalies), has_ground_truth=has_gt, health_state=health[0]["state"], correlated_endpoint=False)
        self.repo.save_simple(
            "net_risk_assessments",
            ("risk_id", "asset_id", "risk_level", "likelihood", "impact", "confidence", "contributions_json", "remediation_authorized", "created_at"),
            [(risk["risk_id"], risk["asset_id"], risk["risk_level"], risk["likelihood"], risk["impact"], risk["confidence"], json.dumps(risk["contributions"]), 0, risk["created_at"])],
        )

        corrs = build_cross_domain_correlations(devices, endpoint_refs=[])
        self.repo.save_simple(
            "net_correlations",
            ("correlation_id", "device_id", "endpoint_ref", "association_type", "window_label", "evidence_refs_json", "conflicting_evidence_json", "created_at"),
            [(c["correlation_id"], c["device_id"], c["endpoint_ref"], c["association_type"], c["window_label"], json.dumps(c["evidence_refs"]), json.dumps(c["conflicting_evidence"]), c["created_at"]) for c in corrs],
        )

        twin = build_network_twin_state(
            windows=w300,
            devices=devices,
            edges=edges,
            health=health,
            anomalies=anomalies,
            window_seconds=300,
            state_origin="SIMULATED" if source_id == "benign_fixture" else "OBSERVED_OFFLINE",
        )
        self.repo.save_simple(
            "net_twin_snapshots",
            ("snapshot_id", "window_seconds", "state_origin", "payload_json", "created_at"),
            [(twin.snapshot_id, twin.window_seconds, twin.state_origin, twin.model_dump_json(), twin.created_at)],
        )

        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        run_id = "run_" + hashlib.sha256(f"{source_id}|{len(records)}|{time.perf_counter_ns()}".encode("utf-8")).hexdigest()[:12]
        self.repo.save_simple(
            "net_replay_runs",
            ("run_id", "source_id", "flows_processed", "duplicates_ignored", "out_of_order_count", "windows_emitted", "elapsed_ms", "details_json", "created_at"),
            [(run_id, source_id, len(records), stats.get("duplicates_ignored", 0), stats.get("out_of_order_count", 0), len(windows), elapsed_ms, json.dumps(stats), _now_iso())],
        )
        self.repo.record_audit("NET_REPLAY_COMPLETE", operator, f"Replayed {len(records)} flows from {source_id}", {"run_id": run_id, "windows": len(windows)})
        return {
            "status": "OK",
            "run_id": run_id,
            "source_id": source_id,
            "flows_processed": len(records),
            "windows_emitted": len(windows),
            "devices_observed": len(devices),
            "edges_observed": len(edges),
            "anomalies_count": len(anomalies),
            "risk_level": risk["risk_level"],
            "twin_snapshot_id": twin.snapshot_id,
            "elapsed_ms": elapsed_ms,
        }

    def get_overview(self) -> dict[str, Any]:
        counts = self.repo.get_counts()
        auths = self.repo.list_authorizations()
        active_auths = [a for a in auths if a["state"] == "ACTIVE"]
        return {
            "phase": "9.5.1",
            "schema_version": "network-v3.0",
            "safe_mode": True,
            "live_monitoring_default": "COLLECTION_DISABLED",
            "active_authorizations": len(active_auths),
            "host_enforcement_enabled": False,
            "legacy_world_model_modified": False,
            "counts": counts,
            "export_formats": get_supported_formats(),
        }

    def _raw_dataset_rows(self, ds: str) -> list[dict[str, Any]]:
        if ds == "devices":
            return self.repo.list_devices(limit=500)["items"]
        if ds == "edges":
            return self.repo.list_edges(limit=500)
        if ds == "windows":
            return self.repo.list_flow_windows(limit=500)
        if ds == "dns":
            return self.repo.list_table("net_dns_aggregates", "created_at", limit=500)
        if ds == "anomalies":
            return self.repo.list_table("net_anomalies", "created_at", limit=500)
        if ds == "risks":
            return self.repo.list_table("net_risk_assessments", "created_at", limit=500)
        if ds == "sources":
            return self.repo.list_sources()
        if ds == "audit":
            return self.repo.list_audit(limit=500)
        raise ValueError(f"Unsupported viewer dataset: {ds}")

    def get_viewer_dataset(
        self,
        *,
        dataset: str = "devices",
        search: str = "",
        sort_by: str = "",
        sort_desc: bool = False,
        page: int = 1,
        page_size: int = 25,
        filter_col: str = "",
        filter_op: str = "contains",
        filter_val: str = "",
        selected_columns: list[str] | None = None,
    ) -> dict[str, Any]:
        ds = dataset.strip().lower()
        rows = self._raw_dataset_rows(ds)
        res = paginate_and_filter(
            rows,
            search=search,
            sort_by=sort_by,
            sort_desc=sort_desc,
            page=page,
            page_size=page_size,
            filter_col=filter_col,
            filter_op=filter_op,
            filter_val=filter_val,
            selected_columns=selected_columns,
        )
        res["dataset"] = ds
        return res

    def compare_viewer_datasets(self, dataset_a: str, dataset_b: str) -> dict[str, Any]:
        a = self._raw_dataset_rows(dataset_a.strip().lower())
        b = self._raw_dataset_rows(dataset_b.strip().lower())
        res = compare_datasets(a, b)
        res["dataset_a"] = dataset_a
        res["dataset_b"] = dataset_b
        return res

    def export_viewer_dataset(
        self,
        *,
        dataset: str,
        fmt: str,
        operator: str,
        redact: bool = True,
        search: str = "",
        selected_columns: list[str] | None = None,
        include_headers: bool = True,
        delimiter: str | None = None,
        encoding: str = "utf-8",
    ) -> dict[str, Any]:
        data = self.get_viewer_dataset(dataset=dataset, search=search, page=1, page_size=200, selected_columns=selected_columns)
        rows = data["rows"]
        ext = fmt.strip().lower()
        eid = generate_opaque_export_id()
        out_path = self.export_dir / f"{eid}.{ext}"
        res = export_rows(
            rows,
            fmt=ext,
            out_path=out_path,
            allowed_roots=[self.export_dir],
            redact=redact,
            title=f"TRINETRA Network Intelligence — {dataset}",
            source_id=dataset,
            filters_applied=f"search={search or 'none'}",
            selected_columns=selected_columns or None,
            include_headers=include_headers,
            delimiter=delimiter,
            encoding=encoding,
            audit_ref=eid,
        )
        if res.get("status") == "OK":
            self.repo.save_simple(
                "net_export_history",
                ("export_id", "format", "row_count", "size_bytes", "output_sha256", "operator", "redacted", "created_at"),
                [(eid, ext, res["row_count"], res["size_bytes"], res["output_sha256"], operator, 1 if redact else 0, _now_iso())],
            )
            self.repo.record_audit("NET_EXPORT", operator, f"Exported {res['row_count']} rows of {dataset} as {ext}", {"export_id": eid, "sha256": res["output_sha256"][:16]})
            # Never leak arbitrary filesystem path to API clients; expose opaque export_id only!
            public = {k: v for k, v in res.items() if k != "path"}
            public["export_id"] = eid
            public["download_url"] = f"/api/v3/network-intelligence/viewer/download/{eid}"
            return public
        return res

    def resolve_export_file(self, export_id: str) -> tuple[Path, str]:
        if not is_valid_opaque_id(export_id):
            raise ValueError("Invalid opaque export ID.")
        matches = [h for h in self.repo.list_table("net_export_history", "created_at", limit=200) if h["export_id"] == export_id]
        if not matches:
            raise FileNotFoundError(f"Export ID not found: {export_id}")
        fmt = matches[0]["format"]
        target = self.export_dir / f"{export_id}.{fmt}"
        ok, reason = validate_safe_export_path(target, [self.export_dir])
        if not ok or not target.exists():
            raise FileNotFoundError(f"Export file unavailable ({reason}).")
        return target, fmt

    def get_conversion_matrix(self) -> list[dict[str, str]]:
        return build_conversion_matrix()

    def get_feature_compatibility_matrix(self) -> list[dict[str, str]]:
        return build_feature_compatibility_matrix()

    def get_privacy_policy(self) -> dict[str, Any]:
        return {
            "mode": "PSEUDONYMOUS_METADATA_ONLY",
            "payload_storage": "DISABLED",
            "active_scanning": "PROHIBITED",
            "formula_injection_protection": True,
            "html_xss_escaping": True,
            "macro_files_rejected": True,
            "junction_symlink_blocked": True,
            "opaque_export_ids": True,
            "default_collection_state": "COLLECTION_DISABLED",
            "retention_days_default": 30,
        }

    def get_detection_compatibility(self) -> dict[str, Any]:
        return assess_detection_compatibility()

    def get_ti_kg_context(self) -> dict[str, Any]:
        return build_ti_kg_context()

    def get_world_model_compat(self) -> dict[str, Any]:
        return get_world_model_compatibility()

    def get_cyberheal_advisories(self) -> list[dict[str, Any]]:
        risks = self.repo.list_table("net_risk_assessments", "created_at", limit=20)
        anomalies = self.repo.list_table("net_anomalies", "created_at", limit=20)
        return build_cyberheal_advisory(risks, anomalies)
