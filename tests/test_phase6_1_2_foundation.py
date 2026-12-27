"""Isolated unit and contract tests for TRINETRA Phase 6.1.2 preprocessing & Candidate D."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from shield_rca.forecasting_research.memmap_streaming import (
    COLLECTOR_CIC2017_FLOW_INDEX,
    MemmapStateStore,
    ResearchFeaturePreprocessorV2,
    symlog_transform,
)
from shield_rca.forecasting_research.resource_preflight import (
    ResourceMonitor,
    ResourceThresholds,
    check_resource_preflight,
    estimate_preprocessing_storage_gb,
)
from shield_rca.forecasting_research.sequence_partitions import (
    CausalSequenceIndexDataset,
    MultiProtocolPartitioner,
    SequenceSpec,
    audit_split_leakage,
    build_split_anchors,
)
from shield_rca.network_state.state_schema import STATE_FEATURE_DIM
from shield_rca.world_model.candidate_d import MultiScaleGroupGatedTCN


def test_resource_preflight_and_storage_estimate(tmp_path: Path) -> None:
    est = estimate_preprocessing_storage_gb()
    assert est["recommended_compact_peak_d_gb"] < est["avoided_dense_t8_window_duplication_gb"]

    report = check_resource_preflight(
        ResourceThresholds(min_c_free_gb=99999.0, min_ram_avail_gb=99999.0),
        cache_root=tmp_path,
    )
    assert report["large_scale_allowed"] is False
    assert report["status"] == "BLOCKED_FOR_FULL_39M_MATERIALIZATION"
    assert len(report["blocked_reasons"]) >= 2

    mon = ResourceMonitor(ResourceThresholds(min_c_free_gb=99999.0), enforce_c_drive=True)
    ok, reason = mon.check_safe(full_corpus_mode=True)
    assert ok is False and "C:" in reason


def test_symlog_and_train_only_masked_welford_preprocessor(tmp_path: Path) -> None:
    raw = np.array([[-1e6, 0.0, 1e6, 5.0], [10.0, np.nan, np.inf, 5.0]], dtype=np.float32)
    sym = symlog_transform(raw)
    assert np.all(np.isfinite(sym))
    assert sym[0, 0] < 0.0 and sym[0, 1] == 0.0 and sym[0, 2] > 0.0

    pre = ResearchFeaturePreprocessorV2(feature_dim=4, use_symlog=True)
    x_tr = np.array([[10.0, 2.0, 100.0, 7.0], [20.0, 4.0, 999.0, 7.0], [30.0, 6.0, 300.0, 7.0]], dtype=np.float32)
    # Mask marks col 2 row 1 as missing (must NOT corrupt mean/std!) and col 3 is constant (7.0)
    m_tr = np.array([[1, 1, 1, 1], [1, 1, 0, 1], [1, 1, 1, 1]], dtype=np.float32)
    pre.partial_fit(x_tr[:2], m_tr[:2]).partial_fit(x_tr[2:], m_tr[2:])
    assert pre.constant_mask_[3]
    assert pre.scale_[3] == pytest.approx(1.0)

    p_json = tmp_path / "pre_v2.json"
    pre.save(p_json)
    loaded = ResearchFeaturePreprocessorV2.load(p_json)
    z = loaded.transform(x_tr, m_tr)
    assert np.all(np.isfinite(z))
    assert z[1, 2] == 0.0  # Missing masked entries stay 0.0


def test_memmap_store_resume_and_domain_boundary(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        MemmapStateStore(tmp_path / "bad_ctu", domain="CTU13_NETFLOW", state_dim=STATE_FEATURE_DIM, capacity_rows=20)

    store_dir = tmp_path / "mm_a"
    st = MemmapStateStore(store_dir, domain="DomainA_280D", state_dim=8, capacity_rows=50)
    arr = np.ones((12, 8), dtype=np.float32)
    msk = np.ones((12, 8), dtype=np.float32)
    lbl = np.zeros(12, dtype=np.int64)
    ts = np.arange(12, dtype=np.float64)
    st.append_session(
        session_id="S1",
        dataset="CIC-IDS2017",
        collector_id=COLLECTOR_CIC2017_FLOW_INDEX,
        time_unit="window_step",
        dt_bin_sec=0.0,
        states=arr,
        masks=msk,
        labels=lbl,
        timestamps=ts,
        categories=["BENIGN"] * 12,
    )
    assert st.row_cursor == 12

    # Simulated recovery after interruption skips completed S1 cleanly
    resumed = MemmapStateStore(store_dir, domain="DomainA_280D", state_dim=8, capacity_rows=50)
    dup = resumed.append_session(
        session_id="S1",
        dataset="CIC-IDS2017",
        collector_id=COLLECTOR_CIC2017_FLOW_INDEX,
        time_unit="window_step",
        dt_bin_sec=0.0,
        states=arr,
        masks=msk,
        labels=lbl,
        timestamps=ts,
        categories=["BENIGN"] * 12,
    )
    assert dup is None and resumed.row_cursor == 12


def test_sequence_partitions_zero_leakage_and_hazard_masking() -> None:
    spec = SequenceSpec(context_len=8, horizons=(1, 3, 5))
    assert spec.boundary_buffer == 12
    tr_anc = build_split_anchors(0, 70, spec)
    val_anc = build_split_anchors(70, 85, spec)
    test_anc = build_split_anchors(85, 100, spec)

    rng = np.random.default_rng(7)
    z = rng.normal(size=(100, 16)).astype(np.float32)
    audit = audit_split_leakage(z_states=z, train_anchors=tr_anc, eval_anchors=val_anc, seq_len=8, max_horizon=5)
    assert audit["boundary_isolated"] is True
    assert audit["index_boundary_collisions"] == 0
    assert len(test_anc) >= 1

    # Timestamp-less window_step datasets MUST zero out hazard_valid
    ds = CausalSequenceIndexDataset(
        z_states=z,
        masks=np.ones_like(z),
        provenance=np.zeros((100, 4), dtype=np.float32),
        labels=np.zeros(100, dtype=np.int64),
        anchors=tr_anc,
        delta_t_sec=0.0,
        time_unit="window_step",
        hazard_targets=np.ones(100, dtype=np.float32),
        hazard_eligible=np.ones(100, dtype=bool),
        spec=spec,
    )
    sample = ds[0]
    assert sample["x_seq"].shape == (8, 16)
    assert sample["y_future"].shape == (3, 16)
    assert float(sample["hazard_valid"].item()) == 0.0


def test_candidate_d_contract_causality_and_budget() -> None:
    m_a = MultiScaleGroupGatedTCN(state_dim=STATE_FEATURE_DIM, horizons=(1, 3, 5))
    m_b = MultiScaleGroupGatedTCN(state_dim=65, horizons=(1, 3, 5))
    assert m_a.count_parameters() <= 500_000
    assert m_b.count_parameters() <= 500_000
    assert "mu_future" in m_a.tensor_contract("DomainA")["outputs"]

    x = torch.randn(3, 8, STATE_FEATURE_DIM)
    out = m_a.forward_multitask(x)
    assert out["mu_future"].shape == (3, 3, STATE_FEATURE_DIM)
    assert out["log_sigma"].shape == (3, 3, STATE_FEATURE_DIM)
    assert out["hazard_logit"].shape == (3, 1)

    # Single-horizon WorldModel interface check
    s_hat, delta = m_a(x, torch.tensor([1, 3, 5]), torch.tensor([30.0, 90.0, 150.0]), return_delta=True)
    assert s_hat.shape == (3, STATE_FEATURE_DIM) and delta.shape == (3, STATE_FEATURE_DIM)

    # Causality invariant: altering t=6..7 must NOT change step t=0..5 TCN representations
    x_fut = x.clone()
    x_fut[:, 6:, :] += 100.0
    m = torch.ones_like(x)
    p = torch.zeros(3, 4)
    m_a.eval()
    with torch.no_grad():
        h1 = m_a._encode_steps(x, m, m_a.prov_proj(p))
        h2 = m_a._encode_steps(x_fut, m, m_a.prov_proj(p))
        for blk in m_a.tcn_blocks:
            h1 = blk(h1)
            h2 = blk(h2)
        assert float(torch.max(torch.abs(h1[:, :6, :] - h2[:, :6, :])).item()) < 1e-6
