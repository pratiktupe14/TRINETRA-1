"""TRINETRA v3.0 Phase 9.7.1 — Real PyTorch Neural Training Engine (M5-M10).

Provides genuine gradient-based optimization, validation monitoring, early stopping,
atomic checkpointing (weights_only-safe), fresh-process reload consistency checks,
cooperative cancellation, interrupted-training resume, and strict hardware gating.

Safety guarantees:
- Zero import-time CUDA initialization or model training.
- Never bypasses hardware resource gates (C: >= 15 GB, RAM >= 4 GB for CUDA).
- Never overwrites production or prior-phase checkpoints.
- Never fabricates losses, gradients, metrics, or GPU execution evidence.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

import numpy as np
import psutil

from shield_rca.v3.anomaly_intelligence.models_config import (
    MIN_C_FREE_GB,
    MIN_RAM_FREE_GB,
    ModelLifecycleState,
)
from shield_rca.v3.anomaly_intelligence.neural_models import build_neural_architecture

TABULAR_ARCHS = frozenset({"M5_DENSE_AE", "M10_VAE"})
SEQUENCE_ARCHS = frozenset({"M6_LSTM_AE", "M7_GRU_AE", "M8_CAUSAL_TCN", "M9_TRANSFORMER"})
FORECASTING_ARCHS = frozenset({"M8_CAUSAL_TCN", "M9_TRANSFORMER"})
ALLOWED_ARCHS = TABULAR_ARCHS | SEQUENCE_ARCHS


@dataclass
class TrainingConfig:
    arch: str
    input_dim: int
    hidden_dim: int = 16
    latent_dim: int = 6
    seq_len: int = 8
    batch_size: int = 32
    max_epochs: int = 15
    lr: float = 1e-3
    weight_decay: float = 1e-4
    patience: int = 4
    min_delta: float = 1e-5
    grad_clip: float = 1.0
    vae_beta: float = 0.05
    seed: int = 42
    device: str = "cpu"  # "cpu" or "cuda" (cuda strictly gated!)
    objective: str = "auto"  # "auto" | "reconstruction" | "causal_forecast"
    dataset_id: str = "unknown"
    dataset_sha256: str = ""
    feature_contract: str = ""
    split_hash: str = ""
    min_ram_gb_cpu: float = 1.2
    min_d_free_gb: float = 2.0


@dataclass
class TrainingResult:
    experiment_id: str
    arch: str
    status: str
    lifecycle_state: str
    device_requested: str
    device_used: str
    objective: str
    seed: int
    input_dim: int
    hidden_dim: int
    latent_dim: int
    seq_len: int
    n_train: int
    n_val: int
    param_count: int
    epochs_completed: int
    best_epoch: int
    early_stop_reason: str
    initial_param_fingerprint: str
    final_param_fingerprint: str
    param_changed: bool
    param_delta_l2: float
    train_loss_history: list[float] = field(default_factory=list)
    val_loss_history: list[float] = field(default_factory=list)
    lr_history: list[float] = field(default_factory=list)
    train_recon_history: list[float] = field(default_factory=list)
    train_kl_history: list[float] = field(default_factory=list)
    val_recon_history: list[float] = field(default_factory=list)
    val_kl_history: list[float] = field(default_factory=list)
    best_val_loss: float | None = None
    duration_ms: float = 0.0
    peak_rss_mb: float = 0.0
    peak_vram_mb: float = 0.0
    checkpoint_path: str = ""
    checkpoint_sha256: str = ""
    checkpoint_size_bytes: int = 0
    resume_state_path: str = ""
    dataset_id: str = ""
    dataset_sha256: str = ""
    feature_contract: str = ""
    split_hash: str = ""
    error: str = ""
    hardware_snapshot: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def check_training_gates(device_requested: str = "cpu", *, min_ram_cpu: float = 1.2, min_d_free: float = 2.0) -> dict[str, Any]:
    """Check hardware safety gates without bypassing them."""
    vm = psutil.virtual_memory()
    c_free = round(shutil.disk_usage("C:\\").free / (1024**3), 2)
    d_free = round(shutil.disk_usage("D:\\").free / (1024**3), 2)
    ram_free = round(vm.available / (1024**3), 2)
    blockers: list[str] = []
    dev = device_requested.lower().strip()
    if dev.startswith("cuda"):
        if c_free < MIN_C_FREE_GB:
            blockers.append(f"BLOCKED_LOW_DISK_C ({c_free} GB < {MIN_C_FREE_GB} GB)")
        if ram_free < MIN_RAM_FREE_GB:
            blockers.append(f"BLOCKED_LOW_RAM ({ram_free} GB < {MIN_RAM_FREE_GB} GB)")
        try:
            import torch
            if not torch.cuda.is_available():
                blockers.append("CUDA_UNAVAILABLE_IN_CURRENT_ENV")
        except Exception as exc:
            blockers.append(f"TORCH_CUDA_CHECK_FAILED: {exc}")
    else:
        if ram_free < min_ram_cpu:
            blockers.append(f"BLOCKED_LOW_RAM_CPU ({ram_free} GB < {min_ram_cpu} GB)")
        if d_free < min_d_free:
            blockers.append(f"BLOCKED_LOW_DISK_D ({d_free} GB < {min_d_free} GB)")
    return {
        "device_requested": device_requested,
        "ram_available_gb": ram_free,
        "ram_total_gb": round(vm.total / (1024**3), 2),
        "c_free_gb": c_free,
        "d_free_gb": d_free,
        "allowed": len(blockers) == 0,
        "blockers": blockers,
    }


def parameter_fingerprint(model: Any) -> str:
    """Deterministic SHA-256 fingerprint over all trainable parameters."""
    h = hashlib.sha256()
    for name, p in sorted(model.named_parameters(), key=lambda kv: kv[0]):
        h.update(name.encode("utf-8"))
        arr = p.detach().cpu().contiguous().numpy()
        h.update(arr.tobytes())
    return h.hexdigest()


def _param_vector_copy(model: Any) -> Any:
    import torch
    with torch.no_grad():
        return torch.cat([p.detach().cpu().reshape(-1) for p in model.parameters()])


def build_sequence_windows(X: np.ndarray, *, seq_len: int, y: np.ndarray | None = None, stride: int = 1) -> tuple[np.ndarray, np.ndarray | None]:
    """Build strictly chronological sliding windows within a single contiguous array."""
    if len(X) < seq_len:
        raise ValueError(f"Need at least seq_len={seq_len} samples, got {len(X)}.")
    idx = range(0, len(X) - seq_len + 1, max(1, stride))
    Xw = np.stack([X[i : i + seq_len] for i in idx], axis=0).astype(np.float32)
    yw = np.array([int(y[i + seq_len - 1]) for i in idx], dtype=np.int64) if y is not None else None
    return Xw, yw


def resolve_objective(arch: str, objective: str = "auto") -> str:
    a = arch.upper()
    if objective != "auto":
        return objective
    if a == "M10_VAE":
        return "vae_elbo"
    if a in FORECASTING_ARCHS:
        return "causal_forecast"
    return "reconstruction"


def _atomic_save_torch(payload: dict[str, Any], target_path: Path) -> str:
    import torch
    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = target_path.with_suffix(target_path.suffix + ".tmp")
    torch.save(payload, str(tmp))
    with tmp.open("rb+") as f:
        os.fsync(f.fileno())
    os.replace(str(tmp), str(target_path))
    h = hashlib.sha256()
    with target_path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def train_neural_model(
    cfg: TrainingConfig,
    X_train: np.ndarray,
    X_val: np.ndarray,
    *,
    output_dir: Path,
    cancel_event: threading.Event | None = None,
    cancel_file: Path | None = None,
    resume_from: Path | None = None,
    epoch_callback: Callable[[dict[str, Any]], None] | None = None,
) -> TrainingResult:
    """Train M5-M10 with real PyTorch autograd, validation early stopping & atomic checkpointing."""
    import torch
    import torch.nn.functional as F
    from torch.utils.data import DataLoader, TensorDataset

    arch = cfg.arch.upper()
    if arch not in ALLOWED_ARCHS:
        raise ValueError(f"Unsupported architecture: {arch}")
    if X_train.shape[1] != cfg.input_dim or X_val.shape[1] != cfg.input_dim:
        raise ValueError("Input feature dimension mismatch with TrainingConfig.input_dim.")

    exp_id = f"exp_{arch.lower()}_s{cfg.seed}_{uuid.uuid4().hex[:8]}"
    obj = resolve_objective(arch, cfg.objective)
    gate = check_training_gates(cfg.device, min_ram_cpu=cfg.min_ram_gb_cpu, min_d_free=cfg.min_d_free_gb)
    if not gate["allowed"]:
        return TrainingResult(
            experiment_id=exp_id, arch=arch, status="BLOCKED_RESOURCE",
            lifecycle_state=ModelLifecycleState.BLOCKED_RESOURCE.value,
            device_requested=cfg.device, device_used="NONE", objective=obj,
            seed=cfg.seed, input_dim=cfg.input_dim, hidden_dim=cfg.hidden_dim,
            latent_dim=cfg.latent_dim, seq_len=cfg.seq_len,
            n_train=int(len(X_train)), n_val=int(len(X_val)), param_count=0,
            epochs_completed=0, best_epoch=0, early_stop_reason="; ".join(gate["blockers"]),
            initial_param_fingerprint="", final_param_fingerprint="",
            param_changed=False, param_delta_l2=0.0,
            dataset_id=cfg.dataset_id, dataset_sha256=cfg.dataset_sha256,
            feature_contract=cfg.feature_contract, split_hash=cfg.split_hash,
            error="; ".join(gate["blockers"]), hardware_snapshot=gate,
        )

    t0 = time.perf_counter()
    torch.manual_seed(cfg.seed)
    np.random.seed(cfg.seed)
    device = torch.device(cfg.device if cfg.device.startswith("cuda") else "cpu")

    # Prepare inputs (tabular vs genuine chronological sequences)
    if arch in SEQUENCE_ARCHS:
        if X_train.ndim == 2:
            tr_arr, _ = build_sequence_windows(X_train, seq_len=cfg.seq_len)
        else:
            tr_arr = X_train.astype(np.float32)
        if X_val.ndim == 2:
            va_arr, _ = build_sequence_windows(X_val, seq_len=cfg.seq_len)
        else:
            va_arr = X_val.astype(np.float32)
    else:
        tr_arr = np.asarray(X_train, dtype=np.float32)
        va_arr = np.asarray(X_val, dtype=np.float32)

    tr_tensor = torch.from_numpy(tr_arr)
    va_tensor = torch.from_numpy(va_arr)
    train_loader = DataLoader(TensorDataset(tr_tensor), batch_size=max(1, cfg.batch_size), shuffle=True, num_workers=0)
    val_loader = DataLoader(TensorDataset(va_tensor), batch_size=max(1, cfg.batch_size * 2), shuffle=False, num_workers=0)

    model = build_neural_architecture(arch, cfg.input_dim, hidden_dim=cfg.hidden_dim, latent_dim=cfg.latent_dim).to(device)
    param_count = sum(p.numel() for p in model.parameters() if p.requires_grad)
    init_fp = parameter_fingerprint(model)
    init_vec = _param_vector_copy(model)

    optimizer = torch.optim.AdamW(model.parameters(), lr=cfg.lr, weight_decay=cfg.weight_decay)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=max(1, cfg.max_epochs))

    start_epoch = 1
    best_val = math.inf
    best_epoch = 0
    best_state: dict[str, Any] | None = None
    epochs_no_improve = 0
    train_hist: list[float] = []
    val_hist: list[float] = []
    lr_hist: list[float] = []
    tr_recon_hist: list[float] = []
    tr_kl_hist: list[float] = []
    va_recon_hist: list[float] = []
    va_kl_hist: list[float] = []
    early_stop_reason = "MAX_EPOCHS_REACHED"
    status = "COMPLETED"
    err_msg = ""
    peak_rss_mb = psutil.Process(os.getpid()).memory_info().rss / (1024**2)
    peak_vram_mb = 0.0

    # Resume support from prior interrupted checkpoint
    if resume_from and Path(resume_from).exists():
        ckpt = torch.load(str(resume_from), map_location=device, weights_only=True)
        model.load_state_dict(ckpt["model_state_dict"])
        if "optimizer_state_dict" in ckpt:
            optimizer.load_state_dict(ckpt["optimizer_state_dict"])
        start_epoch = int(ckpt.get("epoch", 0)) + 1
        best_val = float(ckpt.get("best_val_loss", math.inf))
        best_epoch = int(ckpt.get("best_epoch", 0))
        train_hist = list(ckpt.get("train_loss_history", []))
        val_hist = list(ckpt.get("val_loss_history", []))
        lr_hist = list(ckpt.get("lr_history", []))
        best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    resume_path = out_dir / f"{exp_id}_resume.pt"

    def _compute_batch_loss(xb: Any) -> tuple[Any, float, float]:
        if arch == "M10_VAE":
            recon, mu, logvar = model(xb)
            recon_loss = F.mse_loss(recon, xb)
            kl_loss = -0.5 * torch.mean(1.0 + logvar - mu.pow(2) - logvar.exp())
            total = recon_loss + cfg.vae_beta * kl_loss
            return total, float(recon_loss.item()), float(kl_loss.item())
        if obj == "causal_forecast" and arch in SEQUENCE_ARCHS:
            # Strict causal next-step forecasting: predict t+1 from <=t
            preds = model(xb[:, :-1, :])
            target = xb[:, 1:, :]
            loss = F.mse_loss(preds, target)
            return loss, float(loss.item()), 0.0
        recon = model(xb)
        loss = F.mse_loss(recon, xb)
        return loss, float(loss.item()), 0.0

    for epoch in range(start_epoch, cfg.max_epochs + 1):
        # Cooperative cancellation check
        if (cancel_event and cancel_event.is_set()) or (cancel_file and cancel_file.exists()):
            status = "CANCELLED"
            early_stop_reason = "OPERATOR_CANCELLED"
            break
        # Live resource safety check
        vm_now = psutil.virtual_memory()
        if (vm_now.available / (1024**3)) < max(0.5, cfg.min_ram_gb_cpu * 0.65):
            status = "STOPPED_LOW_RESOURCE"
            early_stop_reason = f"LOW_RAM_GUARD ({vm_now.available / (1024**3):.2f} GB)"
            break

        try:
            model.train()
            tr_sum, tr_r_sum, tr_k_sum, tr_n = 0.0, 0.0, 0.0, 0
            for (xb,) in train_loader:
                xb = xb.to(device)
                optimizer.zero_grad(set_to_none=True)
                loss, r_val, k_val = _compute_batch_loss(xb)
                if not torch.isfinite(loss):
                    raise RuntimeError(f"Non-finite training loss at epoch {epoch}: {loss.item()}")
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), cfg.grad_clip)
                optimizer.step()
                bsz = xb.size(0)
                tr_sum += float(loss.item()) * bsz
                tr_r_sum += r_val * bsz
                tr_k_sum += k_val * bsz
                tr_n += bsz

            lr_now = float(optimizer.param_groups[0]["lr"])
            scheduler.step()

            model.eval()
            va_sum, va_r_sum, va_k_sum, va_n = 0.0, 0.0, 0.0, 0
            with torch.no_grad():
                for (xb,) in val_loader:
                    xb = xb.to(device)
                    loss, r_val, k_val = _compute_batch_loss(xb)
                    if not torch.isfinite(loss):
                        raise RuntimeError(f"Non-finite validation loss at epoch {epoch}: {loss.item()}")
                    bsz = xb.size(0)
                    va_sum += float(loss.item()) * bsz
                    va_r_sum += r_val * bsz
                    va_k_sum += k_val * bsz
                    va_n += bsz

            tr_loss = round(tr_sum / max(1, tr_n), 6)
            va_loss = round(va_sum / max(1, va_n), 6)
            train_hist.append(tr_loss)
            val_hist.append(va_loss)
            lr_hist.append(round(lr_now, 8))
            tr_recon_hist.append(round(tr_r_sum / max(1, tr_n), 6))
            tr_kl_hist.append(round(tr_k_sum / max(1, tr_n), 6))
            va_recon_hist.append(round(va_r_sum / max(1, va_n), 6))
            va_kl_hist.append(round(va_k_sum / max(1, va_n), 6))

            if va_loss < best_val - cfg.min_delta:
                best_val = va_loss
                best_epoch = epoch
                best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
                epochs_no_improve = 0
            else:
                epochs_no_improve += 1

            rss_now = psutil.Process(os.getpid()).memory_info().rss / (1024**2)
            peak_rss_mb = max(peak_rss_mb, rss_now)
            if device.type == "cuda":
                peak_vram_mb = max(peak_vram_mb, torch.cuda.max_memory_allocated() / (1024**2))

            if epoch_callback:
                epoch_callback({
                    "experiment_id": exp_id, "epoch": epoch,
                    "train_loss": tr_loss, "val_loss": va_loss, "lr": lr_now,
                    "best_val_loss": best_val, "rss_mb": round(rss_now, 2),
                })

            if epochs_no_improve >= cfg.patience:
                early_stop_reason = f"EARLY_STOP_PATIENCE_{cfg.patience}"
                break
        except RuntimeError as exc:
            if "out of memory" in str(exc).lower():
                status = "OOM_ABORTED"
                early_stop_reason = "OOM_BOUNDED_RECOVERY"
                err_msg = str(exc)[:300]
                if device.type == "cuda":
                    torch.cuda.empty_cache()
                break
            status = "TRAINING_FAILED"
            early_stop_reason = "RUNTIME_ERROR"
            err_msg = str(exc)[:300]
            break

    # Save best state (or latest if cancelled before val improvement)
    final_state = best_state if best_state is not None else {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
    model.load_state_dict(final_state)
    final_fp = parameter_fingerprint(model)
    final_vec = _param_vector_copy(model)
    delta_l2 = float((final_vec - init_vec).norm().item())
    changed = (init_fp != final_fp) and (delta_l2 > 0.0)

    ckpt_path = out_dir / f"{exp_id}.pt"
    payload = {
        "schema_version": "trinetra-neural-ckpt-v3.1",
        "experiment_id": exp_id,
        "arch": arch,
        "objective": obj,
        "input_dim": cfg.input_dim,
        "hidden_dim": cfg.hidden_dim,
        "latent_dim": cfg.latent_dim,
        "seq_len": cfg.seq_len,
        "seed": cfg.seed,
        "best_epoch": best_epoch,
        "best_val_loss": best_val if math.isfinite(best_val) else None,
        "model_state_dict": final_state,
    }
    ckpt_sha = _atomic_save_torch(payload, ckpt_path)
    ckpt_size = ckpt_path.stat().st_size

    # Persist lightweight resume artifact only if cancelled/stopped mid-run
    saved_resume = ""
    if status in {"CANCELLED", "STOPPED_LOW_RESOURCE"}:
        _atomic_save_torch({
            "model_state_dict": model.state_dict(),
            "epoch": len(train_hist),
            "best_val_loss": best_val if math.isfinite(best_val) else 1e9,
            "best_epoch": best_epoch,
            "train_loss_history": train_hist,
            "val_loss_history": val_hist,
            "lr_history": lr_hist,
        }, resume_path)
        saved_resume = str(resume_path)

    dur_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    lifecycle = ModelLifecycleState.TRAINED.value if status == "COMPLETED" else (
        "TRAINING_FAILED" if status in {"TRAINING_FAILED", "OOM_ABORTED"} else ModelLifecycleState.BLOCKED_RESOURCE.value
    )
    return TrainingResult(
        experiment_id=exp_id, arch=arch, status=status, lifecycle_state=lifecycle,
        device_requested=cfg.device, device_used=str(device), objective=obj,
        seed=cfg.seed, input_dim=cfg.input_dim, hidden_dim=cfg.hidden_dim,
        latent_dim=cfg.latent_dim, seq_len=cfg.seq_len,
        n_train=int(len(tr_arr)), n_val=int(len(va_arr)), param_count=param_count,
        epochs_completed=len(train_hist), best_epoch=best_epoch,
        early_stop_reason=early_stop_reason,
        initial_param_fingerprint=init_fp, final_param_fingerprint=final_fp,
        param_changed=changed, param_delta_l2=round(delta_l2, 6),
        train_loss_history=train_hist, val_loss_history=val_hist, lr_history=lr_hist,
        train_recon_history=tr_recon_hist, train_kl_history=tr_kl_hist,
        val_recon_history=va_recon_hist, val_kl_history=va_kl_hist,
        best_val_loss=round(best_val, 6) if math.isfinite(best_val) else None,
        duration_ms=dur_ms, peak_rss_mb=round(peak_rss_mb, 2),
        peak_vram_mb=round(peak_vram_mb, 3),
        checkpoint_path=str(ckpt_path), checkpoint_sha256=ckpt_sha,
        checkpoint_size_bytes=ckpt_size, resume_state_path=saved_resume,
        dataset_id=cfg.dataset_id, dataset_sha256=cfg.dataset_sha256,
        feature_contract=cfg.feature_contract, split_hash=cfg.split_hash,
        error=err_msg, hardware_snapshot=gate,
    )


def score_neural_model(
    checkpoint_path: Path,
    X: np.ndarray,
    *,
    device: str = "cpu",
    return_feature_errors: bool = False,
) -> dict[str, Any]:
    """Load weights_only=True checkpoint safely and compute genuine anomaly scores."""
    import torch

    ckpt = torch.load(str(checkpoint_path), map_location=device, weights_only=True)
    arch = ckpt["arch"]
    obj = ckpt["objective"]
    seq_len = int(ckpt["seq_len"])
    model = build_neural_architecture(
        arch, int(ckpt["input_dim"]), hidden_dim=int(ckpt["hidden_dim"]), latent_dim=int(ckpt["latent_dim"])
    ).to(device)
    model.load_state_dict(ckpt["model_state_dict"])
    model.eval()

    t0 = time.perf_counter()
    if arch in SEQUENCE_ARCHS and X.ndim == 2:
        arr, _ = build_sequence_windows(X, seq_len=seq_len)
    else:
        arr = np.asarray(X, dtype=np.float32)

    xt = torch.from_numpy(arr).to(device)
    with torch.no_grad():
        if arch == "M10_VAE":
            recon, mu, _ = model(xt)
            # Deterministic eval pass using posterior mean for reproducible reload check
            h = model.enc(xt)
            mu_det = model.mu(h)
            recon_det = model.dec(mu_det)
            err = (xt - recon_det).pow(2).cpu().numpy()
            scores = np.mean(err, axis=1).astype(np.float32)
            feat_err = err
        elif obj == "causal_forecast" and arch in SEQUENCE_ARCHS:
            preds = model(xt[:, :-1, :])
            target = xt[:, 1:, :]
            err = (target - preds).pow(2).cpu().numpy()
            scores = np.mean(err[:, -1, :], axis=1).astype(np.float32)
            feat_err = err[:, -1, :]
        else:
            recon = model(xt)
            err = (xt - recon).pow(2).cpu().numpy()
            if err.ndim == 3:
                scores = np.mean(err[:, -1, :], axis=1).astype(np.float32)
                feat_err = err[:, -1, :]
            else:
                scores = np.mean(err, axis=1).astype(np.float32)
                feat_err = err

    infer_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    out: dict[str, Any] = {
        "arch": arch,
        "objective": obj,
        "scores": scores,
        "n_scored": int(len(scores)),
        "infer_ms": infer_ms,
        "per_sample_ms": round(infer_ms / max(1, len(scores)), 4),
    }
    if return_feature_errors:
        out["feature_errors"] = feat_err.astype(np.float32)
    return out


def verify_fresh_process_reload(checkpoint_path: Path, sample_X: np.ndarray, *, temp_dir: Path) -> dict[str, Any]:
    """Verify checkpoint reload determinism inside a brand-new isolated Python process."""
    in_scores = score_neural_model(checkpoint_path, sample_X, device="cpu")["scores"]
    temp_dir.mkdir(parents=True, exist_ok=True)
    sample_file = temp_dir / f"reload_sample_{uuid.uuid4().hex[:8]}.npy"
    np.save(str(sample_file), np.asarray(sample_X, dtype=np.float32))
    script = (
        "import json, sys, numpy as np; "
        "from pathlib import Path; "
        "sys.path.insert(0, 'src'); "
        "from shield_rca.v3.anomaly_intelligence.training_engine import score_neural_model; "
        f"X = np.load(r'{sample_file}'); "
        f"res = score_neural_model(Path(r'{checkpoint_path}'), X, device='cpu'); "
        "print(json.dumps(res['scores'].tolist()))"
    )
    try:
        proc = subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True, text=True, timeout=60, check=True,
        )
        reloaded_scores = np.array(json.loads(proc.stdout.strip().splitlines()[-1]), dtype=np.float32)
        max_diff = float(np.max(np.abs(in_scores - reloaded_scores))) if len(in_scores) else 0.0
        return {
            "reload_verified": bool(max_diff < 1e-5 and len(in_scores) == len(reloaded_scores)),
            "n_samples": int(len(in_scores)),
            "max_abs_diff": round(max_diff, 8),
            "fresh_process_exit": proc.returncode,
        }
    except Exception as exc:
        return {"reload_verified": False, "error": str(exc)[:300]}
    finally:
        if sample_file.exists():
            sample_file.unlink(missing_ok=True)
