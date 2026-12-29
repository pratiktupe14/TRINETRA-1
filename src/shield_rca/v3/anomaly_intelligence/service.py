"""Thread-safe lightweight facade service for TRINETRA v3.0 Phase 9.7."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import psutil

from shield_rca.v3.anomaly_intelligence.features_splits import FEATURE_CONTRACTS
from shield_rca.v3.anomaly_intelligence.models_config import (
    DEFAULT_RESEARCH_ROOT,
    MIN_C_FREE_GB,
    MIN_RAM_FREE_GB,
    PRODUCTION_PROMOTION_ENABLED,
    SAFE_MODE,
    SHADOW_DEFAULT_STATE,
)
from shield_rca.v3.anomaly_intelligence.neural_models import get_neural_catalog
from shield_rca.v3.anomaly_intelligence.storage import AnomalyResearchRepository, ensure_research_dirs


class AnomalyIntelligenceV3Service:
    def __init__(self, research_root: Path | None = None, db_path: Path | None = None) -> None:
        self.research_root = ensure_research_dirs(research_root or Path(DEFAULT_RESEARCH_ROOT))
        self.db_path = Path(db_path) if db_path else (self.research_root / "trinetra_anomaly_v3.sqlite")
        self.repo = AnomalyResearchRepository(self.db_path)

    def get_hardware_status(self) -> dict[str, Any]:
        vm = psutil.virtual_memory()
        c_free = round(shutil.disk_usage("C:\\").free / (1024**3), 2)
        d_free = round(shutil.disk_usage("D:\\").free / (1024**3), 2)
        ram_free = round(vm.available / (1024**3), 2)
        blockers = []
        if c_free < MIN_C_FREE_GB:
            blockers.append(f"BLOCKED_LOW_DISK_C ({c_free} GB < {MIN_C_FREE_GB} GB)")
        if ram_free < MIN_RAM_FREE_GB:
            blockers.append(f"BLOCKED_LOW_RAM ({ram_free} GB < {MIN_RAM_FREE_GB} GB)")
        return {
            "cpu_physical": psutil.cpu_count(logical=False),
            "cpu_logical": psutil.cpu_count(logical=True),
            "ram_total_gb": round(vm.total / (1024**3), 2),
            "ram_available_gb": ram_free,
            "c_free_gb": c_free,
            "d_free_gb": d_free,
            "gpu_training_gate": "BLOCKED_RESOURCE" if blockers else "READY_FOR_CUDA_CHECK",
            "cpu_research_gate": "READY_CPU" if (ram_free >= 1.5 and d_free >= 5.0) else "BLOCKED_LOW_RAM",
            "blockers": blockers,
        }

    def get_overview(self) -> dict[str, Any]:
        return {
            "phase": "9.7",
            "schema_version": "anomaly-research-v3.0",
            "safe_mode": SAFE_MODE,
            "shadow_default_state": SHADOW_DEFAULT_STATE,
            "production_promotion_enabled": PRODUCTION_PROMOTION_ENABLED,
            "feature_contracts_count": len(FEATURE_CONTRACTS),
            "neural_architectures_count": len(get_neural_catalog()),
            "counts": self.repo.get_counts(),
            "hardware": self.get_hardware_status(),
        }

    def get_feature_contracts(self) -> list[dict[str, Any]]:
        return FEATURE_CONTRACTS

    def get_neural_catalog(self) -> list[dict[str, str]]:
        return get_neural_catalog()
