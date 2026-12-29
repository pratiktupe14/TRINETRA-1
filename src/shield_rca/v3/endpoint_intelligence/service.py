"""Thread-safe facade service for TRINETRA v3.0 Phase 9.4 Endpoint Intelligence.

Live collection is strictly COLLECTION_DISABLED by default until explicitly authorized,
approved, and activated by an operator. Zero import-time background polling.
"""

from __future__ import annotations

import hashlib
import time
from pathlib import Path
from typing import Any

from shield_rca.v3.endpoint_intelligence.app_health import assess_application_health
from shield_rca.v3.endpoint_intelligence.authorization import (
    create_authorization,
    is_collector_authorized,
    transition_authorization,
)
from shield_rca.v3.endpoint_intelligence.baselines_anomaly import CausalBehaviouralBaseline
from shield_rca.v3.endpoint_intelligence.bridges import (
    assess_detection_field_compatibility,
    build_cyberheal_endpoint_advisory,
    build_private_kg_context,
    build_world_model_endpoint_interface,
)
from shield_rca.v3.endpoint_intelligence.collectors_adapter import (
    collect_device_inventory_snapshot,
    collect_process_snapshot,
    collect_python_software_inventory,
    collect_resource_snapshot,
    collect_security_posture_snapshot,
    collect_service_snapshot,
    discover_capabilities,
    get_local_endpoint_ref,
    read_linux_events_offline,
    read_windows_events_safe,
)
from shield_rca.v3.endpoint_intelligence.file_integrity_v3 import compare_fim_directory, create_fim_baseline
from shield_rca.v3.endpoint_intelligence.models import ALL_COLLECTOR_CATEGORIES, DEFAULT_INTERVALS_S
from shield_rca.v3.endpoint_intelligence.privacy import default_retention_policy
from shield_rca.v3.endpoint_intelligence.storage import EndpointV3Repository


class EndpointIntelligenceV3Service:
    def __init__(self, dataset_root: Path | None = None, db_path: Path | None = None) -> None:
        self.dataset_root = Path(dataset_root) if dataset_root else None
        if db_path is not None:
            self.db_path = Path(db_path)
        elif self.dataset_root is not None:
            self.db_path = self.dataset_root / "12_processed" / "endpoint_intelligence" / "trinetra_endpoint_v3.sqlite"
        else:
            self.db_path = Path("artifacts/endpoint_intelligence/trinetra_endpoint_v3.sqlite")
        self.endpoint_ref = get_local_endpoint_ref()
        self.repo = EndpointV3Repository(self.db_path)
        self.baseline = CausalBehaviouralBaseline(warmup_samples=8, window_size=60)

    def get_overview(self) -> dict[str, Any]:
        counts = self.repo.get_counts()
        auths = self.repo.list_authorizations()
        active_auths = [a for a in auths if a["state"] == "ACTIVE"]
        latest_res = self.repo.list_resource_samples(limit=1)
        posture = self.repo.get_latest_posture()
        anomalies = self.repo.list_anomalies(limit=20)
        return {
            "endpoint_ref": self.endpoint_ref,
            "safe_mode": True,
            "physical_host_remediation": "HOST_DISABLED",
            "level4_autonomy": "DESIGN_ONLY_DISABLED",
            "collection_status": "ACTIVE_AUTHORIZED" if active_auths else "COLLECTION_DISABLED",
            "active_authorizations_count": len(active_auths),
            "counts": counts,
            "latest_resource": latest_res[0] if latest_res else None,
            "latest_posture": posture,
            "open_anomalies": sum(1 for a in anomalies if a["category"] in {"UNUSUAL", "SUSTAINED_DEVIATION", "HEALTH_DEGRADATION", "REVIEW_REQUIRED"}),
            "default_intervals_s": DEFAULT_INTERVALS_S,
            "db_path": str(self.db_path),
        }

    def get_capabilities(self) -> dict[str, Any]:
        return discover_capabilities()

    def create_auth(self, **kwargs: Any) -> dict[str, Any]:
        kwargs.setdefault("endpoint_ref", self.endpoint_ref)
        kwargs.setdefault("operator", "operator")
        return create_authorization(self.repo, **kwargs)

    def transition_auth(self, authorization_id: str, target_state: str, operator: str, rationale: str = "") -> dict[str, Any]:
        return transition_authorization(self.repo, authorization_id=authorization_id, target_state=target_state, operator=operator, rationale=rationale)

    def collect_authorized_snapshot(self, operator: str = "operator", collectors: list[str] | None = None) -> dict[str, Any]:
        """Collect ONE bounded read-only snapshot ONLY for explicitly authorized collectors.

        Tracks per-collector execution duration (`collector_timings_ms`) to prevent slow
        collectors from being hidden behind aggregate latency.
        """
        requested = collectors or list(ALL_COLLECTOR_CATEGORIES)
        results: dict[str, Any] = {}
        denied: dict[str, str] = {}
        timings_ms: dict[str, float] = {}
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        for cat in requested:
            t_cat = time.perf_counter()
            allowed, reason, auth = is_collector_authorized(self.repo, self.endpoint_ref, cat)
            if not allowed or auth is None:
                denied[cat] = reason
                timings_ms[cat] = round((time.perf_counter() - t_cat) * 1000.0, 2)
                continue
            aid = auth["authorization_id"]
            if cat == "device_inventory":
                inv = collect_device_inventory_snapshot(self.endpoint_ref)
                ver = self.repo.save_inventory(inv)
                results[cat] = {"status": "AVAILABLE", "version": ver}
            elif cat == "resource_monitor":
                rs = collect_resource_snapshot(self.endpoint_ref, aid)
                self.repo.insert_resource_sample(rs)
                # Feed causal baseline engine
                obs_cpu = self.baseline.observe(self.endpoint_ref, "cpu_percent", rs["cpu_percent"])
                obs_ram = self.baseline.observe(self.endpoint_ref, "ram_used_percent", rs["ram_used_percent"])
                self.repo.insert_anomaly(obs_cpu)
                self.repo.insert_anomaly(obs_ram)
                results[cat] = {"status": "AVAILABLE", "sample": rs, "anomalies": [obs_cpu["category"], obs_ram["category"]]}
            elif cat == "process_monitor":
                procs = collect_process_snapshot(self.endpoint_ref, max_procs=30)
                self.repo.insert_processes(procs)
                results[cat] = {"status": "AVAILABLE", "count": len(procs)}
            elif cat == "service_monitor":
                svcs = collect_service_snapshot(self.endpoint_ref, max_services=40)
                self.repo.insert_services(svcs)
                results[cat] = {"status": "AVAILABLE" if svcs else "UNSUPPORTED", "count": len(svcs)}
            elif cat == "application_health":
                app_obs = assess_application_health(endpoint_ref=self.endpoint_ref, app_name="trinetra_backend_fixture", is_running=True, cpu_percent=2.1, memory_mb=145.0, recent_crashes=0, responsive=True)
                self.repo.insert_app_observation(app_obs)
                results[cat] = {"status": "AVAILABLE", "health_state": app_obs["health_state"]}
            elif cat == "software_inventory":
                pkgs = collect_python_software_inventory(self.endpoint_ref, max_pkgs=120)
                self.repo.upsert_software(pkgs)
                results[cat] = {"status": "AVAILABLE", "count": len(pkgs)}
            elif cat == "security_posture":
                post = collect_security_posture_snapshot(self.endpoint_ref)
                self.repo.insert_posture(post)
                results[cat] = {"status": "AVAILABLE", "findings": len(post["findings"])}
            elif cat == "windows_events":
                results[cat] = read_windows_events_safe("Application", max_events=10)
            elif cat == "linux_events":
                results[cat] = read_linux_events_offline(self.dataset_root, "loghub_openssh", max_events=10)
            elif cat == "file_integrity":
                results[cat] = {"status": "AVAILABLE_ON_ALLOWLISTED_ROOT_REQUEST"}
            self.repo.insert_event({
                "event_id": "epe_" + hashlib.sha256(f"{self.endpoint_ref}|{cat}|{now}".encode()).hexdigest()[:14],
                "endpoint_ref": self.endpoint_ref,
                "event_source": cat,
                "event_category": "telemetry_snapshot",
                "event_timestamp": now,
                "collection_timestamp": now,
                "authorization_id": aid,
                "missing_fields": [],
                "redaction_applied": True,
                "payload": {"status": results[cat].get("status", "OK")},
            })
            timings_ms[cat] = round((time.perf_counter() - t_cat) * 1000.0, 2)

        self.repo.record_audit("SNAPSHOT_RUN", operator, f"Collected {len(results)} authorized, denied {len(denied)}", {"collected": list(results.keys()), "denied": denied, "timings_ms": timings_ms})
        return {"endpoint_ref": self.endpoint_ref, "collected": results, "denied": denied, "collector_timings_ms": timings_ms, "observed_at": now}

    def get_timeline(self, limit: int = 50) -> list[dict[str, Any]]:
        events = self.repo.list_events(limit=limit)
        anoms = self.repo.list_anomalies(limit=min(limit, 25))
        merged = [
            {"timestamp": e["event_timestamp"], "kind": "EVENT", "source": e["event_source"], "summary": f"{e['event_category']} ({e['payload'].get('status', 'OK')})", "ref": e["event_id"]}
            for e in events
        ] + [
            {"timestamp": a["observed_at"], "kind": "ANOMALY", "source": a["metric_category"], "summary": f"{a['category']}: obs={a['observed_value']} base={a['baseline_value']}", "ref": a["observation_id"]}
            for a in anoms
        ]
        merged.sort(key=lambda x: str(x["timestamp"]), reverse=True)
        return merged[:limit]

    def get_cyberheal_recommendations(self) -> list[dict[str, Any]]:
        recs = []
        post = self.repo.get_latest_posture()
        if post:
            for f in post.get("findings", []):
                if f.get("state") != "HEALTHY":
                    recs.append(build_cyberheal_endpoint_advisory(
                        endpoint_ref=self.endpoint_ref,
                        finding_type=f"POSTURE_{f['control'].upper()}",
                        summary=f["explanation"],
                        evidence_refs=[f"posture_snapshot_{post['snapshot_id']}"],
                        recommended_review=f"Review {f['control']} configuration on authorized endpoint.",
                    ))
        for a in self.repo.list_anomalies(limit=10):
            if a["category"] in {"SUSTAINED_DEVIATION", "HEALTH_DEGRADATION", "REVIEW_REQUIRED"}:
                recs.append(build_cyberheal_endpoint_advisory(
                    endpoint_ref=self.endpoint_ref,
                    finding_type=f"ANOMALY_{a['metric_category'].upper()}",
                    summary=f"{a['category']} observed on {a['metric_category']} (obs={a['observed_value']}, base={a['baseline_value']}).",
                    evidence_refs=[a["observation_id"]],
                    recommended_review=a["review_recommendation"],
                ))
        return recs

    def get_detection_compatibility(self) -> dict[str, Any]:
        return assess_detection_field_compatibility()

    def get_knowledge_context(self) -> dict[str, Any]:
        return build_private_kg_context(self.endpoint_ref, self.repo.get_latest_posture(), self.repo.list_anomalies(limit=20))

    def get_world_model_interface(self) -> dict[str, Any]:
        lr = self.repo.list_resource_samples(limit=1)
        return build_world_model_endpoint_interface(
            endpoint_ref=self.endpoint_ref,
            latest_resource=lr[0] if lr else None,
            posture=self.repo.get_latest_posture(),
            anomalies=self.repo.list_anomalies(limit=20),
        )

    def get_privacy_policy(self) -> dict[str, Any]:
        return default_retention_policy()
