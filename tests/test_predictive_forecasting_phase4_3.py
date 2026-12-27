"""TRINETRA Phase 4.3: Scientific Causality, Pre-Onset Forecasting & Research API Test Suite."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import torch
from fastapi.testclient import TestClient

import api.main as api_main
from shield_rca.forecasting_research.baselines import (
    CausalPredictorSuite,
    build_causal_feature_views,
    extract_wm_causal_signals,
)
from shield_rca.forecasting_research.datasets import (
    PROHIBITED_ID_COLUMNS,
    CausalObservationSeries,
    _normalize_2018_timestamps,
    to_posix_seconds,
)
from shield_rca.forecasting_research.event_registry import (
    build_attack_event_registry,
    build_pre_onset_targets,
)
from shield_rca.forecasting_research.validation import (
    build_forecast_warning_evidence_card,
    paired_block_bootstrap_auc,
    run_negative_controls,
)
from shield_rca.forecasting_research.warning_eval import (
    FrozenWarningPolicy,
    calibrate_warning_policy,
    evaluate_warning_policy,
    safe_binary_metrics,
)
from shield_rca.world_model.checkpoint import load_world_model_checkpoint

FROZEN_HASHES = {
    "artifacts/world_model/best_model.pt": "78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4",
    "artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/candidate_model.pt": "77ecac277112416efbd44c810540644ab81e00e556de1b57eff5bc0897296592",
    "artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/state_scaler.joblib": "91c97144e87e14522bcc74b832440a504a74d73dd96dd465703d35ba03bd361e",
}


def test_to_posix_seconds_avoids_pandas3_us_scaling_bug() -> None:
    s = pd.Series(["2011/08/10 09:46:59.000000", "2011/08/10 11:04:30.500000"])
    sec = to_posix_seconds(s)
    diff = float(sec[1] - sec[0])
    # Exact 1h 17m 31.5s = 4651.5 seconds (must NOT be 4.6515s)
    assert abs(diff - 4651.5) < 1e-4


def test_2018_timestamp_repair_availability_and_id_column_guard() -> None:
    raw_ts = pd.Series([
        "Timestamp",
        "10/01/1970 00:00:05",
        "02/03/2018 08:47:38",
        "02/03/2018 02:08:33",  # Afternoon 14:08:33 (12h clock)
    ])
    dur_us = np.array([0.0, 100.0, -5000.0, 2_500_000.0])  # negative duration must clamp >= 0
    t_avail, valid_mask, stats = _normalize_2018_timestamps(raw_ts, dur_us)

    assert stats["embedded_headers"] == 1
    assert stats["corrupt_1970"] == 1
    assert list(valid_mask) == [False, False, True, True]
    # Afternoon 14:08:33 + 2.5s MUST be strictly later than morning 08:47:38 + 0s
    delta = float(t_avail[3] - t_avail[2])
    expected = (14 * 3600 + 8 * 60 + 35.5) - (8 * 3600 + 47 * 60 + 38.0)
    assert abs(delta - expected) < 1e-4
    assert {"Flow ID", "Src IP", "Src Port", "Dst IP", "SrcAddr", "DstAddr"}.issubset(PROHIBITED_ID_COLUMNS)


def test_onset_registry_pre_vs_post_separation_and_censoring() -> None:
    n = 30
    ts = np.arange(n, dtype=np.float64) * 30.0
    lbl = np.zeros(n, dtype=np.int64)
    # Episode 1 spans idx [10..13], Episode 2 spans idx [24..25]
    lbl[10:14] = 1
    lbl[24:26] = 1
    cats = ["Benign"] * n
    for i in range(10, 14):
        cats[i] = "Bot"
    for i in range(24, 26):
        cats[i] = "Infilteration"

    ser = CausalObservationSeries(
        dataset="SYN_UNIT",
        session_id="sess1",
        split_role="TEST",
        time_unit="seconds",
        obs_timestamps=ts,
        raw_states=np.zeros((n, 16), dtype=np.float32),
        bin_labels=lbl,
        attack_fraction=lbl.astype(np.float32),
        dominant_category=cats,
        flow_counts=np.ones(n, dtype=np.int32) * 10,
    )
    events = build_attack_event_registry(ser, merge_gap=90.0)
    assert len(events) == 2
    assert events[0].onset_obs_idx == 10 and events[0].attack_stage == "COMMAND_AND_CONTROL"
    assert events[0].preceding_clean_obs == 10
    assert events[1].onset_obs_idx == 24 and events[1].attack_stage == "INFILTRATION"
    assert events[1].preceding_clean_obs == 10  # indices 14..23 cleanly separate episodes

    tmat = build_pre_onset_targets(ser, events, horizons=[60.0])  # H = 2 bins ahead
    elig = tmat.pre_onset_eligible[60.0]
    y_fut = tmat.y_future[60.0]

    # Active episode bins MUST be excluded from pre-onset eligibility
    assert not np.any(elig[10:14])
    assert not np.any(elig[24:26])
    # Tail right-censored bins (idx 28, 29 where remaining < 60s) excluded
    assert not elig[28] and not elig[29]
    # Positives strictly at idx 8 (leads by 60s), 9 (leads by 30s) and idx 22, 23
    assert set(np.flatnonzero(y_fut == 1).tolist()) == {8, 9, 22, 23}


def test_causal_wm_extraction_zero_future_state_leakage() -> None:
    prod_model, _, _ = load_world_model_checkpoint("artifacts/world_model", device="cpu")
    rng = np.random.RandomState(7)
    z_a = rng.randn(25, 280).astype(np.float32)
    z_b = z_a.copy()
    # Mutate all future states AFTER cutoff idx 14 massively
    z_b[15:] += 50.0
    ts = np.arange(25, dtype=np.float64) * 10.0

    sig_a = extract_wm_causal_signals(z_a, ts, prod_model, prod_model, horizons=(1, 3, 5), seq_len=5)
    sig_b = extract_wm_causal_signals(z_b, ts, prod_model, prod_model, horizons=(1, 3, 5), seq_len=5)

    # Every signal up through cutoff idx 14 MUST remain bit-identical despite massive t>=15 change
    assert np.allclose(sig_a.past_res_prod[:15], sig_b.past_res_prod[:15], atol=1e-6)
    assert np.allclose(sig_a.fwd_drift_prod[1][:15], sig_b.fwd_drift_prod[1][:15], atol=1e-6)
    assert np.allclose(sig_a.fwd_drift_cand[5][:15], sig_b.fwd_drift_cand[5][:15], atol=1e-6)


def test_warning_matching_cooldown_lead_time_and_single_class_na() -> None:
    ts = np.arange(20, dtype=np.float64) * 30.0
    sids = np.array(["s1"] * 20, dtype=object)
    scores = np.zeros(20, dtype=np.float64)
    # Consecutive high scores BEFORE onset at idx 12 (t=360s): indices 9 (t=270), 10 (t=300)
    scores[8] = 0.9
    scores[9] = 0.9
    scores[10] = 0.9
    elig = np.ones(20, dtype=bool)
    elig[12:15] = False  # active event
    y_fut = np.zeros(20, dtype=np.int64)
    y_fut[8:12] = 1

    ev = build_attack_event_registry(
        CausalObservationSeries(
            dataset="UNIT", session_id="s1", split_role="TEST", time_unit="seconds",
            obs_timestamps=ts, raw_states=np.zeros((20, 4), dtype=np.float32),
            bin_labels=np.where(np.isin(np.arange(20), [12, 13, 14]), 1, 0),
            attack_fraction=np.zeros(20, dtype=np.float32),
            dominant_category=["Benign"] * 12 + ["Bot"] * 3 + ["Benign"] * 5,
            flow_counts=np.ones(20, dtype=np.int32),
        )
    )

    pol = FrozenWarningPolicy(model_name="M", threshold=0.5, persistence_k=2, cooldown_span=120.0, expiry_span=180.0)
    res = evaluate_warning_policy(pol, "UNIT", "H=180s", ts, sids, scores, y_fut, elig, ev, "seconds")
    # Persistence=2 fires at idx 9 (t=270s); cooldown=120s suppresses idx 10; onset is t=360s -> lead=+90.0s
    assert res.n_events_warned_pre_onset == 1
    assert res.event_pre_onset_recall == pytest.approx(1.0)
    assert res.median_lead_time == pytest.approx(90.0)
    assert res.false_warnings_total == 0

    # Single-class metric handling must return None rather than fabricating 0.0
    single_m, notes = safe_binary_metrics(np.zeros(10, dtype=np.int64), np.linspace(0, 1, 10), 0.5)
    assert single_m["roc_auc"] is None
    assert single_m["pr_auc"] is None
    assert len(notes) >= 1

    # Val-only threshold calibration on flat zeros adds safe tie jitter
    val_pol = calibrate_warning_policy("M", np.zeros(20), np.zeros(20, dtype=int), np.ones(20, dtype=bool), "seconds", 60.0)
    assert val_pol.threshold > 0.0


def test_negative_controls_bootstrap_evidence_card_and_baselines() -> None:
    rng = np.random.RandomState(99)
    n = 200
    y = np.zeros(n, dtype=np.int64)
    y[50:65] = 1
    y[130:145] = 1
    # Synthetic score separating Signal vs chance cleanly
    sc = np.where(y == 1, 0.8 + rng.randn(n) * 0.1, 0.2 + rng.randn(n) * 0.1)

    ctrls = run_negative_controls("UNIT", "H", y, sc, n_iterations=100, seed=42)
    lbl_ctrl = next(r for r in ctrls if r["control_type"] == "Label_Permutation_100x")
    assert abs(lbl_ctrl["null_mean_roc_auc"] - 0.50) < 0.06

    bt = paired_block_bootstrap_auc(y, np.full(n, 0.5) + rng.randn(n) * 0.05, sc, block_length=5, n_boot=100, seed=42)
    assert bt["valid"] is True
    assert bt["observed_roc_diff"] > 0.2

    cj, cm = build_forecast_warning_evidence_card(
        "CARD-UNIT", "UNIT", "s1", 10, 300.0, "seconds", 0.82, 0.55,
        delta_vec_280d=rng.randn(280).astype(np.float32), next_event=None, outcome_status="PRE_ONSET_HIT"
    )
    assert "EXPERIMENTAL / RESEARCH ONLY" in cj["status_badge"]
    assert "NOT SHAP" in cj["attribution_method"]
    assert all(d["evidence_category"] == "STATE_DELTA_ATTRIBUTION" for d in cj["top_state_delta_drivers"])
    assert "STATE_DELTA_ATTRIBUTION" in cm


def test_frozen_checkpoints_and_safe_mode_invariant() -> None:
    assert os.getenv("SAFE_MODE", "true").lower() == "true"
    for rel, exp in FROZEN_HASHES.items():
        actual = hashlib.sha256(Path(rel).read_bytes()).hexdigest()
        assert actual == exp


def test_phase4_3_read_only_research_api_endpoints() -> None:
    client = TestClient(api_main.app)
    for ep in (
        "/api/v1/research/predictive-validation",
        "/api/v1/research/events",
        "/api/v1/research/baselines",
        "/api/v1/research/warnings",
        "/api/v1/research/ablations",
        "/api/v1/research/negative-controls",
        "/api/v1/research/claims",
    ):
        resp = client.get(ep)
        assert resp.status_code == 200, f"Endpoint failed: {ep}"
        assert isinstance(resp.json(), dict)

    d = client.get("/api/v1/research/predictive-validation").json()
    assert d["governance_banner"]["safe_mode"] is True
    assert "EXPERIMENTAL" in d["governance_banner"]["status_badge"]
