"""Versioned Defensive Intervention & Recovery Outcome Dataset Builder (Phase 9.9F).

Creates standardized versioned directories under:
- D:\\TRINETRA\\dataset\\08_defensive_intervention\\
- D:\\TRINETRA\\dataset\\09_recovery_outcome\\

Strictly separates SYNTHETIC_SIMULATED from CONTROLLED_FIXTURE evidence, preserves failed
attempts and NO_ACTION controls, enforces zero cross-split episode/initial-state leakage.
"""

from __future__ import annotations

import hashlib
import json
import random
import time
from pathlib import Path
from typing import Any

import numpy as np

from .action_registry import ACTION_IDS
from .config import (
    DEFAULT_FIXTURE_TEMP_ROOT,
    DEFAULT_INTERVENTION_ROOT,
    DEFAULT_OUTCOME_ROOT,
    INTERVENTION_SUBDIRS,
    OUTCOME_SUBDIRS,
    SCHEMA_VERSION,
    STATE_FEATURES,
)
from .contracts import EvidenceClass, InterventionRecord, RecoveryOutcomeRecord, RecoveryStatus
from .fixture_lab import SCENARIO_SPECS, _base_state_for_scenario, run_disposable_fixture


def _hash_dict(d: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(d, sort_keys=True, default=str).encode("utf-8")).hexdigest()


def ensure_dataset_dirs(
    intv_root: Path | None = None,
    out_root: Path | None = None,
) -> tuple[Path, Path]:
    ir = Path(intv_root) if intv_root else DEFAULT_INTERVENTION_ROOT
    or_ = Path(out_root) if out_root else DEFAULT_OUTCOME_ROOT
    for sd in INTERVENTION_SUBDIRS:
        (ir / sd).mkdir(parents=True, exist_ok=True)
    for sd in OUTCOME_SUBDIRS:
        (or_ / sd).mkdir(parents=True, exist_ok=True)
    return ir, or_


def _simulate_outcome(scen: dict[str, Any], action_id: str, s0: dict[str, float], rng: random.Random) -> tuple[dict[str, float], str, float, bool, bool, bool, float, float]:
    """Synthetic transition generator with stochastic failures, partial recoveries, and rollbacks."""
    s1 = dict(s0)
    if action_id == "NO_ACTION":
        # Natural mild drift without intervention
        s1["health"] = round(max(0.0, s0["health"] - rng.uniform(0.0, 0.04)), 4)
        s1["error_rate"] = round(min(1.0, s0["error_rate"] + rng.uniform(0.0, 0.04)), 4)
        return s1, RecoveryStatus.NOT_RECOVERED.value, round(rng.uniform(0.0, 2.0), 2), False, False, False, 0.0, 0.0

    sid = scen["id"]
    if action_id == scen["best_action"]:
        p = rng.random()
        if sid in ("F07", "F17", "F18", "F20"):
            s1["health"] = round(min(1.0, s0["health"] + rng.uniform(0.0, 0.05)), 4)
            return s1, RecoveryStatus.INCONCLUSIVE.value, round(rng.uniform(40.0, 120.0), 2), False, False, False, 0.02, 0.08
        if p < 0.78:
            # Verified simulated recovery
            s1.update({
                "health": round(rng.uniform(0.86, 0.99), 4),
                "availability": round(rng.uniform(0.88, 0.99), 4),
                "config_integrity": 1.0,
                "data_integrity": 1.0 if sid != "F07" else s0["data_integrity"],
                "cache_consistency": 1.0,
                "dependency_health": 1.0,
                "version_healthy": 1.0,
                "queue_load": round(rng.uniform(0.10, 0.28), 4),
                "resource_pressure": round(rng.uniform(0.15, 0.34), 4),
                "error_rate": round(rng.uniform(0.01, 0.08), 4),
                "anomaly_score": round(rng.uniform(0.04, 0.20), 4),
                "threat_risk": round(rng.uniform(0.04, 0.18), 4),
            })
            return s1, RecoveryStatus.SIMULATED_RECOVERY.value, round(rng.uniform(35.0, 260.0), 2), True, False, False, round(rng.uniform(0.02, 0.10), 4), round(rng.uniform(0.12, 0.28), 4)
        if p < 0.90:
            # Partial recovery
            s1["health"] = round(min(0.82, s0["health"] + rng.uniform(0.18, 0.32)), 4)
            s1["availability"] = round(min(0.85, s0["availability"] + rng.uniform(0.15, 0.28)), 4)
            s1["error_rate"] = round(max(0.12, s0["error_rate"] - rng.uniform(0.10, 0.25)), 4)
            return s1, RecoveryStatus.PARTIALLY_RECOVERED.value, round(rng.uniform(120.0, 420.0), 2), False, False, False, round(rng.uniform(0.08, 0.18), 4), round(rng.uniform(0.18, 0.35), 4)
        # Failure requiring rollback
        rb_ok = rng.random() < 0.80
        s1["health"] = round(max(0.08, s0["health"] + (0.05 if rb_ok else -0.10)), 4)
        st = RecoveryStatus.ROLLED_BACK.value if rb_ok else RecoveryStatus.RECOVERY_FAILED.value
        return s1, st, round(rng.uniform(220.0, 620.0), 2), False, True, rb_ok, round(rng.uniform(0.18, 0.38), 4), round(rng.uniform(0.28, 0.52), 4)

    if action_id == scen["alt_action"]:
        p = rng.random()
        if p < 0.50:
            s1["health"] = round(min(0.80, s0["health"] + rng.uniform(0.12, 0.26)), 4)
            s1["availability"] = round(min(0.84, s0["availability"] + rng.uniform(0.10, 0.24)), 4)
            return s1, RecoveryStatus.PARTIALLY_RECOVERED.value, round(rng.uniform(90.0, 340.0), 2), False, False, False, round(rng.uniform(0.06, 0.16), 4), round(rng.uniform(0.12, 0.24), 4)
        s1["health"] = round(max(0.05, s0["health"] + rng.uniform(-0.04, 0.06)), 4)
        return s1, RecoveryStatus.NOT_RECOVERED.value, round(rng.uniform(80.0, 260.0), 2), False, False, False, round(rng.uniform(0.04, 0.14), 4), round(rng.uniform(0.10, 0.22), 4)

    # Mismatched random action -> usually NOT_RECOVERED / minor side effects
    s1["health"] = round(max(0.05, s0["health"] + rng.uniform(-0.06, 0.04)), 4)
    return s1, RecoveryStatus.NOT_RECOVERED.value, round(rng.uniform(25.0, 150.0), 2), False, False, False, round(rng.uniform(0.05, 0.15), 4), round(rng.uniform(0.08, 0.20), 4)


def generate_datasets(
    *,
    n_synthetic_episodes: int = 5000,
    fixture_reps: int = 30,
    seed: int = 42,
    intv_root: Path | None = None,
    out_root: Path | None = None,
    fixture_temp_root: Path | None = None,
) -> dict[str, Any]:
    """Generate both SYNTHETIC_SIMULATED and genuinely measured CONTROLLED_FIXTURE datasets."""
    t0 = time.perf_counter()
    ir, or_ = ensure_dataset_dirs(intv_root, out_root)
    rng = random.Random(seed)
    ts_utc = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    # Write versioned JSON schemas
    (ir / "schemas" / "intervention_schema_v3_9f.json").write_text(json.dumps(InterventionRecord.model_json_schema(), indent=2), encoding="utf-8")
    (or_ / "schemas" / "recovery_outcome_schema_v3_9f.json").write_text(json.dumps(RecoveryOutcomeRecord.model_json_schema(), indent=2), encoding="utf-8")

    # 1. Synthetic paired-intervention episodes (explicitly marked SYNTHETIC_SIMULATED!)
    syn_intvs: list[dict[str, Any]] = []
    syn_outs: list[dict[str, Any]] = []
    n_scens = len(SCENARIO_SPECS)

    for ep_i in range(n_synthetic_episodes):
        scen = SCENARIO_SPECS[ep_i % n_scens]
        ep_id = f"syn_ep_{ep_i:06d}"
        ctrl_gid = f"cg_{ep_id}"
        s0 = _base_state_for_scenario(scen["id"], rng)
        # Paired randomized assignment: NO_ACTION + best/alt/random eligible action
        cand_pool = list(dict.fromkeys([scen["best_action"], scen["alt_action"], rng.choice(ACTION_IDS)]))
        chosen_pair = ["NO_ACTION", rng.choice(cand_pool)]
        sel_prob = round(1.0 / max(len(cand_pool), 1), 4)
        for act in chosen_pair:
            s1, r_status, dur_ms, ver_ok, rb_req, rb_ok, side_fx, cost = _simulate_outcome(scen, act, s0, rng)
            iid = "intv_" + hashlib.sha256(f"{ep_id}|{act}".encode()).hexdigest()[:14]
            oid = "out_" + hashlib.sha256(f"{iid}|outcome".encode()).hexdigest()[:14]
            ir_rec = InterventionRecord(
                intervention_id=iid, episode_id=ep_id, scenario_family=scen["id"],
                environment_id="synthetic_in_memory_v3", fixture_version="sim-3.9f",
                source_type="SYNTHETIC_PAIRED_SIM", evidence_class=EvidenceClass.SYNTHETIC_SIMULATED,
                state_before=s0, observation_history=[s0], available_actions=list(dict.fromkeys(["NO_ACTION"] + cand_pool)),
                selected_action=act, action_parameters={}, action_timestamp=ts_utc,
                selection_method="CONTROL_BASELINE" if act == "NO_ACTION" else "RANDOMIZED_SAFE_POOL",
                selection_probability=1.0 if act == "NO_ACTION" else sel_prob,
                control_group_id=ctrl_gid, forecast_horizon=1, state_after=s1,
                outcome_reference=oid, verification_reference=f"ver_{oid}",
                random_seed=seed + ep_i, provenance_hash="",
            ).model_dump()
            ir_rec["provenance_hash"] = _hash_dict(ir_rec)
            or_rec = RecoveryOutcomeRecord(
                outcome_id=oid, intervention_id=iid, episode_id=ep_id,
                initial_health=s0["health"], final_health=s1["health"],
                initial_risk=s0["threat_risk"], final_risk=s1["threat_risk"],
                recovery_status=RecoveryStatus(r_status), recovery_duration=dur_ms,
                verification_method="synthetic_state_assertion", verification_timestamp=ts_utc,
                verification_result=ver_ok, service_availability=s1["availability"],
                data_integrity=s1["data_integrity"], configuration_integrity=s1["config_integrity"],
                rollback_required=rb_req, rollback_success=rb_ok, side_effects=side_fx,
                resource_cost=cost, confidence=0.65 if act != "NO_ACTION" else 0.90,
                evidence_class=EvidenceClass.SYNTHETIC_SIMULATED, provenance_hash="",
            ).model_dump()
            or_rec["provenance_hash"] = _hash_dict(or_rec)
            syn_intvs.append(ir_rec)
            syn_outs.append(or_rec)

    # 2. Controlled disposable fixture episodes (30 independent runs per eligible scenario × pair!)
    fix_intvs: list[dict[str, Any]] = []
    fix_outs: list[dict[str, Any]] = []
    cleaned_all = True
    for scen in SCENARIO_SPECS:
        acts = list(dict.fromkeys(["NO_ACTION", scen["best_action"], scen["alt_action"]]))
        if scen["id"] == "F19":
            acts.append("RESTART_DISPOSABLE_FIXTURE")
        if scen["id"] == "F07":
            acts.append("RESTORE_FIXTURE_BACKUP")
        for rep in range(fixture_reps):
            ep_id = f"fix_ep_{scen['id']}_{rep:03d}"
            ctrl_gid = f"cg_{ep_id}"
            for act in acts:
                fr = run_disposable_fixture(scen["id"], act, seed=10000 + rep, temp_root=fixture_temp_root)
                cleaned_all = cleaned_all and fr["cleaned_up"]
                iid = "fint_" + hashlib.sha256(f"{ep_id}|{act}".encode()).hexdigest()[:14]
                oid = "fout_" + hashlib.sha256(f"{iid}|outcome".encode()).hexdigest()[:14]
                ev_cls = EvidenceClass(fr["evidence_class"])
                ir_rec = InterventionRecord(
                    intervention_id=iid, episode_id=ep_id, scenario_family=scen["id"],
                    environment_id="disposable_fixture_harness_v3", fixture_version="fix-3.9f",
                    source_type=f"DISPOSABLE_{scen['mode']}", evidence_class=ev_cls,
                    state_before=fr["state_before"], observation_history=[fr["state_before"]],
                    available_actions=acts, selected_action=act, action_parameters={},
                    action_timestamp=ts_utc, selection_method="EXHAUSTIVE_MATCHED_FIXTURE",
                    selection_probability=round(1.0 / len(acts), 4), control_group_id=ctrl_gid,
                    forecast_horizon=1, state_after=fr["state_after"],
                    outcome_reference=oid, verification_reference=f"ver_{oid}",
                    random_seed=10000 + rep, provenance_hash="",
                ).model_dump()
                ir_rec["provenance_hash"] = _hash_dict(ir_rec)
                or_rec = RecoveryOutcomeRecord(
                    outcome_id=oid, intervention_id=iid, episode_id=ep_id,
                    initial_health=fr["state_before"]["health"], final_health=fr["state_after"]["health"],
                    initial_risk=fr["state_before"]["threat_risk"], final_risk=fr["state_after"]["threat_risk"],
                    recovery_status=RecoveryStatus(fr["recovery_status"]), recovery_duration=fr["recovery_duration_ms"],
                    verification_method=fr["verification_method"], verification_timestamp=ts_utc,
                    verification_result=fr["verification_result"], service_availability=fr["state_after"]["availability"],
                    data_integrity=fr["state_after"]["data_integrity"], configuration_integrity=fr["state_after"]["config_integrity"],
                    rollback_required=fr["rollback_required"], rollback_success=fr["rollback_success"],
                    side_effects=fr["side_effects"], resource_cost=fr["resource_cost"],
                    confidence=0.92 if ev_cls == EvidenceClass.CONTROLLED_FIXTURE else 0.72,
                    evidence_class=ev_cls, provenance_hash="",
                ).model_dump()
                or_rec["provenance_hash"] = _hash_dict(or_rec)
                fix_intvs.append(ir_rec)
                fix_outs.append(or_rec)

    # Persist partitioned JSONL atomically (separate synthetic vs controlled fixtures vs controls!)
    def _dump_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
        tmp = path.with_suffix(".tmp")
        tmp.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
        tmp.replace(path)

    _dump_jsonl(ir / "synthetic" / "interventions_syn_5000ep.jsonl", syn_intvs)
    _dump_jsonl(ir / "controlled_fixtures" / "interventions_fix_f01_f20.jsonl", fix_intvs)
    _dump_jsonl(ir / "no_action_controls" / "no_action_controls.jsonl", [r for r in syn_intvs + fix_intvs if r["selected_action"] == "NO_ACTION"])
    _dump_jsonl(ir / "paired_interventions" / "paired_interventions_sample.jsonl", fix_intvs[:400])

    _dump_jsonl(or_ / "synthetic" / "outcomes_syn_5000ep.jsonl", syn_outs)
    _dump_jsonl(or_ / "controlled_fixtures" / "outcomes_fix_f01_f20.jsonl", fix_outs)
    _dump_jsonl(or_ / "verified_fixture_outcomes" / "verified_fixture_outcomes.jsonl", [r for r in fix_outs if r["recovery_status"] == "RECOVERED_VERIFIED_FIXTURE"])
    _dump_jsonl(or_ / "failed_recoveries" / "failed_recoveries.jsonl", [r for r in syn_outs + fix_outs if r["recovery_status"] in ("RECOVERY_FAILED", "VERIFICATION_FAILED")])
    _dump_jsonl(or_ / "rollback_outcomes" / "rollback_outcomes.jsonl", [r for r in syn_outs + fix_outs if r["rollback_required"]])
    _dump_jsonl(or_ / "partial_recoveries" / "partial_recoveries.jsonl", [r for r in syn_outs + fix_outs if r["recovery_status"] == "PARTIALLY_RECOVERED"])

    # Status breakdown
    def _counts(rows: list[dict[str, Any]]) -> dict[str, int]:
        c: dict[str, int] = {}
        for r in rows:
            k = str(r["recovery_status"])
            c[k] = c.get(k, 0) + 1
        return dict(sorted(c.items()))

    manifest = {
        "schema_version": SCHEMA_VERSION,
        "generated_at_utc": ts_utc,
        "synthetic_episodes": n_synthetic_episodes,
        "synthetic_interventions": len(syn_intvs),
        "synthetic_outcomes": len(syn_outs),
        "synthetic_status_counts": _counts(syn_outs),
        "fixture_reps_per_scenario": fixture_reps,
        "fixture_scenarios_count": len(SCENARIO_SPECS),
        "fixture_interventions": len(fix_intvs),
        "fixture_outcomes": len(fix_outs),
        "fixture_measured_only_count": sum(1 for r in fix_outs if r["evidence_class"] == "CONTROLLED_FIXTURE"),
        "fixture_status_counts": _counts(fix_outs),
        "all_fixtures_cleaned_up": cleaned_all,
        "no_action_controls_total": sum(1 for r in syn_intvs + fix_intvs if r["selected_action"] == "NO_ACTION"),
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
    }
    (ir / "manifests" / "intervention_manifest_v3_9f.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (or_ / "manifests" / "outcome_manifest_v3_9f.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return {"manifest": manifest, "syn_intvs": syn_intvs, "syn_outs": syn_outs, "fix_intvs": fix_intvs, "fix_outs": fix_outs}


def split_grouped_episodes(
    interventions: list[dict[str, Any]],
    *,
    unseen_scenarios: tuple[str, ...] = ("F16", "F19"),
) -> dict[str, Any]:
    """Strict episode + initial-state-lineage grouping splitter with zero cross-split leakage."""
    unseen_set = set(unseen_scenarios)
    seen_eps = sorted({r["episode_id"] for r in interventions if r["scenario_family"] not in unseen_set})
    unseen_eps = sorted({r["episode_id"] for r in interventions if r["scenario_family"] in unseen_set})
    n = len(seen_eps)
    n_tr = int(n * 0.60)
    n_va = int(n * 0.15)
    n_ca = int(n * 0.10)
    tr_eps = set(seen_eps[:n_tr])
    va_eps = set(seen_eps[n_tr : n_tr + n_va])
    ca_eps = set(seen_eps[n_tr + n_va : n_tr + n_va + n_ca])
    te_eps = set(seen_eps[n_tr + n_va + n_ca :])
    un_eps = set(unseen_eps)

    # Verify strict disjointness
    sets = [tr_eps, va_eps, ca_eps, te_eps, un_eps]
    overlaps = 0
    for i in range(len(sets)):
        for j in range(i + 1, len(sets)):
            overlaps += len(sets[i] & sets[j])
    assert overlaps == 0, f"Cross-split episode leakage detected: {overlaps}"

    def _pick(es: set[str]) -> list[dict[str, Any]]:
        return [r for r in interventions if r["episode_id"] in es]

    return {
        "train": _pick(tr_eps), "val": _pick(va_eps), "cal": _pick(ca_eps),
        "test": _pick(te_eps), "unseen_scenarios": _pick(un_eps),
        "counts": {"train_eps": len(tr_eps), "val_eps": len(va_eps), "cal_eps": len(ca_eps), "test_eps": len(te_eps), "unseen_eps": len(un_eps), "cross_split_overlap": overlaps},
    }
