"""TRINETRA Phase 6.1.6 Resource-Optimized Candidate D Trainer & Adaptive GPU Optimizer.

Supports:
- Adaptive batch sizes (256 -> 128 -> 64 -> 32) with automatic gradient accumulation
  preserving target effective batch size (256)
- FP32 baseline and validated optional FP16 (GradScaler) / BF16 mixed precision
- DataLoader(num_workers=0, pin_memory=False)
- EarlyStopping + atomic resumable checkpointing (temp -> os.replace)
- Automatic resource-based pausing via ResourceMonitor (RAM, C: drive, D: drive)
- Strict isolation away from production best_model.pt, Candidate C, and CyberHeal

Note: Provides training infrastructure & bounded config benchmarking ONLY; full Phase 6.2
training is NOT initiated automatically by this module.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

import numpy as np
import psutil
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import DataLoader, Dataset, WeightedRandomSampler

from ..forecasting_research.memmap_streaming import atomic_write_json
from ..forecasting_research.resource_preflight import ResourceMonitor, redirect_caches_to_d
from .candidate_d import MultiScaleGroupGatedTCN

_PROTECTED_ARTIFACT_TOKENS = (
    "best_model.pt",
    "state_scaler.joblib",
    "phase2_3_temporal_residual_corrected",
    "cyberheal.db",
)


def _assert_isolated_checkpoint_dir(ckpt_dir: Path) -> None:
    """Prevent experimental Candidate D checkpoints from colliding with protected artifacts."""
    resolved = str(ckpt_dir.resolve()).lower()
    for tok in _PROTECTED_ARTIFACT_TOKENS:
        if tok in resolved:
            raise ValueError(f"Refusing non-isolated Candidate D path containing protected token '{tok}': {ckpt_dir}")
    # Also forbid writing directly to repository root world_model production folder
    if ckpt_dir.resolve().name == "world_model":
        raise ValueError(f"Candidate D checkpoints must reside inside an isolated subfolder: {ckpt_dir}")


def atomic_save_torch_checkpoint(path: Path | str, state: dict[str, Any]) -> None:
    """Atomically write a PyTorch checkpoint on disk (temp -> fsync -> os.replace)."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    with open(tmp_path, "wb") as fh:
        torch.save(state, fh)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp_path, target)


@dataclass(slots=True)
class AdaptiveTrainingConfig:
    """Resource-aware training parameters for Candidate D."""

    isolated_checkpoint_dir: str = r"D:\TRINETRA\tmp\candidate_d_isolated_ckpts"
    device: str = "cuda:0"
    precision: str = "FP32"  # FP32 | FP16 | BF16
    physical_batch_size: int = 256
    target_effective_batch: int = 256
    adaptive_batch_ladder: tuple[int, ...] = (256, 128, 64, 32)
    num_workers: int = 0
    lr: float = 1e-3
    weight_decay: float = 1e-4
    max_epochs: int = 20
    early_stopping_patience: int = 4
    early_stopping_min_delta: float = 1e-4
    grad_clip_norm: float = 1.0
    enforce_c_drive_guard: bool = True
    full_corpus_resource_gate: bool = False
    min_runtime_ram_gb: float = 0.75
    min_runtime_c_gb: float = 1.5
    min_runtime_d_gb: float = 10.0
    nll_loss_weight: float = 0.01
    hazard_loss_weight: float = 0.25
    experiment_name: str = "candidate_d"
    dataset_name: str = "unknown"

    @property
    def grad_accum_steps(self) -> int:
        return max(1, (int(self.target_effective_batch) + int(self.physical_batch_size) - 1) // int(self.physical_batch_size))


class EarlyStopping:
    """Validation loss monitor halting training when improvement stalls."""

    def __init__(self, patience: int = 4, min_delta: float = 1e-4) -> None:
        self.patience = int(patience)
        self.min_delta = float(min_delta)
        self.best_loss = float("inf")
        self.bad_epochs = 0
        self.should_stop = False

    def step(self, val_loss: float) -> bool:
        """Update state with current epoch validation loss; return True if new best."""
        if val_loss < (self.best_loss - self.min_delta):
            self.best_loss = float(val_loss)
            self.bad_epochs = 0
            return True
        self.bad_epochs += 1
        if self.bad_epochs >= self.patience:
            self.should_stop = True
        return False


class CandidateDAdaptiveTrainer:
    """Resumable, resource-guarded trainer for MultiScaleGroupGatedTCN."""

    def __init__(self, model: MultiScaleGroupGatedTCN, config: AdaptiveTrainingConfig) -> None:
        redirect_caches_to_d()
        self.config = config
        self.ckpt_dir = Path(config.isolated_checkpoint_dir)
        _assert_isolated_checkpoint_dir(self.ckpt_dir)
        self.ckpt_dir.mkdir(parents=True, exist_ok=True)

        req_dev = config.device if (config.device.startswith("cuda") and torch.cuda.is_available()) else "cpu"
        self.device = torch.device(req_dev)
        self.model = model.to(self.device)
        self.optimizer = torch.optim.AdamW(self.model.parameters(), lr=config.lr, weight_decay=config.weight_decay)
        self.scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(self.optimizer, mode="min", factor=0.5, patience=2)

        prec = config.precision.upper()
        if prec not in ("FP32", "FP16", "BF16"):
            raise ValueError(f"Unsupported precision '{config.precision}'. Choose FP32, FP16, or BF16.")
        self.precision = prec if self.device.type == "cuda" else "FP32"
        self.use_amp = self.device.type == "cuda" and self.precision in ("FP16", "BF16")
        self.amp_dtype = torch.float16 if self.precision == "FP16" else (torch.bfloat16 if self.precision == "BF16" else torch.float32)
        self.scaler = torch.amp.GradScaler("cuda", enabled=(self.device.type == "cuda" and self.precision == "FP16"))

        self.early_stopping = EarlyStopping(
            patience=config.early_stopping_patience,
            min_delta=config.early_stopping_min_delta,
        )
        self.monitor = ResourceMonitor(
            enforce_c_drive=config.enforce_c_drive_guard,
            min_runtime_ram_gb=config.min_runtime_ram_gb,
            min_runtime_c_gb=config.min_runtime_c_gb,
            min_runtime_d_gb=config.min_runtime_d_gb,
        )
        self.huber = nn.HuberLoss(delta=1.0)
        self.epoch = 0
        self.history: list[dict[str, Any]] = []

        self.ckpt_last_path = self.ckpt_dir / "checkpoint_last.pt"
        self.ckpt_best_path = self.ckpt_dir / "checkpoint_best.pt"
        self.state_meta_path = self.ckpt_dir / "trainer_state.json"

    def save_checkpoint(self, *, is_best: bool = False, status: str = "RUNNING") -> None:
        payload = {
            "epoch": self.epoch,
            "model_state": self.model.state_dict(),
            "optimizer_state": self.optimizer.state_dict(),
            "scheduler_state": self.scheduler.state_dict(),
            "scaler_state": self.scaler.state_dict() if self.scaler.is_enabled() else None,
            "rng_torch": torch.get_rng_state(),
            "rng_cuda": torch.cuda.get_rng_state(self.device) if self.device.type == "cuda" else None,
            "best_val_loss": self.early_stopping.best_loss,
            "bad_epochs": self.early_stopping.bad_epochs,
            "history": self.history,
            "config": asdict(self.config),
        }
        atomic_save_torch_checkpoint(self.ckpt_last_path, payload)
        if is_best:
            atomic_save_torch_checkpoint(self.ckpt_best_path, payload)
        atomic_write_json(
            self.state_meta_path,
            {
                "status": status,
                "epoch": self.epoch,
                "best_val_loss": None if self.early_stopping.best_loss == float("inf") else round(self.early_stopping.best_loss, 6),
                "bad_epochs": self.early_stopping.bad_epochs,
                "lr": float(self.optimizer.param_groups[0]["lr"]),
                "device": str(self.device),
                "precision": self.precision,
                "updated_at_utc": datetime.now(timezone.utc).isoformat(),
            },
        )

    def resume_if_available(self) -> bool:
        """Reload atomic checkpoint_last.pt if present."""
        if not self.ckpt_last_path.is_file():
            return False
        ckpt = torch.load(self.ckpt_last_path, map_location=self.device, weights_only=True)
        self.model.load_state_dict(ckpt["model_state"])
        self.optimizer.load_state_dict(ckpt["optimizer_state"])
        if ckpt.get("scheduler_state") is not None:
            self.scheduler.load_state_dict(ckpt["scheduler_state"])
        if self.scaler.is_enabled() and ckpt.get("scaler_state") is not None:
            self.scaler.load_state_dict(ckpt["scaler_state"])
        self.epoch = int(ckpt["epoch"])
        self.early_stopping.best_loss = float(ckpt.get("best_val_loss", float("inf")))
        self.early_stopping.bad_epochs = int(ckpt.get("bad_epochs", 0))
        self.history = list(ckpt.get("history", []))
        return True

    def _compute_loss(self, batch: dict[str, torch.Tensor]) -> tuple[torch.Tensor, dict[str, float]]:
        xb = batch["x_seq"].to(self.device)
        mb = batch["mask_seq"].to(self.device)
        pb = batch["provenance"].to(self.device)
        yb = batch["y_future"].to(self.device)
        ym = batch["y_mask"].to(self.device)
        yh = batch["y_hazard"].to(self.device)
        h_valid = batch["hazard_valid"].to(self.device)
        dtb = batch["delta_t"].to(self.device)

        with torch.amp.autocast("cuda", dtype=self.amp_dtype, enabled=self.use_amp):
            out = self.model.forward_multitask(xb, mb, pb, dtb)
            mu = out["mu_future"]
            log_sig = out["log_sigma"]

            # Missing-feature-aware masked Huber + Gaussian NLL forecasting loss
            elem_huber = F.huber_loss(mu, yb, reduction="none", delta=1.0)
            m_denom = torch.clamp(ym.sum(), min=1.0)
            loss_huber = (elem_huber * ym).sum() / m_denom

            elem_nll = torch.exp(-log_sig) * ((mu - yb) ** 2) + log_sig
            loss_nll = (elem_nll * ym).sum() / m_denom

            # Masked pre-onset hazard loss (active strictly where timestamped hazard_valid == 1.0)
            h_denom = h_valid.sum()
            if float(h_denom.item()) > 0.0:
                bce = F.binary_cross_entropy_with_logits(out["hazard_logit"].squeeze(-1), yh, reduction="none")
                loss_hazard = (bce * h_valid).sum() / torch.clamp(h_denom, min=1.0)
            else:
                loss_hazard = mu.new_zeros(())

            total = loss_huber + self.config.nll_loss_weight * loss_nll + self.config.hazard_loss_weight * loss_hazard
            parts = {
                "huber": float(loss_huber.item()),
                "nll": float(loss_nll.item()),
                "hazard": float(loss_hazard.item()),
            }
            return total, parts

    @staticmethod
    def _query_gpu_telemetry() -> dict[str, Any]:
        if not torch.cuda.is_available():
            return {"gpu_util_pct": 0, "gpu_temp_c": 0}
        try:
            out = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=utilization.gpu,temperature.gpu", "--format=csv,noheader,nounits"],
                text=True,
                timeout=3,
            ).strip()
            parts = [p.strip() for p in out.splitlines()[0].split(",")]
            return {"gpu_util_pct": int(parts[0]), "gpu_temp_c": int(parts[1])}
        except Exception:
            return {"gpu_util_pct": -1, "gpu_temp_c": -1}

    def fit_epochs(
        self,
        train_ds: Dataset,
        val_ds: Dataset | None = None,
        *,
        epochs_to_run: int | None = None,
        shuffle_train: bool = False,
        sample_weights: Sequence[float] | None = None,
        verbose: bool = False,
    ) -> dict[str, Any]:
        """Run up to `epochs_to_run` with gradient accumulation, LR scheduler, resource pausing, and early stopping."""
        target_end_epoch = self.config.max_epochs if epochs_to_run is None else (self.epoch + int(epochs_to_run))
        accum = self.config.grad_accum_steps

        sampler = None
        do_shuffle = shuffle_train
        if sample_weights is not None:
            sampler = WeightedRandomSampler(weights=list(sample_weights), num_samples=len(train_ds), replacement=True)
            do_shuffle = False

        train_loader = DataLoader(
            train_ds,
            batch_size=self.config.physical_batch_size,
            shuffle=do_shuffle,
            sampler=sampler,
            num_workers=self.config.num_workers,
            pin_memory=False,
        )
        val_loader = (
            DataLoader(
                val_ds,
                batch_size=self.config.physical_batch_size,
                shuffle=False,
                num_workers=self.config.num_workers,
                pin_memory=False,
            )
            if val_ds is not None
            else None
        )

        pause_reason: str | None = None
        while self.epoch < target_end_epoch:
            ok, msg = self.monitor.check_safe(full_corpus_mode=self.config.full_corpus_resource_gate)
            if not ok:
                pause_reason = msg
                self.save_checkpoint(is_best=False, status="PAUSED_BY_RESOURCE_GUARD")
                break

            t_ep = time.perf_counter()
            if self.device.type == "cuda":
                torch.cuda.reset_peak_memory_stats(self.device)
            self.model.train()
            self.optimizer.zero_grad(set_to_none=True)
            train_losses: list[float] = []
            samples_ep = 0

            train_iter = (
                (train_loader.dataset.get_batch(idx) for idx in train_loader.batch_sampler)
                if hasattr(train_loader.dataset, "get_batch") and self.config.num_workers == 0
                else train_loader
            )
            for step_idx, batch in enumerate(train_iter, start=1):
                loss, _ = self._compute_loss(batch)
                if not torch.isfinite(loss):
                    pause_reason = f"NON_FINITE_LOSS_AT_EPOCH_{self.epoch}_STEP_{step_idx}"
                    self.save_checkpoint(is_best=False, status="STOPPED_NON_FINITE")
                    return {
                        "status": "STOPPED_NON_FINITE",
                        "epoch": self.epoch,
                        "reason": pause_reason,
                        "history": self.history,
                    }

                scaled = loss / float(accum)
                self.scaler.scale(scaled).backward()
                train_losses.append(float(loss.item()))
                samples_ep += int(batch["x_seq"].shape[0])

                if step_idx % accum == 0 or step_idx == len(train_loader):
                    self.scaler.unscale_(self.optimizer)
                    nn.utils.clip_grad_norm_(self.model.parameters(), self.config.grad_clip_norm)
                    self.scaler.step(self.optimizer)
                    self.scaler.update()
                    self.optimizer.zero_grad(set_to_none=True)

            mean_tr_loss = sum(train_losses) / max(1, len(train_losses))

            mean_val_loss = mean_tr_loss
            val_huber, val_hazard = 0.0, 0.0
            if val_loader is not None and len(val_ds) > 0:
                self.model.eval()
                val_losses: list[float] = []
                vh_list, vhaz_list = [], []
                with torch.no_grad():
                    val_iter = (
                        (val_loader.dataset.get_batch(idx) for idx in val_loader.batch_sampler)
                        if hasattr(val_loader.dataset, "get_batch") and self.config.num_workers == 0
                        else val_loader
                    )
                    for vbatch in val_iter:
                        vloss, vparts = self._compute_loss(vbatch)
                        val_losses.append(float(vloss.item()))
                        vh_list.append(vparts["huber"])
                        vhaz_list.append(vparts["hazard"])
                mean_val_loss = sum(val_losses) / max(1, len(val_losses))
                val_huber = sum(vh_list) / max(1, len(vh_list))
                val_hazard = sum(vhaz_list) / max(1, len(vhaz_list))

            self.scheduler.step(mean_val_loss)
            self.epoch += 1
            ep_sec = max(1e-6, time.perf_counter() - t_ep)
            sps = float(samples_ep) / ep_sec
            is_best = self.early_stopping.step(mean_val_loss)
            deltas = self.monitor.measure_drive_deltas_mb()
            vm_avail_gb = round(psutil.virtual_memory().available / (1024**3), 2)
            vram_alloc_mb = round(torch.cuda.max_memory_allocated(self.device) / (1024**2), 2) if self.device.type == "cuda" else 0.0
            gpu_tel = self._query_gpu_telemetry()
            cur_lr = float(self.optimizer.param_groups[0]["lr"])
            eta_sec = round((target_end_epoch - self.epoch) * ep_sec, 1)

            rec = {
                "epoch": self.epoch,
                "max_epochs": target_end_epoch,
                "train_loss": round(mean_tr_loss, 6),
                "val_loss": round(mean_val_loss, 6),
                "val_huber": round(val_huber, 6),
                "val_hazard": round(val_hazard, 6),
                "lr": cur_lr,
                "is_best": is_best,
                "epoch_sec": round(ep_sec, 2),
                "samples_per_sec": round(sps, 1),
                "eta_remaining_sec": eta_sec,
                "vram_alloc_mb": vram_alloc_mb,
                "ram_available_gb": vm_avail_gb,
                "gpu_util_pct": gpu_tel["gpu_util_pct"],
                "gpu_temp_c": gpu_tel["gpu_temp_c"],
                "physical_batch_size": self.config.physical_batch_size,
                "grad_accum_steps": accum,
                "effective_batch_size": self.config.physical_batch_size * accum,
                "drive_deltas": deltas,
            }
            self.history.append(rec)
            self.save_checkpoint(is_best=is_best, status="RUNNING")
            if verbose:
                print(
                    f"[{self.config.experiment_name} | {self.config.dataset_name}] "
                    f"ep={self.epoch}/{target_end_epoch} tr={rec['train_loss']:.5f} val={rec['val_loss']:.5f} "
                    f"lr={cur_lr:.2e} sps={rec['samples_per_sec']:.1f} vram={vram_alloc_mb:.1f}MB "
                    f"gpu={gpu_tel['gpu_util_pct']}%/{gpu_tel['gpu_temp_c']}C ram={vm_avail_gb}GB "
                    f"C={deltas['c_free_gb']}GB D={deltas['d_free_gb']}GB eta={eta_sec:.0f}s best={is_best}",
                    flush=True,
                )

            if self.early_stopping.should_stop:
                self.save_checkpoint(is_best=False, status="EARLY_STOPPED")
                return {
                    "status": "EARLY_STOPPED",
                    "epoch": self.epoch,
                    "history": self.history,
                    "drive_deltas": deltas,
                }

        final_status = "PAUSED_BY_RESOURCE_GUARD" if pause_reason else "COMPLETED_REQUESTED_EPOCHS"
        if pause_reason is None:
            self.save_checkpoint(is_best=False, status=final_status)
        return {
            "status": final_status,
            "pause_reason": pause_reason,
            "epoch": self.epoch,
            "history": self.history,
            "drive_deltas": self.monitor.measure_drive_deltas_mb(),
        }


def benchmark_adaptive_gpu_configs(
    dataset: Dataset,
    *,
    state_dim: int = 280,
    steps_per_config: int = 12,
    scratch_root: Path | str = Path(r"D:\TRINETRA\tmp\phase6_1_6_bench"),
) -> dict[str, Any]:
    """Benchmark adaptive batch sizes (32, 64, 128, 256), grad accum, and FP32/FP16/BF16."""
    redirect_caches_to_d()
    device = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
    specs: list[tuple[int, int, str]] = [
        (32, 1, "FP32"),
        (64, 1, "FP32"),
        (64, 4, "FP32"),   # Gradient accumulation: physical 64 -> effective 256
        (128, 1, "FP32"),
        (256, 1, "FP32"),
    ]
    if device.type == "cuda":
        specs.extend([
            (128, 2, "FP16"),
            (256, 1, "FP16"),
            (256, 1, "BF16"),
        ])

    results: list[dict[str, Any]] = []
    scratch = Path(scratch_root)
    for bs, accum, prec in specs:
        monitor = ResourceMonitor(enforce_c_drive=False)
        model = MultiScaleGroupGatedTCN(state_dim=state_dim, horizons=(1, 3, 5)).to(device)
        opt = torch.optim.AdamW(model.parameters(), lr=1e-3)
        huber = nn.HuberLoss(delta=1.0)
        use_amp = device.type == "cuda" and prec in ("FP16", "BF16")
        amp_dt = torch.float16 if prec == "FP16" else (torch.bfloat16 if prec == "BF16" else torch.float32)
        scaler = torch.amp.GradScaler("cuda", enabled=(device.type == "cuda" and prec == "FP16"))

        loader = DataLoader(dataset, batch_size=bs, shuffle=False, num_workers=0, pin_memory=False)
        if device.type == "cuda":
            torch.cuda.reset_peak_memory_stats(device)
            torch.cuda.synchronize(device)

        total_samples = 0
        finite_ok = True
        opt.zero_grad(set_to_none=True)
        t0 = time.perf_counter()
        steps_run = 0
        while steps_run < steps_per_config:
            for b in loader:
                xb = b["x_seq"].to(device)
                mb = b["mask_seq"].to(device)
                pb = b["provenance"].to(device)
                yb = b["y_future"].to(device)
                dtb = b["delta_t"].to(device)

                with torch.amp.autocast("cuda", dtype=amp_dt, enabled=use_amp):
                    out = model.forward_multitask(xb, mb, pb, dtb)
                    loss = huber(out["mu_future"], yb)
                if not bool(torch.isfinite(loss).item()):
                    finite_ok = False
                    break
                scaler.scale(loss / float(accum)).backward()
                steps_run += 1
                total_samples += int(xb.shape[0])
                if steps_run % accum == 0 or steps_run >= steps_per_config:
                    scaler.step(opt)
                    scaler.update()
                    opt.zero_grad(set_to_none=True)
                if steps_run >= steps_per_config:
                    break

        if device.type == "cuda":
            torch.cuda.synchronize(device)
        dt = time.perf_counter() - t0
        deltas = monitor.measure_drive_deltas_mb()

        row = {
            "device": str(device),
            "precision": prec,
            "physical_batch_size": bs,
            "grad_accum_steps": accum,
            "effective_batch_size": bs * accum,
            "num_workers": 0,
            "steps_measured": steps_run,
            "samples_processed": total_samples,
            "elapsed_sec": round(dt, 4),
            "samples_per_sec": round(total_samples / max(1e-6, dt), 2),
            "avg_step_ms": round((dt / max(1, steps_run)) * 1000.0, 3),
            "peak_vram_allocated_mb": round(torch.cuda.max_memory_allocated(device) / (1024**2), 2) if device.type == "cuda" else 0.0,
            "peak_vram_reserved_mb": round(torch.cuda.max_memory_reserved(device) / (1024**2), 2) if device.type == "cuda" else 0.0,
            "peak_ram_rss_mb": round(psutil.Process().memory_info().rss / (1024**2), 2),
            "c_consumption_delta_mb": deltas["c_consumption_delta_mb"],
            "d_consumption_delta_mb": deltas["d_consumption_delta_mb"],
            "numerical_stable_finite": finite_ok,
        }
        results.append(row)
        del model, opt, scaler
        if device.type == "cuda":
            torch.cuda.empty_cache()

    valid_rows = [r for r in results if r["numerical_stable_finite"]]
    best_throughput = max(valid_rows, key=lambda r: r["samples_per_sec"]) if valid_rows else results[0]
    low_vram_accum = next((r for r in valid_rows if r["physical_batch_size"] == 64 and r["grad_accum_steps"] == 4), best_throughput)

    payload = {
        "phase": "6.1.6",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "device": str(device),
        "recommended_primary": best_throughput,
        "recommended_low_ram_accum_profile": low_vram_accum,
        "benchmark_matrix": results,
    }
    atomic_write_json(scratch / "adaptive_gpu_benchmark.json", payload)
    return payload
