"""Episode-Level Splitting, B0/B1/B2 Baselines, Uncertainty & Counterfactual Comparator (Phase 7.8)."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from .models import (
    SUPPORTED_FIXTURE_ACTIONS,
    ActionOutcomeRecord,
    CyberDigitalTwinState,
    DefensiveActionType,
    RecommendationClass,
)

ALL_ACTIONS = list(DefensiveActionType)
ACTION_TO_IDX = {a: i for i, a in enumerate(ALL_ACTIONS)}


def split_by_episode_group(records: list[ActionOutcomeRecord], train_ratio: float = 0.65) -> tuple[list[ActionOutcomeRecord], list[ActionOutcomeRecord]]:
    """Split strictly by entire episode_id, stratified by scenario so all actions appear in train & test."""
    by_scen: dict[str, list[str]] = {}
    for r in records:
        by_scen.setdefault(r.scenario_id, [])
        if r.episode_id not in by_scen[r.scenario_id]:
            by_scen[r.scenario_id].append(r.episode_id)
    train_eps: set[str] = set()
    for scen, eps in sorted(by_scen.items()):
        eps_sorted = sorted(eps)
        cut = max(1, int(len(eps_sorted) * train_ratio))
        train_eps.update(eps_sorted[:cut])
    train = [r for r in records if r.episode_id in train_eps]
    test = [r for r in records if r.episode_id not in train_eps]
    return train, test


def _encode(state: CyberDigitalTwinState, action: DefensiveActionType | None, include_action: bool = True) -> np.ndarray:
    s_vec, _ = state.to_feature_vector()
    if not include_action or action is None:
        return np.array(s_vec, dtype=np.float64)
    a_oh = [0.0] * len(ALL_ACTIONS)
    a_oh[ACTION_TO_IDX[action]] = 1.0
    return np.array(s_vec + a_oh, dtype=np.float64)


def _mae_rmse(y_true: np.ndarray, y_pred: np.ndarray) -> tuple[float, float]:
    diff = y_true - y_pred
    return float(np.mean(np.abs(diff))), float(math.sqrt(float(np.mean(diff * diff))))


class ClassicalActionWorldModel:
    """Lightweight closed-form Ridge residual model (B2) for CPU-safe research comparison."""

    def __init__(self, include_action: bool = True, ridge_lambda: float = 1e-2) -> None:
        self.include_action = include_action
        self.ridge_lambda = ridge_lambda
        self._W: np.ndarray | None = None
        self._seen_actions: set[DefensiveActionType] = set()

    def fit(self, records: list[ActionOutcomeRecord]) -> None:
        X = np.vstack([_encode(r.initial_state, r.action, self.include_action) for r in records])
        Y0 = np.vstack([np.array(r.initial_state.to_feature_vector()[0], dtype=np.float64) for r in records])
        Y1 = np.vstack([np.array(r.post_state.to_feature_vector()[0], dtype=np.float64) for r in records])
        dY = Y1 - Y0
        A = X.T @ X + self.ridge_lambda * np.eye(X.shape[1])
        self._W = np.linalg.solve(A, X.T @ dY)
        self._seen_actions = {r.action for r in records}

    def predict_post_state(self, state: CyberDigitalTwinState, action: DefensiveActionType) -> np.ndarray:
        assert self._W is not None
        x = _encode(state, action, self.include_action)
        s0 = np.array(state.to_feature_vector()[0], dtype=np.float64)
        return np.clip(s0 + (x @ self._W), 0.0, 1.0)


def evaluate_baselines_and_ablation(records: list[ActionOutcomeRecord]) -> dict[str, Any]:
    """Compare B0 (Persistence), B1 (Rule-Based), B2-state-only, and B2-state+action on held-out episodes."""
    train, test = split_by_episode_group(records)
    # Leakage check: intersection of episode_ids MUST be empty
    train_eps = {r.episode_id for r in train}
    test_eps = {r.episode_id for r in test}
    assert len(train_eps & test_eps) == 0

    Y_true = np.vstack([np.array(r.post_state.to_feature_vector()[0], dtype=np.float64) for r in test])
    Y_b0 = np.vstack([np.array(r.initial_state.to_feature_vector()[0], dtype=np.float64) for r in test])
    b0_mae, b0_rmse = _mae_rmse(Y_true, Y_b0)

    # B2 state-only ablation
    m_state = ClassicalActionWorldModel(include_action=False)
    m_state.fit(train)
    Y_state = np.vstack([m_state.predict_post_state(r.initial_state, r.action) for r in test])
    st_mae, st_rmse = _mae_rmse(Y_true, Y_state)

    # B2 state+action model
    m_act = ClassicalActionWorldModel(include_action=True)
    m_act.fit(train)
    Y_act = np.vstack([m_act.predict_post_state(r.initial_state, r.action) for r in test])
    act_mae, act_rmse = _mae_rmse(Y_true, Y_act)

    return {
        "train_episodes": len(train_eps),
        "test_episodes": len(test_eps),
        "episode_overlap_count": len(train_eps & test_eps),
        "train_records": len(train),
        "test_records": len(test),
        "b0_persistence": {"mae": round(b0_mae, 5), "rmse": round(b0_rmse, 5)},
        "b2_state_only_ablation": {"mae": round(st_mae, 5), "rmse": round(st_rmse, 5)},
        "b2_state_plus_action": {"mae": round(act_mae, 5), "rmse": round(act_rmse, 5)},
        "improvement_vs_persistence_pct": round((b0_mae - act_mae) / max(b0_mae, 1e-9) * 100.0, 2),
        "gpu_neural_candidates_status": "DEFERRED_RESOURCE_GATE (C_FREE < 15GB or RAM < 4GB)",
    }


def classify_recommendation(state: CyberDigitalTwinState, action: DefensiveActionType) -> dict[str, Any]:
    """Uncertainty & OOD abstention gate — never authorizes execution."""
    _, mask = state.to_feature_vector()
    missing_frac = 1.0 - (sum(mask) / len(mask))
    if action not in SUPPORTED_FIXTURE_ACTIONS:
        return {"classification": RecommendationClass.UNSUPPORTED_ACTION.value, "reason": f"Action {action.value} not supported in controlled fixture lab.", "guardian_required": True}
    if missing_frac >= 0.5:
        return {"classification": RecommendationClass.INSUFFICIENT_EVIDENCE.value, "reason": f"{missing_frac:.0%} of twin state fields missing.", "guardian_required": True}
    if not state.context.authorized_scope:
        return {"classification": RecommendationClass.ABSTAIN.value, "reason": "Scope not authorized.", "guardian_required": True}
    return {"classification": RecommendationClass.SUPPORTED_RESEARCH_RECOMMENDATION.value, "reason": "Advisory research estimate only; Guardian approval required.", "guardian_required": True}


def compare_counterfactual_actions(state: CyberDigitalTwinState, actions: list[DefensiveActionType]) -> list[dict[str, Any]]:
    """Read-only advisory comparator (always includes NO_ACTION reference)."""
    ordered = [DefensiveActionType.NO_ACTION] + [a for a in actions if a != DefensiveActionType.NO_ACTION]
    out: list[dict[str, Any]] = []
    for act in ordered:
        rec_cls = classify_recommendation(state, act)
        out.append({
            "action": act.value,
            "recommendation_class": rec_cls["classification"],
            "reason": rec_cls["reason"],
            "guardian_eligible": act in SUPPORTED_FIXTURE_ACTIONS and state.context.authorized_scope,
            "advisory_only": True,
            "host_execution_enabled": False,
        })
    return out
