"""Thread-safe facade service for TRINETRA v3.0 Phase 9.3 Detection Engineering."""

from __future__ import annotations

import hashlib
import time
from pathlib import Path
from typing import Any

from shield_rca.v3.detection_engineering.alert_manager import create_suppression, transition_alert
from shield_rca.v3.detection_engineering.catalog_builder import build_detection_catalog
from shield_rca.v3.detection_engineering.correlation import correlate_alerts_by_window, match_offline_indicator
from shield_rca.v3.detection_engineering.coverage_kg_bridge import compute_attack_coverage
from shield_rca.v3.detection_engineering.cyberheal_bridge import build_detection_bridge_packet
from shield_rca.v3.detection_engineering.event_adapters import get_adapter_compatibility_matrix, load_lanl_bounded_sample, load_loghub_sample
from shield_rca.v3.detection_engineering.replay_engine import run_offline_replay
from shield_rca.v3.detection_engineering.repository import DetectionRepository
from shield_rca.v3.detection_engineering.sigma_engine import PYSIGMA_AVAILABLE, PYSIGMA_VERSION, validate_sigma_yaml
from shield_rca.v3.detection_engineering.yara_engine import (
    YARA_AVAILABLE,
    YARA_VERSION,
    run_synthetic_yara_scan,
    validate_yara_text,
)


class DetectionEngineeringService:
    """High-level read/write facade backed by isolated trinetra_detection_v3.sqlite."""

    def __init__(self, dataset_root: Path | None, db_path: Path | None = None, kg_db_path: Path | None = None):
        self.dataset_root = Path(dataset_root) if dataset_root else None
        if db_path is not None:
            self.db_path = Path(db_path)
        elif self.dataset_root is not None:
            self.db_path = self.dataset_root / "12_processed" / "detection_engineering" / "trinetra_detection_v3.sqlite"
        else:
            self.db_path = Path("artifacts/detection_engineering/trinetra_detection_v3.sqlite")
        if kg_db_path is not None:
            self.kg_db_path = Path(kg_db_path)
        elif self.dataset_root is not None:
            self.kg_db_path = self.dataset_root / "12_processed" / "knowledge_graph" / "trinetra_kg_v3.sqlite"
        else:
            self.kg_db_path = None
        self.repo = DetectionRepository(self.db_path)

    def get_overview(self) -> dict[str, Any]:
        agg = self.repo.get_rule_aggregates()
        sources = self.repo.list_sources()
        alerts = self.repo.list_alerts(limit=5)
        runs = self.repo.list_replay_runs(limit=1)
        cov = compute_attack_coverage(self.repo, self.kg_db_path)
        return {
            "safe_mode": True,
            "physical_host_remediation": "HOST_DISABLED",
            "level4_autonomy": "DESIGN_ONLY_DISABLED",
            "engines": {
                "pySigma": {"available": PYSIGMA_AVAILABLE, "version": PYSIGMA_VERSION},
                "yara_python": {"available": YARA_AVAILABLE, "version": YARA_VERSION},
                "tomllib": {"available": True, "version": "stdlib-3.12"},
            },
            "sources_count": len(sources),
            "rules": agg,
            "alerts_total": alerts["total"],
            "alerts_by_state": alerts["counts_by_state"],
            "latest_replay": runs[0] if runs else None,
            "coverage_summary": {
                "kg_snapshot_id": cov["kg_snapshot_id"],
                "kg_active_enterprise_techniques": cov["kg_active_enterprise_techniques"],
                "techniques_matched_in_kg": cov["techniques_matched_in_kg"],
                "coverage_percent": cov["coverage_percent"],
                "cross_source_overlap_techniques": cov["cross_source_overlap_techniques"],
                "gaps_total": cov["gaps_total"],
            },
            "last_catalog_build": self.repo.get_meta("last_catalog_build"),
            "db_path": str(self.db_path),
        }

    def rebuild_catalog(self, *, max_sigma_ast: int = 3500, max_yara_compile: int = 600) -> dict[str, Any]:
        if not self.dataset_root or not self.dataset_root.exists():
            raise FileNotFoundError("Dataset root is unavailable.")
        return build_detection_catalog(
            self.dataset_root,
            self.repo,
            max_sigma_ast=max_sigma_ast,
            max_yara_compile=max_yara_compile,
        )

    def get_sources(self) -> dict[str, Any]:
        return {"items": self.repo.list_sources()}

    def list_rules(self, **kwargs: Any) -> dict[str, Any]:
        return self.repo.query_rules(**kwargs)

    def get_rule(self, rule_uid: str) -> dict[str, Any] | None:
        return self.repo.get_rule(rule_uid)

    def run_replay(self, *, max_sigma_rules: int = 120, include_duplicate_pass: bool = False) -> dict[str, Any]:
        return run_offline_replay(self.repo, max_sigma_rules=max_sigma_rules, include_duplicate_pass=include_duplicate_pass)

    def list_replay_runs(self, limit: int = 20) -> dict[str, Any]:
        return {"items": self.repo.list_replay_runs(limit=limit)}

    def list_alerts(self, **kwargs: Any) -> dict[str, Any]:
        return self.repo.list_alerts(**kwargs)

    def get_alert(self, alert_id: str) -> dict[str, Any] | None:
        return self.repo.get_alert(alert_id)

    def transition_alert(self, alert_id: str, target_state: str, actor: str, rationale: str) -> dict[str, Any]:
        return transition_alert(self.repo, alert_id=alert_id, target_state=target_state, actor=actor, rationale=rationale)

    def get_coverage(self) -> dict[str, Any]:
        return compute_attack_coverage(self.repo, self.kg_db_path)

    def list_suppressions(self, active_only: bool = False) -> dict[str, Any]:
        return {"items": self.repo.list_suppressions(active_only=active_only)}

    def create_suppression(self, **kwargs: Any) -> dict[str, Any]:
        return create_suppression(self.repo, **kwargs)

    def deactivate_suppression(self, suppression_id: str) -> bool:
        return self.repo.deactivate_suppression(suppression_id)

    def validate_and_save_custom_rule(self, *, rule_format: str, title: str, content: str, created_by: str = "operator", save: bool = False) -> dict[str, Any]:
        fmt = rule_format.upper()
        if fmt in {"SIGMA", "SIGMA_YAML", "CUSTOM_SIGMA"}:
            res = validate_sigma_yaml(content)
        elif fmt in {"YARA", "CUSTOM_YARA"}:
            res = validate_yara_text(content)
        else:
            raise ValueError(f"Unsupported custom rule format: {rule_format}")
        status = "VALIDATED" if res.get("valid") else "INVALID"
        msg = res.get("error") or f"Validated via {res.get('engine')}"
        saved_id = None
        if save:
            now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            saved_id = "cr_" + hashlib.sha256(f"{fmt}|{title}|{now}".encode()).hexdigest()[:12]
            self.repo.add_custom_rule({
                "custom_rule_id": saved_id,
                "rule_format": fmt,
                "title": title[:200],
                "content": content[:16000],
                "validation_status": status,
                "validation_message": str(msg)[:400],
                "created_by": created_by,
                "created_at": now,
            })
        return {"validation": res, "status": status, "saved_rule_id": saved_id}

    def list_custom_rules(self) -> dict[str, Any]:
        return {"items": self.repo.list_custom_rules()}

    def run_yara_fixture_test(self) -> dict[str, Any]:
        return run_synthetic_yara_scan()

    def build_cyberheal_packet(self, alert_id: str, target_agent_context: str = "ThreatIntelAgent") -> dict[str, Any]:
        return build_detection_bridge_packet(self.repo, alert_id=alert_id, target_agent_context=target_agent_context)

    def list_cyberheal_packets(self, limit: int = 50) -> dict[str, Any]:
        return {"items": self.repo.list_cyberheal_packets(limit=limit)}

    def get_event_adapters(self) -> dict[str, Any]:
        if not self.dataset_root:
            return {"items": []}
        return {"items": get_adapter_compatibility_matrix(self.dataset_root)}

    def get_correlated_alert_groups(self, window_seconds: int = 300) -> dict[str, Any]:
        alerts = self.repo.list_alerts(limit=200)["items"]
        groups = correlate_alerts_by_window(alerts, window_seconds=window_seconds)
        return {"window_seconds": window_seconds, "group_count": len(groups), "groups": groups}

    def preview_normalized_events(self, source: str, max_lines: int = 20) -> dict[str, Any]:
        if not self.dataset_root:
            return {"source": source, "items": []}
        if source.startswith("lanl_"):
            evs = load_lanl_bounded_sample(self.dataset_root, source.replace("lanl_", ""), max_lines=min(max_lines, 50))
        else:
            evs = load_loghub_sample(self.dataset_root, source, max_lines=min(max_lines, 50))
        return {"source": source, "count": len(evs), "items": [e.model_dump() for e in evs]}
