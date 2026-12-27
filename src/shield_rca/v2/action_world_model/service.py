"""Action-Conditioned World Model & Cyber Digital Twin Service (Phase 7.8)."""

from __future__ import annotations

import uuid
from typing import Any

from .lab import run_paired_experiments
from .models import (
    CyberDigitalTwinState,
    DefensiveActionType,
)
from .models_research import (
    compare_counterfactual_actions,
    evaluate_baselines_and_ablation,
)
from .store import ActionWorldModelStore


class ActionWorldModelService:
    def __init__(self, store: ActionWorldModelStore | None = None) -> None:
        self.store = store or ActionWorldModelStore()

    def run_lab_and_evaluate(self, n_seeds: int = 8) -> dict[str, Any]:
        records = run_paired_experiments(n_seeds=n_seeds)
        for r in records:
            self.store.save_experience(r.model_dump())
        metrics = evaluate_baselines_and_ablation(records)
        eval_id = f"EVAL-{uuid.uuid4().hex[:8].upper()}"
        self.store.save_evaluation(eval_id, "B2_CLASSICAL_ACTION_RIDGE", metrics)
        self.store.audit("LAB_EVALUATED", eval_id, f"records={len(records)} b2_mae={metrics['b2_state_plus_action']['mae']}")
        return {"eval_id": eval_id, "records_generated": len(records), "metrics": metrics}

    def compare_actions(self, state: CyberDigitalTwinState, actions: list[DefensiveActionType]) -> list[dict[str, Any]]:
        self.store.save_twin(state.model_dump())
        return compare_counterfactual_actions(state, actions)

    def get_overview(self) -> dict[str, Any]:
        evals = self.store.list_evaluations(limit=1)
        return {
            "safe_mode": True,
            "research_only": True,
            "autonomous_execution_enabled": False,
            "legacy_280d_model_modified": False,
            "experiences_count": len(self.store.list_experiences(limit=500)),
            "twin_snapshots_count": len(self.store.list_twins(limit=50)),
            "latest_evaluation": evals[0] if evals else None,
            "gpu_training_status": "DEFERRED_RESOURCE_GATE",
        }


_singleton_awm: ActionWorldModelService | None = None


def get_action_world_model_service() -> ActionWorldModelService:
    global _singleton_awm
    if _singleton_awm is None:
        _singleton_awm = ActionWorldModelService()
    return _singleton_awm
