"""World Model Registry & Promotion Governance for TRINETRA Phase 4.1.

Provides structured model lifecycle tracking, pre-registered promotion gate evaluation,
isolated candidate isolation guarantees, and dry-run/sandbox rollback staging.
Never automatically promotes a candidate model or overwrites active production weights.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any


class ModelLifecycleStatus(str, Enum):
    ACTIVE_PRODUCTION = "ACTIVE_PRODUCTION"
    SHADOW_EVALUATION = "SHADOW_EVALUATION"
    EXPERIMENTAL = "EXPERIMENTAL"
    PROMOTION_ELIGIBLE = "PROMOTION_ELIGIBLE"
    PROMOTION_REJECTED = "PROMOTION_REJECTED"
    RETIRED = "RETIRED"


DEFAULT_PROMOTION_THRESHOLDS: dict[str, Any] = {
    "min_forecast_z_mae_improvement_pct": 5.0,
    "require_statistically_significant": True,
    "max_p_holm": 0.05,
    "min_detection_roc_auc": 0.70,
    "min_detection_precision": 0.25,
    "max_botnet_fpr": 0.01,
    "require_zero_regression_failures": True,
    "require_safe_mode": True,
}


@dataclass
class RegisteredModelEntry:
    model_id: str
    display_name: str
    architecture: str
    status: ModelLifecycleStatus
    checkpoint_path: str | None
    checkpoint_sha256: str | None
    scaler_path: str | None
    scaler_sha256: str | None
    normalization_domain: str
    state_dim: int
    training_dataset: str
    notes: str = ""
    metrics: dict[str, Any] = field(default_factory=dict)
    promotion_checks: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["status"] = self.status.value
        return d


def compute_sha256(path: Path | None) -> str | None:
    if path is None or not path.exists() or not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def evaluate_promotion_gates(
    metrics: dict[str, Any],
    thresholds: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate a candidate model's empirical metrics against pre-registered promotion gates."""
    th = thresholds or DEFAULT_PROMOTION_THRESHOLDS
    checks: dict[str, dict[str, Any]] = {}

    impr = metrics.get("z_mae_improvement_vs_prod_pct")
    checks["forecast_improvement"] = {
        "threshold": f">= {th['min_forecast_z_mae_improvement_pct']}%",
        "observed": impr,
        "passed": bool(impr is not None and float(impr) >= float(th["min_forecast_z_mae_improvement_pct"])),
    }

    p_holm = metrics.get("max_p_holm")
    checks["statistical_significance"] = {
        "threshold": f"p_holm <= {th['max_p_holm']}",
        "observed": p_holm,
        "passed": bool(p_holm is not None and float(p_holm) <= float(th["max_p_holm"])),
    }

    bot_auc = metrics.get("protocol_c_botnet_roc_auc")
    inf_auc = metrics.get("protocol_c_infiltration_roc_auc")
    min_auc = min([v for v in (bot_auc, inf_auc) if v is not None], default=None)
    checks["detection_roc_auc"] = {
        "threshold": f">= {th['min_detection_roc_auc']}",
        "observed": {"botnet": bot_auc, "infiltration": inf_auc, "min": min_auc},
        "passed": bool(min_auc is not None and float(min_auc) >= float(th["min_detection_roc_auc"])),
    }

    bot_prec = metrics.get("protocol_c_botnet_precision")
    inf_prec = metrics.get("protocol_c_infiltration_precision")
    min_prec = min([v for v in (bot_prec, inf_prec) if v is not None], default=None)
    checks["detection_precision"] = {
        "threshold": f">= {th['min_detection_precision']}",
        "observed": {"botnet": bot_prec, "infiltration": inf_prec, "min": min_prec},
        "passed": bool(min_prec is not None and float(min_prec) >= float(th["min_detection_precision"])),
    }

    bot_fpr = metrics.get("protocol_c_botnet_fpr")
    checks["botnet_fpr"] = {
        "threshold": f"<= {th['max_botnet_fpr']}",
        "observed": bot_fpr,
        "passed": bool(bot_fpr is not None and float(bot_fpr) <= float(th["max_botnet_fpr"])),
    }

    reg_ok = bool(metrics.get("regression_zero_failures", True))
    safe_ok = bool(metrics.get("safe_mode_enforced", True))
    checks["engineering_safety"] = {
        "threshold": "0 failures & SAFE_MODE=True",
        "observed": {"regression_zero_failures": reg_ok, "safe_mode_enforced": safe_ok},
        "passed": reg_ok and safe_ok,
    }

    overall_eligible = all(c["passed"] for c in checks.values())
    failed_gates = [name for name, c in checks.items() if not c["passed"]]
    return {
        "eligible_for_promotion": overall_eligible,
        "recommendation": "A: Promote" if overall_eligible else "B: Continue Shadow Evaluation (Do Not Promote)",
        "failed_gates": failed_gates,
        "checks": checks,
    }


class ModelRegistry:
    """In-memory and JSON-serializable governance registry for TRINETRA World Models."""

    def __init__(self, active_production_dir: str | Path = "artifacts/world_model") -> None:
        self.active_production_dir = Path(active_production_dir)
        self.entries: dict[str, RegisteredModelEntry] = {}
        self.thresholds = dict(DEFAULT_PROMOTION_THRESHOLDS)
        self.audit_log: list[dict[str, Any]] = []

    def register(self, entry: RegisteredModelEntry) -> None:
        self.entries[entry.model_id] = entry
        self.audit_log.append({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event": "MODEL_REGISTERED",
            "model_id": entry.model_id,
            "status": entry.status.value,
            "checkpoint_sha256": entry.checkpoint_sha256,
        })

    def get_active_production(self) -> RegisteredModelEntry | None:
        for e in self.entries.values():
            if e.status == ModelLifecycleStatus.ACTIVE_PRODUCTION:
                return e
        return None

    def stage_rollback(
        self,
        target_model_id: str,
        sandbox_dir: str | Path,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Validate and optionally stage a rollback bundle inside an ISOLATED sandbox directory.

        Safety Guard:
            Never overwrites live `artifacts/world_model/best_model.pt`.
        """
        if target_model_id not in self.entries:
            raise KeyError(f"Unknown model_id in registry: {target_model_id}")
        target = self.entries[target_model_id]
        if not target.checkpoint_path or not Path(target.checkpoint_path).exists():
            raise FileNotFoundError(f"Target rollback checkpoint missing: {target.checkpoint_path}")

        sandbox = Path(sandbox_dir).resolve()
        prod_resolved = self.active_production_dir.resolve()
        if sandbox == prod_resolved or prod_resolved in sandbox.parents:
            raise PermissionError(
                f"Rollback staging refused inside active production directory: {prod_resolved}"
            )

        src_ckpt = Path(target.checkpoint_path)
        expected_hash = target.checkpoint_sha256 or compute_sha256(src_ckpt)
        actual_src_hash = compute_sha256(src_ckpt)
        if expected_hash != actual_src_hash:
            raise ValueError(f"Source checkpoint hash mismatch for {target_model_id}")

        staged_ckpt = sandbox / "best_model.pt"
        if not dry_run:
            sandbox.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_ckpt, staged_ckpt)
            staged_hash = compute_sha256(staged_ckpt)
            if staged_hash != expected_hash:
                raise RuntimeError("Staged rollback verification hash mismatch")
        else:
            staged_hash = expected_hash

        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event": "ROLLBACK_STAGED" if not dry_run else "ROLLBACK_DRY_RUN",
            "target_model_id": target_model_id,
            "source_checkpoint": str(src_ckpt),
            "sandbox_dir": str(sandbox),
            "verified_sha256": staged_hash,
            "live_production_untouched": True,
            "dry_run": dry_run,
        }
        self.audit_log.append(record)
        return record

    def to_dict(self) -> dict[str, Any]:
        active = self.get_active_production()
        return {
            "schema_version": "4.1.0",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "active_production_model_id": active.model_id if active else None,
            "active_production_checkpoint": str(self.active_production_dir / "best_model.pt"),
            "promotion_policy": "MANUAL_GOVERNED_ONLY (Auto-promotion strictly prohibited; SAFE_MODE=True)",
            "thresholds": self.thresholds,
            "models": [m.to_dict() for m in self.entries.values()],
            "audit_log": self.audit_log,
        }

    def save(self, out_path: str | Path) -> Path:
        p = Path(out_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        return p
