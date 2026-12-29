"""Read-only/Governed Service Facade for Phase 9.10 CyberHeal Orchestration API."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .agent_registry import get_canonical_agent_inventory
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


class CyberHealOrchestrationService:
    def __init__(self, research_root: Path | None = None) -> None:
        ov = os.getenv("TRINETRA_CHO_V3_ROOT", "").strip()
        self.root = Path(research_root) if research_root else (Path(ov) if ov else DEFAULT_RESEARCH_ROOT)

    def _manifest(self) -> dict[str, Any]:
        p = self.root / "manifests" / "phase9_10_results.json"
        if not p.exists():
            return {"status": "NOT_RUN", "phase": "9.10"}
        return json.loads(p.read_text(encoding="utf-8"))

    def get_overview(self) -> dict[str, Any]:
        d = self._manifest()
        return {
            "phase": "9.10", "schema_version": SCHEMA_VERSION,
            "status": d.get("status", "COMPLETED_WITH_SCIENTIFIC_LIMITATIONS"),
            "safety": {
                "SAFE_MODE": SAFE_MODE, "guardian_required": GUARDIAN_REQUIRED,
                "host_execution_enabled": HOST_EXECUTION_ENABLED,
                "production_remediation": PRODUCTION_REMEDIATION,
                "production_promotion_enabled": PRODUCTION_PROMOTION_ENABLED,
                "auto_retrain_enabled": AUTO_RETRAIN_ENABLED,
            },
            "metrics": d.get("metrics", {}),
            "db_integrity": d.get("db_integrity", "unknown"),
            "db_counts": d.get("db_counts", {}),
            "agents_count": len(get_canonical_agent_inventory()),
            "scenarios_count": len(d.get("scenarios", [])),
        }

    def get_agents(self) -> list[dict[str, Any]]:
        return get_canonical_agent_inventory()

    def get_workflows(self) -> list[dict[str, Any]]:
        return self._manifest().get("scenarios", [])

    def get_messages(self) -> list[dict[str, Any]]:
        return self._manifest().get("messages_sample", [])

    def get_experiments(self) -> list[dict[str, Any]]:
        return self._manifest().get("experiments_a_to_z", [])

    def get_learning(self) -> list[dict[str, Any]]:
        return [w.get("learning", {}) for w in self.get_workflows() if w.get("learning")]
