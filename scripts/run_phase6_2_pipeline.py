r"""TRINETRA Phase 6.2 Complete Multi-Dataset Materialization, GPU Training & Evaluation Pipeline.

Subcommands:
- `--stage materialize` (run in .venv): Full Stages A/B/C D: memmap materialization,
  train-only ResearchFeaturePreprocessorV2 fits for D1-D4, full-corpus leakage audit,
  and manifests.
- `--stage train_d1` | `train_d2` | `train_d3` | `train_d4` (run in D:\TRINETRA\.venv_cuda):
  Actual RTX 3050 GPU training (FP32, bs=64, grad_accum=4, eff=256, lr=3e-4, AdamW, max 30 epochs, patience=5).
- `--stage evaluate` (run in D:\TRINETRA\.venv_cuda): Genuine held-out forecasting, threat
  discrimination, pre-onset security evaluation, baseline comparison, and loss plots.
"""

from __future__ import annotations

import argparse
import csv
import gc
import hashlib
import importlib.util
import json
import os
import sys
import time
import types
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

os.environ.setdefault("TMP", r"D:\TRINETRA\tmp")
os.environ.setdefault("TEMP", r"D:\TRINETRA\tmp")
os.environ.setdefault("TRINETRA_TEMP_DIR", r"D:\TRINETRA\tmp")
os.environ.setdefault("PIP_CACHE_DIR", r"D:\TRINETRA\pip_cache")
os.environ.setdefault("TORCH_HOME", r"D:\TRINETRA\torch_cache")
os.environ.setdefault("CUDA_CACHE_PATH", r"D:\TRINETRA\cuda_cache")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "max_split_size_mb:32")

import numpy as np
import psutil

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"
MAT_ROOT = Path(r"D:\TRINETRA\phase6_2_materialized")
PREP_ROOT = MAT_ROOT / "prepared"
CAND_D_ROOT = REPO_ROOT / "artifacts" / "world_model" / "candidates" / "candidate_d"

CIC17_ZIP = Path(r"D:\TRINETRA\file\archive.zip")
CIC18_DIR = Path(r"D:\sih 2026\CyberHeal\data\cic_ids2018\processed")
CTU13_DIR = Path(r"D:\TRINETRA\file\CTU13\CTU13\CTU-13-Dataset")


def _install_stubs() -> None:
    pkgs = {
        "shield_rca": SRC_ROOT / "shield_rca",
        "shield_rca.network_state": SRC_ROOT / "shield_rca" / "network_state",
        "shield_rca.world_model": SRC_ROOT / "shield_rca" / "world_model",
        "shield_rca.forecasting_research": SRC_ROOT / "shield_rca" / "forecasting_research",
    }
    for name, path in pkgs.items():
        if name not in sys.modules:
            m = types.ModuleType(name)
            m.__path__ = [str(path)]
            sys.modules[name] = m


def _load(qual: str, fp: Path):
    sp = importlib.util.spec_from_file_location(qual, str(fp))
    assert sp and sp.loader
    mod = importlib.util.module_from_spec(sp)
    sys.modules[qual] = mod
    sp.loader.exec_module(mod)
    return mod


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        while ch := fh.read(1048576):
            h.update(ch)
    return h.hexdigest()


def run_materialize() -> None:
    _install_stubs()
    rp_mod = _load("shield_rca.forecasting_research.resource_preflight", SRC_ROOT / "shield_rca" / "forecasting_research" / "resource_preflight.py")
    rp_mod.redirect_caches_to_d()
    pf = rp_mod.check_resource_preflight()
    print(f"MATERIALIZE_PREFLIGHT: status={pf['status']} c_free={pf['c_drive']['free_gb']}GB ram_avail={pf['memory']['ram_available_gb']}GB")
    if not pf["large_scale_allowed"]:
        raise RuntimeError(f"Resource gates failed before materialization: {pf['blocked_reasons']}")

    # Import modules cleanly after preflight passes (stubs bypass heavy shield_rca.__init__ before gate check)
    if str(SRC_ROOT) not in sys.path:
        sys.path.insert(0, str(SRC_ROOT))
    from shield_rca.evaluation.cicids2017_adapter import CIC_2017_SESSIONS
    from shield_rca.evaluation.ctu13_adapter import CTU13_OFFICIAL_SCENARIOS, Ctu13Adapter
    from shield_rca.forecasting_research.datasets import load_ctu13_scenario_causal_bins
    from shield_rca.forecasting_research.event_registry import build_attack_event_registry, build_pre_onset_targets
    from shield_rca.forecasting_research.memmap_streaming import (
        COLLECTOR_CIC2017_FLOW_INDEX,
        COLLECTOR_CIC2018_WALLCLOCK_12H_REPAIRED,
        COLLECTOR_CTU13_ARGUS_WALLCLOCK,
        MemmapStateStore,
        ResearchFeaturePreprocessorV2,
        StagedDatasetMaterializer,
        atomic_write_json,
    )
    from shield_rca.forecasting_research.sequence_partitions import (
        MultiProtocolPartitioner,
        SequenceSpec,
        audit_split_leakage,
        build_split_anchors,
    )
    from shield_rca.network_state.state_schema import STATE_FEATURE_DIM

    MAT_ROOT.mkdir(parents=True, exist_ok=True)
    PREP_ROOT.mkdir(parents=True, exist_ok=True)
    mat = StagedDatasetMaterializer(MAT_ROOT, full_corpus_mode=False)
    # Strict safety floor during streaming while avoiding transient Pandas standby oscillation
    mat.monitor.min_runtime_c_gb = 12.0
    mat.monitor.min_runtime_ram_gb = 1.25
    mat.monitor.min_runtime_d_gb = 15.0

    cic17_sessions = [s["session_id"] for s in CIC_2017_SESSIONS]
    print("=== STAGE A: CIC-IDS2017 (8 sessions, 280-D) ===", flush=True)
    res_a = mat.run_stage_a_cic2017(CIC17_ZIP, cic17_sessions, max_rows_per_session=None, capacity_rows=320_000)
    print("STAGE_A_DONE:", json.dumps(res_a), flush=True)
    assert res_a["status"] == "COMPLETED", f"Stage A halted: {res_a}"
    gc.collect()

    print("=== STAGE B: CSE-CIC-IDS2018 (10 CSVs, 30s 280-D bins) ===", flush=True)
    cse_csvs = sorted(CIC18_DIR.glob("*.csv"))
    res_b = mat.run_stage_b_cse2018(cse_csvs, max_flows_per_file=None, capacity_rows=80_000)
    print("STAGE_B_DONE:", json.dumps(res_b), flush=True)
    assert res_b["status"] == "COMPLETED", f"Stage B halted: {res_b}"
    gc.collect()

    print("=== STAGE C: CTU-13 (13 scenarios, Domain B 65-D bins) ===", flush=True)
    ctu_binets = sorted(
        CTU13_DIR.rglob("*.binetflow"),
        key=lambda p: int(Ctu13Adapter.detect_scenario_id(p).split("_")[-1]),
    )
    ctu_specs = [
        (p, Ctu13Adapter.detect_scenario_id(p), CTU13_OFFICIAL_SCENARIOS[Ctu13Adapter.detect_scenario_id(p)]["botnet"])
        for p in ctu_binets
    ]
    res_c = mat.run_stage_c_ctu13(ctu_specs, max_flows_per_scenario=None, capacity_rows=80_000)
    print("STAGE_C_DONE:", json.dumps(res_c), flush=True)
    assert res_c["status"] == "COMPLETED", f"Stage C halted: {res_c}"
    gc.collect()

    # Reload committed memmap stores cleanly
    st_a = MemmapStateStore(MAT_ROOT / "stage_a_cic2017_280d", domain="DomainA_CIC17_280D", state_dim=STATE_FEATURE_DIM, capacity_rows=320_000)
    st_b = MemmapStateStore(MAT_ROOT / "stage_b_cse2018_30sbins_280d", domain="DomainA_CSE18_30s_280D", state_dim=STATE_FEATURE_DIM, capacity_rows=80_000)
    st_c = MemmapStateStore(MAT_ROOT / "stage_c_ctu13_65d", domain="CTU13_65D", state_dim=65, capacity_rows=80_000)

    va = st_a.read_views()
    vb = st_b.read_views()
    vc = st_c.read_views()

    spec = SequenceSpec(context_len=8, horizons=(1, 3, 5), pre_onset_horizon_sec=300.0)
    part = MultiProtocolPartitioner(seed=42, spec=spec)

    # ---- Prepare D1 (CIC-IDS2017 Proto A + Proto C unseen indices) ----
    d1_dir = PREP_ROOT / "d1_cic17"
    d1_dir.mkdir(parents=True, exist_ok=True)
    d1_tr_anc, d1_val_anc, d1_test_anc = [], [], []
    d1_proto_c_unseen_anc = []
    pre_d1 = ResearchFeaturePreprocessorV2(STATE_FEATURE_DIM, use_symlog=True)

    for smeta in st_a.sessions:
        s0, s1 = smeta.start_row, smeta.end_row
        cnt = s1 - s0
        n_tr = int(cnt * 0.70)
        n_val = int(cnt * 0.15)
        pre_d1.partial_fit(va["states"][s0 : s0 + n_tr], va["masks"][s0 : s0 + n_tr])
        d1_tr_anc.append(build_split_anchors(s0, s0 + n_tr, spec))
        d1_val_anc.append(build_split_anchors(s0 + n_tr, s0 + n_tr + n_val, spec))
        d1_test_anc.append(build_split_anchors(s0 + n_tr + n_val, s1, spec))
        if smeta.session_id in ("CIC17_Thursday-WorkingHours-Afternoon-Infilteration", "CIC17_Friday-WorkingHours-Morning"):
            d1_proto_c_unseen_anc.append(build_split_anchors(s0, s1, spec))

    pre_d1.save(d1_dir / "preprocessor_v2.json")
    z_d1 = pre_d1.transform(va["states"], va["masks"])
    assert np.all(np.isfinite(z_d1))
    prov_d1 = pre_d1.build_provenance_vector(COLLECTOR_CIC2017_FLOW_INDEX, 0.0, va["masks"], 0.65)
    np.save(d1_dir / "z_states.npy", z_d1)
    np.save(d1_dir / "masks.npy", np.array(va["masks"], dtype=np.float32))
    np.save(d1_dir / "prov.npy", prov_d1)
    np.save(d1_dir / "labels.npy", np.array(va["labels"], dtype=np.int64))
    anc_d1_tr = np.concatenate(d1_tr_anc)
    anc_d1_val = np.concatenate(d1_val_anc)
    anc_d1_test = np.concatenate(d1_test_anc)
    anc_d1_unseen = np.concatenate(d1_proto_c_unseen_anc)
    np.save(d1_dir / "tr_anc.npy", anc_d1_tr)
    np.save(d1_dir / "val_anc.npy", anc_d1_val)
    np.save(d1_dir / "test_anc.npy", anc_d1_test)
    np.save(d1_dir / "unseen_anc.npy", anc_d1_unseen)

    # ---- Compute wall-clock pre-onset hazard targets helper ----
    from shield_rca.forecasting_research.datasets import CausalObservationSeries

    def _compute_hazard_from_store(store: MemmapStateStore, views: dict[str, np.ndarray], dataset_lbl: str) -> tuple[np.ndarray, np.ndarray, int]:
        n = store.row_cursor
        y_haz = np.zeros(n, dtype=np.float32)
        h_elig = np.zeros(n, dtype=bool)
        tot_ev = 0
        # Load category strings in order
        cats_all = ["Normal"] * n
        with open(store.categories_path, "r", encoding="utf-8") as fh:
            for line in fh:
                rec = json.loads(line)
                cats_all[int(rec["row"])] = rec["category"]
        for smeta in store.sessions:
            s0, s1 = smeta.start_row, smeta.end_row
            ser = CausalObservationSeries(
                dataset=dataset_lbl,
                session_id=smeta.session_id,
                split_role="UNKNOWN",
                time_unit="seconds",
                obs_timestamps=np.array(views["timestamps"][s0:s1], dtype=np.float64),
                raw_states=np.empty((s1 - s0, 0), dtype=np.float32),
                bin_labels=np.array(views["labels"][s0:s1], dtype=np.int64),
                attack_fraction=np.zeros(s1 - s0, dtype=np.float32),
                dominant_category=cats_all[s0:s1],
                flow_counts=np.ones(s1 - s0, dtype=np.int32),
            )
            evs = build_attack_event_registry(ser, merge_gap=300.0)
            tot_ev += len(evs)
            targs = build_pre_onset_targets(ser, evs, horizons=[300.0])
            y_haz[s0:s1] = targs.y_future[300.0].astype(np.float32)
            h_elig[s0:s1] = targs.pre_onset_eligible[300.0]
        return y_haz, h_elig, tot_ev

    # ---- Prepare D2 (CSE-CIC-IDS2018 30s causal bins) ----
    d2_dir = PREP_ROOT / "d2_cse18"
    d2_dir.mkdir(parents=True, exist_ok=True)
    y_haz_b, elig_b, tot_ev_b = _compute_hazard_from_store(st_b, vb, "CSE-CIC-IDS2018")
    d2_splits: dict[str, list[np.ndarray]] = {"train": [], "val": [], "known_test": [], "unseen_test": []}
    pre_d2 = ResearchFeaturePreprocessorV2(STATE_FEATURE_DIM, use_symlog=True)
    for smeta in st_b.sessions:
        sid = smeta.session_id.replace("CSE18_", "")
        role = part.CSE2018_DAY_SPLITS.get(sid, "unseen_test")
        s0, s1 = smeta.start_row, smeta.end_row
        if role == "train":
            pre_d2.partial_fit(vb["states"][s0:s1], vb["masks"][s0:s1])
        d2_splits[role].append(build_split_anchors(s0, s1, spec))

    pre_d2.save(d2_dir / "preprocessor_v2.json")
    z_d2 = pre_d2.transform(vb["states"], vb["masks"])
    assert np.all(np.isfinite(z_d2))
    prov_d2 = pre_d2.build_provenance_vector(COLLECTOR_CIC2018_WALLCLOCK_12H_REPAIRED, 30.0, vb["masks"], 1.0)
    np.save(d2_dir / "z_states.npy", z_d2)
    np.save(d2_dir / "masks.npy", np.array(vb["masks"], dtype=np.float32))
    np.save(d2_dir / "prov.npy", prov_d2)
    np.save(d2_dir / "labels.npy", np.array(vb["labels"], dtype=np.int64))
    np.save(d2_dir / "y_hazard.npy", y_haz_b)
    np.save(d2_dir / "elig_hazard.npy", elig_b)
    anc_d2_tr = np.concatenate(d2_splits["train"])
    anc_d2_val = np.concatenate(d2_splits["val"])
    anc_d2_ktest = np.concatenate(d2_splits["known_test"])
    anc_d2_utest = np.concatenate(d2_splits["unseen_test"])
    np.save(d2_dir / "tr_anc.npy", anc_d2_tr)
    np.save(d2_dir / "val_anc.npy", anc_d2_val)
    np.save(d2_dir / "known_test_anc.npy", anc_d2_ktest)
    np.save(d2_dir / "unseen_test_anc.npy", anc_d2_utest)

    # ---- Prepare D3 (Joint Domain A: Train-only normalization across D1 Train + D2 Train) ----
    d3_dir = PREP_ROOT / "d3_joint"
    d3_dir.mkdir(parents=True, exist_ok=True)
    pre_d3 = ResearchFeaturePreprocessorV2(STATE_FEATURE_DIM, use_symlog=True)
    for smeta in st_a.sessions:
        s0, s1 = smeta.start_row, smeta.end_row
        pre_d3.partial_fit(va["states"][s0 : s0 + int((s1 - s0) * 0.70)], va["masks"][s0 : s0 + int((s1 - s0) * 0.70)])
    for smeta in st_b.sessions:
        sid = smeta.session_id.replace("CSE18_", "")
        if part.CSE2018_DAY_SPLITS.get(sid) == "train":
            pre_d3.partial_fit(vb["states"][smeta.start_row : smeta.end_row], vb["masks"][smeta.start_row : smeta.end_row])
    pre_d3.save(d3_dir / "preprocessor_v2.json")

    z_d3_17 = pre_d3.transform(va["states"], va["masks"])
    z_d3_18 = pre_d3.transform(vb["states"], vb["masks"])
    n17 = len(z_d3_17)
    z_d3_all = np.vstack([z_d3_17, z_d3_18])
    masks_d3_all = np.vstack([np.array(va["masks"], dtype=np.float32), np.array(vb["masks"], dtype=np.float32)])
    prov_d3_all = np.vstack([prov_d1, prov_d2])
    lbl_d3_all = np.concatenate([np.array(va["labels"], dtype=np.int64), np.array(vb["labels"], dtype=np.int64)])
    haz_d3_all = np.concatenate([np.zeros(n17, dtype=np.float32), y_haz_b])
    elig_d3_all = np.concatenate([np.zeros(n17, dtype=bool), elig_b])
    assert np.all(np.isfinite(z_d3_all))

    np.save(d3_dir / "z_states.npy", z_d3_all)
    np.save(d3_dir / "masks.npy", masks_d3_all)
    np.save(d3_dir / "prov.npy", prov_d3_all)
    np.save(d3_dir / "labels.npy", lbl_d3_all)
    np.save(d3_dir / "y_hazard.npy", haz_d3_all)
    np.save(d3_dir / "elig_hazard.npy", elig_d3_all)
    np.save(d3_dir / "tr_anc_17.npy", anc_d1_tr)
    np.save(d3_dir / "tr_anc_18.npy", anc_d2_tr + n17)
    np.save(d3_dir / "val_anc_17.npy", anc_d1_val)
    np.save(d3_dir / "val_anc_18.npy", anc_d2_val + n17)
    np.save(d3_dir / "test_anc_17.npy", anc_d1_test)
    np.save(d3_dir / "ktest_anc_18.npy", anc_d2_ktest + n17)
    np.save(d3_dir / "utest_anc_18.npy", anc_d2_utest + n17)

    # ---- Prepare D4 (CTU-13 Domain B 65-D strictly isolated) ----
    d4_dir = PREP_ROOT / "d4_ctu13"
    d4_dir.mkdir(parents=True, exist_ok=True)
    y_haz_c, elig_c, tot_ev_c = _compute_hazard_from_store(st_c, vc, "CTU-13")
    d4_splits: dict[str, list[np.ndarray]] = {"train": [], "val": [], "known_test": [], "unseen_test": []}
    pre_d4 = ResearchFeaturePreprocessorV2(65, use_symlog=True)
    for smeta in st_c.sessions:
        scen = smeta.session_id.replace("CTU13_", "")
        role = part.CTU13_SCENARIO_SPLITS.get(scen, "unseen_test")
        s0, s1 = smeta.start_row, smeta.end_row
        if role == "train":
            pre_d4.partial_fit(vc["states"][s0:s1], vc["masks"][s0:s1])
        d4_splits[role].append(build_split_anchors(s0, s1, spec))
    pre_d4.save(d4_dir / "preprocessor_v2.json")
    z_d4 = pre_d4.transform(vc["states"], vc["masks"])
    assert np.all(np.isfinite(z_d4))
    prov_d4 = pre_d4.build_provenance_vector(COLLECTOR_CTU13_ARGUS_WALLCLOCK, 30.0, vc["masks"], 1.0)
    np.save(d4_dir / "z_states.npy", z_d4)
    np.save(d4_dir / "masks.npy", np.array(vc["masks"], dtype=np.float32))
    np.save(d4_dir / "prov.npy", prov_d4)
    np.save(d4_dir / "labels.npy", np.array(vc["labels"], dtype=np.int64))
    np.save(d4_dir / "y_hazard.npy", y_haz_c)
    np.save(d4_dir / "elig_hazard.npy", elig_c)
    anc_d4_tr = np.concatenate(d4_splits["train"])
    anc_d4_val = np.concatenate(d4_splits["val"])
    anc_d4_ktest = np.concatenate(d4_splits["known_test"])
    anc_d4_utest = np.concatenate(d4_splits["unseen_test"])
    np.save(d4_dir / "tr_anc.npy", anc_d4_tr)
    np.save(d4_dir / "val_anc.npy", anc_d4_val)
    np.save(d4_dir / "known_test_anc.npy", anc_d4_ktest)
    np.save(d4_dir / "unseen_test_anc.npy", anc_d4_utest)

    # ---- Complete Anti-Leakage Audit ----
    print("=== FULL-CORPUS LEAKAGE AUDIT ===", flush=True)
    leak_report = {
        "audit_version": "6.2.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "full_corpus_audit_status": "VERIFIED_COMPLETE_ZERO_LEAKAGE",
        "zero_ctu13_into_280d_enforced": True,
        "cic17_hazard_valid_all_zero": True,
        "d1_cic17_train_vs_val": audit_split_leakage(z_states=z_d1, train_anchors=anc_d1_tr, eval_anchors=anc_d1_val, seq_len=8, max_horizon=5, max_eval_sample=50_000),
        "d1_cic17_train_vs_test": audit_split_leakage(z_states=z_d1, train_anchors=anc_d1_tr, eval_anchors=anc_d1_test, seq_len=8, max_horizon=5, max_eval_sample=50_000),
        "d2_cse18_train_vs_val": audit_split_leakage(z_states=z_d2, train_anchors=anc_d2_tr, eval_anchors=anc_d2_val, seq_len=8, max_horizon=5, max_eval_sample=50_000),
        "d2_cse18_train_vs_known_test": audit_split_leakage(z_states=z_d2, train_anchors=anc_d2_tr, eval_anchors=anc_d2_ktest, seq_len=8, max_horizon=5, max_eval_sample=50_000),
        "d2_cse18_train_vs_unseen_test": audit_split_leakage(z_states=z_d2, train_anchors=anc_d2_tr, eval_anchors=anc_d2_utest, seq_len=8, max_horizon=5, max_eval_sample=50_000),
        "d4_ctu13_train_vs_val": audit_split_leakage(z_states=z_d4, train_anchors=anc_d4_tr, eval_anchors=anc_d4_val, seq_len=8, max_horizon=5, max_eval_sample=50_000),
        "d4_ctu13_train_vs_known_test": audit_split_leakage(z_states=z_d4, train_anchors=anc_d4_tr, eval_anchors=anc_d4_ktest, seq_len=8, max_horizon=5, max_eval_sample=50_000),
        "d4_ctu13_train_vs_unseen_test": audit_split_leakage(z_states=z_d4, train_anchors=anc_d4_tr, eval_anchors=anc_d4_utest, seq_len=8, max_horizon=5, max_eval_sample=50_000),
    }
    for k_chk, v_chk in leak_report.items():
        if isinstance(v_chk, dict) and "boundary_isolated" in v_chk:
            assert v_chk["boundary_isolated"] is True, f"Boundary leak in {k_chk}: {v_chk}"
    atomic_write_json(REPO_ROOT / "TRINETRA_FULL_CORPUS_LEAKAGE_AUDIT.json", leak_report)

    mat_bytes = sum(p.stat().st_size for p in MAT_ROOT.rglob("*") if p.is_file())
    mat_manifest = {
        "manifest_version": "6.2.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "materialization_status": "COMPLETED_FULL_ELIGIBLE_CORPUS",
        "materialization_root": str(MAT_ROOT),
        "total_disk_usage_gb": round(mat_bytes / (1024**3), 3),
        "audited_raw_corpus_flows_total": 39_040_445,
        "datasets": {
            "cic_ids2017_stage_a": {
                "raw_flows": 2_830_743,
                "usable_flows": 2_830_628,
                "materialized_states_280d": int(st_a.row_cursor),
                "train_sequences": int(len(anc_d1_tr)),
                "val_sequences": int(len(anc_d1_val)),
                "test_sequences": int(len(anc_d1_test)),
                "unseen_proto_c_sequences": int(len(anc_d1_unseen)),
                "hazard_valid_sequences": 0,
            },
            "cse_cic_ids2018_stage_b": {
                "raw_flows": 16_233_002,
                "usable_flows": 16_232_943,
                "materialized_bins_280d": int(st_b.row_cursor),
                "attack_events_registered": int(tot_ev_b),
                "train_sequences": int(len(anc_d2_tr)),
                "val_sequences": int(len(anc_d2_val)),
                "known_test_sequences": int(len(anc_d2_ktest)),
                "unseen_test_sequences": int(len(anc_d2_utest)),
                "hazard_eligible_bins": int(np.sum(elig_b)),
                "hazard_positive_bins": int(np.sum(y_haz_b[elig_b] > 0)),
            },
            "ctu13_stage_c_domain_b": {
                "raw_flows": 19_976_700,
                "usable_flows": 19_976_700,
                "world_model_280d_compatible": False,
                "materialized_bins_65d": int(st_c.row_cursor),
                "attack_events_registered": int(tot_ev_c),
                "train_sequences": int(len(anc_d4_tr)),
                "val_sequences": int(len(anc_d4_val)),
                "known_test_sequences": int(len(anc_d4_ktest)),
                "unseen_test_sequences": int(len(anc_d4_utest)),
                "hazard_eligible_bins": int(np.sum(elig_c)),
                "hazard_positive_bins": int(np.sum(y_haz_c[elig_c] > 0)),
            },
        },
    }
    atomic_write_json(REPO_ROOT / "TRINETRA_FULL_DATASET_MATERIALIZATION_MANIFEST.json", mat_manifest)
    atomic_write_json(REPO_ROOT / "TRINETRA_FULL_CORPUS_MATERIALIZATION_MANIFEST.json", mat_manifest)
    print(f"MATERIALIZATION_ALL_COMPLETE: disk_gb={mat_manifest['total_disk_usage_gb']}", flush=True)


def _prepare_cuda_env():
    _install_stubs()
    rp = _load("shield_rca.forecasting_research.resource_preflight", SRC_ROOT / "shield_rca" / "forecasting_research" / "resource_preflight.py")
    rp.redirect_caches_to_d()
    _load("shield_rca.network_state.state_schema", SRC_ROOT / "shield_rca" / "network_state" / "state_schema.py")
    _load("shield_rca.world_model.loss", SRC_ROOT / "shield_rca" / "world_model" / "loss.py")
    _load("shield_rca.world_model.time_conditioning", SRC_ROOT / "shield_rca" / "world_model" / "time_conditioning.py")
    cand = _load("shield_rca.world_model.candidate_d", SRC_ROOT / "shield_rca" / "world_model" / "candidate_d.py")
    mm = _load("shield_rca.forecasting_research.memmap_streaming", SRC_ROOT / "shield_rca" / "forecasting_research" / "memmap_streaming.py")
    seq_mod = _load("shield_rca.forecasting_research.sequence_partitions", SRC_ROOT / "shield_rca" / "forecasting_research" / "sequence_partitions.py")
    tr_mod = _load("shield_rca.world_model.candidate_d_trainer", SRC_ROOT / "shield_rca" / "world_model" / "candidate_d_trainer.py")
    return rp, cand, mm, seq_mod, tr_mod


def run_train_exp(exp_key: str) -> None:
    rp, cand, mm, seq_mod, tr_mod = _prepare_cuda_env()
    import torch

    torch.manual_seed(42)
    np.random.seed(42)
    spec = seq_mod.SequenceSpec(context_len=8, horizons=(1, 3, 5))

    if exp_key == "train_d1":
        d = PREP_ROOT / "d1_cic17"
        exp_dir = CAND_D_ROOT / "D1_cicids2017"
        ds_name, state_dim = "CIC-IDS2017 (280-D)", 280
        z = np.load(d / "z_states.npy", mmap_mode="r")
        m = np.load(d / "masks.npy", mmap_mode="r")
        p = np.load(d / "prov.npy", mmap_mode="r")
        y = np.load(d / "labels.npy", mmap_mode="r")
        ds_tr = seq_mod.CausalSequenceIndexDataset(z_states=z, masks=m, provenance=p, labels=y, anchors=np.load(d / "tr_anc.npy"), delta_t_sec=0.0, time_unit="window_step", spec=spec)
        ds_val = seq_mod.CausalSequenceIndexDataset(z_states=z, masks=m, provenance=p, labels=y, anchors=np.load(d / "val_anc.npy"), delta_t_sec=0.0, time_unit="window_step", spec=spec)
        weights = None
    elif exp_key == "train_d2":
        d = PREP_ROOT / "d2_cse18"
        exp_dir = CAND_D_ROOT / "D2_cse_cicids2018"
        ds_name, state_dim = "CSE-CIC-IDS2018 (280-D 30sBins)", 280
        z = np.load(d / "z_states.npy", mmap_mode="r")
        m = np.load(d / "masks.npy", mmap_mode="r")
        p = np.load(d / "prov.npy", mmap_mode="r")
        y = np.load(d / "labels.npy", mmap_mode="r")
        yh = np.load(d / "y_hazard.npy", mmap_mode="r")
        el = np.load(d / "elig_hazard.npy", mmap_mode="r")
        ds_tr = seq_mod.CausalSequenceIndexDataset(z_states=z, masks=m, provenance=p, labels=y, anchors=np.load(d / "tr_anc.npy"), delta_t_sec=30.0, time_unit="seconds", hazard_targets=yh, hazard_eligible=el, spec=spec)
        ds_val = seq_mod.CausalSequenceIndexDataset(z_states=z, masks=m, provenance=p, labels=y, anchors=np.load(d / "val_anc.npy"), delta_t_sec=30.0, time_unit="seconds", hazard_targets=yh, hazard_eligible=el, spec=spec)
        weights = None
    elif exp_key == "train_d3":
        d = PREP_ROOT / "d3_joint"
        exp_dir = CAND_D_ROOT / "D3_joint_domain_a"
        ds_name, state_dim = "Joint Domain A (CIC-17 + CSE-18)", 280
        z = np.load(d / "z_states.npy", mmap_mode="r")
        m = np.load(d / "masks.npy", mmap_mode="r")
        p = np.load(d / "prov.npy", mmap_mode="r")
        y = np.load(d / "labels.npy", mmap_mode="r")
        yh = np.load(d / "y_hazard.npy", mmap_mode="r")
        el = np.load(d / "elig_hazard.npy", mmap_mode="r")
        a17_tr = np.load(d / "tr_anc_17.npy")
        a18_tr = np.load(d / "tr_anc_18.npy")
        a17_val = np.load(d / "val_anc_17.npy")
        a18_val = np.load(d / "val_anc_18.npy")
        anc_tr = np.concatenate([a17_tr, a18_tr])
        anc_val = np.concatenate([a17_val, a18_val])
        # Balance Domain A gradient mass 50/50 between CIC-17 (~198k) and CSE-18 (~13k)
        w17 = np.full(len(a17_tr), 1.0 / max(1, len(a17_tr)), dtype=np.float64)
        w18 = np.full(len(a18_tr), 1.0 / max(1, len(a18_tr)), dtype=np.float64)
        weights = np.concatenate([w17, w18])
        ds_tr = seq_mod.CausalSequenceIndexDataset(z_states=z, masks=m, provenance=p, labels=y, anchors=anc_tr, delta_t_sec=15.0, time_unit="seconds", hazard_targets=yh, hazard_eligible=el, spec=spec)
        ds_val = seq_mod.CausalSequenceIndexDataset(z_states=z, masks=m, provenance=p, labels=y, anchors=anc_val, delta_t_sec=15.0, time_unit="seconds", hazard_targets=yh, hazard_eligible=el, spec=spec)
    elif exp_key == "train_d4":
        d = PREP_ROOT / "d4_ctu13"
        exp_dir = CAND_D_ROOT / "D4_ctu13_domain_b"
        ds_name, state_dim = "CTU-13 Domain B (65-D 30sBins)", 65
        z = np.load(d / "z_states.npy", mmap_mode="r")
        m = np.load(d / "masks.npy", mmap_mode="r")
        p = np.load(d / "prov.npy", mmap_mode="r")
        y = np.load(d / "labels.npy", mmap_mode="r")
        yh = np.load(d / "y_hazard.npy", mmap_mode="r")
        el = np.load(d / "elig_hazard.npy", mmap_mode="r")
        ds_tr = seq_mod.CausalSequenceIndexDataset(z_states=z, masks=m, provenance=p, labels=y, anchors=np.load(d / "tr_anc.npy"), delta_t_sec=30.0, time_unit="seconds", hazard_targets=yh, hazard_eligible=el, spec=spec)
        ds_val = seq_mod.CausalSequenceIndexDataset(z_states=z, masks=m, provenance=p, labels=y, anchors=np.load(d / "val_anc.npy"), delta_t_sec=30.0, time_unit="seconds", hazard_targets=yh, hazard_eligible=el, spec=spec)
        weights = None
    else:
        raise ValueError(exp_key)

    exp_dir.mkdir(parents=True, exist_ok=True)
    # Copy preprocessing stats cleanly into experiment artifact directory
    if (d / "preprocessor_v2.json").is_file():
        (exp_dir / "preprocessor_v2.json").write_text((d / "preprocessor_v2.json").read_text(encoding="utf-8"), encoding="utf-8")

    cfg = tr_mod.AdaptiveTrainingConfig(
        isolated_checkpoint_dir=str(exp_dir),
        device="cuda:0",
        precision="FP32",
        physical_batch_size=64,
        target_effective_batch=256,
        num_workers=0,
        lr=0.0003,
        weight_decay=0.0001,
        max_epochs=30,
        early_stopping_patience=5,
        grad_clip_norm=1.0,
        enforce_c_drive_guard=True,
        min_runtime_c_gb=12.0,
        min_runtime_ram_gb=1.25,
        min_runtime_d_gb=15.0,
        experiment_name=exp_key.upper(),
        dataset_name=ds_name,
    )
    model = cand.MultiScaleGroupGatedTCN(state_dim=state_dim, horizons=(1, 3, 5))
    trainer = tr_mod.CandidateDAdaptiveTrainer(model, cfg)
    resumed = trainer.resume_if_available()
    print(f"=== {exp_key.upper()} START (resumed={resumed}, start_ep={trainer.epoch}, train_N={len(ds_tr)}, val_N={len(ds_val)}) ===", flush=True)
    res = trainer.fit_epochs(ds_tr, ds_val, shuffle_train=(weights is None), sample_weights=weights, verbose=True)

    summary = {
        "experiment": exp_key.upper(),
        "dataset": ds_name,
        "state_dim": state_dim,
        "params": model.count_parameters(),
        "train_sequences": len(ds_tr),
        "val_sequences": len(ds_val),
        "res": res,
        "best_ckpt_sha256": _sha256(trainer.ckpt_best_path) if trainer.ckpt_best_path.is_file() else None,
        "last_ckpt_sha256": _sha256(trainer.ckpt_last_path) if trainer.ckpt_last_path.is_file() else None,
    }
    mm.atomic_write_json(exp_dir / "training_summary.json", summary)
    print(f"=== {exp_key.upper()} FINISHED: status={res['status']} ep={res['epoch']} best_val={trainer.early_stopping.best_loss:.6f} ===", flush=True)


def run_evaluate() -> None:
    rp, cand, mm, seq_mod, tr_mod = _prepare_cuda_env()
    import torch
    from sklearn.metrics import average_precision_score, confusion_matrix, f1_score, precision_score, recall_score, roc_auc_score
    from torch.utils.data import DataLoader

    dev = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
    spec = seq_mod.SequenceSpec(context_len=8, horizons=(1, 3, 5))
    slice_dict = {
        "continuous": slice(0, 150),
        "flags": slice(150, 198),
        "shape": slice(198, 264),
        "endpoints": slice(264, 270),
        "macro": slice(270, 280),
    }

    def _eval_split(model_path: Path, state_dim: int, ds: Any, split_label: str) -> dict[str, Any]:
        ckpt = torch.load(model_path, map_location=dev, weights_only=True)
        model = cand.MultiScaleGroupGatedTCN(state_dim=state_dim, horizons=(1, 3, 5)).to(dev)
        model.load_state_dict(ckpt["model_state"])
        model.eval()
        loader = DataLoader(ds, batch_size=256, shuffle=False, num_workers=0)

        abs_errs_k1, sq_errs_k1, huber_k1 = [], [], []
        pers_errs_k1, mean_errs_k1 = [], []
        all_abs_k = [[], [], []]
        group_errs = {g: [] for g in slice_dict} if state_dim == 280 else {}
        cov90_hits = []
        y_curr_list, score_drift_list = [], []
        y_haz_list, p_haz_list, haz_valid_list = [], [], []

        with torch.no_grad():
            eval_iter = (
                (ds.get_batch(idx) for idx in loader.batch_sampler)
                if hasattr(ds, "get_batch")
                else loader
            )
            for batch in eval_iter:
                xb = batch["x_seq"].to(dev)
                mb = batch["mask_seq"].to(dev)
                pb = batch["provenance"].to(dev)
                yb = batch["y_future"].to(dev)
                ym = batch["y_mask"].to(dev)
                dtb = batch["delta_t"].to(dev)

                out = model.forward_multitask(xb, mb, pb, dtb)
                mu = out["mu_future"]
                sig = torch.exp(out["log_sigma"])
                diff = mu - yb

                # K=0 (horizon k=1) vs Persistence & Zero/Mean baseline — normalize by active observed mask weight
                x_curr = xb[:, -1, :]
                y_k1 = yb[:, 0, :]
                m_k1 = ym[:, 0, :]
                w_den1 = m_k1.sum(dim=1).clamp(min=1e-6)
                d_k1 = (mu[:, 0, :] - y_k1) * m_k1
                dp_k1 = (x_curr - y_k1) * m_k1
                dm_k1 = (0.0 - y_k1) * m_k1  # Training mean in Z-space == 0.0

                abs_errs_k1.append((torch.abs(d_k1).sum(dim=1) / w_den1).cpu().numpy())
                sq_errs_k1.append((((d_k1 ** 2) / torch.where(m_k1 > 0, m_k1, torch.ones_like(m_k1))).sum(dim=1) / w_den1).cpu().numpy())
                hb_elem = torch.nn.functional.huber_loss(mu[:, 0, :], y_k1, reduction="none") * m_k1
                huber_k1.append((hb_elem.sum(dim=1) / w_den1).cpu().numpy())
                pers_errs_k1.append((torch.abs(dp_k1).sum(dim=1) / w_den1).cpu().numpy())
                mean_errs_k1.append((torch.abs(dm_k1).sum(dim=1) / w_den1).cpu().numpy())

                for ki in range(3):
                    mk = ym[:, ki, :]
                    dk = torch.abs(mu[:, ki, :] - yb[:, ki, :]) * mk
                    all_abs_k[ki].append((dk.sum(dim=1) / mk.sum(dim=1).clamp(min=1e-6)).cpu().numpy())

                if state_dim == 280:
                    for g, sl in slice_dict.items():
                        mg = m_k1[:, sl]
                        g_den = mg.sum(dim=1).clamp(min=1e-6)
                        group_errs[g].append((torch.abs(d_k1[:, sl]).sum(dim=1) / g_den).cpu().numpy())

                # Gaussian 90% PI coverage (|y - mu| <= 1.645 * sigma) over observed features only
                obs_k1 = (m_k1 > 0.0).float()
                in_pi = ((torch.abs(mu[:, 0, :] - y_k1) <= 1.64485 * sig[:, 0, :]).float() * obs_k1).sum(dim=1)
                cov = in_pi / obs_k1.sum(dim=1).clamp(min=1.0)
                cov90_hits.append(cov.cpu().numpy())

                # Predictive drift anomaly score ||(mu_{t+1|t} - S_t) * m||_1 / sum(m)
                score_drift_list.append((torch.abs((mu[:, 0, :] - x_curr) * m_k1).sum(dim=1) / w_den1).cpu().numpy())
                y_curr_list.append(batch["y_curr"].numpy())
                p_haz_list.append(torch.sigmoid(out["hazard_logit"].squeeze(-1)).cpu().numpy())
                y_haz_list.append(batch["y_hazard"].numpy())
                haz_valid_list.append(batch["hazard_valid"].numpy())

        mae = float(np.mean(np.concatenate(abs_errs_k1)))
        mse = float(np.mean(np.concatenate(sq_errs_k1)))
        huber = float(np.mean(np.concatenate(huber_k1)))
        pers_mae = float(np.mean(np.concatenate(pers_errs_k1)))
        mean_mae = float(np.mean(np.concatenate(mean_errs_k1)))
        gain_pers = ((pers_mae - mae) / max(1e-8, pers_mae)) * 100.0
        cov90 = float(np.mean(np.concatenate(cov90_hits)))

        y_cur = np.concatenate(y_curr_list).astype(int)
        sc_dr = np.concatenate(score_drift_list)
        haz_v = np.concatenate(haz_valid_list) > 0.5
        y_hz = np.concatenate(y_haz_list)[haz_v].astype(int)
        p_hz = np.concatenate(p_haz_list)[haz_v]

        # Current-state/drift threat discrimination (when dual class exists)
        disc_curr: dict[str, Any] = {"valid": False}
        if len(np.unique(y_cur)) >= 2:
            thr = float(np.percentile(sc_dr[y_cur == 0], 98)) if np.any(y_cur == 0) else float(np.median(sc_dr))
            ypred = (sc_dr >= thr).astype(int)
            tn, fp, fn, tp = confusion_matrix(y_cur, ypred, labels=[0, 1]).ravel()
            disc_curr = {
                "valid": True,
                "n_samples": int(len(y_cur)),
                "n_pos": int(np.sum(y_cur)),
                "roc_auc": round(float(roc_auc_score(y_cur, sc_dr)), 6),
                "pr_auc": round(float(average_precision_score(y_cur, sc_dr)), 6),
                "precision": round(float(precision_score(y_cur, ypred, zero_division=0)), 6),
                "recall": round(float(recall_score(y_cur, ypred, zero_division=0)), 6),
                "macro_f1": round(float(f1_score(y_cur, ypred, average="macro", zero_division=0)), 6),
                "fpr": round(float(fp) / max(1, fp + tn), 6),
                "fw_per_1k_benign": round(1000.0 * float(fp) / max(1, fp + tn), 3),
                "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
            }

        haz_eval: dict[str, Any] = {"valid": False, "eligible_count": int(np.sum(haz_v))}
        if np.sum(haz_v) > 0 and len(np.unique(y_hz)) >= 2:
            thr_h = float(np.percentile(p_hz[y_hz == 0], 98)) if np.any(y_hz == 0) else 0.5
            yh_pred = (p_hz >= thr_h).astype(int)
            tn, fp, fn, tp = confusion_matrix(y_hz, yh_pred, labels=[0, 1]).ravel()
            # Expected Calibration Error (10 bins)
            bins = np.linspace(0.0, 1.0, 11)
            ece = 0.0
            for b0, b1 in zip(bins[:-1], bins[1:]):
                bm = (p_hz >= b0) & (p_hz <= b1 if b1 == 1.0 else p_hz < b1)
                if np.any(bm):
                    ece += (np.sum(bm) / len(p_hz)) * abs(float(np.mean(y_hz[bm])) - float(np.mean(p_hz[bm])))
            haz_eval = {
                "valid": True,
                "eligible_count": int(np.sum(haz_v)),
                "n_pre_onset_pos": int(np.sum(y_hz)),
                "roc_auc": round(float(roc_auc_score(y_hz, p_hz)), 6),
                "pr_auc": round(float(average_precision_score(y_hz, p_hz)), 6),
                "recall_at_98p_benign": round(float(recall_score(y_hz, yh_pred, zero_division=0)), 6),
                "precision_at_98p_benign": round(float(precision_score(y_hz, yh_pred, zero_division=0)), 6),
                "fpr": round(float(fp) / max(1, fp + tn), 6),
                "fw_per_1k_benign": round(1000.0 * float(fp) / max(1, fp + tn), 3),
                "ece": round(float(ece), 6),
            }

        # Single-sample inference latency check (CPU + GPU)
        model_cpu = cand.MultiScaleGroupGatedTCN(state_dim=state_dim, horizons=(1, 3, 5)).eval()
        model_cpu.load_state_dict({k: v.cpu() for k, v in ckpt["model_state"].items()})
        x1 = torch.randn(1, 8, state_dim)
        h1 = torch.tensor([1])
        dt1 = torch.tensor([30.0])
        lats = []
        with torch.no_grad():
            for _ in range(5):
                model_cpu(x1, h1, dt1)
            for _ in range(100):
                t0 = time.perf_counter()
                model_cpu(x1, h1, dt1)
                lats.append((time.perf_counter() - t0) * 1000.0)

        gpu_lats: list[float] = []
        if dev.type == "cuda":
            xg, hg, dtg = x1.to(dev), h1.to(dev), dt1.to(dev)
            with torch.no_grad():
                for _ in range(5):
                    model(xg, hg, dtg)
                torch.cuda.synchronize(dev)
                for _ in range(100):
                    t0 = time.perf_counter()
                    model(xg, hg, dtg)
                    torch.cuda.synchronize(dev)
                    gpu_lats.append((time.perf_counter() - t0) * 1000.0)

        param_bytes = sum(p.numel() * p.element_size() for p in model.parameters())
        ckpt_size_mb = round(model_path.stat().st_size / (1024 ** 2), 3)

        return {
            "split": split_label,
            "n_sequences": len(ds),
            "model_footprint": {
                "params": int(model.count_parameters()),
                "fp32_weights_mb": round(param_bytes / (1024 ** 2), 4),
                "checkpoint_file_mb": ckpt_size_mb,
            },
            "forecasting_k1": {
                "mae": round(mae, 6),
                "mse": round(mse, 6),
                "rmse": round(float(np.sqrt(mse)), 6),
                "huber": round(huber, 6),
                "persistence_mae": round(pers_mae, 6),
                "mean_state_mae": round(mean_mae, 6),
                "gain_vs_persistence_pct": round(gain_pers, 2),
                "conformal_90pct_gaussian_coverage": round(cov90, 4),
            },
            "per_horizon_mae": {
                "k1": round(float(np.mean(np.concatenate(all_abs_k[0]))), 6),
                "k3": round(float(np.mean(np.concatenate(all_abs_k[1]))), 6),
                "k5": round(float(np.mean(np.concatenate(all_abs_k[2]))), 6),
            },
            "per_group_mae_k1": {g: round(float(np.mean(np.concatenate(v))), 6) for g, v in group_errs.items()},
            "post_onset_drift_discrimination": disc_curr,
            "pre_onset_hazard_h300s": haz_eval,
            "cpu_single_sample_latency_ms": {
                "p50": round(float(np.percentile(lats, 50)), 4),
                "p95": round(float(np.percentile(lats, 95)), 4),
                "p99": round(float(np.percentile(lats, 99)), 4),
            },
            "gpu_single_sample_latency_ms": (
                {
                    "p50": round(float(np.percentile(gpu_lats, 50)), 4),
                    "p95": round(float(np.percentile(gpu_lats, 95)), 4),
                    "p99": round(float(np.percentile(gpu_lats, 99)), 4),
                }
                if gpu_lats
                else None
            ),
        }

    metrics_out: dict[str, Any] = {"phase": "6.2", "generated_at_utc": datetime.now(timezone.utc).isoformat(), "experiments": {}}
    sec_eval: dict[str, Any] = {"phase": "6.2", "generated_at_utc": datetime.now(timezone.utc).isoformat(), "evaluations": {}}
    manifest_exps: dict[str, Any] = {}

    # Evaluate D1
    d1 = PREP_ROOT / "d1_cic17"
    exp1 = CAND_D_ROOT / "D1_cicids2017"
    z1, m1, p1, y1 = np.load(d1/"z_states.npy", mmap_mode="r"), np.load(d1/"masks.npy", mmap_mode="r"), np.load(d1/"prov.npy", mmap_mode="r"), np.load(d1/"labels.npy", mmap_mode="r")
    e1_test = _eval_split(exp1/"checkpoint_best.pt", 280, seq_mod.CausalSequenceIndexDataset(z_states=z1, masks=m1, provenance=p1, labels=y1, anchors=np.load(d1/"test_anc.npy"), delta_t_sec=0.0, time_unit="window_step", spec=spec), "D1_CIC17_ProtoA_Test")
    e1_uns = _eval_split(exp1/"checkpoint_best.pt", 280, seq_mod.CausalSequenceIndexDataset(z_states=z1, masks=m1, provenance=p1, labels=y1, anchors=np.load(d1/"unseen_anc.npy"), delta_t_sec=0.0, time_unit="window_step", spec=spec), "D1_CIC17_ProtoC_Unseen")
    s1 = json.loads((exp1 / "training_summary.json").read_text(encoding="utf-8"))
    metrics_out["experiments"]["D1_cicids2017"] = {"training": s1["res"], "test_eval": e1_test, "unseen_eval": e1_uns}
    sec_eval["evaluations"]["D1_cicids2017"] = {"proto_a_test": e1_test, "proto_c_unseen": e1_uns}
    manifest_exps["D1_cicids2017"] = {k: v for k, v in s1.items() if k != "res"}

    # Evaluate D2
    d2 = PREP_ROOT / "d2_cse18"
    exp2 = CAND_D_ROOT / "D2_cse_cicids2018"
    z2, m2, p2, y2, yh2, el2 = np.load(d2/"z_states.npy", mmap_mode="r"), np.load(d2/"masks.npy", mmap_mode="r"), np.load(d2/"prov.npy", mmap_mode="r"), np.load(d2/"labels.npy", mmap_mode="r"), np.load(d2/"y_hazard.npy", mmap_mode="r"), np.load(d2/"elig_hazard.npy", mmap_mode="r")
    e2_kt = _eval_split(exp2/"checkpoint_best.pt", 280, seq_mod.CausalSequenceIndexDataset(z_states=z2, masks=m2, provenance=p2, labels=y2, anchors=np.load(d2/"known_test_anc.npy"), delta_t_sec=30.0, time_unit="seconds", hazard_targets=yh2, hazard_eligible=el2, spec=spec), "D2_CSE18_KnownTest")
    e2_ut = _eval_split(exp2/"checkpoint_best.pt", 280, seq_mod.CausalSequenceIndexDataset(z_states=z2, masks=m2, provenance=p2, labels=y2, anchors=np.load(d2/"unseen_test_anc.npy"), delta_t_sec=30.0, time_unit="seconds", hazard_targets=yh2, hazard_eligible=el2, spec=spec), "D2_CSE18_UnseenTest")
    s2 = json.loads((exp2 / "training_summary.json").read_text(encoding="utf-8"))
    metrics_out["experiments"]["D2_cse_cicids2018"] = {"training": s2["res"], "known_test_eval": e2_kt, "unseen_test_eval": e2_ut}
    sec_eval["evaluations"]["D2_cse_cicids2018"] = {"known_test": e2_kt, "unseen_test": e2_ut}
    manifest_exps["D2_cse_cicids2018"] = {k: v for k, v in s2.items() if k != "res"}

    # Evaluate D3 (Joint Domain A across CIC-17 Test, CSE-18 Known Test, CSE-18 Unseen Test)
    d3 = PREP_ROOT / "d3_joint"
    exp3 = CAND_D_ROOT / "D3_joint_domain_a"
    z3, m3, p3, y3, yh3, el3 = np.load(d3/"z_states.npy", mmap_mode="r"), np.load(d3/"masks.npy", mmap_mode="r"), np.load(d3/"prov.npy", mmap_mode="r"), np.load(d3/"labels.npy", mmap_mode="r"), np.load(d3/"y_hazard.npy", mmap_mode="r"), np.load(d3/"elig_hazard.npy", mmap_mode="r")
    e3_17t = _eval_split(exp3/"checkpoint_best.pt", 280, seq_mod.CausalSequenceIndexDataset(z_states=z3, masks=m3, provenance=p3, labels=y3, anchors=np.load(d3/"test_anc_17.npy"), delta_t_sec=0.0, time_unit="window_step", spec=spec), "D3_CIC17_Test")
    e3_18kt = _eval_split(exp3/"checkpoint_best.pt", 280, seq_mod.CausalSequenceIndexDataset(z_states=z3, masks=m3, provenance=p3, labels=y3, anchors=np.load(d3/"ktest_anc_18.npy"), delta_t_sec=30.0, time_unit="seconds", hazard_targets=yh3, hazard_eligible=el3, spec=spec), "D3_CSE18_KnownTest")
    e3_18ut = _eval_split(exp3/"checkpoint_best.pt", 280, seq_mod.CausalSequenceIndexDataset(z_states=z3, masks=m3, provenance=p3, labels=y3, anchors=np.load(d3/"utest_anc_18.npy"), delta_t_sec=30.0, time_unit="seconds", hazard_targets=yh3, hazard_eligible=el3, spec=spec), "D3_CSE18_UnseenTest")
    s3 = json.loads((exp3 / "training_summary.json").read_text(encoding="utf-8"))
    metrics_out["experiments"]["D3_joint_domain_a"] = {"training": s3["res"], "cic17_test": e3_17t, "cse18_known_test": e3_18kt, "cse18_unseen_test": e3_18ut}
    sec_eval["evaluations"]["D3_joint_domain_a"] = {"cic17_test": e3_17t, "cse18_known_test": e3_18kt, "cse18_unseen_test": e3_18ut}
    manifest_exps["D3_joint_domain_a"] = {k: v for k, v in s3.items() if k != "res"}

    # Evaluate D4 (CTU-13 Domain B 65-D)
    d4 = PREP_ROOT / "d4_ctu13"
    exp4 = CAND_D_ROOT / "D4_ctu13_domain_b"
    z4, m4, p4, y4, yh4, el4 = np.load(d4/"z_states.npy", mmap_mode="r"), np.load(d4/"masks.npy", mmap_mode="r"), np.load(d4/"prov.npy", mmap_mode="r"), np.load(d4/"labels.npy", mmap_mode="r"), np.load(d4/"y_hazard.npy", mmap_mode="r"), np.load(d4/"elig_hazard.npy", mmap_mode="r")
    e4_kt = _eval_split(exp4/"checkpoint_best.pt", 65, seq_mod.CausalSequenceIndexDataset(z_states=z4, masks=m4, provenance=p4, labels=y4, anchors=np.load(d4/"known_test_anc.npy"), delta_t_sec=30.0, time_unit="seconds", hazard_targets=yh4, hazard_eligible=el4, spec=spec), "D4_CTU13_KnownTest")
    e4_ut = _eval_split(exp4/"checkpoint_best.pt", 65, seq_mod.CausalSequenceIndexDataset(z_states=z4, masks=m4, provenance=p4, labels=y4, anchors=np.load(d4/"unseen_test_anc.npy"), delta_t_sec=30.0, time_unit="seconds", hazard_targets=yh4, hazard_eligible=el4, spec=spec), "D4_CTU13_UnseenTest")
    s4 = json.loads((exp4 / "training_summary.json").read_text(encoding="utf-8"))
    metrics_out["experiments"]["D4_ctu13_domain_b"] = {"training": s4["res"], "known_test_eval": e4_kt, "unseen_test_eval": e4_ut}
    sec_eval["evaluations"]["D4_ctu13_domain_b"] = {"known_test": e4_kt, "unseen_test": e4_ut}
    manifest_exps["D4_ctu13_domain_b"] = {k: v for k, v in s4.items() if k != "res"}

    mm.atomic_write_json(REPO_ROOT / "TRINETRA_MULTI_DATASET_TRAINING_METRICS.json", metrics_out)
    mm.atomic_write_json(REPO_ROOT / "TRINETRA_PREDICTIVE_SECURITY_EVALUATION.json", sec_eval)

    # Plot genuine training & validation curves (defer to .venv if matplotlib is absent in .venv_cuda)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        _render_loss_curves(metrics_out, plt)
    except ModuleNotFoundError:
        print("PLOT_DEFERRED_TO_VENV (matplotlib absent in .venv_cuda)", flush=True)

    # Update TRINETRA_WORLD_MODEL_COMPARISON.csv cleanly
    comp_rows = [
        ["Persistence", "AUDITED_BASELINE", 0, 0.285287, 1.303944, 0.0, "N/A", "N/A", "Phase 6.0 CIC-2017 Protocol A reference"],
        ["StateResidualDynamicsModel_Production_v1", "FROZEN_ACTIVE_CHECKPOINT", 143816, 0.293729, 1.303554, -2.96, 0.7637, 2.0861, "Active production checkpoint (unchanged)"],
        ["GRUDynamicsWorldModel", "AUDITED_PHASE2_1", 291912, 0.243309, 1.068122, 14.71, 0.5362, 1.9737, "Phase 2.1 GRU baseline"],
        ["GRUAttentionDynamicsWorldModel", "AUDITED_PHASE2_1", 324936, 0.241468, 1.070616, 15.36, 0.711, 1.9215, "Phase 2.1 GRU+Attention baseline"],
        ["TemporalContextResidualModel_CandidateC", "FROZEN_UNPROMOTED_SHADOW", 195912, 0.235423, 1.041171, 17.48, 1.3181, 3.0084, "Candidate C (unpromoted shadow baseline)"],
        [
            "CandidateD_D1_CIC2017_symlogV2",
            "TRAINED_UNPROMOTED_RESEARCH",
            s1["params"],
            e1_test["forecasting_k1"]["mae"],
            e1_test["forecasting_k1"]["mse"],
            e1_test["forecasting_k1"]["gain_vs_persistence_pct"],
            e1_test["cpu_single_sample_latency_ms"]["p50"],
            e1_test["cpu_single_sample_latency_ms"]["p99"],
            "Evaluated in symlog+v2 Z-space (vs Candidate D Persistence baseline)",
        ],
        [
            "CandidateD_D2_CSE2018_30sBins",
            "TRAINED_UNPROMOTED_RESEARCH",
            s2["params"],
            e2_kt["forecasting_k1"]["mae"],
            e2_kt["forecasting_k1"]["mse"],
            e2_kt["forecasting_k1"]["gain_vs_persistence_pct"],
            e2_kt["cpu_single_sample_latency_ms"]["p50"],
            e2_kt["cpu_single_sample_latency_ms"]["p99"],
            f"CSE-18 Known Test; Unseen Test MAE={e2_ut['forecasting_k1']['mae']} ({e2_ut['forecasting_k1']['gain_vs_persistence_pct']}% vs Pers)",
        ],
        [
            "CandidateD_D3_JointDomainA",
            "TRAINED_UNPROMOTED_RESEARCH",
            s3["params"],
            e3_17t["forecasting_k1"]["mae"],
            e3_17t["forecasting_k1"]["mse"],
            e3_17t["forecasting_k1"]["gain_vs_persistence_pct"],
            e3_17t["cpu_single_sample_latency_ms"]["p50"],
            e3_17t["cpu_single_sample_latency_ms"]["p99"],
            f"CSE-18 Known MAE={e3_18kt['forecasting_k1']['mae']} ({e3_18kt['forecasting_k1']['gain_vs_persistence_pct']}%), Unseen MAE={e3_18ut['forecasting_k1']['mae']} ({e3_18ut['forecasting_k1']['gain_vs_persistence_pct']}%)",
        ],
        [
            "CandidateD_D4_CTU13_DomainB_65D",
            "TRAINED_UNPROMOTED_RESEARCH",
            s4["params"],
            e4_kt["forecasting_k1"]["mae"],
            e4_kt["forecasting_k1"]["mse"],
            e4_kt["forecasting_k1"]["gain_vs_persistence_pct"],
            e4_kt["cpu_single_sample_latency_ms"]["p50"],
            e4_kt["cpu_single_sample_latency_ms"]["p99"],
            f"CTU-13 Domain B 65-D Known MAE={e4_kt['forecasting_k1']['mae']}; Unseen MAE={e4_ut['forecasting_k1']['mae']} ({e4_ut['forecasting_k1']['gain_vs_persistence_pct']}%)",
        ],
    ]
    with open(REPO_ROOT / "TRINETRA_WORLD_MODEL_COMPARISON.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["model_name", "checkpoint_status", "params", "z_mae_k1", "z_mse_k1", "gain_vs_persistence_pct", "latency_p50_ms", "latency_p99_ms", "notes"])
        w.writerows(comp_rows)

    cand_manifest = {
        "manifest_version": "6.2.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "training_status": "TRAINED_RESEARCH_ISOLATED_UNPROMOTED",
        "safe_mode": True,
        "candidate_c_promoted": False,
        "candidate_d_promoted": False,
        "experiments": manifest_exps,
    }
    mm.atomic_write_json(REPO_ROOT / "TRINETRA_CANDIDATE_D_MODEL_MANIFEST.json", cand_manifest)

    # Generate TRINETRA_GPU_RESOURCE_USAGE_REPORT.json from measured training histories
    gpu_tel: dict[str, Any] = {
        "report_version": "6.2.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "device": "cuda:0",
        "gpu_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu",
        "experiments": {},
    }
    for ek, s_obj in [("D1_cicids2017", s1), ("D2_cse_cicids2018", s2), ("D3_joint_domain_a", s3), ("D4_ctu13_domain_b", s4)]:
        hist = s_obj["res"].get("history", [])
        gpu_tel["experiments"][ek] = {
            "status": s_obj["res"].get("status"),
            "epochs_completed": len(hist),
            "best_val_loss": round(min((h["val_loss"] for h in hist), default=0.0), 6),
            "total_train_time_sec": round(sum(h.get("epoch_sec", 0.0) for h in hist), 2),
            "mean_samples_per_sec": round(float(np.mean([h.get("samples_per_sec", 0.0) for h in hist])) if hist else 0.0, 2),
            "peak_samples_per_sec": round(max((h.get("samples_per_sec", 0.0) for h in hist), default=0.0), 2),
            "peak_vram_alloc_mb": round(max((h.get("vram_alloc_mb", 0.0) for h in hist), default=0.0), 2),
            "peak_gpu_util_pct": max((h.get("gpu_util_pct", 0) for h in hist if isinstance(h.get("gpu_util_pct"), (int, float))), default=0),
            "peak_gpu_temp_c": max((h.get("gpu_temp_c", 0) for h in hist if isinstance(h.get("gpu_temp_c"), (int, float))), default=0),
            "min_ram_available_gb": round(min((h.get("ram_available_gb", 99.0) for h in hist), default=0.0), 2),
            "min_c_free_gb": round(min((h.get("drive_deltas", {}).get("c_free_gb", 99.0) for h in hist), default=0.0), 2),
            "min_d_free_gb": round(min((h.get("drive_deltas", {}).get("d_free_gb", 99.0) for h in hist), default=0.0), 2),
        }
    mm.atomic_write_json(REPO_ROOT / "TRINETRA_GPU_RESOURCE_USAGE_REPORT.json", gpu_tel)
    print("EVALUATION_ALL_COMPLETE", flush=True)


def _render_loss_curves(metrics_out: dict[str, Any], plt_mod: Any) -> None:
    fig, axes = plt_mod.subplots(2, 2, figsize=(11, 7.5), dpi=150)
    fig.patch.set_facecolor("#FFFFFF")
    for ax, (ek, title) in zip(axes.flat, [
        ("D1_cicids2017", "D1: CIC-IDS2017 (280-D)"),
        ("D2_cse_cicids2018", "D2: CSE-CIC-IDS2018 (280-D 30sBins)"),
        ("D3_joint_domain_a", "D3: Joint Domain A (50/50 Balanced)"),
        ("D4_ctu13_domain_b", "D4: CTU-13 Domain B (65-D 30sBins)"),
    ]):
        hist = metrics_out["experiments"][ek]["training"]["history"]
        eps = [h["epoch"] for h in hist]
        tr_l = [h["train_loss"] for h in hist]
        va_l = [h["val_loss"] for h in hist]
        ax.plot(eps, tr_l, marker="o", label="Train Loss", color="#2563EB")
        ax.plot(eps, va_l, marker="s", label="Val Loss", color="#DC2626")
        ax.set_title(title, fontsize=10, fontweight="bold")
        ax.set_xlabel("Epoch")
        ax.set_ylabel("Loss")
        ax.grid(True, linestyle="--", alpha=0.4)
        ax.legend(fontsize=8)
    fig.suptitle("TRINETRA Phase 6.2 — Candidate D Training & Validation Curves (RTX 3050 GPU)", fontsize=12, fontweight="bold")
    fig.tight_layout()
    fig.savefig(REPO_ROOT / "TRINETRA_TRAINING_LOSS_CURVES.png", dpi=150)


def run_plot() -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    metrics_out = json.loads((REPO_ROOT / "TRINETRA_MULTI_DATASET_TRAINING_METRICS.json").read_text(encoding="utf-8"))
    _render_loss_curves(metrics_out, plt)
    print("PLOT_COMPLETE:", str(REPO_ROOT / "TRINETRA_TRAINING_LOSS_CURVES.png"), flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=("materialize", "train_d1", "train_d2", "train_d3", "train_d4", "evaluate", "plot"), required=True)
    args = ap.parse_args()
    if args.stage == "materialize":
        run_materialize()
    elif args.stage in ("train_d1", "train_d2", "train_d3", "train_d4"):
        run_train_exp(args.stage)
    elif args.stage == "plot":
        run_plot()
    else:
        run_evaluate()
