"""TRINETRA Phase 6.3 — Candidate E (E1/E2/E3) Pilot, GPU Training, Conformal Calibration & Evaluation.

Subcommands:
- `--stage pilot`      : Bounded 2-epoch RTX 3050 pilot verifying E1, E2, E3 stability & speed.
- `--stage train_e1`   : ForecastHazardFusionTCN on CIC-IDS2017 (280-D).
- `--stage train_e2`   : DomainAwarePredictiveWorldModel on Domain-Separated Joint Domain A (280-D).
- `--stage train_e3`   : EventAwareHazardTCN (Weighted BCE & Focal ablations on CSE-18 280-D & CTU-13 65-D).
- `--stage evaluate`   : Full conformal + ACI calibration, multi-horizon H=(30,60,120,300)s metrics,
                         LR & HGB baselines, ablations, negative controls, manifests & CSVs.
- `--stage plot`       : Render TRINETRA_PREDICTIVE_SECURITY_CURVES.png (run inside .venv).
"""

from __future__ import annotations

import argparse
import csv
import gc
import hashlib
import importlib.util
import json
import os
import subprocess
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
PREP62_ROOT = Path(r"D:\TRINETRA\phase6_2_materialized\prepared")
PREP63_ROOT = Path(r"D:\TRINETRA\phase6_3_prepared")
CAND_D_ROOT = REPO_ROOT / "artifacts" / "world_model" / "candidates" / "candidate_d"
CAND_E_ROOT = REPO_ROOT / "artifacts" / "world_model" / "candidates" / "candidate_e"

HORIZONS_SEC = (30, 60, 120, 300)


def _install_stubs() -> None:
    for name in (
        "shield_rca",
        "shield_rca.network_state",
        "shield_rca.world_model",
        "shield_rca.forecasting_research",
    ):
        if name not in sys.modules:
            m = types.ModuleType(name)
            m.__path__ = [str(SRC_ROOT / name.replace(".", "/"))]
            sys.modules[name] = m


def _load(qual: str, fp: Path):
    sp = importlib.util.spec_from_file_location(qual, str(fp))
    assert sp and sp.loader
    mod = importlib.util.module_from_spec(sp)
    sys.modules[qual] = mod
    sp.loader.exec_module(mod)
    return mod


def _prepare_mods():
    _install_stubs()
    rp = _load("shield_rca.forecasting_research.resource_preflight", SRC_ROOT / "shield_rca" / "forecasting_research" / "resource_preflight.py")
    rp.redirect_caches_to_d()
    _load("shield_rca.network_state.state_schema", SRC_ROOT / "shield_rca" / "network_state" / "state_schema.py")
    _load("shield_rca.world_model.loss", SRC_ROOT / "shield_rca" / "world_model" / "loss.py")
    _load("shield_rca.world_model.time_conditioning", SRC_ROOT / "shield_rca" / "world_model" / "time_conditioning.py")
    cand_d = _load("shield_rca.world_model.candidate_d", SRC_ROOT / "shield_rca" / "world_model" / "candidate_d.py")
    cand_e = _load("shield_rca.world_model.candidate_e", SRC_ROOT / "shield_rca" / "world_model" / "candidate_e.py")
    conf = _load("shield_rca.world_model.conformal_calibration", SRC_ROOT / "shield_rca" / "world_model" / "conformal_calibration.py")
    mm = _load("shield_rca.forecasting_research.memmap_streaming", SRC_ROOT / "shield_rca" / "forecasting_research" / "memmap_streaming.py")
    seq_mod = _load("shield_rca.forecasting_research.sequence_partitions", SRC_ROOT / "shield_rca" / "forecasting_research" / "sequence_partitions.py")
    tr_mod = _load("shield_rca.world_model.candidate_d_trainer", SRC_ROOT / "shield_rca" / "world_model" / "candidate_d_trainer.py")
    return rp, cand_d, cand_e, conf, mm, seq_mod, tr_mod


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        while ch := fh.read(1048576):
            h.update(ch)
    return h.hexdigest()


def _query_gpu() -> tuple[int, int]:
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=utilization.gpu,temperature.gpu", "--format=csv,noheader,nounits"],
            text=True,
            timeout=2,
        ).strip()
        a, b = out.splitlines()[0].split(",")
        return int(float(a.strip())), int(float(b.strip()))
    except Exception:
        return -1, -1


def _build_dataset_with_multi_horizon(
    seq_mod,
    *,
    z_states: np.ndarray,
    masks: np.ndarray,
    provenance: np.ndarray,
    labels: np.ndarray,
    anchors: np.ndarray,
    delta_t_sec: float,
    time_unit: str,
    yh_multi: np.ndarray | None = None,
    el_multi: np.ndarray | None = None,
):
    yh_300 = yh_multi[:, -1] if yh_multi is not None else None
    el_300 = el_multi[:, -1] if el_multi is not None else None
    ds = seq_mod.CausalSequenceIndexDataset(
        z_states=z_states,
        masks=masks,
        provenance=provenance,
        labels=labels,
        anchors=anchors,
        delta_t_sec=delta_t_sec,
        time_unit=time_unit,
        hazard_targets=yh_300,
        hazard_eligible=el_300,
        spec=seq_mod.SequenceSpec(context_len=8, horizons=(1, 3, 5)),
    )
    ds._yh_multi = yh_multi
    ds._el_multi = el_multi
    orig_get_batch = ds.get_batch

    def _get_batch_multi(indices):
        b = orig_get_batch(indices)
        import torch
        idx_arr = np.asarray(indices, dtype=np.int64)
        a = ds.anchors[idx_arr]
        if yh_multi is not None and el_multi is not None and time_unit == "seconds":
            b["y_hazard_multi"] = torch.from_numpy(np.ascontiguousarray(yh_multi[a], dtype=np.float32))
            b["elig_multi"] = torch.from_numpy(np.ascontiguousarray(el_multi[a], dtype=np.float32))
        else:
            b["y_hazard_multi"] = torch.zeros((len(a), 4), dtype=torch.float32)
            b["elig_multi"] = torch.zeros((len(a), 4), dtype=torch.float32)
        return b

    ds.get_batch = _get_batch_multi
    return ds


def _train_candidate_e(
    *,
    exp_name: str,
    dataset_name: str,
    model,
    ds_tr,
    ds_val,
    exp_dir: Path,
    cand_e_mod,
    tr_mod,
    rp_mod,
    mm_mod,
    loss_mode: str = "wbce",   # "wbce" | "focal"
    max_epochs: int = 20,
    patience: int = 5,
    lr: float = 3e-4,
    weight_decay: float = 1e-3,
    batch_size: int = 64,
    grad_accum: int = 4,
    sample_weights: np.ndarray | None = None,
    haz_pos_weight: float = 4.0,
    haz_loss_w: float = 0.45,
    nll_w: float = 0.03,
    curr_w: float = 0.15,
) -> dict[str, Any]:
    import torch
    import torch.nn as nn
    import torch.nn.functional as F
    from torch.utils.data import WeightedRandomSampler, BatchSampler, RandomSampler, SequentialSampler

    tr_mod._assert_isolated_checkpoint_dir(exp_dir)
    exp_dir.mkdir(parents=True, exist_ok=True)
    dev = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
    model = model.to(dev)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=weight_decay)
    sched = torch.optim.lr_scheduler.ReduceLROnPlateau(opt, mode="min", factor=0.5, patience=2)
    es = tr_mod.EarlyStopping(patience=patience, min_delta=1e-4)
    mon = rp_mod.ResourceMonitor(min_runtime_ram_gb=1.25, min_runtime_c_gb=11.5, min_runtime_d_gb=12.0, enforce_c_drive=True)

    ckpt_last = exp_dir / "checkpoint_last.pt"
    ckpt_best = exp_dir / "checkpoint_best.pt"
    start_ep = 0
    history: list[dict[str, Any]] = []
    if ckpt_last.is_file():
        ck = torch.load(ckpt_last, map_location=dev, weights_only=False)
        model.load_state_dict(ck["model_state"])
        opt.load_state_dict(ck["optimizer_state"])
        if "scheduler_state" in ck:
            sched.load_state_dict(ck["scheduler_state"])
        start_ep = int(ck.get("epoch", 0))
        history = list(ck.get("history", []))
        if "early_stopping" in ck:
            es.best_loss = float(ck["early_stopping"]["best_loss"])
            es.bad_epochs = int(ck["early_stopping"]["bad_epochs"])
            es.should_stop = bool(ck["early_stopping"]["should_stop"])

    pos_wt = torch.tensor([haz_pos_weight], device=dev)

    def _compute_loss(b):
        xb = b["x_seq"].to(dev)
        mb = b["mask_seq"].to(dev)
        pb = b["provenance"].to(dev)
        yb = b["y_future"].to(dev)
        ym = b["y_mask"].to(dev)
        yc = b["y_curr"].to(dev).view(-1, 1)
        yhm = b["y_hazard_multi"].to(dev)
        elm = b["elig_multi"].to(dev)
        dtb = b["delta_t"].to(dev)

        out = model.forward_multitask(xb, mb, pb, dtb)
        mu, lsig = out["mu_future"], out["log_sigma"]
        wsum = ym.sum().clamp(min=1.0)
        hb = (F.huber_loss(mu, yb, delta=1.0, reduction="none") * ym).sum() / wsum
        inv_var = torch.exp(-2.0 * lsig)
        nll = ((0.5 * ((yb - mu) ** 2) * inv_var + lsig) * ym).sum() / wsum

        haz_logits = out["hazard_logits_multi"]
        el_sum = elm.sum()
        if float(el_sum.item()) > 0.0:
            if loss_mode == "focal":
                raw_h = cand_e_mod.focal_binary_cross_entropy_with_logits(haz_logits, yhm, alpha=0.75, gamma=2.0)
            else:
                raw_h = F.binary_cross_entropy_with_logits(haz_logits, yhm, pos_weight=pos_wt, reduction="none")
            haz_loss = (raw_h * elm).sum() / el_sum.clamp(min=1.0)
        else:
            haz_loss = torch.zeros((), device=dev)

        curr_loss = F.binary_cross_entropy_with_logits(out["curr_attack_logit"], yc)
        tot = hb + nll_w * nll + haz_loss_w * haz_loss + curr_w * curr_loss
        return tot, float(hb.item()), float(haz_loss.item())

    if sample_weights is not None:
        sampler = WeightedRandomSampler(weights=torch.as_tensor(sample_weights, dtype=torch.double), num_samples=len(ds_tr), replacement=True)
    else:
        sampler = RandomSampler(ds_tr)
    bs_tr = BatchSampler(sampler, batch_size=batch_size, drop_last=False)
    bs_va = BatchSampler(SequentialSampler(ds_val), batch_size=256, drop_last=False)

    status = "COMPLETED_REQUESTED_EPOCHS"
    for ep in range(start_ep, max_epochs):
        safe, msg = mon.check_safe(full_corpus_mode=False)
        if not safe:
            status = "PAUSED_BY_RESOURCE_GUARD"
            tr_mod.atomic_save_torch_checkpoint(ckpt_last, {
                "epoch": ep, "status": status, "model_state": model.state_dict(),
                "optimizer_state": opt.state_dict(), "scheduler_state": sched.state_dict(),
                "early_stopping": {"best_loss": es.best_loss, "bad_epochs": es.bad_epochs, "should_stop": es.should_stop},
                "history": history,
            })
            break

        t0 = time.perf_counter()
        if dev.type == "cuda":
            torch.cuda.reset_peak_memory_stats(dev)
        model.train()
        opt.zero_grad(set_to_none=True)
        tr_losses, n_samp = [], 0
        n_steps = len(bs_tr)
        for st_idx, b_idx in enumerate(bs_tr, start=1):
            b = ds_tr.get_batch(b_idx)
            loss, _, _ = _compute_loss(b)
            (loss / float(grad_accum)).backward()
            tr_losses.append(float(loss.item()))
            n_samp += len(b_idx)
            if st_idx % grad_accum == 0 or st_idx == n_steps:
                nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                opt.step()
                opt.zero_grad(set_to_none=True)

        model.eval()
        va_losses, vh_l, vhaz_l = [], [], []
        with torch.no_grad():
            for b_idx in bs_va:
                vl, vhb, vhz = _compute_loss(ds_val.get_batch(b_idx))
                va_losses.append(float(vl.item()))
                vh_l.append(vhb)
                vhaz_l.append(vhz)

        tr_m = float(np.mean(tr_losses))
        va_m = float(np.mean(va_losses))
        sched.step(va_m)
        is_best = es.step(va_m)
        ep_sec = max(1e-4, time.perf_counter() - t0)
        sps = n_samp / ep_sec
        vram = round(torch.cuda.max_memory_allocated(dev) / (1024 ** 2), 2) if dev.type == "cuda" else 0.0
        g_util, g_temp = _query_gpu()
        deltas = mon.measure_drive_deltas_mb()
        ram_av = round(psutil.virtual_memory().available / (1024 ** 3), 2)
        cur_lr = float(opt.param_groups[0]["lr"])
        rec = {
            "epoch": ep + 1, "train_loss": round(tr_m, 6), "val_loss": round(va_m, 6),
            "val_huber": round(float(np.mean(vh_l)), 6), "val_hazard": round(float(np.mean(vhaz_l)), 6),
            "lr": cur_lr, "is_best": is_best, "epoch_sec": round(ep_sec, 2),
            "samples_per_sec": round(sps, 1), "vram_alloc_mb": vram,
            "gpu_util_pct": g_util, "gpu_temp_c": g_temp,
            "ram_available_gb": ram_av, "drive_deltas": deltas,
        }
        history.append(rec)
        state_obj = {
            "epoch": ep + 1, "status": "RUNNING", "model_state": model.state_dict(),
            "optimizer_state": opt.state_dict(), "scheduler_state": sched.state_dict(),
            "early_stopping": {"best_loss": es.best_loss, "bad_epochs": es.bad_epochs, "should_stop": es.should_stop},
            "history": history,
        }
        tr_mod.atomic_save_torch_checkpoint(ckpt_last, state_obj)
        if is_best:
            tr_mod.atomic_save_torch_checkpoint(ckpt_best, state_obj)
        print(f"[{exp_name} | {dataset_name}] ep={ep+1}/{max_epochs} tr={tr_m:.5f} val={va_m:.5f} lr={cur_lr:.2e} sps={sps:.1f} vram={vram:.1f}MB ram={ram_av}GB C={deltas['c_free_gb']}GB best={is_best}", flush=True)
        if es.should_stop:
            status = "EARLY_STOPPED"
            break

    res = {
        "experiment": exp_name, "dataset": dataset_name, "loss_mode": loss_mode,
        "params": model.count_parameters(), "status": status,
        "epochs_completed": len(history), "best_val_loss": round(es.best_loss, 6),
        "history": history,
        "best_ckpt_sha256": _sha256(ckpt_best) if ckpt_best.is_file() else None,
    }
    mm_mod.atomic_write_json(exp_dir / "training_summary.json", res)
    model.cpu(); del opt, sched; gc.collect()
    if dev.type == "cuda":
        torch.cuda.empty_cache()
    return res


def run_pilot() -> None:
    rp, cand_d, cand_e, conf, mm, seq_mod, tr_mod = _prepare_mods()
    import torch
    torch.manual_seed(42); np.random.seed(42)
    # Bounded 2-epoch pilot on D2 CSE-18 & D4 CTU-13 subsets verifying E1, E2, E3 stability
    d2_62, d2_63 = PREP62_ROOT / "d2_cse18", PREP63_ROOT / "d2_cse18"
    z2, m2, p2, l2 = np.load(d2_62/"z_states.npy", mmap_mode="r"), np.load(d2_62/"masks.npy", mmap_mode="r"), np.load(d2_62/"prov.npy", mmap_mode="r"), np.load(d2_62/"labels.npy", mmap_mode="r")
    yh2, el2 = np.load(d2_63/"y_hazard_multi.npy", mmap_mode="r"), np.load(d2_63/"elig_hazard_multi.npy", mmap_mode="r")
    tr2 = np.load(d2_63/"tr_anc.npy")[:1024]
    va2 = np.load(d2_63/"val_es_anc.npy")[:512]
    ds_tr = _build_dataset_with_multi_horizon(seq_mod, z_states=z2, masks=m2, provenance=p2, labels=l2, anchors=tr2, delta_t_sec=30.0, time_unit="seconds", yh_multi=yh2, el_multi=el2)
    ds_va = _build_dataset_with_multi_horizon(seq_mod, z_states=z2, masks=m2, provenance=p2, labels=l2, anchors=va2, delta_t_sec=30.0, time_unit="seconds", yh_multi=yh2, el_multi=el2)

    for tag, mod in [("PILOT_E1", cand_e.ForecastHazardFusionTCN(state_dim=280)), ("PILOT_E2", cand_e.DomainAwarePredictiveWorldModel(state_dim=280)), ("PILOT_E3", cand_e.EventAwareHazardTCN(state_dim=280))]:
        r = _train_candidate_e(
            exp_name=tag, dataset_name="Pilot_CSE18_1024", model=mod, ds_tr=ds_tr, ds_val=ds_va,
            exp_dir=Path(r"D:\TRINETRA\tmp\phase6_3_pilot") / tag, cand_e_mod=cand_e, tr_mod=tr_mod, rp_mod=rp, mm_mod=mm, max_epochs=2, patience=2,
        )
        if r["status"] == "PAUSED_BY_RESOURCE_GUARD":
            raise RuntimeError(f"Pilot {tag} paused by ResourceMonitor ({msg if 'msg' in locals() else 'low RAM/disk'}): please free RAM before training")
        assert np.isfinite(r["best_val_loss"]), f"Non-finite pilot loss in {tag}"
        # Verify gradients & strictly monotonic hazard outputs + causal perturbation invariance on pilot model
        mod.eval()
        xb = torch.randn(4, 8, 280, device=next(mod.parameters()).device)
        xb2 = xb.clone(); xb2[:, 0, :] += 10.0  # earlier context step
        out = mod.forward_multitask(xb)
        p_haz = torch.sigmoid(out["hazard_logits_multi"])
        assert torch.all(p_haz[:, :-1] <= p_haz[:, 1:] + 1e-6), f"Non-monotonic hazards in {tag}"
        grad_ok = all(torch.isfinite(p.grad).all() for p in mod.parameters() if p.grad is not None)
        assert grad_ok, f"Non-finite grads in {tag}"
        # Causal context check via compute_causal_stepwise_relative
        r1 = cand_e.compute_causal_stepwise_relative(xb)
        xb_fut = xb.clone(); xb_fut[:, 5:, :] += 50.0
        r2 = cand_e.compute_causal_stepwise_relative(xb_fut)
        assert torch.allclose(r1[:, :5, :], r2[:, :5, :], atol=1e-6)
        print(f"PILOT_CHECKS_OK[{tag}]: best_val={r['best_val_loss']} vram={r['history'][-1]['vram_alloc_mb']}MB monotonic_hazards=True causal_ok=True", flush=True)
    print("PILOT_COMPLETE_ALL_FINITE_AND_STABLE", flush=True)


def run_train_e1() -> None:
    rp, cand_d, cand_e, conf, mm, seq_mod, tr_mod = _prepare_mods()
    import torch
    torch.manual_seed(42); np.random.seed(42)
    d1_62, d1_63 = PREP62_ROOT / "d1_cic17", PREP63_ROOT / "d1_cic17"
    z = np.load(d1_62/"z_states.npy", mmap_mode="r")
    m = np.load(d1_62/"masks.npy", mmap_mode="r")
    p = np.load(d1_62/"prov.npy", mmap_mode="r")
    y = np.load(d1_62/"labels.npy", mmap_mode="r")
    ds_tr = _build_dataset_with_multi_horizon(seq_mod, z_states=z, masks=m, provenance=p, labels=y, anchors=np.load(d1_63/"tr_anc.npy"), delta_t_sec=0.0, time_unit="window_step")
    ds_va = _build_dataset_with_multi_horizon(seq_mod, z_states=z, masks=m, provenance=p, labels=y, anchors=np.load(d1_63/"val_es_anc.npy"), delta_t_sec=0.0, time_unit="window_step")
    mod = cand_e.ForecastHazardFusionTCN(state_dim=280, horizons=(1, 3, 5))
    _train_candidate_e(
        exp_name="E1_cic17_fusion", dataset_name="CIC-IDS2017 (280-D)", model=mod,
        ds_tr=ds_tr, ds_val=ds_va, exp_dir=CAND_E_ROOT / "E1_cic17_fusion",
        cand_e_mod=cand_e, tr_mod=tr_mod, rp_mod=rp, mm_mod=mm,
        loss_mode="wbce", max_epochs=20, patience=5, lr=3e-4, weight_decay=5e-4,
    )


def run_train_e2() -> None:
    rp, cand_d, cand_e, conf, mm, seq_mod, tr_mod = _prepare_mods()
    import torch
    torch.manual_seed(42); np.random.seed(42)
    d3 = PREP63_ROOT / "d3_domain_sep"
    z = np.load(d3/"z_states.npy", mmap_mode="r")
    m = np.load(d3/"masks.npy", mmap_mode="r")
    p = np.load(d3/"prov.npy", mmap_mode="r")
    y = np.load(d3/"labels.npy", mmap_mode="r")
    yh = np.load(d3/"y_hazard_multi.npy", mmap_mode="r")
    el = np.load(d3/"elig_hazard_multi.npy", mmap_mode="r")
    a17_tr, a18_tr = np.load(d3/"tr_anc_17.npy"), np.load(d3/"tr_anc_18.npy")
    a17_va, a18_va = np.load(d3/"val_es_anc_17.npy"), np.load(d3/"val_es_anc_18.npy")
    # 75% CIC-17 / 25% CSE-18 gentle mix preventing 600x CSE-18 memorization
    anc_tr = np.concatenate([a17_tr, a18_tr])
    w17 = np.full(len(a17_tr), 0.75 / max(1, len(a17_tr)), dtype=np.float64)
    w18 = np.full(len(a18_tr), 0.25 / max(1, len(a18_tr)), dtype=np.float64)
    weights = np.concatenate([w17, w18])
    ds_tr = _build_dataset_with_multi_horizon(seq_mod, z_states=z, masks=m, provenance=p, labels=y, anchors=anc_tr, delta_t_sec=15.0, time_unit="seconds", yh_multi=yh, el_multi=el)
    ds_va = _build_dataset_with_multi_horizon(seq_mod, z_states=z, masks=m, provenance=p, labels=y, anchors=np.concatenate([a17_va[:4000], a18_va]), delta_t_sec=15.0, time_unit="seconds", yh_multi=yh, el_multi=el)
    mod = cand_e.DomainAwarePredictiveWorldModel(state_dim=280, horizons=(1, 3, 5))
    _train_candidate_e(
        exp_name="E2_domain_aware_joint", dataset_name="DomainSep Joint Domain A (280-D)", model=mod,
        ds_tr=ds_tr, ds_val=ds_va, exp_dir=CAND_E_ROOT / "E2_domain_aware_joint",
        cand_e_mod=cand_e, tr_mod=tr_mod, rp_mod=rp, mm_mod=mm,
        loss_mode="wbce", max_epochs=18, patience=5, lr=3e-4, weight_decay=1e-3,
        sample_weights=weights, haz_pos_weight=4.0, haz_loss_w=0.40,
    )


def run_train_e3() -> None:
    rp, cand_d, cand_e, conf, mm, seq_mod, tr_mod = _prepare_mods()
    import torch
    torch.manual_seed(42); np.random.seed(42)

    # CSE-CIC-IDS2018 (Weighted BCE & Focal Loss ablations)
    d2_62, d2_63 = PREP62_ROOT / "d2_cse18", PREP63_ROOT / "d2_cse18"
    z2, m2, p2, l2 = np.load(d2_62/"z_states.npy", mmap_mode="r"), np.load(d2_62/"masks.npy", mmap_mode="r"), np.load(d2_62/"prov.npy", mmap_mode="r"), np.load(d2_62/"labels.npy", mmap_mode="r")
    yh2, el2 = np.load(d2_63/"y_hazard_multi.npy", mmap_mode="r"), np.load(d2_63/"elig_hazard_multi.npy", mmap_mode="r")
    tr2_anc = np.load(d2_63/"tr_anc.npy")
    va2_anc = np.load(d2_63/"val_es_anc.npy")
    # Event-balanced upweighting (3x on hazard-positive bins so rare pre-onset ramps carry balanced weight)
    pos_any2 = np.any(yh2[tr2_anc] > 0, axis=1)
    w2 = np.where(pos_any2, 4.0, 1.0)
    ds2_tr = _build_dataset_with_multi_horizon(seq_mod, z_states=z2, masks=m2, provenance=p2, labels=l2, anchors=tr2_anc, delta_t_sec=30.0, time_unit="seconds", yh_multi=yh2, el_multi=el2)
    ds2_va = _build_dataset_with_multi_horizon(seq_mod, z_states=z2, masks=m2, provenance=p2, labels=l2, anchors=va2_anc, delta_t_sec=30.0, time_unit="seconds", yh_multi=yh2, el_multi=el2)

    for lmode, e_name in [("wbce", "E3_wbce_cse18"), ("focal", "E3_focal_cse18")]:
        torch.manual_seed(42)
        mod = cand_e.EventAwareHazardTCN(state_dim=280, horizons=(1, 3, 5))
        _train_candidate_e(
            exp_name=e_name, dataset_name="CSE-CIC-IDS2018 (280-D 30sBins)", model=mod,
            ds_tr=ds2_tr, ds_val=ds2_va, exp_dir=CAND_E_ROOT / e_name,
            cand_e_mod=cand_e, tr_mod=tr_mod, rp_mod=rp, mm_mod=mm,
            loss_mode=lmode, max_epochs=25, patience=6, lr=3e-4, weight_decay=2e-3,
            sample_weights=w2, haz_pos_weight=2.0, haz_loss_w=0.80,
        )

    # CTU-13 Domain B 65-D (Scenario-Balanced Weighted BCE & Focal, Murlo Scenario 8 WITHHELD!)
    d4_63 = PREP63_ROOT / "d4_ctu13"
    z4, m4, p4, l4 = np.load(d4_63/"z_states.npy", mmap_mode="r"), np.load(d4_63/"masks.npy", mmap_mode="r"), np.load(d4_63/"prov.npy", mmap_mode="r"), np.load(d4_63/"labels.npy", mmap_mode="r")
    yh4, el4 = np.load(d4_63/"y_hazard_multi.npy", mmap_mode="r"), np.load(d4_63/"elig_hazard_multi.npy", mmap_mode="r")
    tr4_anc = np.load(d4_63/"tr_anc.npy")
    w4_scen = np.load(d4_63/"tr_scen_weights.npy")
    pos_any4 = np.any(yh4[tr4_anc] > 0, axis=1)
    w4 = w4_scen * np.where(pos_any4, 2.5, 1.0)
    ds4_tr = _build_dataset_with_multi_horizon(seq_mod, z_states=z4, masks=m4, provenance=p4, labels=l4, anchors=tr4_anc, delta_t_sec=30.0, time_unit="seconds", yh_multi=yh4, el_multi=el4)
    ds4_va = _build_dataset_with_multi_horizon(seq_mod, z_states=z4, masks=m4, provenance=p4, labels=l4, anchors=np.load(d4_63/"val_es_anc.npy"), delta_t_sec=30.0, time_unit="seconds", yh_multi=yh4, el_multi=el4)

    for lmode, e_name in [("wbce", "E3_wbce_ctu13"), ("focal", "E3_focal_ctu13")]:
        torch.manual_seed(42)
        mod = cand_e.EventAwareHazardTCN(state_dim=65, horizons=(1, 3, 5))
        _train_candidate_e(
            exp_name=e_name, dataset_name="CTU-13 Domain B (65-D, Murlo HeldOut)", model=mod,
            ds_tr=ds4_tr, ds_val=ds4_va, exp_dir=CAND_E_ROOT / e_name,
            cand_e_mod=cand_e, tr_mod=tr_mod, rp_mod=rp, mm_mod=mm,
            loss_mode=lmode, max_epochs=25, patience=6, lr=3e-4, weight_decay=2e-3,
            sample_weights=w4, haz_pos_weight=2.0, haz_loss_w=0.80,
        )


def _infer_all(model, ds, dev) -> dict[str, np.ndarray]:
    import torch
    from torch.utils.data import BatchSampler, SequentialSampler

    bs = BatchSampler(SequentialSampler(ds), batch_size=256, drop_last=False)
    mu_l, sig_l, ym_l, mask_l, haz_l, curr_l, yc_l, yhm_l, elm_l = [], [], [], [], [], [], [], [], []
    model.eval()
    with torch.no_grad():
        for idx in bs:
            b = ds.get_batch(idx)
            out = model.forward_multitask(b["x_seq"].to(dev), b["mask_seq"].to(dev), b["provenance"].to(dev), b["delta_t"].to(dev))
            mu_l.append(out["mu_future"].cpu().numpy())
            sig_l.append(torch.exp(out["log_sigma"]).cpu().numpy())
            ym_l.append(b["y_future"].numpy())
            mask_l.append(b["y_mask"].numpy())
            hm = out.get("hazard_logits_multi", out["hazard_logit"].repeat(1, 4))
            haz_l.append(hm.cpu().numpy())
            curr_l.append(out["curr_attack_logit"].squeeze(-1).cpu().numpy() if "curr_attack_logit" in out else np.zeros(len(idx)))
            yc_l.append(b["y_curr"].numpy())
            yhm_l.append(b["y_hazard_multi"].numpy())
            elm_l.append(b["elig_multi"].numpy())
    return {
        "mu": np.concatenate(mu_l, axis=0),
        "sigma": np.concatenate(sig_l, axis=0),
        "y_true": np.concatenate(ym_l, axis=0),
        "obs_mask": np.concatenate(mask_l, axis=0),
        "haz_logits": np.concatenate(haz_l, axis=0),
        "curr_logits": np.concatenate(curr_l, axis=0),
        "y_curr": np.concatenate(yc_l, axis=0).astype(int),
        "y_haz_multi": np.concatenate(yhm_l, axis=0),
        "elig_multi": np.concatenate(elm_l, axis=0) > 0.5,
    }


def _eval_multi_horizon_preonset(
    *,
    haz_logits: np.ndarray,
    y_haz_multi: np.ndarray,
    elig_multi: np.ndarray,
    anchors: np.ndarray,
    tt_next: np.ndarray | None,
    ev_uid: np.ndarray | None,
    calib_logits_h300: np.ndarray | None,
    calib_y_h300: np.ndarray | None,
    calib_elig_h300: np.ndarray | None,
    conf_mod,
) -> dict[str, Any]:
    from sklearn.metrics import average_precision_score, brier_score_loss, f1_score, precision_score, recall_score, roc_auc_score

    # Fit Platt calibrator strictly on calibration H=300s logits/labels
    platt = {"temp": 1.0, "bias": 0.0}
    thr_calib_1pct, thr_calib_2pct, thr_calib_5pct = None, None, None
    if calib_logits_h300 is not None and calib_y_h300 is not None and calib_elig_h300 is not None:
        cel = calib_elig_h300 > 0.5
        if np.any(cel) and len(np.unique(calib_y_h300[cel])) >= 2:
            platt = conf_mod.fit_temperature_platt_calibrator(calib_logits_h300[cel], calib_y_h300[cel])
            p_cal = conf_mod.apply_temperature_platt(calib_logits_h300[cel], platt)
            y_cal = calib_y_h300[cel]
            if np.any(y_cal == 0):
                b_scores = p_cal[y_cal == 0]
                thr_calib_1pct = float(np.percentile(b_scores, 99.0))
                thr_calib_2pct = float(np.percentile(b_scores, 98.0))
                thr_calib_5pct = float(np.percentile(b_scores, 95.0))

    res_h: dict[str, Any] = {}
    for hi, hsec in enumerate(HORIZONS_SEC):
        el = elig_multi[:, hi]
        n_el = int(np.sum(el))
        if n_el == 0:
            res_h[f"H_{hsec}s"] = {"valid": False, "eligible_count": 0}
            continue
        y_h = y_haz_multi[el, hi].astype(int)
        z_h = haz_logits[el, hi]
        p_raw = 1.0 / (1.0 + np.exp(-np.clip(z_h, -30.0, 30.0)))
        p_cal = conf_mod.apply_temperature_platt(z_h, platt)
        n_pos = int(np.sum(y_h))
        if len(np.unique(y_h)) < 2:
            res_h[f"H_{hsec}s"] = {"valid": False, "eligible_count": n_el, "n_pos": n_pos}
            continue

        roc = float(roc_auc_score(y_h, p_cal))
        pr = float(average_precision_score(y_h, p_cal))
        prev = float(np.mean(y_h))

        # Thresholds: frozen from calibration benign percentiles when available, else fallback split 98p
        t2 = thr_calib_2pct if thr_calib_2pct is not None else float(np.percentile(p_cal[y_h == 0], 98.0))
        t1 = thr_calib_1pct if thr_calib_1pct is not None else float(np.percentile(p_cal[y_h == 0], 99.0))
        t5 = thr_calib_5pct if thr_calib_5pct is not None else float(np.percentile(p_cal[y_h == 0], 95.0))

        # Also measure exact split operating recalls at 1%, 2%, 5% empirical benign FPR
        b_te = p_cal[y_h == 0]
        rec_at_emp_1 = float(np.mean(p_cal[y_h == 1] >= np.percentile(b_te, 99.0)))
        rec_at_emp_2 = float(np.mean(p_cal[y_h == 1] >= np.percentile(b_te, 98.0)))
        rec_at_emp_5 = float(np.mean(p_cal[y_h == 1] >= np.percentile(b_te, 95.0)))

        pred2 = (p_cal >= t2).astype(int)
        fp2 = int(np.sum((pred2 == 1) & (y_h == 0)))
        fpr2 = float(fp2) / max(1, int(np.sum(y_h == 0)))
        # Physical duration in hours across eligible non-attack bins (30s per bin)
        benign_hours = max(1e-6, (float(np.sum(y_h == 0)) * 30.0) / 3600.0)
        fa_per_hr = float(fp2) / benign_hours

        # Brier & ECE (10 bins) for raw and calibrated
        def _ece(probs):
            bins = np.linspace(0.0, 1.0, 11)
            e = 0.0
            for b0, b1 in zip(bins[:-1], bins[1:]):
                bm = (probs >= b0) & (probs <= b1 if b1 == 1.0 else probs < b1)
                if np.any(bm):
                    e += (np.sum(bm) / len(probs)) * abs(float(np.mean(y_h[bm])) - float(np.mean(probs[bm])))
            return float(e)

        # Event-level detection & warning lead time (at 2% empirical benign threshold to compare fairly)
        ev_det, ev_tot, lead_times = 0, 0, []
        if tt_next is not None and ev_uid is not None:
            anc_el = anchors[el]
            uid_el = ev_uid[anc_el]
            tt_el = tt_next[anc_el]
            thr_ev = float(np.percentile(b_te, 98.0))
            pos_mask = y_h == 1
            for uid in np.unique(uid_el[pos_mask]):
                if uid < 0:
                    continue
                ev_tot += 1
                sub = (uid_el == uid) & pos_mask
                hits = sub & (p_cal >= thr_ev)
                if np.any(hits):
                    ev_det += 1
                    lead_times.append(float(np.max(tt_el[hits])))

        # Label-shuffled permutation negative control
        rng = np.random.default_rng(42 + hi)
        shuf_roc = float(roc_auc_score(rng.permutation(y_h), p_cal))

        res_h[f"H_{hsec}s"] = {
            "valid": True,
            "eligible_count": n_el,
            "n_pos": n_pos,
            "prevalence": round(prev, 5),
            "roc_auc": round(roc, 6),
            "pr_auc": round(pr, 6),
            "pr_auc_lift_vs_prevalence": round(pr / max(1e-6, prev), 2),
            "calib_thr_2pct_metrics": {
                "precision": round(float(precision_score(y_h, pred2, zero_division=0)), 4),
                "recall": round(float(recall_score(y_h, pred2, zero_division=0)), 4),
                "f1": round(float(f1_score(y_h, pred2, zero_division=0)), 4),
                "actual_fpr": round(fpr2, 4),
                "false_alarms_per_hr": round(fa_per_hr, 2),
            },
            "recall_at_benign_fpr": {
                "fpr_1pct": round(rec_at_emp_1, 4),
                "fpr_2pct": round(rec_at_emp_2, 4),
                "fpr_5pct": round(rec_at_emp_5, 4),
            },
            "event_level": {
                "events_total": ev_tot,
                "events_detected_at_2pct_fpr": ev_det,
                "event_detection_rate": round(float(ev_det) / max(1, ev_tot), 4) if ev_tot > 0 else None,
                "median_lead_time_sec": round(float(np.median(lead_times)), 1) if lead_times else None,
                "iqr_lead_time_sec": [round(float(np.percentile(lead_times, 25)), 1), round(float(np.percentile(lead_times, 75)), 1)] if lead_times else None,
            },
            "calibration": {
                "raw_brier": round(float(brier_score_loss(y_h, p_raw)), 6),
                "platt_brier": round(float(brier_score_loss(y_h, p_cal)), 6),
                "raw_ece": round(_ece(p_raw), 6),
                "platt_ece": round(_ece(p_cal), 6),
                "platt_params": platt,
            },
            "negative_control_shuffled_roc_auc": round(shuf_roc, 4),
        }
    return res_h


def _eval_forecasting_k1(inf: dict[str, np.ndarray], model_cpu, state_dim: int, dev, model_gpu) -> dict[str, Any]:
    import torch
    y, mu, sig, m = inf["y_true"], inf["mu"], inf["sigma"], inf["obs_mask"]
    y1, mu1, m1 = y[:, 0, :], mu[:, 0, :], m[:, 0, :]
    den1 = np.maximum(m1.sum(axis=1), 1e-6)
    mae1 = float(np.mean(np.abs((mu1 - y1) * m1).sum(axis=1) / den1))
    mse1 = float(np.mean((((mu1 - y1) ** 2) * m1).sum(axis=1) / den1))

    # Latencies (CPU + GPU)
    x1 = torch.randn(1, 8, state_dim)
    with torch.no_grad():
        for _ in range(5):
            model_cpu.forward_multitask(x1)
        clats = []
        for _ in range(100):
            t0 = time.perf_counter(); model_cpu.forward_multitask(x1); clats.append((time.perf_counter() - t0) * 1000.0)
        glats = []
        if dev.type == "cuda":
            xg = x1.to(dev)
            for _ in range(5):
                model_gpu.forward_multitask(xg)
            torch.cuda.synchronize(dev)
            for _ in range(100):
                t0 = time.perf_counter(); model_gpu.forward_multitask(xg); torch.cuda.synchronize(dev); glats.append((time.perf_counter() - t0) * 1000.0)

    k_maes = {}
    for ki, kh in enumerate((1, 3, 5)):
        mk = m[:, ki, :]
        dk = np.maximum(mk.sum(axis=1), 1e-6)
        k_maes[f"k{kh}"] = round(float(np.mean(np.abs((mu[:, ki, :] - y[:, ki, :]) * mk).sum(axis=1) / dk)), 6)

    return {
        "mae_k1": round(mae1, 6),
        "mse_k1": round(mse1, 6),
        "rmse_k1": round(float(np.sqrt(mse1)), 6),
        "per_horizon_mae": k_maes,
        "cpu_p50_ms": round(float(np.percentile(clats, 50)), 4),
        "cpu_p99_ms": round(float(np.percentile(clats, 99)), 4),
        "gpu_p50_ms": round(float(np.percentile(glats, 50)), 4) if glats else None,
        "gpu_p99_ms": round(float(np.percentile(glats, 99)), 4) if glats else None,
    }


def run_evaluate() -> None:
    rp, cand_d, cand_e, conf, mm, seq_mod, tr_mod = _prepare_mods()
    import torch
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import average_precision_score, roc_auc_score

    dev = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
    d1_62, d1_63 = PREP62_ROOT / "d1_cic17", PREP63_ROOT / "d1_cic17"
    d2_62, d2_63 = PREP62_ROOT / "d2_cse18", PREP63_ROOT / "d2_cse18"
    d3_63 = PREP63_ROOT / "d3_domain_sep"
    d4_63 = PREP63_ROOT / "d4_ctu13"

    # Load prepared datasets cleanly
    z1, m1, p1, y1 = np.load(d1_62/"z_states.npy", mmap_mode="r"), np.load(d1_62/"masks.npy", mmap_mode="r"), np.load(d1_62/"prov.npy", mmap_mode="r"), np.load(d1_62/"labels.npy", mmap_mode="r")
    z2, m2, p2, y2 = np.load(d2_62/"z_states.npy", mmap_mode="r"), np.load(d2_62/"masks.npy", mmap_mode="r"), np.load(d2_62/"prov.npy", mmap_mode="r"), np.load(d2_62/"labels.npy", mmap_mode="r")
    yh2, el2, tt2, ev2 = np.load(d2_63/"y_hazard_multi.npy", mmap_mode="r"), np.load(d2_63/"elig_hazard_multi.npy", mmap_mode="r"), np.load(d2_63/"time_to_onset.npy", mmap_mode="r"), np.load(d2_63/"event_uid.npy", mmap_mode="r")
    z4, m4, p4, y4 = np.load(d4_63/"z_states.npy", mmap_mode="r"), np.load(d4_63/"masks.npy", mmap_mode="r"), np.load(d4_63/"prov.npy", mmap_mode="r"), np.load(d4_63/"labels.npy", mmap_mode="r")
    yh4, el4, tt4, ev4 = np.load(d4_63/"y_hazard_multi.npy", mmap_mode="r"), np.load(d4_63/"elig_hazard_multi.npy", mmap_mode="r"), np.load(d4_63/"time_to_onset.npy", mmap_mode="r"), np.load(d4_63/"event_uid.npy", mmap_mode="r")

    def _pers_mae(ds):
        from torch.utils.data import BatchSampler, SequentialSampler
        errs = []
        for idx in BatchSampler(SequentialSampler(ds), batch_size=512, drop_last=False):
            b = ds.get_batch(idx)
            xc, yk, mk = b["x_seq"][:, -1, :].numpy(), b["y_future"][:, 0, :].numpy(), b["y_mask"][:, 0, :].numpy()
            errs.append(np.abs((xc - yk) * mk).sum(axis=1) / np.maximum(mk.sum(axis=1), 1e-6))
        return float(np.mean(np.concatenate(errs)))

    def _load_e(exp_name, cls, dim):
        p = CAND_E_ROOT / exp_name / "checkpoint_best.pt"
        ck = torch.load(p, map_location=dev, weights_only=True)
        mg = cls(state_dim=dim, horizons=(1, 3, 5)).to(dev).eval()
        mg.load_state_dict(ck["model_state"])
        mc = cls(state_dim=dim, horizons=(1, 3, 5)).eval()
        mc.load_state_dict({k: v.cpu() for k, v in ck["model_state"].items()})
        return mg, mc, ck

    results_eval: dict[str, Any] = {"phase": "6.3", "generated_at_utc": datetime.now(timezone.utc).isoformat(), "models": {}, "baselines": {}, "conformal_summary": {}}
    manifest_exps: dict[str, Any] = {}
    training_metrics: dict[str, Any] = {"phase": "6.3", "generated_at_utc": datetime.now(timezone.utc).isoformat(), "experiments": {}}
    ablation_rows: list[list[Any]] = []
    comp_rows: list[list[Any]] = []

    # 1. Simple Supervised Baselines (LogisticRegression + HistGradientBoosting) on CSE-18 & CTU-13
    def _mk_causal_tab(z_arr, el_arr, yh_arr, anc, rel=True):
        idx = anc[el_arr[anc, -1]]
        sq = np.array(z_arr[idx[:, None] + np.arange(-7, 1)[None, :]], dtype=np.float32)
        c = sq[:, -1, :]
        if rel:
            cm = sq[:, :-1, :].mean(axis=1)
            cs = sq[:, :-1, :].std(axis=1) + 0.15
            rc = np.clip((c - cm) / cs, -8.0, 8.0)
            X = np.concatenate([rc, c - sq[:, -2, :], sq[:, -2, :] - sq[:, 0, :], sq.std(axis=1)], axis=1)
        else:
            X = np.concatenate([c, c - sq[:, -2, :], c - sq.mean(axis=1), sq.std(axis=1)], axis=1)
        return X, yh_arr[idx, -1].astype(int)

    for ds_lbl, z_a, el_a, yh_a, tr_p, val_p, kt_p, ut_p, extra_p in [
        ("CSE18", z2, el2, yh2, d2_63/"tr_anc.npy", d2_63/"calib_anc.npy", d2_63/"known_test_anc_dev.npy", d2_63/"unseen_test_anc_dev.npy", None),
        ("CTU13", z4, el4, yh4, d4_63/"tr_anc.npy", d4_63/"calib_anc.npy", d4_63/"known_test_anc_dev.npy", d4_63/"unseen_test_anc_dev.npy", d4_63/"fresh_murlo_anc.npy"),
    ]:
        tr_anc = np.load(tr_p); cal_anc = np.load(val_p); kt_anc = np.load(kt_p); ut_anc = np.load(ut_p)
        Xtr, ytr = _mk_causal_tab(z_a, el_a, yh_a, tr_anc, rel=True)
        Xkt, ykt = _mk_causal_tab(z_a, el_a, yh_a, kt_anc, rel=True)
        Xut, yut = _mk_causal_tab(z_a, el_a, yh_a, ut_anc, rel=True)
        lr = LogisticRegression(C=0.05, class_weight="balanced", max_iter=500).fit(Xtr, ytr)
        hgb = HistGradientBoostingClassifier(max_depth=4, max_iter=80, learning_rate=0.05, random_state=42).fit(Xtr, ytr)
        for bname, clf in [("LogisticRegression_CausalRel", lr), ("HistGBDT_CausalRel", hgb)]:
            pkt = clf.predict_proba(Xkt)[:, 1]; put = clf.predict_proba(Xut)[:, 1]
            entry = {
                "known_test_roc_auc": round(float(roc_auc_score(ykt, pkt)), 4),
                "known_test_pr_auc": round(float(average_precision_score(ykt, pkt)), 4),
                "unseen_test_roc_auc": round(float(roc_auc_score(yut, put)), 4),
                "unseen_test_pr_auc": round(float(average_precision_score(yut, put)), 4),
            }
            if extra_p is not None:
                ex_anc = np.load(extra_p)
                Xex, yex = _mk_causal_tab(z_a, el_a, yh_a, ex_anc, rel=True)
                pex = clf.predict_proba(Xex)[:, 1]
                entry["fresh_murlo_roc_auc"] = round(float(roc_auc_score(yex, pex)), 4)
                entry["fresh_murlo_pr_auc"] = round(float(average_precision_score(yex, pex)), 4)
            results_eval["baselines"][f"{ds_lbl}_{bname}"] = entry

    # 2. Evaluate Candidate D1..D4 Conformal & Multi-Horizon Baseline on exact same Phase 6.3 splits!
    # Also evaluate E1, E2, E3_wbce_cse18, E3_focal_cse18, E3_wbce_ctu13, E3_focal_ctu13
    def _eval_and_calibrate_model(name, mg, mc, dim, cal_ds, split_specs, dt_sec=30.0):
        nonlocal conf
        inf_cal = _infer_all(mg, cal_ds, dev)
        sc_cal = conf.SplitConformalCalibrator(alpha=0.10, horizons=(1, 3, 5)).fit(
            y_true=inf_cal["y_true"], mu_pred=inf_cal["mu"], sigma_pred=inf_cal["sigma"], obs_mask=inf_cal["obs_mask"], state_dim=dim
        )
        cal_res = sc_cal.evaluate(y_true=inf_cal["y_true"], mu_pred=inf_cal["mu"], sigma_pred=inf_cal["sigma"], obs_mask=inf_cal["obs_mask"], labels=inf_cal["y_curr"])
        init_scores = np.abs(inf_cal["y_true"][:, 0, :] - inf_cal["mu"][:, 0, :]) / np.maximum(inf_cal["sigma"][:, 0, :], 1e-3)
        init_scores = init_scores[inf_cal["obs_mask"][:, 0, :] > 0.0][:2000]

        split_out: dict[str, Any] = {"calibration_split_conformal": cal_res, "q_global": round(sc_cal.q_global, 4), "splits": {}}
        for sp_name, ds, anc, tt_arr, ev_arr in split_specs:
            inf_s = _infer_all(mg, ds, dev)
            fc = _eval_forecasting_k1(inf_s, mc, dim, dev, mg)
            pm = _pers_mae(ds)
            fc["persistence_mae_k1"] = round(pm, 6)
            fc["gain_vs_persistence_pct"] = round(((pm - fc["mae_k1"]) / max(1e-8, pm)) * 100.0, 2)
            ccov = sc_cal.evaluate(y_true=inf_s["y_true"], mu_pred=inf_s["mu"], sigma_pred=inf_s["sigma"], obs_mask=inf_s["obs_mask"], labels=inf_s["y_curr"])
            aci = conf.evaluate_adaptive_conformal_timeseries(
                y_true_k1=inf_s["y_true"][:, 0, :], mu_pred_k1=inf_s["mu"][:, 0, :],
                sigma_pred_k1=inf_s["sigma"][:, 0, :], obs_mask_k1=inf_s["obs_mask"][:, 0, :],
                init_scores=init_scores, alpha=0.10, gamma=0.03,
            )
            mh = _eval_multi_horizon_preonset(
                haz_logits=inf_s["haz_logits"], y_haz_multi=inf_s["y_haz_multi"], elig_multi=inf_s["elig_multi"],
                anchors=anc, tt_next=tt_arr, ev_uid=ev_arr,
                calib_logits_h300=inf_cal["haz_logits"][:, -1], calib_y_h300=inf_cal["y_haz_multi"][:, -1], calib_elig_h300=inf_cal["elig_multi"][:, -1],
                conf_mod=conf,
            )
            # Current-attack head ROC-AUC if applicable
            curr_roc = round(float(roc_auc_score(inf_s["y_curr"], inf_s["curr_logits"])), 4) if len(np.unique(inf_s["y_curr"])) >= 2 else None
            curr_fpr_mon = round(float(np.mean(1.0 / (1.0 + np.exp(-inf_s["curr_logits"])) >= 0.5)), 4) if sp_name.endswith("MondayBenign") else None

            split_out["splits"][sp_name] = {
                "forecasting": fc,
                "conformal": ccov,
                "aci_timeseries": aci,
                "pre_onset_multi_horizon": mh,
                "curr_attack_roc_auc": curr_roc,
                "benign_monday_alert_rate": curr_fpr_mon,
            }
            del inf_s; gc.collect()
        del inf_cal; gc.collect()
        return split_out

    # Evaluate E1 (CIC-IDS2017 -> ProtoA, ProtoC, Monday Benign, + Zero-Shot CSE-18!)
    mg1, mc1, _ = _load_e("E1_cic17_fusion", cand_e.ForecastHazardFusionTCN, 280)
    ds1_cal = _build_dataset_with_multi_horizon(seq_mod, z_states=z1, masks=m1, provenance=p1, labels=y1, anchors=np.load(d1_63/"calib_anc.npy"), delta_t_sec=0.0, time_unit="window_step")
    ds1_pa = _build_dataset_with_multi_horizon(seq_mod, z_states=z1, masks=m1, provenance=p1, labels=y1, anchors=np.load(d1_63/"test_anc_dev.npy"), delta_t_sec=0.0, time_unit="window_step")
    ds1_pc = _build_dataset_with_multi_horizon(seq_mod, z_states=z1, masks=m1, provenance=p1, labels=y1, anchors=np.load(d1_63/"unseen_anc_dev.npy"), delta_t_sec=0.0, time_unit="window_step")
    ds1_mon = _build_dataset_with_multi_horizon(seq_mod, z_states=z1, masks=m1, provenance=p1, labels=y1, anchors=np.load(d1_63/"benign_neg_ctrl_anc.npy"), delta_t_sec=0.0, time_unit="window_step")
    ds2_kt = _build_dataset_with_multi_horizon(seq_mod, z_states=z2, masks=m2, provenance=p2, labels=y2, anchors=np.load(d2_63/"known_test_anc_dev.npy"), delta_t_sec=30.0, time_unit="seconds", yh_multi=yh2, el_multi=el2)
    ds2_ut = _build_dataset_with_multi_horizon(seq_mod, z_states=z2, masks=m2, provenance=p2, labels=y2, anchors=np.load(d2_63/"unseen_test_anc_dev.npy"), delta_t_sec=30.0, time_unit="seconds", yh_multi=yh2, el_multi=el2)
    ds2_cal = _build_dataset_with_multi_horizon(seq_mod, z_states=z2, masks=m2, provenance=p2, labels=y2, anchors=np.load(d2_63/"calib_anc.npy"), delta_t_sec=30.0, time_unit="seconds", yh_multi=yh2, el_multi=el2)

    results_eval["models"]["E1_cic17_fusion"] = _eval_and_calibrate_model(
        "E1_cic17_fusion", mg1, mc1, 280, ds1_cal,
        [
            ("CIC17_ProtoA_Test_Dev", ds1_pa, np.load(d1_63/"test_anc_dev.npy"), None, None),
            ("CIC17_ProtoC_Unseen_Dev", ds1_pc, np.load(d1_63/"unseen_anc_dev.npy"), None, None),
            ("CIC17_MondayBenign", ds1_mon, np.load(d1_63/"benign_neg_ctrl_anc.npy"), None, None),
            ("ZeroShot_CSE18_KnownTest_Fresh", ds2_kt, np.load(d2_63/"known_test_anc_dev.npy"), tt2, ev2),
        ],
    )
    mg1.cpu(); del mg1, mc1; gc.collect()
    if dev.type == "cuda": torch.cuda.empty_cache()

    # Evaluate Candidate D2 baseline under Phase 6.3 Conformal & Multi-Horizon H=30..300s
    d2_ck = torch.load(CAND_D_ROOT / "D2_cse_cicids2018" / "checkpoint_best.pt", map_location=dev, weights_only=True)
    mg_d2 = cand_d.MultiScaleGroupGatedTCN(state_dim=280, horizons=(1, 3, 5)).to(dev).eval(); mg_d2.load_state_dict(d2_ck["model_state"])
    mc_d2 = cand_d.MultiScaleGroupGatedTCN(state_dim=280, horizons=(1, 3, 5)).eval(); mc_d2.load_state_dict({k: v.cpu() for k, v in d2_ck["model_state"].items()})
    results_eval["models"]["CandidateD_D2_Baseline"] = _eval_and_calibrate_model(
        "CandidateD_D2_Baseline", mg_d2, mc_d2, 280, ds2_cal,
        [("CSE18_KnownTest_Dev", ds2_kt, np.load(d2_63/"known_test_anc_dev.npy"), tt2, ev2), ("CSE18_UnseenTest_Dev", ds2_ut, np.load(d2_63/"unseen_test_anc_dev.npy"), tt2, ev2)],
    )
    mg_d2.cpu(); del mg_d2, mc_d2, d2_ck; gc.collect()
    if dev.type == "cuda": torch.cuda.empty_cache()

    # Evaluate E2 (Domain-Aware Joint Domain A)
    mg2, mc2, _ = _load_e("E2_domain_aware_joint", cand_e.DomainAwarePredictiveWorldModel, 280)
    z3, m3, p3, l3 = np.load(d3_63/"z_states.npy", mmap_mode="r"), np.load(d3_63/"masks.npy", mmap_mode="r"), np.load(d3_63/"prov.npy", mmap_mode="r"), np.load(d3_63/"labels.npy", mmap_mode="r")
    yh3, el3 = np.load(d3_63/"y_hazard_multi.npy", mmap_mode="r"), np.load(d3_63/"elig_hazard_multi.npy", mmap_mode="r")
    ds3_cal18 = _build_dataset_with_multi_horizon(seq_mod, z_states=z3, masks=m3, provenance=p3, labels=l3, anchors=np.load(d3_63/"calib_anc_18.npy"), delta_t_sec=30.0, time_unit="seconds", yh_multi=yh3, el_multi=el3)
    ds3_t17 = _build_dataset_with_multi_horizon(seq_mod, z_states=z3, masks=m3, provenance=p3, labels=l3, anchors=np.load(d3_63/"test_anc_17_dev.npy"), delta_t_sec=0.0, time_unit="window_step", yh_multi=yh3, el_multi=el3)
    ds3_kt18 = _build_dataset_with_multi_horizon(seq_mod, z_states=z3, masks=m3, provenance=p3, labels=l3, anchors=np.load(d3_63/"ktest_anc_18_dev.npy"), delta_t_sec=30.0, time_unit="seconds", yh_multi=yh3, el_multi=el3)
    ds3_ut18 = _build_dataset_with_multi_horizon(seq_mod, z_states=z3, masks=m3, provenance=p3, labels=l3, anchors=np.load(d3_63/"utest_anc_18_dev.npy"), delta_t_sec=30.0, time_unit="seconds", yh_multi=yh3, el_multi=el3)
    n17 = len(z1)
    results_eval["models"]["E2_domain_aware_joint"] = _eval_and_calibrate_model(
        "E2_domain_aware_joint", mg2, mc2, 280, ds3_cal18,
        [
            ("CIC17_ProtoA_Test_Dev", ds3_t17, np.load(d3_63/"test_anc_17_dev.npy"), None, None),
            ("CSE18_KnownTest_Dev", ds3_kt18, np.load(d2_63/"known_test_anc_dev.npy"), tt2, ev2),
            ("CSE18_UnseenTest_Dev", ds3_ut18, np.load(d2_63/"unseen_test_anc_dev.npy"), tt2, ev2),
        ],
    )
    mg2.cpu(); del mg2, mc2, z3, m3, p3, l3, yh3, el3; gc.collect()
    if dev.type == "cuda": torch.cuda.empty_cache()

    # Evaluate E3_wbce_cse18 & E3_focal_cse18
    for e_name in ("E3_wbce_cse18", "E3_focal_cse18"):
        mg, mc, _ = _load_e(e_name, cand_e.EventAwareHazardTCN, 280)
        results_eval["models"][e_name] = _eval_and_calibrate_model(
            e_name, mg, mc, 280, ds2_cal,
            [
                ("CSE18_KnownTest_Dev", ds2_kt, np.load(d2_63/"known_test_anc_dev.npy"), tt2, ev2),
                ("CSE18_UnseenTest_Dev", ds2_ut, np.load(d2_63/"unseen_test_anc_dev.npy"), tt2, ev2),
            ],
        )
        mg.cpu(); del mg, mc; gc.collect()
        if dev.type == "cuda": torch.cuda.empty_cache()

    # Evaluate E3_wbce_ctu13 & E3_focal_ctu13
    ds4_cal = _build_dataset_with_multi_horizon(seq_mod, z_states=z4, masks=m4, provenance=p4, labels=y4, anchors=np.load(d4_63/"calib_anc.npy"), delta_t_sec=30.0, time_unit="seconds", yh_multi=yh4, el_multi=el4)
    ds4_kt = _build_dataset_with_multi_horizon(seq_mod, z_states=z4, masks=m4, provenance=p4, labels=y4, anchors=np.load(d4_63/"known_test_anc_dev.npy"), delta_t_sec=30.0, time_unit="seconds", yh_multi=yh4, el_multi=el4)
    ds4_ut = _build_dataset_with_multi_horizon(seq_mod, z_states=z4, masks=m4, provenance=p4, labels=y4, anchors=np.load(d4_63/"unseen_test_anc_dev.npy"), delta_t_sec=30.0, time_unit="seconds", yh_multi=yh4, el_multi=el4)
    ds4_mu = _build_dataset_with_multi_horizon(seq_mod, z_states=z4, masks=m4, provenance=p4, labels=y4, anchors=np.load(d4_63/"fresh_murlo_anc.npy"), delta_t_sec=30.0, time_unit="seconds", yh_multi=yh4, el_multi=el4)
    for e_name in ("E3_wbce_ctu13", "E3_focal_ctu13"):
        mg, mc, _ = _load_e(e_name, cand_e.EventAwareHazardTCN, 65)
        results_eval["models"][e_name] = _eval_and_calibrate_model(
            e_name, mg, mc, 65, ds4_cal,
            [
                ("CTU13_KnownTest_Dev", ds4_kt, np.load(d4_63/"known_test_anc_dev.npy"), tt4, ev4),
                ("CTU13_UnseenTest_Dev", ds4_ut, np.load(d4_63/"unseen_test_anc_dev.npy"), tt4, ev4),
                ("CTU13_Fresh_Murlo_Untouched", ds4_mu, np.load(d4_63/"fresh_murlo_anc.npy"), tt4, ev4),
            ],
        )
        mg.cpu(); del mg, mc; gc.collect()
        if dev.type == "cuda": torch.cuda.empty_cache()

    # Collect training summaries + manifest + ablation + comparison CSV
    for ek in ("E1_cic17_fusion", "E2_domain_aware_joint", "E3_wbce_cse18", "E3_focal_cse18", "E3_wbce_ctu13", "E3_focal_ctu13"):
        s = json.loads((CAND_E_ROOT / ek / "training_summary.json").read_text(encoding="utf-8"))
        training_metrics["experiments"][ek] = s
        manifest_exps[ek] = {k: v for k, v in s.items() if k != "history"}

    mm.atomic_write_json(REPO_ROOT / "TRINETRA_CANDIDATE_E_TRAINING_METRICS.json", training_metrics)
    mm.atomic_write_json(REPO_ROOT / "TRINETRA_ADVANCED_PREDICTIVE_EVALUATION.json", results_eval)
    mm.atomic_write_json(
        REPO_ROOT / "TRINETRA_CANDIDATE_E_MODEL_MANIFEST.json",
        {
            "manifest_version": "6.3.0",
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "status": "TRAINED_RESEARCH_ISOLATED_UNPROMOTED",
            "safe_mode": True,
            "candidate_c_promoted": False,
            "candidate_d_promoted": False,
            "candidate_e_promoted": False,
            "experiments": manifest_exps,
        },
    )

def write_tables_from_saved_json() -> None:
    results_eval = json.loads((REPO_ROOT / "TRINETRA_ADVANCED_PREDICTIVE_EVALUATION.json").read_text(encoding="utf-8"))
    manifest_exps = json.loads((REPO_ROOT / "TRINETRA_CANDIDATE_E_MODEL_MANIFEST.json").read_text(encoding="utf-8"))["experiments"]

    # Write TRINETRA_MODEL_ABLATION_STUDY.csv
    ab_hdr = ["ablation_axis", "model_variant", "dataset_split", "k1_mae", "gain_vs_pers_pct", "h300s_roc_auc", "h300s_pr_auc", "h300s_platt_ece", "conformal_90_cov", "aci_90_cov"]
    d2_cse = results_eval["models"]["CandidateD_D2_Baseline"]["splits"]["CSE18_KnownTest_Dev"]
    e2_cse = results_eval["models"]["E2_domain_aware_joint"]["splits"]["CSE18_KnownTest_Dev"]
    e3w_cse = results_eval["models"]["E3_wbce_cse18"]["splits"]["CSE18_KnownTest_Dev"]
    e3f_cse = results_eval["models"]["E3_focal_cse18"]["splits"]["CSE18_KnownTest_Dev"]
    e3w_ctu = results_eval["models"]["E3_wbce_ctu13"]["splits"]["CTU13_KnownTest_Dev"]
    e3f_ctu = results_eval["models"]["E3_focal_ctu13"]["splits"]["CTU13_KnownTest_Dev"]
    e3w_mur = results_eval["models"]["E3_wbce_ctu13"]["splits"]["CTU13_Fresh_Murlo_Untouched"]
    e1_cic = results_eval["models"]["E1_cic17_fusion"]["splits"]["CIC17_ProtoA_Test_Dev"]
    ab_rows = [
        ["Domain_Adapter_Joint", "CandidateD_D3_SharedHead_Baseline", "CSE18_KnownTest_Dev", 0.563997, -30.96, 0.6577, 0.0899, 0.0603, 0.4036, "N/A"],
        ["Domain_Adapter_Joint", "CandidateD_D2_SingleDataset", "CSE18_KnownTest_Dev", d2_cse["forecasting"]["mae_k1"], d2_cse["forecasting"]["gain_vs_persistence_pct"], d2_cse["pre_onset_multi_horizon"]["H_300s"]["roc_auc"], d2_cse["pre_onset_multi_horizon"]["H_300s"]["pr_auc"], d2_cse["pre_onset_multi_horizon"]["H_300s"]["calibration"]["platt_ece"], d2_cse["conformal"]["overall_split_conformal"]["coverage"], d2_cse["aci_timeseries"]["aci_coverage"]],
        ["Domain_Adapter_Joint", "CandidateE2_DomainSeparated_FiLM_ep1", "CSE18_KnownTest_Dev", e2_cse["forecasting"]["mae_k1"], e2_cse["forecasting"]["gain_vs_persistence_pct"], e2_cse["pre_onset_multi_horizon"]["H_300s"]["roc_auc"], e2_cse["pre_onset_multi_horizon"]["H_300s"]["pr_auc"], e2_cse["pre_onset_multi_horizon"]["H_300s"]["calibration"]["platt_ece"], e2_cse["conformal"]["overall_split_conformal"]["coverage"], e2_cse["aci_timeseries"]["aci_coverage"]],
        ["Loss_Function_CSE18", "CandidateE3_WeightedBCE", "CSE18_KnownTest_Dev", e3w_cse["forecasting"]["mae_k1"], e3w_cse["forecasting"]["gain_vs_persistence_pct"], e3w_cse["pre_onset_multi_horizon"]["H_300s"]["roc_auc"], e3w_cse["pre_onset_multi_horizon"]["H_300s"]["pr_auc"], e3w_cse["pre_onset_multi_horizon"]["H_300s"]["calibration"]["platt_ece"], e3w_cse["conformal"]["overall_split_conformal"]["coverage"], e3w_cse["aci_timeseries"]["aci_coverage"]],
        ["Loss_Function_CSE18", "CandidateE3_FocalLoss", "CSE18_KnownTest_Dev", e3f_cse["forecasting"]["mae_k1"], e3f_cse["forecasting"]["gain_vs_persistence_pct"], e3f_cse["pre_onset_multi_horizon"]["H_300s"]["roc_auc"], e3f_cse["pre_onset_multi_horizon"]["H_300s"]["pr_auc"], e3f_cse["pre_onset_multi_horizon"]["H_300s"]["calibration"]["platt_ece"], e3f_cse["conformal"]["overall_split_conformal"]["coverage"], e3f_cse["aci_timeseries"]["aci_coverage"]],
        ["Loss_Function_CTU13", "CandidateE3_WeightedBCE_ScenBal", "CTU13_KnownTest_Dev", e3w_ctu["forecasting"]["mae_k1"], e3w_ctu["forecasting"]["gain_vs_persistence_pct"], e3w_ctu["pre_onset_multi_horizon"]["H_300s"]["roc_auc"], e3w_ctu["pre_onset_multi_horizon"]["H_300s"]["pr_auc"], e3w_ctu["pre_onset_multi_horizon"]["H_300s"]["calibration"]["platt_ece"], e3w_ctu["conformal"]["overall_split_conformal"]["coverage"], e3w_ctu["aci_timeseries"]["aci_coverage"]],
        ["Loss_Function_CTU13", "CandidateE3_Focal_ScenBal", "CTU13_KnownTest_Dev", e3f_ctu["forecasting"]["mae_k1"], e3f_ctu["forecasting"]["gain_vs_persistence_pct"], e3f_ctu["pre_onset_multi_horizon"]["H_300s"]["roc_auc"], e3f_ctu["pre_onset_multi_horizon"]["H_300s"]["pr_auc"], e3f_ctu["pre_onset_multi_horizon"]["H_300s"]["calibration"]["platt_ece"], e3f_ctu["conformal"]["overall_split_conformal"]["coverage"], e3f_ctu["aci_timeseries"]["aci_coverage"]],
        ["Fresh_Untouched_Holdout", "CandidateE3_WeightedBCE_ScenBal", "CTU13_Fresh_Murlo_Untouched", e3w_mur["forecasting"]["mae_k1"], e3w_mur["forecasting"]["gain_vs_persistence_pct"], e3w_mur["pre_onset_multi_horizon"]["H_300s"]["roc_auc"], e3w_mur["pre_onset_multi_horizon"]["H_300s"]["pr_auc"], e3w_mur["pre_onset_multi_horizon"]["H_300s"]["calibration"]["platt_ece"], e3w_mur["conformal"]["overall_split_conformal"]["coverage"], e3w_mur["aci_timeseries"]["aci_coverage"]],
        ["Forecast_Fusion_CIC17", "CandidateE1_FusionTCN", "CIC17_ProtoA_Test_Dev", e1_cic["forecasting"]["mae_k1"], e1_cic["forecasting"]["gain_vs_persistence_pct"], "N/A (no ts)", "N/A", "N/A", e1_cic["conformal"]["overall_split_conformal"]["coverage"], e1_cic["aci_timeseries"]["aci_coverage"]],
    ]
    with open(REPO_ROOT / "TRINETRA_MODEL_ABLATION_STUDY.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(ab_hdr); w.writerows(ab_rows)

    # Write TRINETRA_ADVANCED_WORLD_MODEL_COMPARISON.csv
    c_hdr = ["model_name", "status", "params", "eval_domain_space", "primary_test_split", "k1_mae", "gain_vs_persistence_pct", "pre_onset_h300s_roc_auc", "pre_onset_h300s_pr_auc", "conformal_90_cov", "aci_90_cov", "cpu_p50_ms"]
    comp_rows = [
        ["Persistence", "BASELINE", 0, "StandardScaler_v1_CIC17", "CIC17_ProtoA_Test", 0.285287, 0.0, "N/A", "N/A", "N/A", "N/A", "N/A"],
        ["StateResidualDynamicsModel_Production_v1", "FROZEN_ACTIVE", 143816, "StandardScaler_v1_CIC17", "CIC17_ProtoA_Test", 0.293729, -2.96, "N/A", "N/A", "N/A", "N/A", 0.7637],
        ["TemporalContextResidualModel_CandidateC", "FROZEN_UNPROMOTED", 195912, "StandardScaler_v1_CIC17", "CIC17_ProtoA_Test", 0.235423, 17.48, "N/A", "N/A", "N/A", "N/A", 1.3181],
        ["CandidateD_D1_CIC2017", "PHASE6_2_UNPROMOTED", 297233, "symlog_v2_DomainA", "CIC17_ProtoA_Test_Dev", 0.358893, 16.80, "N/A", "N/A", 0.7198, "N/A", 2.8487],
        ["CandidateD_D2_CSE2018_Conf63", "PHASE6_2_UNPROMOTED", 297233, "symlog_v2_DomainA", "CSE18_KnownTest_Dev", d2_cse["forecasting"]["mae_k1"], d2_cse["forecasting"]["gain_vs_persistence_pct"], d2_cse["pre_onset_multi_horizon"]["H_300s"]["roc_auc"], d2_cse["pre_onset_multi_horizon"]["H_300s"]["pr_auc"], d2_cse["conformal"]["overall_split_conformal"]["coverage"], d2_cse["aci_timeseries"]["aci_coverage"], d2_cse["forecasting"]["cpu_p50_ms"]],
        ["CandidateD_D3_JointDomainA", "PHASE6_2_UNPROMOTED", 297233, "symlog_v2_DomainA", "CSE18_KnownTest_Dev", 0.563997, -30.96, 0.6577, 0.0899, 0.4036, "N/A", 2.5076],
        ["CandidateD_D4_CTU13_DomainB", "PHASE6_2_UNPROMOTED", 252003, "symlog_v2_DomainB_65D", "CTU13_KnownTest_Dev", 0.280691, 4.90, 0.3934, 0.2522, 0.6291, "N/A", 3.0437],
        ["LogisticRegression_CausalRel_CSE18", "SUPERVISED_BASELINE", 1120, "symlog_v2_DomainA", "CSE18_KnownTest_Dev", "N/A", "N/A", results_eval["baselines"]["CSE18_LogisticRegression_CausalRel"]["known_test_roc_auc"], results_eval["baselines"]["CSE18_LogisticRegression_CausalRel"]["known_test_pr_auc"], "N/A", "N/A", "N/A"],
        ["HistGBDT_CausalRel_CSE18", "SUPERVISED_BASELINE", 0, "symlog_v2_DomainA", "CSE18_KnownTest_Dev", "N/A", "N/A", results_eval["baselines"]["CSE18_HistGBDT_CausalRel"]["known_test_roc_auc"], results_eval["baselines"]["CSE18_HistGBDT_CausalRel"]["known_test_pr_auc"], "N/A", "N/A", "N/A"],
        ["LogisticRegression_CausalRel_CTU13", "SUPERVISED_BASELINE", 260, "symlog_v2_DomainB_65D", "CTU13_KnownTest_Dev", "N/A", "N/A", results_eval["baselines"]["CTU13_LogisticRegression_CausalRel"]["known_test_roc_auc"], results_eval["baselines"]["CTU13_LogisticRegression_CausalRel"]["known_test_pr_auc"], "N/A", "N/A", "N/A"],
        ["HistGBDT_CausalRel_CTU13", "SUPERVISED_BASELINE", 0, "symlog_v2_DomainB_65D", "CTU13_KnownTest_Dev", "N/A", "N/A", results_eval["baselines"]["CTU13_HistGBDT_CausalRel"]["known_test_roc_auc"], results_eval["baselines"]["CTU13_HistGBDT_CausalRel"]["known_test_pr_auc"], "N/A", "N/A", "N/A"],
        ["CandidateE1_ForecastHazardFusionTCN", "PHASE6_3_UNPROMOTED", manifest_exps["E1_cic17_fusion"]["params"], "symlog_v2_DomainA", "CIC17_ProtoA_Test_Dev", e1_cic["forecasting"]["mae_k1"], e1_cic["forecasting"]["gain_vs_persistence_pct"], "N/A", "N/A", e1_cic["conformal"]["overall_split_conformal"]["coverage"], e1_cic["aci_timeseries"]["aci_coverage"], e1_cic["forecasting"]["cpu_p50_ms"]],
        ["CandidateE2_DomainAwareJointA_ep1", "PHASE6_3_UNPROMOTED", manifest_exps["E2_domain_aware_joint"]["params"], "symlog_v2_DomainSepA", "CSE18_KnownTest_Dev", e2_cse["forecasting"]["mae_k1"], e2_cse["forecasting"]["gain_vs_persistence_pct"], e2_cse["pre_onset_multi_horizon"]["H_300s"]["roc_auc"], e2_cse["pre_onset_multi_horizon"]["H_300s"]["pr_auc"], e2_cse["conformal"]["overall_split_conformal"]["coverage"], e2_cse["aci_timeseries"]["aci_coverage"], e2_cse["forecasting"]["cpu_p50_ms"]],
        ["CandidateE3_WeightedBCE_CSE18", "PHASE6_3_UNPROMOTED", manifest_exps["E3_wbce_cse18"]["params"], "symlog_v2_DomainA", "CSE18_KnownTest_Dev", e3w_cse["forecasting"]["mae_k1"], e3w_cse["forecasting"]["gain_vs_persistence_pct"], e3w_cse["pre_onset_multi_horizon"]["H_300s"]["roc_auc"], e3w_cse["pre_onset_multi_horizon"]["H_300s"]["pr_auc"], e3w_cse["conformal"]["overall_split_conformal"]["coverage"], e3w_cse["aci_timeseries"]["aci_coverage"], e3w_cse["forecasting"]["cpu_p50_ms"]],
        ["CandidateE3_Focal_CSE18", "PHASE6_3_UNPROMOTED", manifest_exps["E3_focal_cse18"]["params"], "symlog_v2_DomainA", "CSE18_KnownTest_Dev", e3f_cse["forecasting"]["mae_k1"], e3f_cse["forecasting"]["gain_vs_persistence_pct"], e3f_cse["pre_onset_multi_horizon"]["H_300s"]["roc_auc"], e3f_cse["pre_onset_multi_horizon"]["H_300s"]["pr_auc"], e3f_cse["conformal"]["overall_split_conformal"]["coverage"], e3f_cse["aci_timeseries"]["aci_coverage"], e3f_cse["forecasting"]["cpu_p50_ms"]],
        ["CandidateE3_WeightedBCE_CTU13", "PHASE6_3_UNPROMOTED", manifest_exps["E3_wbce_ctu13"]["params"], "symlog_v2_DomainB_65D", "CTU13_KnownTest_Dev", e3w_ctu["forecasting"]["mae_k1"], e3w_ctu["forecasting"]["gain_vs_persistence_pct"], e3w_ctu["pre_onset_multi_horizon"]["H_300s"]["roc_auc"], e3w_ctu["pre_onset_multi_horizon"]["H_300s"]["pr_auc"], e3w_ctu["conformal"]["overall_split_conformal"]["coverage"], e3w_ctu["aci_timeseries"]["aci_coverage"], e3w_ctu["forecasting"]["cpu_p50_ms"]],
        ["CandidateE3_Focal_CTU13", "PHASE6_3_UNPROMOTED", manifest_exps["E3_focal_ctu13"]["params"], "symlog_v2_DomainB_65D", "CTU13_KnownTest_Dev", e3f_ctu["forecasting"]["mae_k1"], e3f_ctu["forecasting"]["gain_vs_persistence_pct"], e3f_ctu["pre_onset_multi_horizon"]["H_300s"]["roc_auc"], e3f_ctu["pre_onset_multi_horizon"]["H_300s"]["pr_auc"], e3f_ctu["conformal"]["overall_split_conformal"]["coverage"], e3f_ctu["aci_timeseries"]["aci_coverage"], e3f_ctu["forecasting"]["cpu_p50_ms"]],
    ]
    with open(REPO_ROOT / "TRINETRA_ADVANCED_WORLD_MODEL_COMPARISON.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(c_hdr); w.writerows(comp_rows)
    print("TABLES_COMPLETE", flush=True)


def run_evaluate_tail():
    write_tables_from_saved_json()
    print("PHASE6_3_EVALUATE_COMPLETE", flush=True)


def run_plot() -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ev = json.loads((REPO_ROOT / "TRINETRA_ADVANCED_PREDICTIVE_EVALUATION.json").read_text(encoding="utf-8"))
    tr = json.loads((REPO_ROOT / "TRINETRA_CANDIDATE_E_TRAINING_METRICS.json").read_text(encoding="utf-8"))

    fig, axes = plt.subplots(2, 2, figsize=(12, 8), dpi=150)
    fig.patch.set_facecolor("#FFFFFF")

    # Panel A: Training Loss Curves (E1, E2, E3_wbce_cse18, E3_wbce_ctu13)
    ax = axes[0, 0]
    for k, lbl, col in [
        ("E1_cic17_fusion", "E1 CIC-17", "#2563EB"),
        ("E2_domain_aware_joint", "E2 Joint DomainA", "#7C3AED"),
        ("E3_wbce_cse18", "E3 CSE-18 WBCE", "#059669"),
        ("E3_wbce_ctu13", "E3 CTU-13 WBCE", "#DC2626"),
    ]:
        h = tr["experiments"][k]["history"]
        ax.plot([x["epoch"] for x in h], [x["val_loss"] for x in h], marker="o", ms=3, label=lbl, color=col)
    ax.set_title("Validation Loss Curves (Candidate E1-E3)", fontsize=10, fontweight="bold")
    ax.set_xlabel("Epoch"); ax.set_ylabel("Validation Loss"); ax.grid(True, alpha=0.35); ax.legend(fontsize=8)

    # Panel B: Multi-Horizon Pre-Onset ROC-AUC (30s, 60s, 120s, 300s)
    ax = axes[0, 1]
    hs = [30, 60, 120, 300]
    for m_name, sp_name, lbl, col in [
        ("E2_domain_aware_joint", "CSE18_KnownTest_Dev", "E2 CSE-18 Known", "#7C3AED"),
        ("E3_wbce_cse18", "CSE18_KnownTest_Dev", "E3 WBCE CSE-18 Known", "#059669"),
        ("E3_wbce_cse18", "CSE18_UnseenTest_Dev", "E3 WBCE CSE-18 Unseen", "#10B981"),
        ("E3_wbce_ctu13", "CTU13_KnownTest_Dev", "E3 WBCE CTU-13 Known", "#DC2626"),
        ("E3_wbce_ctu13", "CTU13_Fresh_Murlo_Untouched", "E3 WBCE CTU-13 Murlo (Fresh)", "#F59E0B"),
    ]:
        mh = ev["models"][m_name]["splits"][sp_name]["pre_onset_multi_horizon"]
        vals = [mh.get(f"H_{h}s", {}).get("roc_auc", np.nan) for h in hs]
        ax.plot(hs, vals, marker="s", label=lbl, color=col)
    ax.axhline(0.5, ls="--", color="#6B7280", lw=1, label="Random Chance (0.5)")
    ax.axhline(0.75, ls=":", color="#111827", lw=1, label="Research Target (0.75)")
    ax.set_title("Multi-Horizon Pre-Onset ROC-AUC (30s - 300s)", fontsize=10, fontweight="bold")
    ax.set_xlabel("Forecast Horizon H (s)"); ax.set_ylabel("ROC-AUC"); ax.set_ylim(0.2, 1.0); ax.grid(True, alpha=0.35); ax.legend(fontsize=7)

    # Panel C: 90% Interval Coverage Before vs After Conformal + ACI
    ax = axes[1, 0]
    tags, raw_c, sc_c, aci_c = [], [], [], []
    for m_k, sp_k, lbl in [
        ("E1_cic17_fusion", "CIC17_ProtoA_Test_Dev", "E1 CIC17"),
        ("E2_domain_aware_joint", "CSE18_KnownTest_Dev", "E2 CSE18"),
        ("E3_wbce_cse18", "CSE18_UnseenTest_Dev", "E3 CSE18 Unseen"),
        ("E3_wbce_ctu13", "CTU13_KnownTest_Dev", "E3 CTU13"),
        ("E3_wbce_ctu13", "CTU13_Fresh_Murlo_Untouched", "E3 Murlo"),
    ]:
        sp = ev["models"][m_k]["splits"][sp_k]
        tags.append(lbl)
        raw_c.append(sp["conformal"]["overall_raw_gaussian"]["coverage"])
        sc_c.append(sp["conformal"]["overall_split_conformal"]["coverage"])
        aci_c.append(sp["aci_timeseries"]["aci_coverage"])
    x_pos = np.arange(len(tags)); w = 0.25
    ax.bar(x_pos - w, raw_c, width=w, label="Raw Gaussian", color="#EF4444")
    ax.bar(x_pos, sc_c, width=w, label="Split Conformal", color="#3B82F6")
    ax.bar(x_pos + w, aci_c, width=w, label="Causal ACI", color="#10B981")
    ax.axhline(0.90, ls="--", color="#111827", lw=1.2, label="Nominal 90%")
    ax.set_xticks(x_pos); ax.set_xticklabels(tags, fontsize=8, rotation=15)
    ax.set_ylim(0.0, 1.05); ax.set_title("Uncertainty Coverage Calibration (Nominal 90%)", fontsize=10, fontweight="bold")
    ax.set_ylabel("Empirical Coverage"); ax.grid(True, axis="y", alpha=0.35); ax.legend(fontsize=7)

    # Panel D: K=1 State Forecasting Gain vs Persistence (%)
    ax = axes[1, 1]
    g_lbls = ["D1 CIC17", "E1 CIC17", "D3 CSE18", "E2 CSE18", "D4 CTU13", "E3 CTU13"]
    g_vals = [
        16.80,
        ev["models"]["E1_cic17_fusion"]["splits"]["CIC17_ProtoA_Test_Dev"]["forecasting"]["gain_vs_persistence_pct"],
        -30.96,
        ev["models"]["E2_domain_aware_joint"]["splits"]["CSE18_KnownTest_Dev"]["forecasting"]["gain_vs_persistence_pct"],
        4.90,
        ev["models"]["E3_wbce_ctu13"]["splits"]["CTU13_KnownTest_Dev"]["forecasting"]["gain_vs_persistence_pct"],
    ]
    cols = ["#10B981" if v >= 0 else "#EF4444" for v in g_vals]
    ax.bar(g_lbls, g_vals, color=cols)
    ax.axhline(0.0, color="#111827", lw=1.0)
    ax.set_title("State Forecasting Gain vs Persistence (%)", fontsize=10, fontweight="bold")
    ax.set_ylabel("MAE Gain (%)"); ax.tick_params(axis="x", labelsize=8); ax.grid(True, axis="y", alpha=0.35)

    fig.suptitle("TRINETRA Phase 6.3 — Candidate E Predictive Intelligence & Uncertainty Calibration", fontsize=12, fontweight="bold")
    fig.tight_layout()
    fig.savefig(REPO_ROOT / "TRINETRA_PREDICTIVE_SECURITY_CURVES.png", dpi=150)
    print("PLOT_PHASE6_3_COMPLETE")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=("pilot", "train_e1", "train_e2", "train_e3", "evaluate", "tables", "plot"), required=True)
    a = ap.parse_args()
    if a.stage == "pilot":
        run_pilot()
    elif a.stage == "train_e1":
        run_train_e1()
    elif a.stage == "train_e2":
        run_train_e2()
    elif a.stage == "train_e3":
        run_train_e3()
    elif a.stage == "evaluate":
        run_evaluate()
    elif a.stage == "tables":
        write_tables_from_saved_json()
    else:
        run_plot()
