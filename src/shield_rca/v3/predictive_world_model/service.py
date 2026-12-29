"""Read-only API facade for TRINETRA v3.0 Phase 9.9B/9.9C manifests & contracts."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from shield_rca.v3.predictive_world_model.config import (
    COLLECTION_DISABLED,
    DEFAULT_RESEARCH_ROOT,
    GPU_TRAINING_ACTIVATED,
    HOST_DISABLED,
    PRODUCTION_PROMOTION_ENABLED,
    SAFE_MODE,
    SCHEMA_VERSION,
    SUPPORTED_CONTEXTS,
    SUPPORTED_HORIZONS,
)
from shield_rca.v3.predictive_world_model.feature_audit import build_280d_contract_rows
from shield_rca.v3.predictive_world_model.forecasting import estimate_phase9_9d_neural_configs


class PredictiveWorldModelService:
    def __init__(self, research_root: Path | None = None) -> None:
        self.root = Path(research_root) if research_root else Path(DEFAULT_RESEARCH_ROOT)
        self.manifest_path = self.root / "manifests" / "phase9_9bc_results.json"

    def _load(self) -> dict[str, Any]:
        if self.manifest_path.exists():
            return json.loads(self.manifest_path.read_text(encoding="utf-8"))
        return {}

    def get_overview(self) -> dict[str, Any]:
        data = self._load()
        return {
            "phase": "9.9B-9.9C",
            "schema_version": SCHEMA_VERSION,
            "safe_mode": SAFE_MODE,
            "host_disabled": HOST_DISABLED,
            "collection_disabled": COLLECTION_DISABLED,
            "production_promotion_enabled": PRODUCTION_PROMOTION_ENABLED,
            "gpu_training_activated": GPU_TRAINING_ACTIVATED,
            "supported_contexts": list(SUPPORTED_CONTEXTS),
            "supported_horizons": list(SUPPORTED_HORIZONS),
            "manifest_loaded": bool(data),
            "dataset_count": len(data.get("datasets", {})),
            "horizon_evals_count": len(data.get("horizon_metrics", [])),
        }

    def get_datasets(self) -> list[dict[str, Any]]:
        d = self._load().get("datasets", {})
        return [{"dataset_id": k, **v} for k, v in d.items()]

    def get_feature_contract(self) -> list[dict[str, Any]]:
        return build_280d_contract_rows()

    def get_feature_quality(self) -> dict[str, Any]:
        return self._load().get("feature_quality", {})

    def get_splits(self) -> dict[str, Any]:
        return self._load().get("splits", {})

    def get_leakage(self) -> dict[str, Any]:
        return self._load().get("leakage_audit", {})

    def get_horizon_metrics(self) -> list[dict[str, Any]]:
        return self._load().get("horizon_metrics", [])

    def get_feature_errors(self) -> list[dict[str, Any]]:
        return self._load().get("top_feature_errors", [])

    def get_external_gen(self) -> dict[str, Any]:
        return self._load().get("external_generalization", {})

    def get_neural_readiness(self) -> list[dict[str, Any]]:
        return estimate_phase9_9d_neural_configs(input_dim=280, context_len=16, batch_size=16)
