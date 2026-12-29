"""Counterfactual Recovery Intelligence, Decision Support, Digital Twin & CyberHeal Bridges."""

from __future__ import annotations

import hashlib
import time
from typing import Any

import numpy as np

from shield_rca.v3.incident_intelligence.config import (
    AUTO_RETRAIN_ENABLED,
    CYBERHEAL_14_ROLES,
    GUARDIAN_REQUIRED,
    HOST_EXECUTION_ENABLED,
    ACCOUNT_MUTATION_ENABLED,
)

from .action_registry import CONTROLLED_ACTIONS
from .config import PRODUCTION_PROMOTION_ENABLED, PRODUCTION_REMEDIATION, STATE_FEATURES
from .contracts import RecommendationStatus

SCORING_WEIGHTS = {
    "version": "acwm-rank-v1.0",
    "health_gain": 0.45,
    "risk_reduction": 0.25,
    "low_side_effect": 0.15,
    "low_cost": 0.10,
    "uncertainty_penalty": 0.05,
}


def compute_counterfactual_summary(fix_records: list[dict[str, Any]], fix_outcomes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Matched-state counterfactual comparison per scenario (action vs NO_ACTION baseline)."""
    out_by_iid = {o["intervention_id"]: o for o in fix_outcomes}
    by_scen_act: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for r in fix_records:
        o = out_by_iid.get(r["intervention_id"])
        if not o:
            continue
        by_scen_act.setdefault((r["scenario_family"], r["selected_action"]), []).append(o)

    scens = sorted({k[0] for k in by_scen_act})
    summary: list[dict[str, Any]] = []
    for s in scens:
        na_rows = by_scen_act.get((s, "NO_ACTION"), [])
        na_h = float(np.mean([o["final_health"] for o in na_rows])) if na_rows else 0.0
        for (sc, act), rows in sorted(by_scen_act.items()):
            if sc != s or act == "NO_ACTION":
                continue
            fh = [o["final_health"] for o in rows]
            durs = [o["recovery_duration"] for o in rows]
            evs = sorted({o["evidence_class"] for o in rows})
            summary.append({
                "scenario_id": sc,
                "action_id": act,
                "n_matched": len(rows),
                "evidence_class": evs[0] if len(evs) == 1 else "MIXED",
                "no_action_mean_health": round(na_h, 4),
                "action_mean_health": round(float(np.mean(fh)), 4),
                "estimated_health_gain": round(float(np.mean(fh)) - na_h, 4),
                "health_std": round(float(np.std(fh)), 4),
                "verified_recovery_rate": round(sum(1 for o in rows if o["verification_result"]) / max(len(rows), 1), 4),
                "rollback_rate": round(sum(1 for o in rows if o["rollback_required"]) / max(len(rows), 1), 4),
                "mean_duration_ms": round(float(np.mean(durs)), 3),
                "mean_side_effects": round(float(np.mean([o["side_effects"] for o in rows])), 4),
                "causal_claim_scope": "CONTROLLED_MATCHED_FIXTURE_ONLY" if evs == ["CONTROLLED_FIXTURE"] else "SYNTHETIC_SIMULATION_ONLY",
            })
    return summary


def rank_recovery_decisions(
    candidates: list[dict[str, Any]],
    *,
    uncertainty_limit: float = 0.35,
    in_distribution: bool = True,
) -> list[dict[str, Any]]:
    """Transparent advisory ranking including NO_ACTION and strict abstention gates."""
    ranked: list[dict[str, Any]] = []
    # Always include NO_ACTION reference
    has_na = any(c["action_id"] == "NO_ACTION" for c in candidates)
    pool = list(candidates)
    if not has_na:
        pool.append({"action_id": "NO_ACTION", "estimated_health_gain": 0.0, "risk_reduction": 0.0, "mean_side_effects": 0.0, "resource_cost": 0.0, "uncertainty": 0.0})

    for c in pool:
        aid = c["action_id"]
        if aid not in CONTROLLED_ACTIONS:
            ranked.append({**c, "score": None, "status": RecommendationStatus.UNSUPPORTED_ACTION.value, "guardian_required": True, "explanation": f"Action '{aid}' rejected (not in controlled registry)."})
            continue
        if not in_distribution:
            ranked.append({**c, "score": None, "status": RecommendationStatus.INSUFFICIENT_EVIDENCE.value, "guardian_required": True, "explanation": "Out-of-distribution state; automatic recommendation abstained."})
            continue
        unc = float(c.get("uncertainty", c.get("health_std", 0.0)))
        if unc > uncertainty_limit and aid != "NO_ACTION":
            ranked.append({**c, "score": None, "status": RecommendationStatus.HIGH_UNCERTAINTY.value, "guardian_required": True, "explanation": f"Uncertainty {unc:.3f} exceeds {uncertainty_limit:.3f}; escalate to human review."})
            continue
        sc = (
            SCORING_WEIGHTS["health_gain"] * float(c.get("estimated_health_gain", 0.0))
            + SCORING_WEIGHTS["risk_reduction"] * float(c.get("risk_reduction", 0.1))
            + SCORING_WEIGHTS["low_side_effect"] * (1.0 - float(c.get("mean_side_effects", 0.0)))
            + SCORING_WEIGHTS["low_cost"] * (1.0 - float(c.get("resource_cost", 0.1)))
            - SCORING_WEIGHTS["uncertainty_penalty"] * unc
        )
        ranked.append({**c, "score": round(sc, 4), "status": RecommendationStatus.GUARDIAN_REQUIRED.value, "guardian_required": True, "remediation_authorized": False, "explanation": f"Advisory score {sc:.4f} (weights {SCORING_WEIGHTS['version']}); Guardian approval mandatory."})

    scored = sorted([r for r in ranked if r["score"] is not None], key=lambda x: -x["score"])
    if scored:
        scored[0]["status"] = RecommendationStatus.RECOMMENDED_FOR_REVIEW.value
        for alt in scored[1:]:
            alt["status"] = RecommendationStatus.ALTERNATIVE_FOR_REVIEW.value
    return scored + [r for r in ranked if r["score"] is None]


def build_recovery_digital_twin_snapshot(
    scenario_id: str,
    state_before: dict[str, float],
    no_action_state: dict[str, float],
    action_id: str,
    predicted_state: dict[str, float],
    evidence_class: str = "PREDICTED",
) -> dict[str, Any]:
    sid = "rtwin_" + hashlib.sha256(f"{scenario_id}|{action_id}|{time.time_ns()}".encode()).hexdigest()[:14]
    return {
        "snapshot_id": sid,
        "schema_version": "recovery-twin-v3.9f",
        "scenario_id": scenario_id,
        "candidate_action": action_id,
        "observed_state": {"evidence_class": "CONTROLLED_FIXTURE", "health": state_before["health"], "availability": state_before["availability"]},
        "no_action_timeline": {"evidence_class": "SIMULATED_NO_ACTION", "health": no_action_state["health"], "availability": no_action_state["availability"]},
        "intervention_timeline": {"evidence_class": evidence_class, "health": predicted_state["health"], "availability": predicted_state["availability"]},
        "overwrites_observed_state": False,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


def build_cyberheal_recovery_advisory(rec: dict[str, Any]) -> dict[str, Any]:
    aid = "acadv_" + hashlib.sha256(f"{rec.get('scenario_id')}|{rec.get('action_id')}".encode()).hexdigest()[:12]
    return {
        "advisory_id": aid,
        "scenario_id": rec.get("scenario_id"),
        "candidate_action": rec.get("action_id"),
        "recommendation_status": rec.get("status"),
        "canonical_roles_count": len(CYBERHEAL_14_ROLES),
        "roles_reused": list(CYBERHEAL_14_ROLES),
        "guardian_required": GUARDIAN_REQUIRED,
        "host_execution_enabled": HOST_EXECUTION_ENABLED,
        "account_mutation_enabled": ACCOUNT_MUTATION_ENABLED,
        "production_remediation": PRODUCTION_REMEDIATION,
        "production_promotion_enabled": PRODUCTION_PROMOTION_ENABLED,
        "auto_retrain_enabled": AUTO_RETRAIN_ENABLED,
        "incident_auto_close_allowed": False,
        "reflective_learning_tag": "GOVERNED_RESEARCH_EXPERIENCE",
    }
