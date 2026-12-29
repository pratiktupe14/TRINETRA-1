"""Read-only Service Facade for Phase 9.9F Action-Conditioned World Model API."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .action_registry import list_actions
from .config import (
    AUTO_RETRAIN_ENABLED,
    DEFAULT_RESEARCH_ROOT,
    GUARDIAN_REQUIRED,
    HOST_EXECUTION_ENABLED,
    PRODUCTION_PROMOTION_ENABLED,
    PRODUCTION_REMEDIATION,
    SAFE_MODE,
    SCHEMA_VERSION,
)
from .fixture_lab import SCENARIO_SPECS


class ActionWorldModelService:
    def __init__(self, research_root: Path | None = None) -> None:
        ov = os.getenv("TRINETRA_ACWM_V3_ROOT", "").strip()
        self.root = Path(research_root) if research_root else (Path(ov) if ov else DEFAULT_RESEARCH_ROOT)

    def _manifest(self) -> dict[str, Any]:
        p = self.root / "manifests" / "phase9_9f_results.json"
        if not p.exists():
            return {"status": "NOT_RUN", "phase": "9.9F"}
        return json.loads(p.read_text(encoding="utf-8"))

    def get_overview(self) -> dict[str, Any]:
        d = self._manifest()
        return {
            "phase": "9.9F",
            "schema_version": SCHEMA_VERSION,
            "status": d.get("status", "COMPLETED_WITH_SCIENTIFIC_LIMITATIONS"),
            "safety": {
                "SAFE_MODE": SAFE_MODE,
                "guardian_required": GUARDIAN_REQUIRED,
                "host_execution_enabled": HOST_EXECUTION_ENABLED,
                "production_remediation": PRODUCTION_REMEDIATION,
                "production_promotion_enabled": PRODUCTION_PROMOTION_ENABLED,
                "auto_retrain_enabled": AUTO_RETRAIN_ENABLED,
            },
            "dataset_manifest": d.get("dataset_manifest", {}),
            "split_counts": d.get("split_counts", {}),
            "db_integrity": d.get("db_integrity", "unknown"),
            "db_counts": d.get("db_counts", {}),
            "neural_runs_count": len(d.get("neural_runs", [])),
            "actions_count": len(list_actions()),
            "scenarios_count": len(SCENARIO_SPECS),
        }

    def get_actions(self) -> list[dict[str, Any]]:
        return list_actions()

    def get_scenarios(self) -> list[dict[str, Any]]:
        return list(SCENARIO_SPECS)

    def get_leaderboard(self) -> dict[str, Any]:
        d = self._manifest()
        return {
            "phase7_8_reproduction": d.get("phase7_8_reproduction", {}),
            "baselines": d.get("baselines", []),
            "neural_runs": d.get("neural_runs", []),
            "fresh_process_checks": d.get("fresh_process_checks", []),
        }

    def get_counterfactuals(self) -> list[dict[str, Any]]:
        return self._manifest().get("counterfactual_summary", [])

    def get_recommendations(self) -> list[dict[str, Any]]:
        return self._manifest().get("decision_recommendations", [])

    def get_digital_twin(self) -> dict[str, Any]:
        return self._manifest().get("digital_twin_snapshot", {})

    def get_advisory(self) -> dict[str, Any]:
        return self._manifest().get("cyberheal_advisory", {})

    def get_experiments(self) -> list[dict[str, Any]]:
        return self._manifest().get("experiments_a_to_z", [])
