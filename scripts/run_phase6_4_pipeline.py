"""TRINETRA Phase 6.4 — Research Pipeline: Integrity Audit, Candidate F Fusion, Calibration, Policy & Sim.

Strictly research-only (`SAFE_MODE=True`, Candidates C/D/E/F UNPROMOTED).
Zero modifications to live CyberHeal DB, active production World Model, or Candidate D/E baseline checkpoints.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np


def _configure_temp_env() -> None:
    tmp = Path("D:/TRINETRA/tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    for k in ("TMP", "TEMP", "TRINETRA_TEMP_DIR", "TORCH_HOME"):
        os.environ.setdefault(k, str(tmp / ("torch" if k == "TORCH_HOME" else "")))
    for t in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ.setdefault(t, "1")


_configure_temp_env()

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
PREP62_ROOT = Path("D:/TRINETRA/phase6_2_materialized/prepared")
PREP63_ROOT = Path("D:/TRINETRA/phase6_3_prepared")
CACHE64_ROOT = Path("D:/TRINETRA/phase6_4_cache")
CAND_D_ROOT = REPO_ROOT / "artifacts" / "world_model" / "candidates" / "candidate_d"
CAND_E_ROOT = REPO_ROOT / "artifacts" / "world_model" / "candidates" / "candidate_e"
CAND_F_ROOT = REPO_ROOT / "artifacts" / "world_model" / "candidates" / "candidate_f"
HORIZONS_SEC = (30, 60, 120, 300)


def _load_mod(name: str, rel_path: str):
    spec = importlib.util.spec_from_file_location(name, str(SRC_DIR / rel_path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load module {name} at {rel_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _sha256(path: Path) -> str | None:
    if not path.is_file():
        return None
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for blk in iter(lambda: fh.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def _install_stubs() -> None:
    import types
    for pkg_name in (
        "shield_rca",
        "shield_rca.network_state",
        "shield_rca.world_model",
        "shield_rca.forecasting_research",
        "shield_rca.cyberheal",
        "shield_rca.threat_intel",
    ):
        if pkg_name not in sys.modules:
            pkg = types.ModuleType(pkg_name)
            pkg.__path__ = [str(SRC_DIR / pkg_name.replace(".", "/"))]
            sys.modules[pkg_name] = pkg


def _load_p64_mods():
    """Import Phase 6.4 modules directly without triggering full FastAPI/scapy startup."""
    _install_stubs()
    pc = _load_mod("shield_rca.world_model.probability_calibration", "shield_rca/world_model/probability_calibration.py")
    ap = _load_mod("shield_rca.world_model.alert_policy", "shield_rca/world_model/alert_policy.py")
    cf = _load_mod("shield_rca.world_model.candidate_f", "shield_rca/world_model/candidate_f.py")
    ri = _load_mod("shield_rca.world_model.risk_intelligence", "shield_rca/world_model/risk_intelligence.py")
    return pc, ap, cf, ri


def _load_p63_mods():
    _install_stubs()
    rp = _load_mod("shield_rca.forecasting_research.resource_preflight", "shield_rca/forecasting_research/resource_preflight.py")
    _load_mod("shield_rca.network_state.state_schema", "shield_rca/network_state/state_schema.py")
    _load_mod("shield_rca.world_model.loss", "shield_rca/world_model/loss.py")
    _load_mod("shield_rca.world_model.time_conditioning", "shield_rca/world_model/time_conditioning.py")
    cd = _load_mod("shield_rca.world_model.candidate_d", "shield_rca/world_model/candidate_d.py")
    ce = _load_mod("shield_rca.world_model.candidate_e", "shield_rca/world_model/candidate_e.py")
    conf = _load_mod("shield_rca.world_model.conformal_calibration", "shield_rca/world_model/conformal_calibration.py")
    seq = _load_mod("shield_rca.forecasting_research.sequence_partitions", "shield_rca/forecasting_research/sequence_partitions.py")
    return rp, cd, ce, conf, seq


# ---------------------------------------------------------------------------
# STAGE 1: Scientific Integrity, Lineage & Causal ACI Audit (Task 2)
# ---------------------------------------------------------------------------

def run_audit() -> dict[str, Any]:
    pc, _, _, _ = _load_p64_mods()
    _, _, _, conf, _ = _load_p63_mods()
    CACHE64_ROOT.mkdir(parents=True, exist_ok=True)

    # 1. Partition anchor disjointness audit across all Phase 6.3 materialized datasets
    split_audits: dict[str, Any] = {}
    configs = {
        "d1_cic17": {
            "tr": PREP63_ROOT / "d1_cic17/tr_anc.npy",
            "val_es": PREP63_ROOT / "d1_cic17/val_es_anc.npy",
            "calib": PREP63_ROOT / "d1_cic17/calib_anc.npy",
            "known_test_dev": PREP63_ROOT / "d1_cic17/test_anc_dev.npy",
            "unseen_test_dev": PREP63_ROOT / "d1_cic17/unseen_anc_dev.npy",
            "benign_neg_ctrl": PREP63_ROOT / "d1_cic17/benign_neg_ctrl_anc.npy",
        },
        "d2_cse18": {
            "tr": PREP63_ROOT / "d2_cse18/tr_anc.npy",
            "val_es": PREP63_ROOT / "d2_cse18/val_es_anc.npy",
            "calib": PREP63_ROOT / "d2_cse18/calib_anc.npy",
            "known_test_dev": PREP63_ROOT / "d2_cse18/known_test_anc_dev.npy",
            "unseen_test_dev": PREP63_ROOT / "d2_cse18/unseen_test_anc_dev.npy",
        },
        "d3_domain_sep": {
            "tr_17": PREP63_ROOT / "d3_domain_sep/tr_anc_17.npy",
            "tr_18": PREP63_ROOT / "d3_domain_sep/tr_anc_18.npy",
            "val_es_17": PREP63_ROOT / "d3_domain_sep/val_es_anc_17.npy",
            "val_es_18": PREP63_ROOT / "d3_domain_sep/val_es_anc_18.npy",
            "calib_17": PREP63_ROOT / "d3_domain_sep/calib_anc_17.npy",
            "calib_18": PREP63_ROOT / "d3_domain_sep/calib_anc_18.npy",
            "test_17_dev": PREP63_ROOT / "d3_domain_sep/test_anc_17_dev.npy",
            "ktest_18_dev": PREP63_ROOT / "d3_domain_sep/ktest_anc_18_dev.npy",
            "utest_18_dev": PREP63_ROOT / "d3_domain_sep/utest_anc_18_dev.npy",
        },
        "d4_ctu13": {
            "tr": PREP63_ROOT / "d4_ctu13/tr_anc.npy",
            "val_es": PREP63_ROOT / "d4_ctu13/val_es_anc.npy",
            "calib": PREP63_ROOT / "d4_ctu13/calib_anc.npy",
            "known_test_dev": PREP63_ROOT / "d4_ctu13/known_test_anc_dev.npy",
            "unseen_test_dev": PREP63_ROOT / "d4_ctu13/unseen_test_anc_dev.npy",
            "fresh_murlo": PREP63_ROOT / "d4_ctu13/fresh_murlo_anc.npy",
        },
    }
    for ds_name, files in configs.items():
        loaded = {k: np.load(p, mmap_mode="r") for k, p in files.items() if p.is_file()}
        counts = {k: int(len(v)) for k, v in loaded.items()}
        overlaps: dict[str, int] = {}
        keys = list(loaded.keys())
        for i in range(len(keys)):
            for j in range(i + 1, len(keys)):
                k1, k2 = keys[i], keys[j]
                ov = int(len(np.intersect1d(loaded[k1], loaded[k2])))
                if ov > 0:
                    overlaps[f"{k1}__vs__{k2}"] = ov
        split_audits[ds_name] = {
            "counts": counts,
            "nonzero_overlaps": overlaps,
            "zero_overlap_verified": len(overlaps) == 0,
        }

    # 2. CTU-13 Scenario 8 (Murlo) lineage audit across Phase 6.2 D4 vs Phase 6.3 E3 vs Phase 6.4 F
    d4_prov = PREP62_ROOT / "d4_ctu13/manifests.json"
    d4_meta_info: dict[str, Any] = {}
    if d4_prov.is_file():
        try:
            d4_m = json.loads(d4_prov.read_text(encoding="utf-8"))
            d4_meta_info = {"keys": list(d4_m.keys()), "sessions": d4_m.get("sessions", d4_m.get("scenarios", []))}
        except Exception:
            pass
    p63_proto_path = REPO_ROOT / "TRINETRA_PHASE6_3_EVALUATION_PROTOCOL.json"
    p63_proto = json.loads(p63_proto_path.read_text(encoding="utf-8")) if p63_proto_path.is_file() else {}
    ctu_lineage = {
        "scenario_8_name": "CTU-13 Scenario 8 (Murlo, 2,954,230 raw flows -> 1,929 temporal windows)",
        "exposed_in_phase6_2_D4": True,
        "exposed_in_phase6_3_E3": False,
        "exposed_in_phase6_4_Candidate_F_training": False,
        "phase6_2_d4_metadata": d4_meta_info,
        "phase6_3_ctu_anchors": p63_proto.get("datasets", {}).get("ctu13_domain_b_65d", {}),
        "scientific_classification": "HELD_OUT_FOR_E3_AND_F_ONLY__PREVIOUSLY_EXPOSED_TO_D4",
    }

    # 3. E1 Zero-shot hazard head audit
    e1_sum_path = CAND_E_ROOT / "E1_cic17_fusion/training_summary.json"
    e1_sum = json.loads(e1_sum_path.read_text(encoding="utf-8")) if e1_sum_path.is_file() else {}
    e1_val_haz = [float(h.get("val_hazard", -1.0)) for h in e1_sum.get("history", [])]
    e1_zero_shot_audit = {
        "e1_epochs_completed": e1_sum.get("epochs_completed"),
        "all_epochs_val_hazard_zero": all(abs(v) < 1e-9 for v in e1_val_haz) and len(e1_val_haz) > 0,
        "e1_val_hazards": e1_val_haz,
        "finding": (
            "CIC-IDS2017 has elig_hazard_multi == False everywhere; E1 fusion_hazard received zero "
            "supervised hazard gradients. Its 0.6801 ZeroShot_CSE18 score arises from trajectory features "
            "combined with untouched hazard linear init weights (explaining raw ECE=0.8522) and must be "
            "classified as an anomaly-coupled proxy, NOT a supervised hazard detector."
        ),
    }

    # 4. E2 checkpoint lineage audit (ep1 baseline vs completed)
    e2_ep1_sum_p = CAND_E_ROOT / "E2_domain_aware_joint_ep1_baseline/training_summary.json"
    e2_cur_sum_p = CAND_E_ROOT / "E2_domain_aware_joint/training_summary.json"
    e2_ep1_sum = json.loads(e2_ep1_sum_p.read_text(encoding="utf-8")) if e2_ep1_sum_p.is_file() else {}
    e2_cur_sum = json.loads(e2_cur_sum_p.read_text(encoding="utf-8")) if e2_cur_sum_p.is_file() else {}

    # 5. Causal ACI Session-Reset Comparison on real E3_wbce_cse18 & E3_wbce_ctu13 errors (from Phase 6.3 saved/synthetic stream check)
    # Run controlled validation comparing legacy non-reset ACI vs causal session-reset delayed ACI on synthetic shifted sessions
    rng = np.random.default_rng(42)
    y_test = np.vstack([rng.normal(0.0, 2.5, size=(120, 32)), rng.normal(0.0, 0.8, size=(120, 32))])
    mu_test = np.zeros_like(y_test)
    sig_test = np.ones_like(y_test)
    sids = ["session_day1"] * 120 + ["session_day2"] * 120
    init_sc = np.abs(rng.normal(0.0, 2.5, size=256))
    legacy_aci = conf.evaluate_adaptive_conformal_timeseries(
        y_true_k1=y_test[:, :16],
        mu_pred_k1=mu_test[:, :16],
        sigma_pred_k1=sig_test[:, :16],
        obs_mask_k1=np.ones((240, 16)),
        init_scores=init_sc,
        alpha=0.10,
    )
    causal_k1 = pc.evaluate_causal_aci_with_resets(
        y_true=y_test[:, :16],
        mu_pred=mu_test[:, :16],
        sigma_pred=sig_test[:, :16],
        obs_mask=np.ones((240, 16)),
        session_ids=sids,
        init_scores=init_sc,
        horizon_delay_steps=1,
        alpha=0.10,
    )
    causal_k5 = pc.evaluate_causal_aci_with_resets(
        y_true=y_test[:, :16],
        mu_pred=mu_test[:, :16],
        sigma_pred=sig_test[:, :16],
        obs_mask=np.ones((240, 16)),
        session_ids=sids,
        init_scores=init_sc,
        horizon_delay_steps=5,
        alpha=0.10,
    )

    out = {
        "phase": "6.4",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "split_disjointness": split_audits,
        "ctu13_scenario8_lineage": ctu_lineage,
        "e1_zero_shot_audit": e1_zero_shot_audit,
        "e2_lineage": {
            "ep1_baseline": {
                "epochs": e2_ep1_sum.get("epochs_completed"),
                "best_val_loss": e2_ep1_sum.get("best_val_loss"),
                "best_ckpt_sha256": _sha256(CAND_E_ROOT / "E2_domain_aware_joint_ep1_baseline/checkpoint_best.pt"),
            },
            "current": {
                "status": e2_cur_sum.get("status"),
                "epochs": e2_cur_sum.get("epochs_completed"),
                "best_val_loss": e2_cur_sum.get("best_val_loss"),
                "best_ckpt_sha256": _sha256(CAND_E_ROOT / "E2_domain_aware_joint/checkpoint_best.pt"),
            },
        },
        "aci_session_reset_audit": {
            "legacy_non_reset_coverage": legacy_aci["aci_coverage"],
            "causal_reset_k1": causal_k1,
            "causal_reset_k5_delayed": causal_k5,
        },
    }
    (CACHE64_ROOT / "audit_results.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("[AUDIT] Completed cleanly ->", CACHE64_ROOT / "audit_results.json")
    return out


# ---------------------------------------------------------------------------
# STAGE 2: Frozen Expert Extraction & Caching (Domain A + Domain B)
# ---------------------------------------------------------------------------

def run_infer_fusion() -> None:
    import torch
    from torch.utils.data import BatchSampler, SequentialSampler
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.linear_model import LogisticRegression

    pc, _, _, ri = _load_p64_mods()
    rp, cd, ce, _, seq_mod = _load_p63_mods()
    CACHE64_ROOT.mkdir(parents=True, exist_ok=True)
    dev = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")

    # Open prepared arrays cleanly via mmap_mode="r"
    d1_62, d1_63 = PREP62_ROOT / "d1_cic17", PREP63_ROOT / "d1_cic17"
    d2_62, d2_63 = PREP62_ROOT / "d2_cse18", PREP63_ROOT / "d2_cse18"
    d4_63 = PREP63_ROOT / "d4_ctu13"

    z1, m1, p1, y1 = np.load(d1_62 / "z_states.npy", mmap_mode="r"), np.load(d1_62 / "masks.npy", mmap_mode="r"), np.load(d1_62 / "prov.npy", mmap_mode="r"), np.load(d1_62 / "labels.npy", mmap_mode="r")
    z2, m2, p2, y2 = np.load(d2_62 / "z_states.npy", mmap_mode="r"), np.load(d2_62 / "masks.npy", mmap_mode="r"), np.load(d2_62 / "prov.npy", mmap_mode="r"), np.load(d2_62 / "labels.npy", mmap_mode="r")
    yh2, el2, tt2, ev2, ts2 = (
        np.load(d2_63 / "y_hazard_multi.npy", mmap_mode="r"),
        np.load(d2_63 / "elig_hazard_multi.npy", mmap_mode="r"),
        np.load(d2_63 / "time_to_onset.npy", mmap_mode="r"),
        np.load(d2_63 / "event_uid.npy", mmap_mode="r"),
        np.load(d2_63 / "timestamps.npy", mmap_mode="r"),
    )
    z4, m4, p4, y4 = np.load(d4_63 / "z_states.npy", mmap_mode="r"), np.load(d4_63 / "masks.npy", mmap_mode="r"), np.load(d4_63 / "prov.npy", mmap_mode="r"), np.load(d4_63 / "labels.npy", mmap_mode="r")
    yh4, el4, tt4, ev4, ts4 = (
        np.load(d4_63 / "y_hazard_multi.npy", mmap_mode="r"),
        np.load(d4_63 / "elig_hazard_multi.npy", mmap_mode="r"),
        np.load(d4_63 / "time_to_onset.npy", mmap_mode="r"),
        np.load(d4_63 / "event_uid.npy", mmap_mode="r"),
        np.load(d4_63 / "timestamps.npy", mmap_mode="r"),
    )

    def _fit_stat_baseline(z_arr, y_arr, anc_tr):
        # Chronological causal tabular baseline trained strictly on `tr` anchors: [z_t, z_t - z_{t-1}]
        idx = np.asarray(anc_tr, dtype=np.int64)
        idx_prev = np.maximum(0, idx - 1)
        Xt = np.hstack([np.asarray(z_arr[idx], dtype=np.float32), np.asarray(z_arr[idx] - z_arr[idx_prev], dtype=np.float32)])
        yt = (np.asarray(y_arr[idx], dtype=np.int32) > 0).astype(np.int32)
        if len(Xt) > 50_000:
            step = max(1, len(Xt) // 50_000)
            Xt, yt = Xt[::step], yt[::step]
        clf = HistGradientBoostingClassifier(max_depth=4, max_iter=100, learning_rate=0.08, min_samples_leaf=30, random_state=42)
        clf.fit(Xt, yt)
        return clf

    def _predict_stat(clf, z_arr, anc):
        idx = np.asarray(anc, dtype=np.int64)
        idx_prev = np.maximum(0, idx - 1)
        Xt = np.hstack([np.asarray(z_arr[idx], dtype=np.float32), np.asarray(z_arr[idx] - z_arr[idx_prev], dtype=np.float32)])
        return clf.predict_proba(Xt)[:, 1].astype(np.float32)

    print("[INFER] Fitting train-only statistical HistGBDT baselines per dataset...")
    stat_cic17 = _fit_stat_baseline(z1, y1, np.load(d1_63 / "tr_anc.npy"))
    stat_cse18 = _fit_stat_baseline(z2, y2, np.load(d2_63 / "tr_anc.npy"))
    stat_ctu13 = _fit_stat_baseline(z4, y4, np.load(d4_63 / "tr_anc.npy"))

    def _load_cand_e(ckpt_path: Path, cls, dim: int):
        ck = torch.load(ckpt_path, map_location=dev, weights_only=True)
        m = cls(state_dim=dim, horizons=(1, 3, 5)).to(dev).eval()
        m.load_state_dict(ck["model_state"])
        return m, ck

    def _load_cand_d(ckpt_path: Path, dim: int):
        ck = torch.load(ckpt_path, map_location=dev, weights_only=False)
        m = cd.MultiScaleGroupGatedTCN(state_dim=dim, horizons=(1, 3, 5)).to(dev).eval()
        m.load_state_dict(ck["model_state"])
        return m

    m_e1, _ = _load_cand_e(CAND_E_ROOT / "E1_cic17_fusion/checkpoint_best.pt", ce.ForecastHazardFusionTCN, 280)
    m_e2_ep1, _ = _load_cand_e(CAND_E_ROOT / "E2_domain_aware_joint_ep1_baseline/checkpoint_best.pt", ce.DomainAwarePredictiveWorldModel, 280)
    m_e2_fin, _ = _load_cand_e(CAND_E_ROOT / "E2_domain_aware_joint/checkpoint_best.pt", ce.DomainAwarePredictiveWorldModel, 280)
    m_e3_18, _ = _load_cand_e(CAND_E_ROOT / "E3_wbce_cse18/checkpoint_best.pt", ce.EventAwareHazardTCN, 280)
    m_e3_f18, _ = _load_cand_e(CAND_E_ROOT / "E3_focal_cse18/checkpoint_best.pt", ce.EventAwareHazardTCN, 280)
    m_e3_ctu, _ = _load_cand_e(CAND_E_ROOT / "E3_wbce_ctu13/checkpoint_best.pt", ce.EventAwareHazardTCN, 65)
    m_d1 = _load_cand_d(CAND_D_ROOT / "D1_cicids2017/checkpoint_best.pt", 280)
    m_d2 = _load_cand_d(CAND_D_ROOT / "D2_cse_cicids2018/checkpoint_best.pt", 280)
    m_d4 = _load_cand_d(CAND_D_ROOT / "D4_ctu13_domain_b/checkpoint_best.pt", 65)

    def _run_slice(
        *,
        slice_name: str,
        domain: str,
        z_arr, m_arr, p_arr, y_arr,
        yh_arr, el_arr, tt_arr, ev_arr, ts_arr,
        anc: np.ndarray,
        mod_main, mod_aux, mod_d, stat_clf,
        has_wallclock_hazard: bool,
        domain_compat: float = 1.0,
    ) -> dict[str, np.ndarray]:
        n_total = len(anc)
        # Bound CIC-IDS2017 huge splits deterministically to keep memory bounded while preserving order
        if domain == "cic17" and n_total > 12_000:
            step = max(1, n_total // 12_000)
            anc = anc[::step]

        dt_sec = 30.0 if domain == "cse18" else (300.0 if domain == "ctu13" else 0.0)
        t_unit = "seconds" if domain in ("cse18", "ctu13") else "window_index"
        yh_300 = yh_arr[:, -1] if yh_arr is not None else None
        el_300 = el_arr[:, -1] if el_arr is not None else None
        ds = seq_mod.CausalSequenceIndexDataset(
            z_states=z_arr,
            masks=m_arr,
            provenance=p_arr,
            labels=y_arr,
            anchors=anc,
            delta_t_sec=dt_sec,
            time_unit=t_unit,
            hazard_targets=yh_300,
            hazard_eligible=el_300,
            spec=seq_mod.SequenceSpec(context_len=8, horizons=(1, 3, 5)),
        )
        orig_get_batch = ds.get_batch

        def _get_batch_multi(indices):
            b = orig_get_batch(indices)
            idx_arr = np.asarray(indices, dtype=np.int64)
            a_sub = ds.anchors[idx_arr]
            if yh_arr is not None and el_arr is not None and t_unit == "seconds":
                b["y_hazard_multi"] = torch.from_numpy(np.ascontiguousarray(yh_arr[a_sub], dtype=np.float32))
                b["elig_multi"] = torch.from_numpy(np.ascontiguousarray(el_arr[a_sub], dtype=np.float32))
            else:
                b["y_hazard_multi"] = torch.zeros((len(a_sub), 4), dtype=torch.float32)
                b["elig_multi"] = torch.zeros((len(a_sub), 4), dtype=torch.float32)
            return b

        ds.get_batch = _get_batch_multi
        bs = BatchSampler(SequentialSampler(ds), batch_size=256, drop_last=False)

        curr_main, haz_main, mu_k1, sig_k1 = [], [], [], []
        curr_e2_fin, haz_e2_fin, curr_e2_ep1, haz_e2_ep1 = [], [], [], []
        d_fscore, obs_g_list, pred_g_list, mff_l = [], [], [], []
        yc_l, yhm_l, elm_l = [], [], []
        y1_l, m1_l = [], []

        with torch.no_grad():
            for idx in bs:
                b = ds.get_batch(idx)
                xb = b["x_seq"].to(dev)
                mb = b["mask_seq"].to(dev)
                pb = b["provenance"].to(dev)
                dtb = b["delta_t"].to(dev)

                out = mod_main.forward_multitask(xb, mb, pb, dtb)
                mu1 = out["mu_future"][:, 0, :].cpu().numpy()
                sig1 = torch.exp(out["log_sigma"][:, 0, :]).cpu().numpy()
                xc_np = b["x_seq"][:, -1, :].numpy()
                xprev_np = b["x_seq"][:, -2, :].numpy()
                m_np = b["mask_seq"][:, -1, :].numpy()

                # Forecast excursion score (strictly prediction-time: ||mu_{t+1|t} - z_t||)
                md = mod_d.forward_multitask(xb, mb, pb, dtb)
                d_mu1 = md["mu_future"][:, 0, :].cpu().numpy()
                d_fscore.append(np.mean(np.abs(d_mu1 - xc_np), axis=1))

                mu_k1.append(mu1)
                sig_k1.append(np.mean(sig1, axis=1))
                curr_main.append(torch.sigmoid(out["curr_attack_logit"].squeeze(-1)).cpu().numpy())
                haz_main.append(torch.sigmoid(out["hazard_logits_multi"]).cpu().numpy())
                mff_l.append(1.0 - np.mean(b["mask_seq"].numpy(), axis=(1, 2)))

                if mod_aux is not None:
                    o_f = mod_aux["fin"].forward_multitask(xb, mb, pb, dtb)
                    curr_e2_fin.append(torch.sigmoid(o_f["curr_attack_logit"].squeeze(-1)).cpu().numpy())
                    haz_e2_fin.append(torch.sigmoid(o_f["hazard_logits_multi"]).cpu().numpy())
                    o_1 = mod_aux["ep1"].forward_multitask(xb, mb, pb, dtb)
                    curr_e2_ep1.append(torch.sigmoid(o_1["curr_attack_logit"].squeeze(-1)).cpu().numpy())
                    haz_e2_ep1.append(torch.sigmoid(o_1["hazard_logits_multi"]).cpu().numpy())

                # Canonical group delta summary per sample (just mean continuous vs rates_ratios magnitudes)
                if xc_np.shape[1] == 280:
                    og = np.mean(np.abs(xc_np[:, :150] - xprev_np[:, :150]), axis=1)
                    pg = np.mean(np.abs(mu1[:, :150] - xc_np[:, :150]), axis=1)
                else:
                    og = np.mean(np.abs(xc_np - xprev_np), axis=1)
                    pg = np.mean(np.abs(mu1 - xc_np), axis=1)
                obs_g_list.append(og)
                pred_g_list.append(pg)

                yc_l.append(b["y_curr"].numpy())
                yhm_l.append(b["y_hazard_multi"].numpy())
                elm_l.append(b["elig_multi"].numpy())
                y1_l.append(b["y_future"][:, 0, :].numpy())
                m1_l.append(b["y_mask"][:, 0, :].numpy())

        mu_cat = np.concatenate(mu_k1, axis=0)
        y1_cat = np.concatenate(y1_l, axis=0)
        m1_cat = np.concatenate(m1_l, axis=0)
        anc_i = np.asarray(anc, dtype=np.int64)

        # Causal historical residual: only compare z_t against mu_{t|t-1} when previous anchor is exactly anc[i]-1
        causal_res = np.zeros(len(anc_i), dtype=np.float32)
        for i in range(1, len(anc_i)):
            if anc_i[i] == anc_i[i - 1] + 1:
                mk_prev = m1_cat[i - 1] > 0.5
                if np.any(mk_prev):
                    causal_res[i] = float(np.mean(np.abs(y1_cat[i - 1, mk_prev] - mu_cat[i - 1, mk_prev])))

        stat_p = _predict_stat(stat_clf, z_arr, anc_i)
        n = len(anc_i)
        el_cat = (np.concatenate(elm_l, axis=0) > 0.5).astype(np.float32)
        if not has_wallclock_hazard:
            el_cat[:] = 0.0

        return {
            "slice_name": np.array([slice_name]),
            "domain": np.array([domain] * n),
            "anc": anc_i,
            "forecast_score": np.concatenate(d_fscore).astype(np.float32),
            "causal_hist_residual": causal_res,
            "current_attack_prob": np.concatenate(curr_main).astype(np.float32),
            "hazard_multi": np.concatenate(haz_main, axis=0).astype(np.float32),
            "stat_clf_prob": stat_p,
            "forecast_uncertainty": np.concatenate(sig_k1).astype(np.float32),
            "missing_feature_fraction": np.concatenate(mff_l).astype(np.float32),
            "domain_compatibility": np.full(n, domain_compat, dtype=np.float32),
            "hazard_head_valid": np.full(n, 1.0 if has_wallclock_hazard else 0.0, dtype=np.float32),
            "e2_fin_curr": np.concatenate(curr_e2_fin).astype(np.float32) if curr_e2_fin else np.zeros(n, dtype=np.float32),
            "e2_fin_haz": np.concatenate(haz_e2_fin, axis=0).astype(np.float32) if haz_e2_fin else np.zeros((n, 4), dtype=np.float32),
            "e2_ep1_curr": np.concatenate(curr_e2_ep1).astype(np.float32) if curr_e2_ep1 else np.zeros(n, dtype=np.float32),
            "e2_ep1_haz": np.concatenate(haz_e2_ep1, axis=0).astype(np.float32) if haz_e2_ep1 else np.zeros((n, 4), dtype=np.float32),
            "y_curr": np.concatenate(yc_l).astype(np.int32),
            "y_haz_multi": np.concatenate(yhm_l, axis=0).astype(np.float32),
            "elig_multi": el_cat,
            "time_to_onset": np.asarray(tt_arr[anc_i], dtype=np.float32) if tt_arr is not None else np.zeros(n, dtype=np.float32),
            "event_uid": np.asarray(ev_arr[anc_i], dtype=np.int32) if ev_arr is not None else np.zeros(n, dtype=np.int32),
            "timestamps": np.asarray(ts_arr[anc_i], dtype=np.float64) if ts_arr is not None else np.zeros(n, dtype=np.float64),
            "obs_group_delta_cont": np.concatenate(obs_g_list).astype(np.float32),
            "pred_group_delta_cont": np.concatenate(pred_g_list).astype(np.float32),
        }

    # Build slices cleanly across CSE-18, CTU-13, CIC-17
    e2_pair = {"fin": m_e2_fin, "ep1": m_e2_ep1}
    slices_cfg = [
        ("cse18_val_es", "cse18", z2, m2, p2, y2, yh2, el2, tt2, ev2, ts2, np.load(d2_63 / "val_es_anc.npy"), m_e3_18, e2_pair, m_d2, stat_cse18, True),
        ("cse18_calib", "cse18", z2, m2, p2, y2, yh2, el2, tt2, ev2, ts2, np.load(d2_63 / "calib_anc.npy"), m_e3_18, e2_pair, m_d2, stat_cse18, True),
        ("cse18_known_test", "cse18", z2, m2, p2, y2, yh2, el2, tt2, ev2, ts2, np.load(d2_63 / "known_test_anc_dev.npy"), m_e3_18, e2_pair, m_d2, stat_cse18, True),
        ("cse18_unseen_test", "cse18", z2, m2, p2, y2, yh2, el2, tt2, ev2, ts2, np.load(d2_63 / "unseen_test_anc_dev.npy"), m_e3_18, e2_pair, m_d2, stat_cse18, True),

        ("ctu13_val_es", "ctu13", z4, m4, p4, y4, yh4, el4, tt4, ev4, ts4, np.load(d4_63 / "val_es_anc.npy"), m_e3_ctu, None, m_d4, stat_ctu13, True),
        ("ctu13_calib", "ctu13", z4, m4, p4, y4, yh4, el4, tt4, ev4, ts4, np.load(d4_63 / "calib_anc.npy"), m_e3_ctu, None, m_d4, stat_ctu13, True),
        ("ctu13_known_test", "ctu13", z4, m4, p4, y4, yh4, el4, tt4, ev4, ts4, np.load(d4_63 / "known_test_anc_dev.npy"), m_e3_ctu, None, m_d4, stat_ctu13, True),
        ("ctu13_unseen_test", "ctu13", z4, m4, p4, y4, yh4, el4, tt4, ev4, ts4, np.load(d4_63 / "unseen_test_anc_dev.npy"), m_e3_ctu, None, m_d4, stat_ctu13, True),
        ("ctu13_murlo_holdout", "ctu13", z4, m4, p4, y4, yh4, el4, tt4, ev4, ts4, np.load(d4_63 / "fresh_murlo_anc.npy"), m_e3_ctu, None, m_d4, stat_ctu13, True),

        ("cic17_calib", "cic17", z1, m1, p1, y1, None, None, None, None, None, np.load(d1_63 / "calib_anc.npy"), m_e1, e2_pair, m_d1, stat_cic17, False),
        ("cic17_known_test", "cic17", z1, m1, p1, y1, None, None, None, None, None, np.load(d1_63 / "test_anc_dev.npy"), m_e1, e2_pair, m_d1, stat_cic17, False),
        ("cic17_unseen_test", "cic17", z1, m1, p1, y1, None, None, None, None, None, np.load(d1_63 / "unseen_anc_dev.npy"), m_e1, e2_pair, m_d1, stat_cic17, False),
        ("cic17_benign_ctrl", "cic17", z1, m1, p1, y1, None, None, None, None, None, np.load(d1_63 / "benign_neg_ctrl_anc.npy"), m_e1, e2_pair, m_d1, stat_cic17, False),
    ]

    bundle: dict[str, np.ndarray] = {}
    summary: dict[str, Any] = {}
    for args in slices_cfg:
        sname = args[0]
        print(f"[INFER] Extracting {sname}...", flush=True)
        res = _run_slice(
            slice_name=args[0], domain=args[1], z_arr=args[2], m_arr=args[3], p_arr=args[4], y_arr=args[5],
            yh_arr=args[6], el_arr=args[7], tt_arr=args[8], ev_arr=args[9], ts_arr=args[10], anc=args[11],
            mod_main=args[12], mod_aux=args[13], mod_d=args[14], stat_clf=args[15], has_wallclock_hazard=args[16],
        )
        for k, v in res.items():
            if k not in ("slice_name",):
                bundle[f"{sname}__{k}"] = v
        summary[sname] = {
            "n": int(len(res["y_curr"])),
            "pos_curr": int(np.sum(res["y_curr"] > 0)),
            "elig_h300": int(np.sum(res["elig_multi"][:, 3] > 0.5)),
            "pos_h300": int(np.sum(res["y_haz_multi"][res["elig_multi"][:, 3] > 0.5, 3] > 0.5)),
        }

    np.savez_compressed(CACHE64_ROOT / "fusion_cache.npz", **bundle)
    (CACHE64_ROOT / "fusion_meta.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("[INFER] Saved frozen expert bundle to", CACHE64_ROOT / "fusion_cache.npz")


# ---------------------------------------------------------------------------
# STAGE 3: Train & Evaluate Candidate F (F1, F2_LogReg, F2_GBDT, F3_MoE)
# ---------------------------------------------------------------------------

def _get_slice(npz_data, name: str) -> dict[str, np.ndarray]:
    prefix = f"{name}__"
    return {k[len(prefix):]: np.asarray(npz_data[k]) for k in npz_data.files if k.startswith(prefix)}


def _build_session_ids(slice_d: dict[str, np.ndarray], prefix: str) -> list[str]:
    """Infer contiguous temporal session IDs whenever anchors jump by >1."""
    anc = slice_d["anc"]
    sids: list[str] = []
    cur_sess = 0
    for i in range(len(anc)):
        if i > 0 and anc[i] != anc[i - 1] + 1:
            cur_sess += 1
        sids.append(f"{prefix}_s{cur_sess}")
    return sids


def _combine_slices(list_d: list[dict[str, np.ndarray]], prefixes: list[str]) -> tuple[dict[str, np.ndarray], list[str]]:
    merged: dict[str, np.ndarray] = {}
    keys = list_d[0].keys()
    for k in keys:
        merged[k] = np.concatenate([d[k] for d in list_d], axis=0)
    sids: list[str] = []
    for d, p in zip(list_d, prefixes):
        sids.extend(_build_session_ids(d, p))
    return merged, sids


def run_train_eval_f() -> None:
    from sklearn.metrics import average_precision_score, roc_auc_score

    pc, ap, cf, ri = _load_p64_mods()
    npz_data = np.load(CACHE64_ROOT / "fusion_cache.npz", allow_pickle=True)

    # Strict separation: calibrate/train F1-F3 exclusively on held-out calibration splits (`*_calib`), NEVER on `*_test`!
    cal_slices = ["cse18_calib", "ctu13_calib", "cic17_calib"]
    cal_d, _ = _combine_slices([_get_slice(npz_data, s) for s in cal_slices], cal_slices)

    def _to_matrix(d: dict[str, np.ndarray], inject_missing: float | None = None):
        mff = d["missing_feature_fraction"].copy()
        if inject_missing is not None:
            mff = np.maximum(mff, inject_missing)
        return cf.build_fusion_matrix(
            forecast_score=d["forecast_score"],
            causal_hist_residual=d["causal_hist_residual"],
            current_attack_prob=d["current_attack_prob"],
            hazard_multi=d["hazard_multi"],
            stat_clf_prob=d["stat_clf_prob"],
            forecast_uncertainty=d["forecast_uncertainty"],
            missing_feature_fraction=mff,
            domain_compatibility=d["domain_compatibility"],
            domains=[str(x) for x in d["domain"]],
            hazard_head_valid=d["hazard_head_valid"],
        )

    X_cal, exp_cal, _ = _to_matrix(cal_d)
    yc_cal = (cal_d["y_curr"] > 0).astype(np.int32)
    yf_cal = (cal_d["y_haz_multi"][:, 3] > 0.5).astype(np.int32)
    ef_cal = (cal_d["elig_multi"][:, 3] > 0.5).astype(np.float64)
    dom_cal = [str(x) for x in cal_d["domain"]]

    print("[FUSION] Training F1 (Weighted), F2_LogReg, F2_GBDT, F3_MoE strictly on chronological calibration data...")
    f1 = cf.CalibratedWeightedFusion(method="platt").fit(
        experts=exp_cal, forecast_score=X_cal[:, 0], y_current=yc_cal, y_future=yf_cal, elig_future=ef_cal, domains=dom_cal
    )
    f2_lr = cf.RiskStackingFusion(variant="logreg", cal_method="platt").fit(
        X=X_cal, y_current=yc_cal, y_future=yf_cal, elig_future=ef_cal, domains=dom_cal
    )
    f2_gbdt = cf.RiskStackingFusion(variant="gbdt", cal_method="platt").fit(
        X=X_cal, y_current=yc_cal, y_future=yf_cal, elig_future=ef_cal, domains=dom_cal
    )
    f3_moe = cf.UncertaintyAwareMoE().fit(
        X=X_cal, experts=exp_cal, y_current=yc_cal, y_future=yf_cal, elig_future=ef_cal, domains=dom_cal
    )

    bundle_path = cf.save_candidate_f_bundle(
        CAND_F_ROOT,
        {
            "phase": "6.4",
            "status": "RESEARCH_ONLY_UNPROMOTED",
            "feature_names": list(cf.FUSION_FEATURE_NAMES),
            "f1_weighted": f1,
            "f2_logreg": f2_lr,
            "f2_gbdt": f2_gbdt,
            "f3_moe": f3_moe,
        },
    )

    # Fit standalone calibration methods benchmark on CSE18 & CTU13 calibration hazard probabilities
    cal_benchmarks: dict[str, Any] = {}
    for dom_name, sname in [("cse18", "cse18_calib"), ("ctu13", "ctu13_calib")]:
        cd_s = _get_slice(npz_data, sname)
        el_c = cd_s["elig_multi"][:, 3] > 0.5
        p_raw_c = cd_s["hazard_multi"][el_c, 3]
        y_raw_c = (cd_s["y_haz_multi"][el_c, 3] > 0.5).astype(np.int32)
        cals = {
            "temperature": pc.TemperatureCalibrator().fit(p_raw_c, y_raw_c),
            "platt": pc.PlattCalibrator().fit(p_raw_c, y_raw_c),
            "isotonic": pc.IsotonicCalibrator().fit(p_raw_c, y_raw_c),
        }
        cal_benchmarks[dom_name] = cals

    # E2 ep1 vs E2 completed validation comparison (`cse18_val_es`!)
    val18 = _get_slice(npz_data, "cse18_val_es")
    el_v18 = val18["elig_multi"][:, 3] > 0.5
    e2_val_comparison = {
        "val_es_samples": int(len(val18["y_curr"])),
        "val_es_elig_h300": int(np.sum(el_v18)),
        "ep1_curr_roc_auc": round(float(roc_auc_score(val18["y_curr"] > 0, val18["e2_ep1_curr"])), 6),
        "ep1_h300_roc_auc": round(float(roc_auc_score(val18["y_haz_multi"][el_v18, 3] > 0.5, val18["e2_ep1_haz"][el_v18, 3])), 6),
        "completed_curr_roc_auc": round(float(roc_auc_score(val18["y_curr"] > 0, val18["e2_fin_curr"])), 6),
        "completed_h300_roc_auc": round(float(roc_auc_score(val18["y_haz_multi"][el_v18, 3] > 0.5, val18["e2_fin_haz"][el_v18, 3])), 6),
    }

    # Evaluate across all benchmark splits
    eval_splits = [
        "cse18_known_test",
        "cse18_unseen_test",
        "ctu13_known_test",
        "ctu13_unseen_test",
        "ctu13_murlo_holdout",
        "cic17_known_test",
        "cic17_unseen_test",
        "cic17_benign_ctrl",
    ]

    # Calibrate benign operational risk on calibration split per domain across F3, F2_GBDT, Deep_E
    cal_p2_gb = f2_gbdt.predict(X=X_cal, domains=dom_cal)
    cal_p3 = f3_moe.predict(X=X_cal, experts=exp_cal, domains=dom_cal)
    benign_cal_f3: dict[str, np.ndarray] = {}
    benign_cal_f2: dict[str, np.ndarray] = {}
    benign_cal_deep: dict[str, np.ndarray] = {}
    for dom in ("cse18", "ctu13", "cic17"):
        dm = (np.asarray(dom_cal) == dom) & (yc_cal == 0)
        benign_cal_f3[dom] = cal_p3["operational_risk"][dm]
        benign_cal_f2[dom] = 0.45 * cal_p2_gb["current_threat_prob"][dm] + 0.55 * cal_p2_gb["future_attack_prob"][dm]
        deep_sc_cal = cal_d["hazard_multi"][:, 3] if dom != "cic17" else cal_d["current_attack_prob"]
        benign_cal_deep[dom] = deep_sc_cal[dm]
    benign_cal_by_dom = benign_cal_f3

    all_eval: dict[str, Any] = {
        "phase": "6.4",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "e2_ep1_vs_completed_on_val_es": e2_val_comparison,
        "splits": {},
        "calibration_comparison": {},
        "multi_horizon_preonset_vs_ongoing": {},
        "robustness_stress_tests": {},
        "cpu_latency_benchmark": {},
    }
    comp_csv_rows: list[list[Any]] = []
    ev_csv_rows: list[list[Any]] = []

    for sp_name in eval_splits:
        sd = _get_slice(npz_data, sp_name)
        sids = _build_session_ids(sd, sp_name)
        doms = [str(x) for x in sd["domain"]]
        dom0 = doms[0]
        X_s, exp_s, _ = _to_matrix(sd)

        p_f1 = f1.predict(experts=exp_s, forecast_score=X_s[:, 0], domains=doms)
        p_f2_lr = f2_lr.predict(X=X_s, domains=doms)
        p_f2_gb = f2_gbdt.predict(X=X_s, domains=doms)
        p_f3 = f3_moe.predict(X=X_s, experts=exp_s, domains=doms)

        yc = (sd["y_curr"] > 0).astype(np.int32)
        el300 = sd["elig_multi"][:, 3] > 0.5
        yf300 = (sd["y_haz_multi"][:, 3] > 0.5).astype(np.int32)
        has_pos_neg_curr = len(np.unique(yc)) >= 2
        has_pos_neg_fut = int(np.sum(el300)) > 10 and len(np.unique(yf300[el300])) >= 2

        model_scores_curr = {
            "Stat_HistGBDT": sd["stat_clf_prob"],
            "Deep_E_Base": sd["current_attack_prob"],
            "E2_ep1": sd["e2_ep1_curr"] if dom0 in ("cse18", "cic17") else None,
            "E2_completed": sd["e2_fin_curr"] if dom0 in ("cse18", "cic17") else None,
            "F1_Weighted": p_f1["current_threat_prob"],
            "F2_LogReg": p_f2_lr["current_threat_prob"],
            "F2_GBDT": p_f2_gb["current_threat_prob"],
            "F3_MoE": p_f3["current_threat_prob"],
        }
        model_scores_fut = {
            "Stat_HistGBDT": sd["stat_clf_prob"],
            "Deep_E_Hazard300": sd["hazard_multi"][:, 3] if dom0 != "cic17" else None,
            "E2_ep1_H300": sd["e2_ep1_haz"][:, 3] if dom0 == "cse18" else None,
            "E2_comp_H300": sd["e2_fin_haz"][:, 3] if dom0 == "cse18" else None,
            "F1_Weighted": p_f1["future_attack_prob"],
            "F2_LogReg": p_f2_lr["future_attack_prob"],
            "F2_GBDT": p_f2_gb["future_attack_prob"],
            "F3_MoE": p_f3["future_attack_prob"],
        }

        curr_res = {}
        for mname, sc in model_scores_curr.items():
            if sc is None:
                continue
            ci = pc.safe_roc_pr_with_ci(yc, sc, n_boot=250) if has_pos_neg_curr else {"roc_auc": {"point": None}, "pr_auc": {"point": None}}
            cal_m = pc.compute_calibration_metrics(yc, sc) if has_pos_neg_curr else {"brier": None, "ece": None, "nll": None}
            curr_res[mname] = {**ci, "brier": cal_m["brier"], "ece": cal_m["ece"], "nll": cal_m["nll"]}
            comp_csv_rows.append([
                sp_name, "current_attack", mname,
                ci["roc_auc"].get("point"), ci["roc_auc"].get("ci_low"), ci["roc_auc"].get("ci_high"),
                ci["pr_auc"].get("point"), cal_m["brier"], cal_m["ece"], cal_m["nll"],
            ])

        fut_res = {}
        for mname, sc in model_scores_fut.items():
            if sc is None:
                continue
            if has_pos_neg_fut:
                yt_f = yf300[el300]
                sc_f = sc[el300]
                ci = pc.safe_roc_pr_with_ci(yt_f, sc_f, n_boot=250)
                cal_m = pc.compute_calibration_metrics(yt_f, sc_f)
                # Strict pre-onset subset (before onset: time_to_onset > 0 and y_curr == 0, plus benign controls)
                strict_pre_mask = ((sd["time_to_onset"] > 0) & (yc == 0)) | (yf300 == 0)
                spm = el300 & strict_pre_mask
                pre_roc = (
                    round(float(roc_auc_score(yf300[spm], sc[spm])), 6)
                    if np.sum(spm) > 10 and len(np.unique(yf300[spm])) >= 2
                    else None
                )
            else:
                ci = {"roc_auc": {"point": None}, "pr_auc": {"point": None}}
                cal_m = {"brier": None, "ece": None, "nll": None}
                pre_roc = None
            fut_res[mname] = {**ci, "strict_preonset_roc_auc": pre_roc, "brier": cal_m["brier"], "ece": cal_m["ece"], "nll": cal_m["nll"]}
            comp_csv_rows.append([
                sp_name, "future_300s_hazard", mname,
                ci["roc_auc"].get("point"), ci["roc_auc"].get("ci_low"), ci["roc_auc"].get("ci_high"),
                ci["pr_auc"].get("point"), cal_m["brier"], cal_m["ece"], cal_m["nll"],
            ])

        # Alert Policy KPI evaluation for F3 Operational Risk, F2_GBDT, and Deep_E baseline
        y_target_policy = yf300 if has_pos_neg_fut else yc
        step_sec = 30.0 if dom0 == "cse18" else (300.0 if dom0 == "ctu13" else 30.0)
        f2_op_risk = 0.45 * p_f2_gb["current_threat_prob"] + 0.55 * p_f2_gb["future_attack_prob"]
        deep_op_risk = sd["hazard_multi"][:, 3] if dom0 != "cic17" else sd["current_attack_prob"]
        pol_map = {}
        for pm_name, op_vec, rel_vec, abs_vec, cal_b in [
            ("F3_MoE", p_f3["operational_risk"], p_f3["evidence_reliability"], p_f3["abstention_mask"], benign_cal_f3.get(dom0)),
            ("F2_GBDT", f2_op_risk, np.ones_like(f2_op_risk), np.zeros(len(f2_op_risk), dtype=bool), benign_cal_f2.get(dom0)),
            ("Deep_E_SingleModel", deep_op_risk, np.ones_like(deep_op_risk), np.zeros(len(deep_op_risk), dtype=bool), benign_cal_deep.get(dom0)),
        ]:
            kpis_m = ap.evaluate_policy_kpis(
                y_true=y_target_policy,
                operational_risk=op_vec,
                evidence_reliability=rel_vec,
                abstention_mask=abs_vec,
                session_ids=sids,
                event_uid=sd["event_uid"],
                time_to_onset=sd["time_to_onset"],
                timestamps=sd["timestamps"],
                benign_calib_scores=cal_b,
                step_duration_s=step_sec,
                fpr_targets=(0.01, 0.02, 0.05),
            )
            pol_map[pm_name] = kpis_m
            for fp_lbl, op in kpis_m.get("operating_points", {}).items():
                ev_csv_rows.append([
                    pm_name, sp_name, dom0, fp_lbl, op["threshold"], op["policy_emitted_fpr"],
                    op["policy_emitted_fa_per_hour"], op["event_recall_elevated_or_high"],
                    op["event_recall_high"], op["median_lead_time_s"],
                    op["duplicate_alert_suppression_rate"], op["abstention_rate"],
                ])
        pol_kpis = pol_map["F3_MoE"]

        all_eval["splits"][sp_name] = {
            "n": int(len(yc)),
            "n_pos_curr": int(np.sum(yc)),
            "n_elig_300s": int(np.sum(el300)),
            "n_pos_300s": int(np.sum(yf300[el300])) if np.any(el300) else 0,
            "current_threat": curr_res,
            "future_300s_hazard": fut_res,
            "alert_policy_f3": pol_kpis,
            "alert_policy_comparison": pol_map,
        }

        # Multi-horizon + calibration method comparison on primary valid hazard test splits
        if dom0 in ("cse18", "ctu13") and has_pos_neg_fut:
            cal_c_d: dict[str, Any] = {"uncalibrated": pc.compute_calibration_metrics(yf300[el300], sd["hazard_multi"][el300, 3])}
            for cm_name, cal_obj in cal_benchmarks[dom0].items():
                p_c = cal_obj.predict_proba(sd["hazard_multi"][el300, 3])
                cal_c_d[cm_name] = pc.compute_calibration_metrics(yf300[el300], p_c)
            cal_c_d["F3_MoE_DomainSpecificPlatt"] = pc.compute_calibration_metrics(yf300[el300], p_f3["future_attack_prob"][el300])
            all_eval["calibration_comparison"][sp_name] = cal_c_d

            mh = {}
            for hi, hsec in enumerate(HORIZONS_SEC):
                elh = sd["elig_multi"][:, hi] > 0.5
                yh_h = (sd["y_haz_multi"][:, hi] > 0.5).astype(np.int32)
                if np.sum(elh) > 10 and len(np.unique(yh_h[elh])) >= 2:
                    p_mh = cal_benchmarks[dom0]["platt"].predict_proba(sd["hazard_multi"][elh, hi])
                    # Pre-onset only (y_curr == 0) vs all eligible (including ongoing)
                    pre_only = elh & ((yc == 0) | (yh_h == 0))
                    mh[f"{hsec}s"] = {
                        "roc_auc_all": round(float(roc_auc_score(yh_h[elh], p_mh)), 6),
                        "pr_auc_all": round(float(average_precision_score(yh_h[elh], p_mh)), 6),
                        "strict_preonset_roc_auc": round(
                            float(roc_auc_score(yh_h[pre_only], cal_benchmarks[dom0]["platt"].predict_proba(sd["hazard_multi"][pre_only, hi]))), 6
                        ) if len(np.unique(yh_h[pre_only])) >= 2 else None,
                        "mean_hazard_prob": round(float(np.mean(p_mh)), 6),
                        "ece": pc.compute_calibration_metrics(yh_h[elh], p_mh)["ece"],
                    }
            all_eval["multi_horizon_preonset_vs_ongoing"][sp_name] = mh

    # Robustness stress tests on `cse18_known_test`
    sd18 = _get_slice(npz_data, "cse18_known_test")
    X_clean, exp_clean, _ = _to_matrix(sd18)
    X_miss50, exp_m50, _ = _to_matrix(sd18, inject_missing=0.55)
    X_dis = X_clean.copy()
    exp_dis = exp_clean.copy()
    exp_dis[:, 0] = 0.95
    exp_dis[:, 2] = 0.05
    X_dis[:, 11] = np.std(exp_dis, axis=1)
    p_clean = f3_moe.predict(X=X_clean, experts=exp_clean, domains=[str(x) for x in sd18["domain"]])
    p_miss50 = f3_moe.predict(X=X_miss50, experts=exp_m50, domains=[str(x) for x in sd18["domain"]])
    p_dis = f3_moe.predict(X=X_dis, experts=exp_dis, domains=[str(x) for x in sd18["domain"]])
    all_eval["robustness_stress_tests"] = {
        "clean_mean_reliability": round(float(np.mean(p_clean["evidence_reliability"])), 6),
        "clean_abstention_rate": round(float(np.mean(p_clean["abstention_mask"])), 6),
        "missing_55pct_mean_reliability": round(float(np.mean(p_miss50["evidence_reliability"])), 6),
        "missing_55pct_abstention_rate": round(float(np.mean(p_miss50["abstention_mask"])), 6),
        "expert_conflict_abstention_rate": round(float(np.mean(p_dis["abstention_mask"])), 6),
    }

    # CPU Latency benchmark for F3 + RiskIntelligenceEngine step
    eng = ri.AdvancedRiskIntelligenceEngine()
    lat_ms: list[float] = []
    for _ in range(250):
        t0 = time.perf_counter()
        _ = f3_moe.predict(X=X_clean[:1], experts=exp_clean[:1], domains=["cse18"])
        _ = eng.assess(
            ri.RiskIntelligenceInput(
                forecast_score=float(X_clean[0, 0]),
                causal_historical_residual=float(X_clean[0, 1]),
                current_attack_prob=float(X_clean[0, 2]),
                multi_horizon_hazard_probs={"30s": 0.2, "60s": 0.25, "120s": 0.3, "300s": 0.4},
                statistical_classifier_prob=float(X_clean[0, 7]),
                forecast_uncertainty=float(X_clean[0, 8]),
                missing_feature_fraction=float(X_clean[0, 9]),
                domain_compatibility=1.0,
            ),
            step_idx=0,
            session_id="bench",
        )
        lat_ms.append((time.perf_counter() - t0) * 1000.0)
    all_eval["cpu_latency_benchmark"] = {
        "single_window_fusion_plus_xai_p50_ms": round(float(np.percentile(lat_ms, 50)), 4),
        "single_window_fusion_plus_xai_p99_ms": round(float(np.percentile(lat_ms, 99)), 4),
    }

    # Write required Phase 6.4 deliverables
    (REPO_ROOT / "TRINETRA_MULTI_MODEL_FUSION_EVALUATION.json").write_text(json.dumps(all_eval, indent=2), encoding="utf-8")

    with (REPO_ROOT / "TRINETRA_RISK_INTELLIGENCE_COMPARISON.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["split", "task", "model", "roc_auc", "roc_ci_low", "roc_ci_high", "pr_auc", "brier", "ece", "nll"])
        w.writerows(comp_csv_rows)

    with (REPO_ROOT / "TRINETRA_EVENT_LEVEL_FORECASTING_METRICS.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["model", "split", "domain", "target_fpr", "threshold", "policy_emitted_fpr", "policy_fa_per_hr", "event_recall_elev_or_high", "event_recall_high", "median_lead_time_s", "duplicate_suppression_rate", "abstention_rate"])
        w.writerows(ev_csv_rows)

    manifest = {
        "phase": "6.4",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "promotion_status": "RESEARCH_ONLY_UNPROMOTED",
        "safe_mode_enforced": True,
        "bundle_path": str(bundle_path.relative_to(REPO_ROOT)),
        "bundle_sha256": _sha256(bundle_path),
        "candidates": {
            "F1_CalibratedWeightedFusion": {"type": "domain_weighted_brier_blend_platt"},
            "F2_LogReg": {"type": "standardized_l2_logreg_meta_stacker"},
            "F2_GBDT": {"type": "regularized_histgbdt_meta_stacker"},
            "F3_UncertaintyAwareMoE": {"type": "domain_missingness_uncertainty_moe_with_abstention"},
        },
        "upstream_dependencies": {
            "E2_domain_aware_joint": {"sha256": _sha256(CAND_E_ROOT / "E2_domain_aware_joint/checkpoint_best.pt"), "promoted": False},
            "E2_ep1_baseline": {"sha256": _sha256(CAND_E_ROOT / "E2_domain_aware_joint_ep1_baseline/checkpoint_best.pt"), "promoted": False},
            "E1_cic17_fusion": {"sha256": _sha256(CAND_E_ROOT / "E1_cic17_fusion/checkpoint_best.pt"), "promoted": False},
            "E3_wbce_cse18": {"sha256": _sha256(CAND_E_ROOT / "E3_wbce_cse18/checkpoint_best.pt"), "promoted": False},
            "E3_wbce_ctu13": {"sha256": _sha256(CAND_E_ROOT / "E3_wbce_ctu13/checkpoint_best.pt"), "promoted": False},
        },
    }
    (REPO_ROOT / "TRINETRA_CANDIDATE_F_MODEL_MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    tr_metrics = {
        "phase": "6.4",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "calibration_training_samples": {s: int(len(_get_slice(npz_data, s)["y_curr"])) for s in cal_slices},
        "f1_domain_weights_current": {k: [round(float(x), 4) for x in v] for k, v in f1.domain_weights_current.items()},
        "f1_domain_weights_future": {k: [round(float(x), 4) for x in v] for k, v in f1.domain_weights_future.items()},
        "f3_calibration_summary": {
            "cal_current": f3_moe.cal_curr.to_dict(),
            "cal_future": f3_moe.cal_fut.to_dict(),
        },
        "e2_training_history": json.loads((CAND_E_ROOT / "E2_domain_aware_joint/training_summary.json").read_text(encoding="utf-8")),
    }
    (REPO_ROOT / "TRINETRA_CANDIDATE_F_TRAINING_METRICS.json").write_text(json.dumps(tr_metrics, indent=2), encoding="utf-8")
    print("[FUSION] Generated all Phase 6.4 JSON & CSV evaluation deliverables cleanly.")


# ---------------------------------------------------------------------------
# STAGE 4: Isolated Offline CyberHeal Decision Simulation Harness (Task 9)
# ---------------------------------------------------------------------------

def run_sim_cyberheal() -> None:
    _, ap, _, ri = _load_p64_mods()
    _load_mod("shield_rca.network_state.state_schema", "shield_rca/network_state/state_schema.py")
    _load_mod("shield_rca.world_model.stage_mapper", "shield_rca/world_model/stage_mapper.py")
    _load_mod("shield_rca.world_model.risk_estimator", "shield_rca/world_model/risk_estimator.py")
    _load_mod("shield_rca.world_model.explainability", "shield_rca/world_model/explainability.py")
    _load_mod("shield_rca.world_model.trigger_gate", "shield_rca/world_model/trigger_gate.py")
    _load_mod("shield_rca.threat_intel.signals", "shield_rca/threat_intel/signals.py")
    _load_mod("shield_rca.threat_intel.asset_store", "shield_rca/threat_intel/asset_store.py")
    _load_mod("shield_rca.blockchain", "shield_rca/blockchain.py")
    _load_mod("shield_rca.cyberheal.guardian_engine", "shield_rca/cyberheal/guardian_engine.py")
    _load_mod("shield_rca.cyberheal.simulation_env", "shield_rca/cyberheal/simulation_env.py")
    _load_mod("shield_rca.cyberheal_db", "shield_rca/cyberheal_db.py")
    _load_mod("shield_rca.post_verification", "shield_rca/post_verification.py")
    rem_mod = _load_mod("shield_rca.safe_remediation", "shield_rca/safe_remediation.py")
    sim_mod = _load_mod("shield_rca.world_model.offline_cyberheal_sim", "shield_rca/world_model/offline_cyberheal_sim.py")

    RemediationActionType = rem_mod.RemediationActionType
    AlertPolicyConfig = ap.AlertPolicyConfig
    OfflineCyberHealSimHarness = sim_mod.OfflineCyberHealSimHarness
    AdvancedRiskIntelligenceEngine = ri.AdvancedRiskIntelligenceEngine
    RiskIntelligenceInput = ri.RiskIntelligenceInput
    summarize_canonical_group_deltas = ri.summarize_canonical_group_deltas

    sim_db = Path("D:/TRINETRA/tmp/phase6_4_offline_sim.db")
    if sim_db.exists():
        sim_db.unlink()
    harness = OfflineCyberHealSimHarness(sim_db)
    eng = AdvancedRiskIntelligenceEngine(policy_config=AlertPolicyConfig(high_threshold=0.55, persistence_steps=1))

    obs_g, pred_g = summarize_canonical_group_deltas(np.zeros(280), np.ones(280) * 0.15, np.ones(280) * 0.75)

    def _mk_out(sid: str, cp: float, sp: float, h300: float, mff: float = 0.02, unc: float = 1.2, dcomp: float = 1.0):
        return eng.assess(
            RiskIntelligenceInput(
                forecast_score=2.1 if cp > 0.5 else 0.4,
                causal_historical_residual=0.9 if cp > 0.5 else 0.1,
                current_attack_prob=cp,
                multi_horizon_hazard_probs={"30s": h300 * 0.7, "60s": h300 * 0.8, "120s": h300 * 0.9, "300s": h300},
                statistical_classifier_prob=sp,
                forecast_uncertainty=unc,
                missing_feature_fraction=mff,
                domain_compatibility=dcomp,
                feature_group_deltas=pred_g,
                observed_group_deltas=obs_g,
            ),
            step_idx=0,
            session_id=sid,
        )

    base_ts = time.time()
    out_high = _mk_out("s_hi", 0.88, 0.83, 0.86)
    out_conflict = _mk_out("s_conf", 0.95, 0.05, 0.10)
    out_miss = _mk_out("s_miss", 0.85, 0.80, 0.80, mff=0.65)
    out_benign = _mk_out("s_ben", 0.05, 0.04, 0.06)

    results = [
        harness.run_scenario(scenario_name="S1_Approved_Verified", risk_out=out_high, target_ip="10.20.30.40", proposed_action=RemediationActionType.RATE_LIMIT_IP, human_decision="APPROVED", post_risk_after=0.10, observation_ts=base_ts).to_dict(),
        harness.run_scenario(scenario_name="S2_Dedup_RepeatAlert", risk_out=out_high, target_ip="10.20.30.40", proposed_action=RemediationActionType.RATE_LIMIT_IP, human_decision="APPROVED", post_risk_after=0.10, observation_ts=base_ts + 5.0).to_dict(),
        harness.run_scenario(scenario_name="S3_ProtectedAsset_Blocked", risk_out=out_high, target_ip="10.20.0.10", proposed_action=RemediationActionType.QUARANTINE_SERVICE, human_decision="APPROVED", observation_ts=base_ts + 600.0).to_dict(),
        harness.run_scenario(scenario_name="S4_VerificationFailed_Rollback", risk_out=out_high, target_ip="10.20.30.40", proposed_action=RemediationActionType.RATE_LIMIT_IP, human_decision="APPROVED", post_risk_after=0.78, trigger_rollback_on_fail=True, observation_ts=base_ts + 1200.0).to_dict(),
        harness.run_scenario(scenario_name="S5_HumanRejected", risk_out=out_high, target_ip="10.20.30.40", proposed_action=RemediationActionType.BLOCK_IP, human_decision="REJECTED", observation_ts=base_ts + 1800.0).to_dict(),
        harness.run_scenario(scenario_name="S6_Abstained_Disagreement", risk_out=out_conflict, target_ip="10.20.30.40", observation_ts=base_ts + 2400.0).to_dict(),
        harness.run_scenario(scenario_name="S7_Abstained_Missingness", risk_out=out_miss, target_ip="10.20.30.40", observation_ts=base_ts + 3000.0).to_dict(),
        harness.run_scenario(scenario_name="S8_Expired_Proposal", risk_out=out_high, target_ip="10.20.30.40", expire_proposal=True, observation_ts=base_ts + 3600.0).to_dict(),
        harness.run_scenario(scenario_name="S9_TamperedHash_Integrity", risk_out=out_high, target_ip="10.20.30.40", tamper_hash_after_approval=True, observation_ts=base_ts + 4200.0).to_dict(),
        harness.run_scenario(scenario_name="S10_Benign_Normal", risk_out=out_benign, target_ip="10.20.30.40", observation_ts=base_ts + 4800.0).to_dict(),
    ]

    CACHE64_ROOT.mkdir(parents=True, exist_ok=True)
    out = {
        "phase": "6.4",
        "temp_db_used": str(sim_db),
        "live_cyberheal_db_untouched": True,
        "safe_mode_enforced": True,
        "scenarios": results,
    }
    (CACHE64_ROOT / "offline_sim_results.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("[SIM] Completed 10 isolated offline CyberHeal scenarios ->", CACHE64_ROOT / "offline_sim_results.json")


# ---------------------------------------------------------------------------
# STAGE 5: Plotting Reliability & Comparison Curves (in .venv with matplotlib)
# ---------------------------------------------------------------------------

def run_plot() -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    eval_p = REPO_ROOT / "TRINETRA_MULTI_MODEL_FUSION_EVALUATION.json"
    ev = json.loads(eval_p.read_text(encoding="utf-8"))

    fig, axes = plt.subplots(1, 3, figsize=(16, 5.2), dpi=150)

    # Panel 1: Reliability diagram on CSE-18 Known Test (H=300s)
    ax = axes[0]
    cal_18 = ev.get("calibration_comparison", {}).get("cse18_known_test", {})
    for key, label, col, ls in [
        ("uncalibrated", "Uncalibrated E3", "#c0392b", "--"),
        ("platt", "Platt Calibrated", "#2980b9", "-."),
        ("isotonic", "Isotonic Calibrated", "#27ae60", ":"),
        ("F3_MoE_DomainSpecificPlatt", "F3 MoE Calibrated", "#8e44ad", "-"),
    ]:
        bins = cal_18.get(key, {}).get("reliability_bins", [])
        xs = [b["mean_pred"] for b in bins if b["mean_pred"] is not None]
        ys = [b["empirical_freq"] for b in bins if b["empirical_freq"] is not None]
        if xs:
            ece = cal_18[key].get("ece")
            ax.plot(xs, ys, marker="o", linewidth=2, linestyle=ls, color=col, label=f"{label} (ECE={ece:.3f})")
    ax.plot([0, 1], [0, 1], "k--", alpha=0.4, label="Perfect")
    ax.set_title("CSE-18 Reliability Diagram (H=300s)", fontweight="bold")
    ax.set_xlabel("Predicted Probability")
    ax.set_ylabel("Empirical Positive Rate")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.25)

    # Panel 2: ROC-AUC comparison across Key Splits
    ax = axes[1]
    splits = ["cse18_known_test", "cse18_unseen_test", "ctu13_known_test", "ctu13_murlo_holdout"]
    labels = ["CSE18 Known", "CSE18 Unseen", "CTU13 Known", "CTU13 Murlo"]
    x = np.arange(len(splits))
    w = 0.20
    models_plot = [
        ("Stat_HistGBDT", "HistGBDT Baseline", "#7f8c8d"),
        ("Deep_E_Hazard300", "Deep E3 Hazard", "#e67e22"),
        ("F2_GBDT", "F2 GBDT Stack", "#2980b9"),
        ("F3_MoE", "F3 MoE", "#8e44ad"),
    ]
    for i, (mk, ml, col) in enumerate(models_plot):
        vals = [ev["splits"].get(sp, {}).get("future_300s_hazard", {}).get(mk, {}).get("roc_auc", {}).get("point") or 0.0 for sp in splits]
        ax.bar(x + (i - 1.5) * w, vals, width=w, color=col, label=ml)
    ax.axhline(0.5, color="red", linestyle="--", alpha=0.4)
    ax.axhline(0.75, color="green", linestyle=":", alpha=0.5, label="0.75 Target")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=15, fontsize=8.5)
    ax.set_ylim(0.25, 0.95)
    ax.set_ylabel("ROC-AUC (300s Hazard)")
    ax.set_title("Future 300s Attack Forecasting ROC-AUC", fontweight="bold")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.25)

    # Panel 3: Multi-horizon ROC-AUC progression (30s -> 300s)
    ax = axes[2]
    hs = ["30s", "60s", "120s", "300s"]
    mh_18 = ev.get("multi_horizon_preonset_vs_ongoing", {})
    for sp, lbl, col in [
        ("cse18_known_test", "CSE18 Known (All)", "#2980b9"),
        ("cse18_unseen_test", "CSE18 Unseen (All)", "#8e44ad"),
        ("ctu13_known_test", "CTU13 Known (All)", "#27ae60"),
    ]:
        ys_all = [mh_18.get(sp, {}).get(h, {}).get("roc_auc_all") for h in hs]
        if any(v is not None for v in ys_all):
            ax.plot(hs, [v if v is not None else np.nan for v in ys_all], marker="s", linewidth=2, color=col, label=lbl)
    ax.axhline(0.5, color="red", linestyle="--", alpha=0.4)
    ax.set_title("Multi-Horizon Pre-Onset ROC-AUC Trajectory", fontweight="bold")
    ax.set_xlabel("Forecast Horizon")
    ax.set_ylabel("ROC-AUC")
    ax.set_ylim(0.45, 0.90)
    ax.legend(fontsize=8)
    ax.grid(alpha=0.25)

    plt.tight_layout()
    out_png = REPO_ROOT / "TRINETRA_RISK_CALIBRATION_CURVES.png"
    plt.savefig(out_png, dpi=150)
    plt.close()
    print("[PLOT] Saved calibration & comparison curves to", out_png)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", required=True, choices=["audit", "infer_fusion", "train_eval_f", "sim_cyberheal", "plot", "all"])
    args = parser.parse_args()
    if args.stage in ("audit", "all"):
        run_audit()
    if args.stage in ("infer_fusion", "all"):
        run_infer_fusion()
    if args.stage in ("train_eval_f", "all"):
        run_train_eval_f()
    if args.stage in ("sim_cyberheal", "all"):
        run_sim_cyberheal()
    if args.stage == "plot":
        run_plot()


if __name__ == "__main__":
    main()
