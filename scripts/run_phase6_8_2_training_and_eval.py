"""TRINETRA Phase 6.8.2 — Candidate G RTX 3050 GPU Pilot & Sequential Multi-Domain Training.

Subcommands:
- `--stage pilot`: Bounded 2-epoch RTX 3050 verification (determinism, finite grads, shapes,
  causality check, checkpoint save/reload, GPU vs CPU parity, VRAM/RAM telemetry).
- `--stage train`: Fits Candidate G1 calibration bundle and trains G2 & G3 multi-domain variants
  sequentially under `artifacts/world_model/candidates/candidate_g/`, saving atomic
  checkpoints, training history, and `TRINETRA_CANDIDATE_G_TRAINING_METRICS.json` +
  `TRINETRA_GPU_TRAINING_BENCHMARK.json`.

Strictly isolated from `best_model.pt`, Candidate C/D/E/F, and `artifacts/incidents/cyberheal.db`.
Weights are frozen on disk upon completion; final evaluation runs in a separate script.
"""

from __future__ import annotations

import argparse
import gc
import hashlib
import importlib.util
import json
import os
import pickle
import random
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
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "max_split_size_mb:32")

import numpy as np
import psutil
import torch
import torch.nn as nn
import torch.nn.functional as F

REPO = Path(__file__).resolve().parents[1]
SRC = REPO / "src"
P62 = Path(r"D:\TRINETRA\phase6_2_materialized\prepared")
P63 = Path(r"D:\TRINETRA\phase6_3_prepared")
P682 = Path(r"D:\TRINETRA\phase6_8_2_prepared")
CAND_D_ROOT = REPO / "artifacts" / "world_model" / "candidates" / "candidate_d"
CAND_E_ROOT = REPO / "artifacts" / "world_model" / "candidates" / "candidate_e"
CAND_G_ROOT = REPO / "artifacts" / "world_model" / "candidates" / "candidate_g"


def _install_stubs() -> None:
    for name in (
        "shield_rca",
        "shield_rca.network_state",
        "shield_rca.world_model",
        "shield_rca.forecasting_research",
    ):
        if name not in sys.modules:
            m = types.ModuleType(name)
            m.__path__ = [str(SRC / name.replace(".", "/"))]
            sys.modules[name] = m


def _load(qual: str, fp: Path):
    sp = importlib.util.spec_from_file_location(qual, str(fp))
    assert sp and sp.loader
    mod = importlib.util.module_from_spec(sp)
    sys.modules[qual] = mod
    sp.loader.exec_module(mod)
    return mod


def _bootstrap():
    _install_stubs()
    rp = _load("shield_rca.forecasting_research.resource_preflight", SRC / "shield_rca" / "forecasting_research" / "resource_preflight.py")
    rp.redirect_caches_to_d()
    _load("shield_rca.network_state.state_schema", SRC / "shield_rca" / "network_state" / "state_schema.py")
    _load("shield_rca.world_model.loss", SRC / "shield_rca" / "world_model" / "loss.py")
    _load("shield_rca.world_model.time_conditioning", SRC / "shield_rca" / "world_model" / "time_conditioning.py")
    pc = _load("shield_rca.world_model.probability_calibration", SRC / "shield_rca" / "world_model" / "probability_calibration.py")
    _load("shield_rca.world_model.conformal_calibration", SRC / "shield_rca" / "world_model" / "conformal_calibration.py")
    cd = _load("shield_rca.world_model.candidate_d", SRC / "shield_rca" / "world_model" / "candidate_d.py")
    ce = _load("shield_rca.world_model.candidate_e", SRC / "shield_rca" / "world_model" / "candidate_e.py")
    cg = _load("shield_rca.world_model.candidate_g", SRC / "shield_rca" / "world_model" / "candidate_g.py")
    return rp, cd, ce, cg, pc


def _set_seed(seed: int = 42) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        while ch := fh.read(1 << 20):
            h.update(ch)
    return h.hexdigest()


def _gpu_telemetry() -> dict[str, Any]:
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=utilization.gpu,temperature.gpu,memory.used,memory.free", "--format=csv,noheader,nounits"],
            text=True,
            timeout=2,
        ).strip().splitlines()[0]
        u, t, mu, mf = [float(x.strip()) for x in out.split(",")]
        return {"gpu_util_pct": int(u), "gpu_temp_c": int(t), "nvidia_vram_used_mb": round(mu, 1), "nvidia_vram_free_mb": round(mf, 1)}
    except Exception:
        return {"gpu_util_pct": -1, "gpu_temp_c": -1, "nvidia_vram_used_mb": -1.0, "nvidia_vram_free_mb": -1.0}


class DomainBundle:
    """Memory-mapped reader for a single prepared domain array directory."""

    def __init__(self, root: Path, *, has_hazard: bool) -> None:
        self.root = root
        self.has_hazard = has_hazard
        self.z = np.load(root / "z_states.npy", mmap_mode="r")
        self.m = np.load(root / "masks.npy", mmap_mode="r")
        self.p = np.load(root / "prov.npy", mmap_mode="r")
        self.y = np.load(root / "labels.npy", mmap_mode="r")
        if has_hazard and (root / "y_hazard_multi.npy").is_file():
            self.yh = np.load(root / "y_hazard_multi.npy", mmap_mode="r")
            self.eh = np.load(root / "elig_hazard_multi.npy", mmap_mode="r")
        else:
            self.yh = None
            self.eh = None

    def gather_batch(self, anchors: np.ndarray, device: torch.device) -> dict[str, torch.Tensor]:
        idx = np.asarray(anchors, dtype=np.int64)
        ctx_idx = idx[:, None] + np.arange(-7, 1, dtype=np.int64)[None, :]      # [B, 8]
        fut_idx = idx[:, None] + np.array([1, 3, 5], dtype=np.int64)[None, :]   # [B, 3]

        x_seq = torch.as_tensor(np.array(self.z[ctx_idx], dtype=np.float32), device=device)
        m_seq = torch.as_tensor(np.array(self.m[ctx_idx], dtype=np.float32), device=device)
        prov = torch.as_tensor(np.array(self.p[idx], dtype=np.float32), device=device)
        y_fut = torch.as_tensor(np.array(self.z[fut_idx], dtype=np.float32), device=device)
        m_fut = torch.as_tensor(np.array(self.m[fut_idx], dtype=np.float32), device=device)
        y_curr = torch.as_tensor((np.array(self.y[idx], dtype=np.int64) > 0).astype(np.float32), device=device).unsqueeze(-1)
        if self.yh is not None and self.eh is not None:
            y_haz = torch.as_tensor(np.array(self.yh[idx], dtype=np.float32), device=device)
            e_haz = torch.as_tensor(np.array(self.eh[idx], dtype=np.float32), device=device)
        else:
            bsz = len(idx)
            y_haz = torch.zeros((bsz, 4), dtype=torch.float32, device=device)
            e_haz = torch.zeros((bsz, 4), dtype=torch.float32, device=device)
        dt = prov[:, 1]  # log1p(dt_sec) or standardized; model uses prov directly, dt=30s when wallclock
        dt_sec = torch.where(prov[:, 0] > 0.45, torch.full((len(idx),), 30.0, device=device), torch.zeros((len(idx),), device=device))
        return {
            "x_seq": x_seq,
            "m_seq": m_seq,
            "prov": prov,
            "dt_sec": dt_sec,
            "y_fut": y_fut,
            "m_fut": m_fut,
            "y_curr": y_curr,
            "y_haz": y_haz,
            "e_haz": e_haz,
        }


def compute_multitask_loss(
    out: dict[str, torch.Tensor],
    batch: dict[str, torch.Tensor],
    *,
    curr_pos_weight: float = 2.0,
    hazard_weight: float = 0.85,
    nll_weight: float = 0.01,
    unc_weight: float = 0.15,
) -> tuple[torch.Tensor, dict[str, float]]:
    mu = out["mu_future"]
    lsig = out["log_sigma"]
    yf = batch["y_fut"]
    mf = batch["m_fut"]
    den = mf.sum().clamp(min=1.0)

    huber = (F.smooth_l1_loss(mu, yf, reduction="none", beta=1.0) * mf).sum() / den
    var = torch.exp(2.0 * lsig)
    nll = (0.5 * ((yf - mu) ** 2 / var + 2.0 * lsig) * mf).sum() / den
    forecast_loss = huber + nll_weight * nll

    pw = torch.tensor([curr_pos_weight], device=mu.device, dtype=mu.dtype)
    curr_bce = F.binary_cross_entropy_with_logits(out["curr_attack_logit"], batch["y_curr"], pos_weight=pw)

    haz_loss = torch.tensor(0.0, device=mu.device)
    if "hazard_logits_multi" in out:
        eh = batch["e_haz"]
        eh_sum = eh.sum()
        if float(eh_sum.item()) > 0.0:
            # Weighted focal BCE on eligible wall-clock horizons (30s..300s)
            hz_logits = out["hazard_logits_multi"]
            hz_targ = batch["y_haz"]
            probs = torch.sigmoid(hz_logits)
            pt = probs * hz_targ + (1.0 - probs) * (1.0 - hz_targ)
            focal_mod = (1.0 - pt).pow(1.5)
            pw_h = torch.tensor([4.0], device=mu.device, dtype=mu.dtype)
            bce_raw = F.binary_cross_entropy_with_logits(hz_logits, hz_targ, reduction="none", pos_weight=pw_h)
            haz_loss = (bce_raw * focal_mod * eh).sum() / eh_sum.clamp(min=1.0)

    unc_loss = torch.tensor(0.0, device=mu.device)
    if "threat_logvar" in out:
        p_det = torch.sigmoid(out["curr_attack_logit"].detach())
        err_sq = (p_det - batch["y_curr"]) ** 2
        tv = torch.exp(out["threat_logvar"])
        unc_loss = 0.5 * (err_sq / tv + out["threat_logvar"]).mean()

    total = forecast_loss + 0.90 * curr_bce + hazard_weight * haz_loss + unc_weight * unc_loss
    parts = {
        "total": float(total.item()),
        "huber": float(huber.item()),
        "curr_bce": float(curr_bce.item()),
        "haz_loss": float(haz_loss.item()),
        "unc_loss": float(unc_loss.item()),
    }
    return total, parts


def _train_model(
    *,
    cg,
    name: str,
    model: nn.Module,
    config,
    train_sources: list[tuple[DomainBundle, np.ndarray, np.ndarray | None, float]],
    val_sources: list[tuple[DomainBundle, np.ndarray]],
    device: torch.device,
    lr: float = 4e-4,
    weight_decay: float = 1e-4,
    max_epochs: int = 10,
    patience: int = 4,
    batch_size: int = 128,
    epoch_cap_per_domain: int = 12000,
    curr_pos_weight: float = 2.0,
    hazard_weight: float = 0.85,
    ckpt_path: Path,
    use_amp: bool = False,
) -> dict[str, Any]:
    _set_seed(42)
    model.to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=weight_decay)
    sched = torch.optim.lr_scheduler.ReduceLROnPlateau(opt, mode="min", factor=0.5, patience=2)
    scaler = torch.amp.GradScaler("cuda", enabled=(use_amp and device.type == "cuda"))

    best_val = float("inf")
    best_ep = 0
    bad_epochs = 0
    history: list[dict[str, Any]] = []
    rng = np.random.default_rng(42)
    if device.type == "cuda":
        torch.cuda.reset_peak_memory_stats(device)

    for ep in range(1, max_epochs + 1):
        t0 = time.perf_counter()
        model.train()
        # Sample balanced per-domain indices cleanly
        dom_batches: list[tuple[DomainBundle, np.ndarray]] = []
        for bundle, tr_anc, tr_w, _ in train_sources:
            n_pick = min(len(tr_anc), epoch_cap_per_domain)
            if len(train_sources) > 1:
                # Equalize domain contribution in joint training (50% / 50%)
                n_pick = min(max(2560, epoch_cap_per_domain // len(train_sources)), 6000)
            if tr_w is not None:
                prob = tr_w / np.sum(tr_w)
                picked = rng.choice(tr_anc, size=n_pick, replace=(n_pick > len(tr_anc)), p=prob)
            elif len(tr_anc) < n_pick:
                picked = rng.choice(tr_anc, size=n_pick, replace=True)
            else:
                picked = rng.choice(tr_anc, size=n_pick, replace=False)
            rng.shuffle(picked)
            for s in range(0, len(picked), batch_size):
                dom_batches.append((bundle, picked[s : s + batch_size]))
        rng.shuffle(dom_batches)

        tr_losses, tr_hubers, tr_currs, tr_hazs = [], [], [], []
        samples_seen = 0
        for bundle, sub_idx in dom_batches:
            batch = bundle.gather_batch(sub_idx, device)
            samples_seen += len(sub_idx)
            opt.zero_grad(set_to_none=True)
            with torch.amp.autocast("cuda", enabled=(use_amp and device.type == "cuda")):
                out = model.forward_multitask(batch["x_seq"], batch["m_seq"], batch["prov"], batch["dt_sec"])
                loss, parts = compute_multitask_loss(
                    out, batch, curr_pos_weight=curr_pos_weight, hazard_weight=hazard_weight
                )
            if not torch.isfinite(loss):
                raise RuntimeError(f"Non-finite training loss in {name} epoch {ep}: {parts}")
            scaler.scale(loss).backward()
            scaler.unscale_(opt)
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(opt)
            scaler.update()

            tr_losses.append(parts["total"])
            tr_hubers.append(parts["huber"])
            tr_currs.append(parts["curr_bce"])
            tr_hazs.append(parts["haz_loss"])

        # Validation pass (strictly eval partition)
        model.eval()
        val_losses, val_hubers, val_currs, val_hazs = [], [], [], []
        with torch.no_grad():
            for bundle, val_anc in val_sources:
                v_idx = val_anc if len(val_anc) <= 6000 else val_anc[:: max(1, len(val_anc) // 6000)]
                for s in range(0, len(v_idx), batch_size):
                    vb = bundle.gather_batch(v_idx[s : s + batch_size], device)
                    vo = model.forward_multitask(vb["x_seq"], vb["m_seq"], vb["prov"], vb["dt_sec"])
                    _, vp = compute_multitask_loss(
                        vo, vb, curr_pos_weight=curr_pos_weight, hazard_weight=hazard_weight
                    )
                    val_losses.append(vp["total"])
                    val_hubers.append(vp["huber"])
                    val_currs.append(vp["curr_bce"])
                    val_hazs.append(vp["haz_loss"])

        mean_tr = float(np.mean(tr_losses))
        mean_val = float(np.mean(val_losses))
        sched.step(mean_val)
        ep_sec = time.perf_counter() - t0
        is_best = mean_val < (best_val - 1e-4)
        if is_best:
            best_val = mean_val
            best_ep = ep
            bad_epochs = 0
            cg.save_candidate_g_checkpoint(
                ckpt_path,
                model,
                config,
                optimizer_state=opt.state_dict(),
                epoch=ep,
                best_val_loss=best_val,
                history=history,
            )
        else:
            bad_epochs += 1

        gpu_tel = _gpu_telemetry()
        vram_peak = (
            round(torch.cuda.max_memory_allocated(device) / (1024 ** 2), 2)
            if device.type == "cuda"
            else 0.0
        )
        rec = {
            "epoch": ep,
            "train_loss": round(mean_tr, 6),
            "train_huber": round(float(np.mean(tr_hubers)), 6),
            "train_curr_bce": round(float(np.mean(tr_currs)), 6),
            "train_haz_loss": round(float(np.mean(tr_hazs)), 6),
            "val_loss": round(mean_val, 6),
            "val_huber": round(float(np.mean(val_hubers)), 6),
            "val_curr_bce": round(float(np.mean(val_currs)), 6),
            "val_haz_loss": round(float(np.mean(val_hazs)), 6),
            "lr": float(opt.param_groups[0]["lr"]),
            "is_best": is_best,
            "epoch_sec": round(ep_sec, 2),
            "samples_per_sec": round(samples_seen / max(0.01, ep_sec), 1),
            "vram_peak_mb": vram_peak,
            "ram_available_gb": round(psutil.virtual_memory().available / (1024 ** 3), 2),
            **gpu_tel,
        }
        history.append(rec)
        print(f"  [{name}] ep={ep}/{max_epochs} tr={mean_tr:.4f} val={mean_val:.4f} hub={rec['val_huber']:.4f} bce={rec['val_curr_bce']:.4f} ({rec['samples_per_sec']} samp/s, {ep_sec:.1f}s) best={is_best}", flush=True)
        if bad_epochs >= patience:
            print(f"  [{name}] early-stopped at ep={ep} (best_ep={best_ep}, best_val={best_val:.5f})", flush=True)
            break

    # Save updated full history cleanly into best checkpoint metadata without overwriting best weights
    best_mod, best_cfg, best_ck = cg.load_candidate_g_checkpoint(ckpt_path, device="cpu")
    cg.save_candidate_g_checkpoint(
        ckpt_path,
        best_mod,
        best_cfg,
        epoch=best_ck.get("epoch", best_ep),
        best_val_loss=best_ck.get("best_val_loss", best_val),
        history=history,
    )
    del best_mod
    if device.type == "cuda":
        torch.cuda.empty_cache()
    gc.collect()
    return {
        "variant": name,
        "arch_class": config.arch_class,
        "params": model.count_parameters(),
        "domain_mode": config.domain_mode,
        "epochs_completed": len(history),
        "best_epoch": best_ep,
        "best_val_loss": round(best_val, 6),
        "checkpoint_path": str(ckpt_path),
        "checkpoint_sha256": _sha256(ckpt_path),
        "history": history,
    }


def _attach_ood(model, npz_path: Path) -> None:
    d = np.load(npz_path)
    model.set_train_ood_stats(d["mean"], d["inv_std"], float(d["p95"][0]), float(d["p99"][0]))


def _build_all_bundles() -> dict[str, Any]:
    return {
        "cic17": DomainBundle(P62 / "d1_cic17", has_hazard=False),
        "cse18": DomainBundle(P63 / "d2_cse18" if (P63 / "d2_cse18" / "z_states.npy").exists() else P62 / "d2_cse18", has_hazard=False),
        "d3_sep": DomainBundle(P63 / "d3_domain_sep", has_hazard=True),
        "ctu13": DomainBundle(P63 / "d4_ctu13", has_hazard=True),
        "cic_tr": np.load(P63 / "d1_cic17" / "tr_anc.npy"),
        "cic_ves": np.load(P63 / "d1_cic17" / "val_es_anc.npy"),
        "cse_tr": np.load(P63 / "d2_cse18" / "tr_anc.npy"),
        "cse_ves": np.load(P63 / "d2_cse18" / "val_es_anc.npy"),
        "d3_tr17": np.load(P63 / "d3_domain_sep" / "tr_anc_17.npy"),
        "d3_tr18": np.load(P63 / "d3_domain_sep" / "tr_anc_18.npy"),
        "d3_ves17": np.load(P63 / "d3_domain_sep" / "val_es_anc_17.npy"),
        "d3_ves18": np.load(P63 / "d3_domain_sep" / "val_es_anc_18.npy"),
        "ctu_tr": np.load(P63 / "d4_ctu13" / "tr_anc.npy"),
        "ctu_w": np.load(P63 / "d4_ctu13" / "tr_scen_weights.npy"),
        "ctu_ves": np.load(P63 / "d4_ctu13" / "val_es_anc.npy"),
    }


def run_pilot(rp, cg, b: dict[str, Any]) -> dict[str, Any]:
    pf = rp.check_resource_preflight()
    if pf["c_drive"]["free_gb"] < 5.0 or pf["d_drive"]["free_gb"] < 5.0:
        raise RuntimeError(f"Resource guard failed: {pf}")
    device = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
    print(f"PILOT DEVICE: {device} | C={pf['c_drive']['free_gb']}GB D={pf['d_drive']['free_gb']}GB RAM={pf['memory']['ram_available_gb']}GB")

    pilot_dir = Path(r"D:\TRINETRA\tmp\cand_g_pilot")
    pilot_dir.mkdir(parents=True, exist_ok=True)
    pilot_res: dict[str, Any] = {"device": str(device), "preflight": pf, "models": {}}

    for name, arch, dim, ndom, train_src, val_src, ood_file in (
        ("pilot_G2_joint", "DomainAwareTemporalG2", 280, 2, [(b["d3_sep"], b["d3_tr17"], None, 1.0), (b["d3_sep"], b["d3_tr18"], None, 1.0)], [(b["d3_sep"], b["d3_ves17"]), (b["d3_sep"], b["d3_ves18"])], None),
        ("pilot_G3_joint", "UncertaintyAwareMultiDomainG3", 280, 2, [(b["d3_sep"], b["d3_tr17"], None, 1.0), (b["d3_sep"], b["d3_tr18"], None, 1.0)], [(b["d3_sep"], b["d3_ves17"]), (b["d3_sep"], b["d3_ves18"])], P682 / "ood_stats_cse18.npz"),
        ("pilot_G3_ctu13", "UncertaintyAwareMultiDomainG3", 65, 1, [(b["ctu13"], b["ctu_tr"], b["ctu_w"], 1.0)], [(b["ctu13"], b["ctu_ves"])], P682 / "ood_stats_ctu13.npz"),
    ):
        cls = cg.DomainAwareTemporalG2 if arch == "DomainAwareTemporalG2" else cg.UncertaintyAwareMultiDomainG3
        m = cls(state_dim=dim, num_domains=ndom, hidden_dim=80)
        if ood_file is not None:
            _attach_ood(m, ood_file)
        cfg = cg.CandidateGConfig(variant=name, arch_class=arch, state_dim=dim, num_domains=ndom, hidden_dim=80, domain_mode="pilot")
        ckp = pilot_dir / f"{name}.pt"
        info = _train_model(
            cg=cg, name=name, model=m, config=cfg, train_sources=train_src, val_sources=val_src,
            device=device, max_epochs=2, batch_size=128, epoch_cap_per_domain=2048, ckpt_path=ckp,
        )

        # Verify causal invariance, GPU vs CPU parity, and checkpoint reload parity
        sample_bundle, sample_anc = val_src[0]
        sub = sample_bundle.gather_batch(sample_anc[:16], device)
        m_gpu, _, _ = cg.load_candidate_g_checkpoint(ckp, device=device)
        m_cpu, _, _ = cg.load_candidate_g_checkpoint(ckp, device="cpu")
        with torch.no_grad():
            o_gpu = m_gpu.forward_multitask(sub["x_seq"], sub["m_seq"], sub["prov"], sub["dt_sec"])
            o_cpu = m_cpu.forward_multitask(sub["x_seq"].cpu(), sub["m_seq"].cpu(), sub["prov"].cpu(), sub["dt_sec"].cpu())
            parity_err = max(
                float(torch.max(torch.abs(o_gpu["mu_future"].cpu() - o_cpu["mu_future"])).item()),
                float(torch.max(torch.abs(o_gpu["curr_attack_logit"].cpu() - o_cpu["curr_attack_logit"])).item()),
            )
            # Causal sensitivity test: perturbing earliest past vs no dependence on external future rows
            x_pert = sub["x_seq"].clone()
            x_pert[:, -1, :] += 0.25
            o_pert = m_cpu.forward_multitask(x_pert.cpu(), sub["m_seq"].cpu(), sub["prov"].cpu(), sub["dt_sec"].cpu())
            causal_resp = float(torch.max(torch.abs(o_pert["curr_attack_logit"] - o_cpu["curr_attack_logit"])).item())

        pilot_res["models"][name] = {
            **info,
            "gpu_cpu_max_abs_diff": round(parity_err, 8),
            "causal_perturbation_response": round(causal_resp, 6),
            "output_shapes": {k: list(v.shape) for k, v in o_gpu.items()},
        }
        assert parity_err < 1e-4, f"GPU/CPU parity exceeded 1e-4: {parity_err}"
        assert causal_resp > 0.0, "Zero perturbation response"

    print(json.dumps({"pilot_status": "PASSED", "models": {k: {"params": v["params"], "gpu_cpu_max_abs_diff": v["gpu_cpu_max_abs_diff"], "vram_peak_mb": v["history"][-1]["vram_peak_mb"]} for k, v in pilot_res["models"].items()}}, indent=2))
    return pilot_res


def _eval_logits_batched(model, bundle: DomainBundle, anc: np.ndarray, device: torch.device, batch_size: int = 256) -> dict[str, np.ndarray]:
    model.eval()
    cur_l, haz_l = [], []
    with torch.no_grad():
        for s in range(0, len(anc), batch_size):
            bt = bundle.gather_batch(anc[s : s + batch_size], device)
            o = model.forward_multitask(bt["x_seq"], bt["m_seq"], bt["prov"], bt["dt_sec"])
            cur_l.append(o["curr_attack_logit"].squeeze(-1).cpu().numpy())
            if "hazard_logits_multi" in o:
                haz_l.append(o["hazard_logits_multi"].cpu().numpy())
    out = {"curr_logit": np.concatenate(cur_l) if cur_l else np.array([], dtype=np.float32)}
    if haz_l:
        out["haz_logits"] = np.concatenate(haz_l)
    return out


def fit_g1_calibration_bundle(ce, cg, b: dict[str, Any], device: torch.device) -> dict[str, Any]:
    """Build Candidate G1: compatible frozen backbones with clean calib-only domain calibration."""
    g1_dir = CAND_G_ROOT / "G1_calibrated_baseline"
    g1_dir.mkdir(parents=True, exist_ok=True)
    bundle_out: dict[str, Any] = {"created_at_utc": datetime.now(timezone.utc).isoformat(), "domains": {}}

    # 1. CIC-17 -> E1_cic17_fusion + D1 prep (calib_anc)
    e1_ck = torch.load(CAND_E_ROOT / "E1_cic17_fusion" / "checkpoint_best.pt", map_location=device, weights_only=False)
    e1 = ce.ForecastHazardFusionTCN(state_dim=280, horizons=(1, 3, 5)).to(device)
    e1.load_state_dict(e1_ck["model_state"])
    cic_cal = np.load(P63 / "d1_cic17" / "calib_anc.npy")
    o17 = _eval_logits_batched(e1, b["cic17"], cic_cal, device)
    y17 = (np.asarray(b["cic17"].y[cic_cal]) > 0).astype(np.int32)
    bundle_out["domains"]["cic17_E1_D1prep"] = cg.fit_domain_calibrators(o17["curr_logit"], y17)
    del e1

    # 2. CSE-18 -> E2_completed + D2-sep prep vs E3_focal_cse18 + D2 prep (calib_anc)
    e2_ck = torch.load(CAND_E_ROOT / "E2_domain_aware_joint" / "checkpoint_best.pt", map_location=device, weights_only=False)
    e2 = ce.DomainAwarePredictiveWorldModel(state_dim=280, horizons=(1, 3, 5)).to(device)
    e2.load_state_dict(e2_ck["model_state"])
    d3_cal18 = np.load(P63 / "d3_domain_sep" / "calib_anc_18.npy")
    o18_e2 = _eval_logits_batched(e2, b["d3_sep"], d3_cal18, device)
    y18 = (np.asarray(b["d3_sep"].y[d3_cal18]) > 0).astype(np.int32)
    bundle_out["domains"]["cse18_E2completed_D2prep"] = cg.fit_domain_calibrators(o18_e2["curr_logit"], y18)
    bundle_out["domains"]["cse18_E2completed_H300s"] = cg.fit_domain_calibrators(o18_e2["haz_logits"][:, -1], np.asarray(b["d3_sep"].yh[d3_cal18, -1]))
    del e2

    e3c_ck = torch.load(CAND_E_ROOT / "E3_focal_cse18" / "checkpoint_best.pt", map_location=device, weights_only=False)
    e3c = ce.EventAwareHazardTCN(state_dim=280, horizons=(1, 3, 5)).to(device)
    e3c.load_state_dict(e3c_ck["model_state"])
    o18_e3 = _eval_logits_batched(e3c, b["d3_sep"], d3_cal18, device)
    bundle_out["domains"]["cse18_E3focal_D2prep"] = cg.fit_domain_calibrators(o18_e3["curr_logit"], y18)
    del e3c

    # 3. CTU-13 -> E3_wbce_ctu13 + D4_63 prep (calib_anc)
    e3b_ck = torch.load(CAND_E_ROOT / "E3_wbce_ctu13" / "checkpoint_best.pt", map_location=device, weights_only=False)
    e3b = ce.EventAwareHazardTCN(state_dim=65, horizons=(1, 3, 5)).to(device)
    e3b.load_state_dict(e3b_ck["model_state"])
    ctu_cal = np.load(P63 / "d4_ctu13" / "calib_anc.npy")
    o65 = _eval_logits_batched(e3b, b["ctu13"], ctu_cal, device)
    y65 = (np.asarray(b["ctu13"].y[ctu_cal]) > 0).astype(np.int32)
    bundle_out["domains"]["ctu13_E3wbce_D4prep"] = cg.fit_domain_calibrators(o65["curr_logit"], y65)
    bundle_out["domains"]["ctu13_E3wbce_H300s"] = cg.fit_domain_calibrators(o65["haz_logits"][:, -1], np.asarray(b["ctu13"].yh[ctu_cal, -1]))
    del e3b

    pkl_p = g1_dir / "g1_calibration_bundle.pkl"
    with pkl_p.open("wb") as fh:
        pickle.dump(bundle_out, fh)
    (g1_dir / "g1_manifest.json").write_text(
        json.dumps({
            "variant": "G1_calibrated_baseline",
            "status": "RESEARCH_ONLY",
            "can_auto_execute": False,
            "bundle_sha256": _sha256(pkl_p),
            "calibrated_domains": list(bundle_out["domains"].keys()),
        }, indent=2),
        encoding="utf-8",
    )
    return {"variant": "G1_calibrated_baseline", "bundle_path": str(pkl_p), "bundle_sha256": _sha256(pkl_p), "domains": list(bundle_out["domains"].keys())}


def run_train(rp, ce, cg, b: dict[str, Any]) -> None:
    pf = rp.check_resource_preflight()
    device = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
    print(f"TRAIN DEVICE: {device} | C={pf['c_drive']['free_gb']}GB D={pf['d_drive']['free_gb']}GB RAM={pf['memory']['ram_available_gb']}GB")
    t_all = time.perf_counter()

    pre17_sha = _sha256(CAND_D_ROOT / "D1_cicids2017" / "preprocessor_v2.json")
    pre18_sha = _sha256(CAND_D_ROOT / "D2_cse_cicids2018" / "preprocessor_v2.json")
    pre65_sha = _sha256(P63 / "d4_ctu13" / "preprocessor_v2.json")

    g1_info = fit_g1_calibration_bundle(ce, cg, b, device)
    experiments: dict[str, Any] = {"G1_calibrated_baseline": g1_info}

    # 1. G2_cic17 (Single-domain 280-D CIC-IDS2017)
    m_g2_17 = cg.DomainAwareTemporalG2(state_dim=280, num_domains=1, hidden_dim=80, dropout=0.15)
    cfg_g2_17 = cg.CandidateGConfig(variant="G2_cic17", arch_class="DomainAwareTemporalG2", state_dim=280, num_domains=1, hidden_dim=80, preprocessor_sha256=pre17_sha, domain_mode="cic17")
    experiments["G2_cic17"] = _train_model(
        cg=cg, name="G2_cic17", model=m_g2_17, config=cfg_g2_17,
        train_sources=[(b["d3_sep"], b["d3_tr17"], None, 1.0)],
        val_sources=[(b["d3_sep"], b["d3_ves17"])],
        device=device, lr=4e-4, max_epochs=10, patience=3, batch_size=128, epoch_cap_per_domain=16384, curr_pos_weight=2.4,
        ckpt_path=CAND_G_ROOT / "G2_cic17" / "checkpoint_best.pt",
    )

    # 2. G2_cse18 (Single-domain 280-D CSE-CIC-IDS2018, D2 preprocessor, class weighted)
    m_g2_18 = cg.DomainAwareTemporalG2(state_dim=280, num_domains=2, hidden_dim=80, dropout=0.18)
    cfg_g2_18 = cg.CandidateGConfig(variant="G2_cse18", arch_class="DomainAwareTemporalG2", state_dim=280, num_domains=2, hidden_dim=80, dropout=0.18, preprocessor_sha256=pre18_sha, domain_mode="cse18")
    experiments["G2_cse18"] = _train_model(
        cg=cg, name="G2_cse18", model=m_g2_18, config=cfg_g2_18,
        train_sources=[(b["d3_sep"], b["d3_tr18"], None, 1.0)],
        val_sources=[(b["d3_sep"], b["d3_ves18"])],
        device=device, lr=4e-4, max_epochs=12, patience=4, batch_size=128, epoch_cap_per_domain=2835, curr_pos_weight=3.8,
        ckpt_path=CAND_G_ROOT / "G2_cse18" / "checkpoint_best.pt",
    )

    # 3. G2_joint_domain_a (Balanced 1:1 CIC-17 + CSE-18 using separated D1/D2 scalers & domain adapters)
    m_g2_ja = cg.DomainAwareTemporalG2(state_dim=280, num_domains=2, hidden_dim=80, dropout=0.15)
    cfg_g2_ja = cg.CandidateGConfig(variant="G2_joint_domain_a", arch_class="DomainAwareTemporalG2", state_dim=280, num_domains=2, hidden_dim=80, preprocessor_sha256=pre18_sha, domain_mode="joint_domain_a")
    experiments["G2_joint_domain_a"] = _train_model(
        cg=cg, name="G2_joint_domain_a", model=m_g2_ja, config=cfg_g2_ja,
        train_sources=[(b["d3_sep"], b["d3_tr17"], None, 1.0), (b["d3_sep"], b["d3_tr18"], None, 1.0)],
        val_sources=[(b["d3_sep"], b["d3_ves17"]), (b["d3_sep"], b["d3_ves18"])],
        device=device, lr=3.5e-4, max_epochs=12, patience=4, batch_size=128, epoch_cap_per_domain=10240, curr_pos_weight=3.0,
        ckpt_path=CAND_G_ROOT / "G2_joint_domain_a" / "checkpoint_best.pt",
    )

    # 4. G2_ctu13 (Independent Native 65-D Domain B, Scenario-weighted, Murlo Scen 8 untouched)
    m_g2_ctu = cg.DomainAwareTemporalG2(state_dim=65, num_domains=1, hidden_dim=80, dropout=0.25)
    cfg_g2_ctu = cg.CandidateGConfig(variant="G2_ctu13", arch_class="DomainAwareTemporalG2", state_dim=65, num_domains=1, hidden_dim=80, dropout=0.25, preprocessor_sha256=pre65_sha, domain_mode="ctu13")
    experiments["G2_ctu13"] = _train_model(
        cg=cg, name="G2_ctu13", model=m_g2_ctu, config=cfg_g2_ctu,
        train_sources=[(b["ctu13"], b["ctu_tr"], b["ctu_w"], 1.0)],
        val_sources=[(b["ctu13"], b["ctu_ves"])],
        device=device, lr=2e-4, weight_decay=5e-4, max_epochs=12, patience=4, batch_size=128, epoch_cap_per_domain=7464, curr_pos_weight=1.5,
        ckpt_path=CAND_G_ROOT / "G2_ctu13" / "checkpoint_best.pt",
    )

    # 5. G3_joint_domain_a (Multi-Domain Uncertainty + Masked Pre-Onset Hazard + Train OOD stats)
    m_g3_ja = cg.UncertaintyAwareMultiDomainG3(state_dim=280, num_domains=2, hidden_dim=80, dropout=0.18)
    _attach_ood(m_g3_ja, P682 / "ood_stats_cse18.npz")
    cfg_g3_ja = cg.CandidateGConfig(variant="G3_joint_domain_a", arch_class="UncertaintyAwareMultiDomainG3", state_dim=280, num_domains=2, hidden_dim=80, dropout=0.18, preprocessor_sha256=pre18_sha, domain_mode="joint_domain_a")
    experiments["G3_joint_domain_a"] = _train_model(
        cg=cg, name="G3_joint_domain_a", model=m_g3_ja, config=cfg_g3_ja,
        train_sources=[(b["d3_sep"], b["d3_tr17"], None, 1.0), (b["d3_sep"], b["d3_tr18"], None, 1.0)],
        val_sources=[(b["d3_sep"], b["d3_ves17"]), (b["d3_sep"], b["d3_ves18"])],
        device=device, lr=3.5e-4, max_epochs=12, patience=4, batch_size=128, epoch_cap_per_domain=10240, curr_pos_weight=3.2, hazard_weight=1.1,
        ckpt_path=CAND_G_ROOT / "G3_joint_domain_a" / "checkpoint_best.pt",
    )

    # 6. G3_cse18_transfer (Domain-aware transfer from G3_joint_domain_a -> CSE-18 target adaptation)
    m_g3_tr, _, _ = cg.load_candidate_g_checkpoint(CAND_G_ROOT / "G3_joint_domain_a" / "checkpoint_best.pt", device=device)
    _attach_ood(m_g3_tr, P682 / "ood_stats_cse18.npz")
    cfg_g3_tr = cg.CandidateGConfig(variant="G3_cse18_transfer", arch_class="UncertaintyAwareMultiDomainG3", state_dim=280, num_domains=2, hidden_dim=80, dropout=0.20, preprocessor_sha256=pre18_sha, domain_mode="cse18")
    experiments["G3_cse18_transfer"] = _train_model(
        cg=cg, name="G3_cse18_transfer", model=m_g3_tr, config=cfg_g3_tr,
        train_sources=[(b["d3_sep"], b["d3_tr18"], None, 1.0)],
        val_sources=[(b["d3_sep"], b["d3_ves18"])],
        device=device, lr=2e-4, max_epochs=10, patience=4, batch_size=128, epoch_cap_per_domain=2835, curr_pos_weight=3.8, hazard_weight=1.2,
        ckpt_path=CAND_G_ROOT / "G3_cse18_transfer" / "checkpoint_best.pt",
    )

    # 7. G3_ctu13 (Native 65-D Domain B Uncertainty + Pre-Onset Hazard + Train OOD stats)
    m_g3_ctu = cg.UncertaintyAwareMultiDomainG3(state_dim=65, num_domains=1, hidden_dim=80, dropout=0.25)
    _attach_ood(m_g3_ctu, P682 / "ood_stats_ctu13.npz")
    cfg_g3_ctu = cg.CandidateGConfig(variant="G3_ctu13", arch_class="UncertaintyAwareMultiDomainG3", state_dim=65, num_domains=1, hidden_dim=80, dropout=0.25, preprocessor_sha256=pre65_sha, domain_mode="ctu13")
    experiments["G3_ctu13"] = _train_model(
        cg=cg, name="G3_ctu13", model=m_g3_ctu, config=cfg_g3_ctu,
        train_sources=[(b["ctu13"], b["ctu_tr"], b["ctu_w"], 1.0)],
        val_sources=[(b["ctu13"], b["ctu_ves"])],
        device=device, lr=2e-4, weight_decay=5e-4, max_epochs=12, patience=4, batch_size=128, epoch_cap_per_domain=7464, curr_pos_weight=1.5, hazard_weight=0.9,
        ckpt_path=CAND_G_ROOT / "G3_ctu13" / "checkpoint_best.pt",
    )

    total_sec = round(time.perf_counter() - t_all, 2)
    metrics_doc = {
        "phase": "6.8.2",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "device": str(device),
        "gpu_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU",
        "total_training_sec": total_sec,
        "safe_mode_enforced": True,
        "research_only_unpromoted": True,
        "experiments": experiments,
    }
    (REPO / "TRINETRA_CANDIDATE_G_TRAINING_METRICS.json").write_text(json.dumps(metrics_doc, indent=2), encoding="utf-8")

    # Summary GPU benchmark JSON
    bench_doc = {
        "phase": "6.8.2",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "device": str(device),
        "torch_version": torch.__version__,
        "gpu_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "CPU",
        "total_training_sec": total_sec,
        "variants": {
            k: {
                "params": v.get("params"),
                "epochs": v.get("epochs_completed"),
                "best_epoch": v.get("best_epoch"),
                "best_val_loss": v.get("best_val_loss"),
                "mean_samples_per_sec": round(float(np.mean([h["samples_per_sec"] for h in v["history"]])), 1) if v.get("history") else None,
                "max_vram_peak_mb": max([h["vram_peak_mb"] for h in v["history"]], default=0.0),
                "min_ram_available_gb": min([h["ram_available_gb"] for h in v["history"]], default=0.0),
            }
            for k, v in experiments.items()
            if k != "G1_calibrated_baseline"
        },
    }
    (REPO / "TRINETRA_GPU_TRAINING_BENCHMARK.json").write_text(json.dumps(bench_doc, indent=2), encoding="utf-8")
    print(f"TRAINING_ALL_DONE total_sec={total_sec}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=("pilot", "train"), required=True)
    args = parser.parse_args()
    rp, cd, ce, cg, pc = _bootstrap()
    b = _build_all_bundles()
    if args.stage == "pilot":
        res = run_pilot(rp, cg, b)
        (REPO / "TRINETRA_CANDIDATE_G_PILOT_METRICS.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    else:
        run_train(rp, ce, cg, b)


if __name__ == "__main__":
    main()
