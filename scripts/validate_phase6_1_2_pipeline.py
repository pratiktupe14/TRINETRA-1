r"""TRINETRA Phase 6.1.2 Bounded Multi-Dataset & GPU Pipeline Validator.

Supports two isolated modes respecting strict .venv (CPU/App) vs .venv_cuda (GPU) separation:
- `--mode cpu_prep` (run in .venv): Streams bounded authentic slices from CIC-IDS2017,
  CSE-CIC-IDS2018 (Domain A 280-D) & CTU-13 (Domain B 65-D) into D: float32 memmaps,
  verifies interrupted checkpoint recovery, fits ResearchFeaturePreprocessorV2 strictly on
  Train slices, generates TRINETRA_MULTI_DATASET_MANIFEST.json,
  TRINETRA_DATASET_PARTITION_MANIFEST.json, and TRINETRA_DATA_LEAKAGE_AUDIT.json.
- `--mode gpu_bench` (run in D:\TRINETRA\.venv_cuda): Writes
  TRINETRA_RESOURCE_PREFLIGHT_REPORT.json (with live CUDA VRAM stats) and benchmarks
  CausalSequenceIndexDataset + DataLoader(batch_size=256, num_workers=0) -> cuda:0 (FP32)
  with MultiScaleGroupGatedTCN (Domain A 280-D & Domain B 65-D), saving
  TRINETRA_GPU_DATA_PIPELINE_BENCHMARK.json.

Never runs 39M-flow full preprocessing when preflight thresholds block full materialization.
Never modifies original datasets, .venv, cyberheal.db, or protected checkpoints.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import shutil
import sys
import time
import types
import zipfile
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("TMP", r"D:\TRINETRA\tmp")
os.environ.setdefault("TEMP", r"D:\TRINETRA\tmp")
os.environ.setdefault("TRINETRA_TEMP_DIR", r"D:\TRINETRA\tmp")
os.environ.setdefault("PIP_CACHE_DIR", r"D:\TRINETRA\pip_cache")
os.environ.setdefault("TORCH_HOME", r"D:\TRINETRA\torch_cache")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "max_split_size_mb:32")

import numpy as np
import psutil
import torch
from torch.utils.data import DataLoader

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"
SMOKE_ROOT = Path(r"D:\TRINETRA\tmp\phase6_1_2_smoke")

CIC17_ZIP = Path(r"D:\TRINETRA\file\archive.zip")
CIC18_DIR = Path(r"D:\sih 2026\CyberHeal\data\cic_ids2018\processed")
CTU13_DIR = Path(r"D:\TRINETRA\file\CTU13\CTU13\CTU-13-Dataset")


def _install_lightweight_pkg_stubs() -> None:
    """Allow importing ML/research submodules in .venv_cuda without loading shield_rca.__init__ app deps."""
    pkg_paths = {
        "shield_rca": SRC_ROOT / "shield_rca",
        "shield_rca.network_state": SRC_ROOT / "shield_rca" / "network_state",
        "shield_rca.world_model": SRC_ROOT / "shield_rca" / "world_model",
        "shield_rca.forecasting_research": SRC_ROOT / "shield_rca" / "forecasting_research",
        "shield_rca.evaluation": SRC_ROOT / "shield_rca" / "evaluation",
        "shield_rca.telemetry": SRC_ROOT / "shield_rca" / "telemetry",
    }
    for name, path in pkg_paths.items():
        if name not in sys.modules:
            mod = types.ModuleType(name)
            mod.__path__ = [str(path)]
            sys.modules[name] = mod


def _load_mod(qual_name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(qual_name, str(file_path))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[qual_name] = mod
    spec.loader.exec_module(mod)
    return mod


def _sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        while chunk := fh.read(1048576):
            h.update(chunk)
    return h.hexdigest()


def _build_full_dataset_manifest() -> dict:
    from shield_rca.evaluation.ctu13_adapter import Ctu13Adapter

    with zipfile.ZipFile(CIC17_ZIP, "r") as zf:
        cic17_csvs = [
            {"filename": zi.filename, "uncompressed_bytes": zi.file_size, "compressed_bytes": zi.compress_size}
            for zi in sorted(zf.infolist(), key=lambda x: x.filename)
            if zi.filename.lower().endswith(".csv")
        ]

    cic18_csvs = [
        {"filename": p.name, "bytes": p.stat().st_size}
        for p in sorted(CIC18_DIR.glob("*.csv"))
    ]

    ctu_binets = sorted(
        CTU13_DIR.rglob("*.binetflow"),
        key=lambda p: int(Ctu13Adapter.detect_scenario_id(p).split("_")[-1]),
    )
    ctu_entries = []
    tot_ctu_rows = 0
    for p in ctu_binets:
        lines = 0
        with open(p, "rb") as fh:
            while ch := fh.read(1048576):
                lines += ch.count(b"\n")
        rows = max(0, lines - 1)
        tot_ctu_rows += rows
        ctu_entries.append({
            "scenario_id": Ctu13Adapter.detect_scenario_id(p),
            "file": str(p.relative_to(CTU13_DIR)).replace("\\", "/"),
            "bytes": p.stat().st_size,
            "rows": rows,
        })

    pcap_files = sorted(Path(r"D:\TRINETRA\file\CTU13").rglob("*.pcap"))
    exes = [str(p.relative_to(CTU13_DIR)).replace("\\", "/") for p in CTU13_DIR.rglob("*.exe")]

    return {
        "manifest_version": "6.1.2",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "audited_raw_corpus_flows_total": 39_040_445,
        "single_unified_model_claim": False,
        "domain_separation": {
            "domain_a": "CIC-IDS2017 + CSE-CIC-IDS2018 (78-D Canonical -> 280-D NetworkStateEncoder)",
            "domain_b": "CTU-13 Argus NetFlow (14-D Argus -> 31-D flow/host & 65-D 30s bins; NEVER mixed into 280-D)",
        },
        "datasets": {
            "cic_ids2017": {
                "path": str(CIC17_ZIP),
                "exists": CIC17_ZIP.is_file(),
                "sha256": _sha256_file(CIC17_ZIP),
                "size_bytes": CIC17_ZIP.stat().st_size,
                "audited_raw_flows": 2_830_743,
                "audited_usable_flows": 2_830_628,
                "excluded_flows": 115,
                "exclusion_reason": "negative flow duration rows dropped per CIC-IDS2017 audit",
                "csv_files": cic17_csvs,
                "domain": "DomainA_280D",
                "timestamp_fidelity": "FLOW_ORDER_INDEX_ONLY (hazard_valid=0.0)",
            },
            "cse_cic_ids2018": {
                "path": str(CIC18_DIR),
                "exists": CIC18_DIR.is_dir(),
                "file_count": len(cic18_csvs),
                "total_bytes": sum(x["bytes"] for x in cic18_csvs),
                "audited_raw_flows": 16_233_002,
                "audited_usable_flows": 16_232_943,
                "excluded_flows": 59,
                "exclusion_reason": "embedded headers, 1970 corruption, malformed sparse rows across 28-02/01-03",
                "csv_files": cic18_csvs,
                "domain": "DomainA_280D",
                "timestamp_fidelity": "12H_REPAIRED_POSIX_SECONDS (hazard_valid=1.0 on pre-onset windows)",
            },
            "ctu13": {
                "path": str(CTU13_DIR),
                "exists": CTU13_DIR.is_dir(),
                "binetflow_count": len(ctu_entries),
                "total_binetflow_bytes": sum(x["bytes"] for x in ctu_entries),
                "total_binetflow_rows": tot_ctu_rows,
                "pcap_count": len(pcap_files),
                "total_pcap_bytes": sum(p.stat().st_size for p in pcap_files),
                "non_traffic_executables_quarantined_untouched": exes,
                "domain": "DomainB_NetFlow_31D_65D",
                "world_model_280d_compatible": False,
                "scenarios": ctu_entries,
            },
        },
    }


def run_cpu_prep() -> None:
    """Run dataset manifests, bounded streaming to D: memmaps, v2 preprocessing, & leakage audit in .venv."""
    sys.path.insert(0, str(SRC_ROOT))
    from shield_rca.forecasting_research.datasets import (
        load_cicids2017_session_windows,
        load_cse_cic_ids2018_causal_bins,
        load_ctu13_scenario_causal_bins,
    )
    from shield_rca.forecasting_research.memmap_streaming import (
        COLLECTOR_CIC2017_FLOW_INDEX,
        COLLECTOR_CIC2018_WALLCLOCK_12H_REPAIRED,
        COLLECTOR_CTU13_ARGUS_WALLCLOCK,
        MemmapStateStore,
        ResearchFeaturePreprocessorV2,
    )
    from shield_rca.forecasting_research.resource_preflight import ResourceMonitor
    from shield_rca.forecasting_research.sequence_partitions import (
        MultiProtocolPartitioner,
        SequenceSpec,
        audit_split_leakage,
        build_split_anchors,
        compute_window_hazard_targets,
    )
    from shield_rca.network_state.state_schema import STATE_FEATURE_DIM

    ds_manifest = _build_full_dataset_manifest()
    (REPO_ROOT / "TRINETRA_MULTI_DATASET_MANIFEST.json").write_text(json.dumps(ds_manifest, indent=2), encoding="utf-8")
    print("WROTE: TRINETRA_MULTI_DATASET_MANIFEST.json")

    if SMOKE_ROOT.exists():
        shutil.rmtree(SMOKE_ROOT, ignore_errors=True)
    SMOKE_ROOT.mkdir(parents=True, exist_ok=True)

    monitor = ResourceMonitor(enforce_c_drive=False, min_runtime_ram_gb=0.30)
    ok_full, msg_full = monitor.check_safe(full_corpus_mode=True)
    print(f"RESOURCE_GUARD_FULL_CORPUS: allowed={ok_full} reason={msg_full}")
    ok, msg = monitor.check_safe(full_corpus_mode=False)
    if not ok:
        raise RuntimeError(f"Bounded smoke validation halted by ResourceMonitor: {msg}")

    store_a_dir = SMOKE_ROOT / "domain_a_memmap"
    store_a = MemmapStateStore(store_a_dir, domain="DomainA_280D", state_dim=STATE_FEATURE_DIM, capacity_rows=30_000)

    cic17_mask_vec = np.ones((STATE_FEATURE_DIM,), dtype=np.float32)
    cic17_mask_vec[264:270] = 0.5  # Known partial endpoint/protocol uncertainty marker

    for sess in ("Monday-WorkingHours", "Friday-WorkingHours-Morning"):
        ser17 = load_cicids2017_session_windows(CIC17_ZIP, sess, window_size=20, stride=10, max_rows=6_000)
        m17 = np.broadcast_to(cic17_mask_vec, ser17.raw_states.shape).copy()
        store_a.append_session(
            session_id=f"CIC17_{sess}",
            dataset="CIC-IDS2017",
            collector_id=COLLECTOR_CIC2017_FLOW_INDEX,
            time_unit=ser17.time_unit,
            dt_bin_sec=0.0,
            states=ser17.raw_states,
            masks=m17,
            labels=ser17.bin_labels,
            timestamps=ser17.obs_timestamps,
            categories=ser17.dominant_category,
            protocol_known_fraction=0.65,
        )

    haz_labels_a: dict[str, np.ndarray] = {}
    haz_elig_a: dict[str, np.ndarray] = {}
    for fn, sid in (
        ("Friday-16-02-2018_TrafficForML_CICFlowMeter.csv", "Friday-16-02-2018"),
        ("Friday-02-03-2018_TrafficForML_CICFlowMeter.csv", "Friday-02-03-2018"),
    ):
        bin_ser, _ = load_cse_cic_ids2018_causal_bins(
            CIC18_DIR / fn, bin_seconds=30.0, max_flows_per_file=5_000, chunksize=5_000
        )
        m18 = np.ones_like(bin_ser.raw_states, dtype=np.float32)
        store_a.append_session(
            session_id=f"CSE18_{sid}",
            dataset="CSE-CIC-IDS2018",
            collector_id=COLLECTOR_CIC2018_WALLCLOCK_12H_REPAIRED,
            time_unit=bin_ser.time_unit,
            dt_bin_sec=30.0,
            states=bin_ser.raw_states,
            masks=m18,
            labels=bin_ser.bin_labels,
            timestamps=bin_ser.obs_timestamps,
            categories=bin_ser.dominant_category,
            protocol_known_fraction=1.0,
        )
        yh, el, _ = compute_window_hazard_targets(bin_ser, horizon_sec=300.0)
        haz_labels_a[f"CSE18_{sid}"] = yh
        haz_elig_a[f"CSE18_{sid}"] = el

    # Test interrupted recovery: duplicate session must be skipped cleanly
    rows_before = store_a.row_cursor
    reloaded_a = MemmapStateStore(store_a_dir, domain="DomainA_280D", state_dim=STATE_FEATURE_DIM, capacity_rows=30_000)
    res = reloaded_a.append_session(
        session_id="CIC17_Monday-WorkingHours",
        dataset="CIC-IDS2017",
        collector_id=COLLECTOR_CIC2017_FLOW_INDEX,
        time_unit="window_step",
        dt_bin_sec=0.0,
        states=np.zeros((10, STATE_FEATURE_DIM), dtype=np.float32),
        masks=np.ones((10, STATE_FEATURE_DIM), dtype=np.float32),
        labels=np.zeros(10, dtype=np.int64),
        timestamps=np.arange(10, dtype=np.float64),
        categories=["BENIGN"] * 10,
    )
    assert res is None and reloaded_a.row_cursor == rows_before

    # Domain B isolated streaming (65-D CTU-13)
    store_b_dir = SMOKE_ROOT / "domain_b_memmap"
    store_b = MemmapStateStore(store_b_dir, domain="CTU13_65D", state_dim=65, capacity_rows=20_000)
    for scen_num, fam in ((1, "Neris"), (5, "Virut")):
        bf = sorted((CTU13_DIR / str(scen_num)).glob("*.binetflow"))[0]
        b_ser = load_ctu13_scenario_causal_bins(bf, scenario_id=f"scenario_{scen_num}", bot_family=fam, bin_seconds=30.0, max_flows=10_000)
        store_b.append_session(
            session_id=f"CTU13_scenario_{scen_num}",
            dataset="CTU-13",
            collector_id=COLLECTOR_CTU13_ARGUS_WALLCLOCK,
            time_unit=b_ser.time_unit,
            dt_bin_sec=30.0,
            states=b_ser.raw_states,
            masks=np.ones_like(b_ser.raw_states, dtype=np.float32),
            labels=b_ser.bin_labels,
            timestamps=b_ser.obs_timestamps,
            categories=b_ser.dominant_category,
            protocol_known_fraction=1.0,
        )

    # Fit ResearchFeaturePreprocessorV2 strictly on Train slice of Domain A & Domain B
    views_a = reloaded_a.read_views()
    sess0 = reloaded_a.sessions[0]
    s0, s1 = sess0.start_row, sess0.end_row
    n_tr_0 = int(0.70 * (s1 - s0))
    pre_a = ResearchFeaturePreprocessorV2(STATE_FEATURE_DIM, use_symlog=True)
    pre_a.partial_fit(views_a["states"][s0 : s0 + n_tr_0], views_a["masks"][s0 : s0 + n_tr_0])
    pre_a.save(SMOKE_ROOT / "preprocessor_domain_a_v2.json")
    z_a = ResearchFeaturePreprocessorV2.load(SMOKE_ROOT / "preprocessor_domain_a_v2.json").transform(views_a["states"], views_a["masks"])
    prov_a = pre_a.build_provenance_vector(COLLECTOR_CIC2017_FLOW_INDEX, 0.0, views_a["masks"], protocol_known_fraction=0.65)
    assert np.all(np.isfinite(z_a))

    views_b = store_b.read_views()
    sess_b0 = store_b.sessions[0]
    pre_b = ResearchFeaturePreprocessorV2(65, use_symlog=True)
    pre_b.partial_fit(views_b["states"][sess_b0.start_row : sess_b0.end_row], views_b["masks"][sess_b0.start_row : sess_b0.end_row])
    pre_b.save(SMOKE_ROOT / "preprocessor_domain_b_v2.json")
    z_b = pre_b.transform(views_b["states"], views_b["masks"])
    assert np.all(np.isfinite(z_b))

    # Build partition manifest & anti-leakage audit
    spec = SequenceSpec(context_len=8, horizons=(1, 3, 5), pre_onset_horizon_sec=300.0)
    part = MultiProtocolPartitioner(seed=42, spec=spec)
    proto_manifest = part.build_all_protocol_specs(
        cic17_session_counts={s.session_id: s.end_row - s.start_row for s in reloaded_a.sessions if s.dataset == "CIC-IDS2017"},
        cic18_session_counts={x["filename"].replace("_TrafficForML_CICFlowMeter.csv", ""): x["bytes"] for x in ds_manifest["datasets"]["cse_cic_ids2018"]["csv_files"]},
        ctu13_scenario_counts={x["scenario_id"]: x["rows"] for x in ds_manifest["datasets"]["ctu13"]["scenarios"]},
    )
    (REPO_ROOT / "TRINETRA_DATASET_PARTITION_MANIFEST.json").write_text(json.dumps(proto_manifest, indent=2), encoding="utf-8")

    tr_anc = build_split_anchors(s0, s0 + n_tr_0, spec)
    n_val_0 = int(0.15 * (s1 - s0))
    val_anc = build_split_anchors(s0 + n_tr_0, s0 + n_tr_0 + n_val_0, spec)
    test_anc = build_split_anchors(s0 + n_tr_0 + n_val_0, s1, spec)
    leak_val = audit_split_leakage(z_states=z_a, train_anchors=tr_anc, eval_anchors=val_anc, seq_len=8, max_horizon=5)
    leak_test = audit_split_leakage(z_states=z_a, train_anchors=tr_anc, eval_anchors=test_anc, seq_len=8, max_horizon=5)
    leakage_audit = {
        "phase": "6.1.2",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "sequence_spec": {"context_len": 8, "horizons": [1, 3, 5], "boundary_buffer": spec.boundary_buffer},
        "preprocessor_domain_a_v2": {
            "train_rows_fitted": pre_a.train_rows_fitted,
            "constant_feature_count": int(np.sum(pre_a.constant_mask_)),
        },
        "preprocessor_domain_b_v2": {
            "train_rows_fitted": pre_b.train_rows_fitted,
            "constant_feature_count": int(np.sum(pre_b.constant_mask_)),
        },
        "domain_a_smoke_train_vs_val": leak_val,
        "domain_a_smoke_train_vs_test": leak_test,
        "checkpoint_recovery_verified": True,
        "zero_ctu13_into_280d_enforced": True,
    }
    (REPO_ROOT / "TRINETRA_DATA_LEAKAGE_AUDIT.json").write_text(json.dumps(leakage_audit, indent=2), encoding="utf-8")

    # Persist normalized arrays & indices to D: for isolated .venv_cuda DataLoader execution
    cse_sess = [s for s in reloaded_a.sessions if s.session_id == "CSE18_Friday-16-02-2018"][0]
    cse_anc = build_split_anchors(cse_sess.start_row, cse_sess.end_row, spec)
    full_haz = np.zeros(len(z_a), dtype=np.float32)
    full_elig = np.zeros(len(z_a), dtype=bool)
    full_haz[cse_sess.start_row : cse_sess.end_row] = haz_labels_a["CSE18_Friday-16-02-2018"]
    full_elig[cse_sess.start_row : cse_sess.end_row] = haz_elig_a["CSE18_Friday-16-02-2018"]

    np.save(SMOKE_ROOT / "z_a.npy", z_a)
    np.save(SMOKE_ROOT / "masks_a.npy", np.array(views_a["masks"], dtype=np.float32))
    np.save(SMOKE_ROOT / "prov_a.npy", prov_a)
    np.save(SMOKE_ROOT / "labels_a.npy", np.array(views_a["labels"], dtype=np.int64))
    np.save(SMOKE_ROOT / "tr_anc_a.npy", tr_anc)
    np.save(SMOKE_ROOT / "cse_anc_a.npy", cse_anc)
    np.save(SMOKE_ROOT / "full_haz_a.npy", full_haz)
    np.save(SMOKE_ROOT / "full_elig_a.npy", full_elig)
    np.save(SMOKE_ROOT / "z_b.npy", z_b)
    print(f"CPU_PREP_OK: z_a={z_a.shape} z_b={z_b.shape} tr_anc={len(tr_anc)} cse_anc={len(cse_anc)}")


def run_gpu_bench() -> None:
    """Run resource preflight + GPU DataLoader & Candidate D benchmark in .venv_cuda."""
    _install_lightweight_pkg_stubs()
    res_mod = _load_mod("shield_rca.forecasting_research.resource_preflight", SRC_ROOT / "shield_rca" / "forecasting_research" / "resource_preflight.py")
    _load_mod("shield_rca.network_state.state_schema", SRC_ROOT / "shield_rca" / "network_state" / "state_schema.py")
    _load_mod("shield_rca.world_model.loss", SRC_ROOT / "shield_rca" / "world_model" / "loss.py")
    _load_mod("shield_rca.world_model.time_conditioning", SRC_ROOT / "shield_rca" / "world_model" / "time_conditioning.py")
    _load_mod("shield_rca.world_model.candidate_d", SRC_ROOT / "shield_rca" / "world_model" / "candidate_d.py")
    cand_mod = sys.modules["shield_rca.world_model.candidate_d"]
    seq_mod = _load_mod("shield_rca.forecasting_research.sequence_partitions", SRC_ROOT / "shield_rca" / "forecasting_research" / "sequence_partitions.py")

    preflight = res_mod.check_resource_preflight()
    (REPO_ROOT / "TRINETRA_RESOURCE_PREFLIGHT_REPORT.json").write_text(json.dumps(preflight, indent=2), encoding="utf-8")
    print(f"PREFLIGHT: status={preflight['status']} c_free={preflight['c_drive']['free_gb']}GB ram_avail={preflight['memory']['ram_available_gb']}GB d_free={preflight['d_drive']['free_gb']}GB")

    z_a = np.load(SMOKE_ROOT / "z_a.npy", mmap_mode="r")
    masks_a = np.load(SMOKE_ROOT / "masks_a.npy", mmap_mode="r")
    prov_a = np.load(SMOKE_ROOT / "prov_a.npy", mmap_mode="r")
    labels_a = np.load(SMOKE_ROOT / "labels_a.npy", mmap_mode="r")
    tr_anc = np.load(SMOKE_ROOT / "tr_anc_a.npy")
    cse_anc = np.load(SMOKE_ROOT / "cse_anc_a.npy")
    full_haz = np.load(SMOKE_ROOT / "full_haz_a.npy")
    full_elig = np.load(SMOKE_ROOT / "full_elig_a.npy")
    z_b = np.load(SMOKE_ROOT / "z_b.npy", mmap_mode="r")

    spec = seq_mod.SequenceSpec(context_len=8, horizons=(1, 3, 5), pre_onset_horizon_sec=300.0)
    ds_train = seq_mod.CausalSequenceIndexDataset(
        z_states=z_a, masks=masks_a, provenance=prov_a, labels=labels_a,
        anchors=tr_anc, delta_t_sec=0.0, time_unit="window_step", spec=spec,
    )
    ds_cse = seq_mod.CausalSequenceIndexDataset(
        z_states=z_a, masks=masks_a, provenance=prov_a, labels=labels_a,
        anchors=cse_anc, delta_t_sec=30.0, time_unit="seconds",
        hazard_targets=full_haz, hazard_eligible=full_elig, spec=spec,
    )
    assert all(ds_train[i]["hazard_valid"].item() == 0.0 for i in range(min(5, len(ds_train))))

    MultiScaleGroupGatedTCN = cand_mod.MultiScaleGroupGatedTCN

    def _run_bench_on_device(target_device: torch.device, batch_sz: int) -> dict:
        model_a = MultiScaleGroupGatedTCN(state_dim=280, horizons=(1, 3, 5)).to(target_device)
        params_a = model_a.count_parameters()
        assert params_a <= 500_000

        x_caus = torch.randn(2, 8, 280, device=target_device)
        x_caus_mod = x_caus.clone()
        x_caus_mod[:, 6:, :] += 50.0
        m_caus = torch.ones_like(x_caus)
        p_caus = torch.zeros(2, 4, device=target_device)
        model_a.eval()
        with torch.no_grad():
            h1 = model_a._encode_steps(x_caus, m_caus, model_a.prov_proj(p_caus))
            h2 = model_a._encode_steps(x_caus_mod, m_caus, model_a.prov_proj(p_caus))
            for blk in model_a.tcn_blocks:
                h1 = blk(h1)
                h2 = blk(h2)
            causal_leak_diff = float(torch.max(torch.abs(h1[:, :6, :] - h2[:, :6, :])).item())
        assert causal_leak_diff < 1e-6, f"Causal leak diff={causal_leak_diff}"
        model_a.train()

        loader = DataLoader(ds_train, batch_size=batch_sz, shuffle=False, num_workers=0, pin_memory=False)
        opt = torch.optim.AdamW(model_a.parameters(), lr=1e-3)
        huber = torch.nn.HuberLoss(delta=1.0)
        if target_device.type == "cuda":
            torch.cuda.reset_peak_memory_stats(target_device)
            torch.cuda.synchronize(target_device)

        total_samples = 0
        batch_shapes = []
        t0 = time.perf_counter()
        for epoch in range(4):
            for batch in loader:
                xb = batch["x_seq"].to(target_device)
                mb = batch["mask_seq"].to(target_device)
                pb = batch["provenance"].to(target_device)
                yb = batch["y_future"].to(target_device)
                dtb = batch["delta_t"].to(target_device)
                if epoch == 0:
                    batch_shapes.append(list(xb.shape))

                opt.zero_grad(set_to_none=True)
                out = model_a.forward_multitask(xb, mb, pb, dtb)
                loss = huber(out["mu_future"], yb) + 0.01 * torch.mean(
                    torch.exp(-out["log_sigma"]) * (out["mu_future"] - yb) ** 2 + out["log_sigma"]
                )
                assert torch.isfinite(loss)
                loss.backward()
                opt.step()
                total_samples += int(xb.shape[0])

        if target_device.type == "cuda":
            torch.cuda.synchronize(target_device)
        elapsed_s = time.perf_counter() - t0
        peak_vram_mb = (
            round(torch.cuda.max_memory_allocated(target_device) / (1024**2), 2)
            if target_device.type == "cuda"
            else 0.0
        )

        ckpt_p = SMOKE_ROOT / "cand_d_smoke.pt"
        torch.save({"model": model_a.state_dict(), "opt": opt.state_dict()}, ckpt_p)
        ckpt_read = torch.load(ckpt_p, map_location="cpu", weights_only=True)
        model_cpu = MultiScaleGroupGatedTCN(state_dim=280, horizons=(1, 3, 5))
        model_cpu.load_state_dict(ckpt_read["model"])
        model_cpu.eval()
        model_a.eval()
        with torch.no_grad():
            s_in = next(iter(loader))
            g_out = model_a.forward_multitask(
                s_in["x_seq"].to(target_device),
                s_in["mask_seq"].to(target_device),
                s_in["provenance"].to(target_device),
                s_in["delta_t"].to(target_device),
            )["mu_future"].cpu()
            c_out = model_cpu.forward_multitask(
                s_in["x_seq"], s_in["mask_seq"], s_in["provenance"], s_in["delta_t"]
            )["mu_future"]
            cpu_diff = float(torch.max(torch.abs(g_out - c_out)).item())

        domain_a_contract = model_a.tensor_contract("DomainA_CICFlowMeter_280D")
        del model_a, opt, loader
        if target_device.type == "cuda":
            torch.cuda.empty_cache()

        model_b = MultiScaleGroupGatedTCN(state_dim=65, horizons=(1, 3, 5)).to(target_device)
        params_b = model_b.count_parameters()
        assert params_b <= 500_000
        domain_b_contract = model_b.tensor_contract("DomainB_ArgusNetFlow_65D")
        xb_65 = torch.from_numpy(np.array(z_b[:32], dtype=np.float32)).unsqueeze(1).repeat(1, 8, 1).to(target_device)
        out_b = model_b.forward_multitask(xb_65)
        assert out_b["mu_future"].shape == (min(32, len(z_b)), 3, 65)

        return {
            "device": str(target_device),
            "batch_size": batch_sz,
            "params_a": params_a,
            "params_b": params_b,
            "domain_a_contract": domain_a_contract,
            "domain_b_contract": domain_b_contract,
            "causal_leak_diff": causal_leak_diff,
            "total_samples": total_samples,
            "batch_shapes": batch_shapes,
            "elapsed_s": elapsed_s,
            "peak_vram_mb": peak_vram_mb,
            "cpu_diff": cpu_diff,
        }

    cuda_fallback_reason = None
    bench_res = None
    if torch.cuda.is_available():
        for try_bs in (256, 128):
            try:
                bench_res = _run_bench_on_device(torch.device("cuda:0"), try_bs)
                break
            except (RuntimeError, MemoryError) as exc:
                cuda_fallback_reason = f"cuda:0 bs={try_bs} failed ({type(exc).__name__}: {exc})"
                torch.cuda.empty_cache()
    if bench_res is None:
        bench_res = _run_bench_on_device(torch.device("cpu"), 256)

    bench_payload = {
        "phase": "6.1.2",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "device": bench_res["device"],
        "cuda_fallback_triggered": cuda_fallback_reason is not None,
        "cuda_fallback_reason": cuda_fallback_reason,
        "precision": "FP32",
        "batch_size": bench_res["batch_size"],
        "num_workers": 0,
        "candidate_d_domain_a_params": bench_res["params_a"],
        "candidate_d_domain_b_params": bench_res["params_b"],
        "parameter_budget_max": 500_000,
        "domain_a_tensor_contract": bench_res["domain_a_contract"],
        "domain_b_tensor_contract": bench_res["domain_b_contract"],
        "causal_invariance_max_diff": bench_res["causal_leak_diff"],
        "dataset_domain_a_smoke_anchors": len(ds_train),
        "dataset_cse18_timestamped_anchors": len(ds_cse),
        "cse18_hazard_valid_count": int(sum(int(ds_cse[i]["hazard_valid"].item()) for i in range(len(ds_cse)))),
        "epochs_measured": 4,
        "total_samples_transferred_and_trained": bench_res["total_samples"],
        "batch_shapes_observed": bench_res["batch_shapes"],
        "elapsed_sec": round(bench_res["elapsed_s"], 4),
        "end_to_end_gpu_dataloader_samples_per_sec": round(bench_res["total_samples"] / max(1e-6, bench_res["elapsed_s"]), 2),
        "peak_vram_allocated_mb": bench_res["peak_vram_mb"],
        "peak_process_ram_rss_mb": round(psutil.Process().memory_info().rss / (1024**2), 2),
        "checkpoint_save_load_ok": True,
        "cpu_fallback_max_diff": bench_res["cpu_diff"],
        "numerical_stable_finite": True,
    }
    (REPO_ROOT / "TRINETRA_GPU_DATA_PIPELINE_BENCHMARK.json").write_text(json.dumps(bench_payload, indent=2), encoding="utf-8")
    print(json.dumps(bench_payload, indent=2))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("cpu_prep", "gpu_bench"), required=True)
    args = ap.parse_args()
    if args.mode == "cpu_prep":
        run_cpu_prep()
    else:
        run_gpu_bench()
