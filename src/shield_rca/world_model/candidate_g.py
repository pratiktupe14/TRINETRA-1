"""TRINETRA Phase 6.8.2 Candidate G — Multi-Domain Adaptive World Model & Uncertainty Intelligence.

Implements strictly isolated, lightweight, causal research architectures (< 400K params):
- Candidate G1 (`CandidateG1CalibrationBundle`): Domain-specific post-hoc calibration
  (Temperature / Platt / Isotonic) and FPR-constrained operating thresholds applied to
  compatible frozen backbones using correct per-domain preprocessing (fixing the Phase 6.6.3
  D3 vs D2 CSE-18 preprocessing skew).
- Candidate G2 (`DomainAwareTemporalG2`): Domain-separated input affine adapters, semantic
  feature-group masked encoders, FiLM provenance modulation, strictly causal stepwise relative
  deviations, shared causal dilated TCN, and decoupled per-domain forecast vs current-threat heads.
- Candidate G3 (`UncertaintyAwareMultiDomainG3`): Extends G2 with strictly causal pre-onset
  monotonic cumulative hazard heads (30, 60, 120, 300s — active ONLY on wall-clock domains),
  learned epistemic/aleatoric uncertainty + MC-dropout spread, and registered train-only
  diagonal Mahalanobis OOD buffers for selective abstention.

GOVERNANCE:
- All artifacts live exclusively under `artifacts/world_model/candidates/candidate_g/`.
- Strictly RESEARCH_ONLY / SHADOW_ONLY; zero modification to `best_model.pt`, Candidate C/D/E/F,
  Guardian policies, or CyberHeal triggers.
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from ..network_state.state_schema import STATE_FEATURE_DIM
from .candidate_d import CausalDilatedTCNBlock
from .candidate_e import (
    _SemanticStateEncoder,
    compute_causal_stepwise_relative,
    compute_causal_trajectory_features,
    monotonic_cumulative_logits,
)
from .probability_calibration import (
    DomainSpecificCalibrator,
    IsotonicCalibrator,
    PlattCalibrator,
    TemperatureCalibrator,
    sigmoid_np,
)
from .time_conditioning import TimeHorizonConditioner

_PROTECTED_PATH_TOKENS = (
    "best_model.pt",
    "state_scaler.joblib",
    "phase2_3_temporal_residual_corrected",
    "cyberheal.db",
)


@dataclass
class CandidateGConfig:
    """Explicit serializable specification for Candidate G checkpoints."""

    variant: str  # G2_cic17 | G2_cse18 | G2_joint_domain_a | G2_ctu13 | G3_joint_domain_a | G3_cse18_transfer | G3_ctu13
    arch_class: str  # DomainAwareTemporalG2 | UncertaintyAwareMultiDomainG3
    state_dim: int = STATE_FEATURE_DIM
    num_domains: int = 2
    horizons: tuple[int, ...] = (1, 3, 5)
    hazard_horizons_sec: tuple[int, ...] = (30, 60, 120, 300)
    hidden_dim: int = 80
    dropout: float = 0.15
    use_domain_adapters: bool = True
    use_relative_branch: bool = True
    use_uncertainty_head: bool = True
    preprocessor_sha256: str | None = None
    domain_mode: str = "joint_domain_a"  # cic17 | cse18 | joint_domain_a | ctu13
    research_status: str = "RESEARCH_ONLY"
    can_auto_execute: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def assert_isolated_candidate_g_path(path: Path | str) -> Path:
    p = Path(path)
    low = str(p.resolve()).lower()
    for tok in _PROTECTED_PATH_TOKENS:
        if tok in low:
            raise ValueError(f"Refusing non-isolated Candidate G path '{tok}': {p}")
    return p


class DomainAwareTemporalG2(nn.Module):
    """Candidate G2: Domain-aware lightweight causal temporal model (Objectives A & B)."""

    def __init__(
        self,
        *,
        state_dim: int = STATE_FEATURE_DIM,
        num_domains: int = 2,
        horizons: tuple[int, ...] = (1, 3, 5),
        hidden_dim: int = 80,
        dropout: float = 0.15,
        use_domain_adapters: bool = True,
        use_relative_branch: bool = True,
    ) -> None:
        super().__init__()
        self.state_dim = int(state_dim)
        self.num_domains = max(1, int(num_domains))
        self.horizons = tuple(int(h) for h in horizons)
        self.hidden_dim = int(hidden_dim)
        self.dropout_rate = float(dropout)
        self.use_domain_adapters = bool(use_domain_adapters)
        self.use_relative_branch = bool(use_relative_branch)

        # Domain-specific input affine adapters (clamped scale in forward for stability)
        self.dom_scale = nn.Parameter(torch.ones(self.num_domains, self.state_dim))
        self.dom_shift = nn.Parameter(torch.zeros(self.num_domains, self.state_dim))

        # Shared semantic feature-group masked encoder (280-D 5 groups vs 65-D Domain B)
        self.abs_encoder = _SemanticStateEncoder(self.state_dim, self.hidden_dim)

        # Strictly causal relative-deviation branch (zero future steps)
        self.rel_step_proj = nn.Sequential(
            nn.Linear(self.state_dim * 2, self.hidden_dim),
            nn.LayerNorm(self.hidden_dim),
            nn.GELU(),
        )
        self.branch_gate = nn.Sequential(
            nn.Linear(self.hidden_dim * 2, self.hidden_dim),
            nn.Sigmoid(),
        )
        self.branch_fuse = nn.Sequential(
            nn.Linear(self.hidden_dim * 2, self.hidden_dim),
            nn.LayerNorm(self.hidden_dim),
            nn.GELU(),
        )

        # FiLM provenance/cadence modulation (collector_id, log_dt, obs_ratio, proto_cert)
        self.film_mod = nn.Sequential(
            nn.Linear(4, self.hidden_dim * 2),
            nn.Tanh(),
        )

        # Shared causal dilated TCN backbone (dilations 1, 2, 4 -> receptive field 29 >= T=8)
        self.tcn_blocks = nn.ModuleList([
            CausalDilatedTCNBlock(self.hidden_dim, kernel_size=3, dilation=d, dropout=dropout)
            for d in (1, 2, 4)
        ])

        # Decoupled per-domain forecast & aleatoric scale heads (Objective A)
        self.conditioner = TimeHorizonConditioner(max_horizon=16)
        self.horizon_fuse = nn.Sequential(
            nn.Linear(self.hidden_dim + self.conditioner.output_dim, self.hidden_dim),
            nn.LayerNorm(self.hidden_dim),
            nn.GELU(),
        )
        self.delta_mu_heads = nn.ModuleList([nn.Linear(self.hidden_dim, self.state_dim) for _ in range(self.num_domains)])
        self.log_sig_heads = nn.ModuleList([nn.Linear(self.hidden_dim, self.state_dim) for _ in range(self.num_domains)])

        # Dedicated Current-Threat Classification Head (Objective B)
        self.curr_rel_proj = nn.Sequential(
            nn.Linear(self.state_dim * 2, 48),
            nn.LayerNorm(48),
            nn.GELU(),
            nn.Dropout(min(0.4, dropout + 0.05)),
        )
        self.curr_attack_head = nn.Sequential(
            nn.Linear(self.hidden_dim + 48 + 16, 48),
            nn.LayerNorm(48),
            nn.GELU(),
            nn.Dropout(min(0.4, dropout + 0.05)),
            nn.Linear(48, 1),
        )

    def count_parameters(self) -> int:
        return sum(p.numel() for p in self.parameters() if p.requires_grad)

    def _resolve_domain_idx(self, prov: torch.Tensor) -> torch.Tensor:
        if self.num_domains <= 1:
            return torch.zeros((prov.shape[0],), device=prov.device, dtype=torch.long)
        # In Joint Domain A: collector_norm 0.333 (CIC-17) -> 0, 0.667 (CSE-18) -> 1
        return (prov[:, 0] > 0.5).long().clamp(0, self.num_domains - 1)

    def encode_causal_backbone(
        self,
        x_seq: torch.Tensor,
        m_seq: torch.Tensor,
        prov: torch.Tensor,
    ) -> dict[str, torch.Tensor]:
        dom_idx = self._resolve_domain_idx(prov)
        if self.use_domain_adapters:
            sc = torch.clamp(self.dom_scale[dom_idx], min=0.25, max=4.0).unsqueeze(1)
            sh = torch.clamp(self.dom_shift[dom_idx], min=-3.0, max=3.0).unsqueeze(1)
            x_in = x_seq * sc + sh
        else:
            x_in = x_seq

        h_abs, prov_emb = self.abs_encoder(x_in, m_seq, prov)
        if self.use_relative_branch:
            rel_step = compute_causal_stepwise_relative(x_seq) * m_seq
            h_rel = self.rel_step_proj(torch.cat([rel_step, m_seq], dim=-1))
            both = torch.cat([h_abs, h_rel], dim=-1)
            h_seq = self.branch_fuse(both) * self.branch_gate(both)
        else:
            h_seq = h_abs

        film = self.film_mod(prov)
        gamma = film[:, : self.hidden_dim].unsqueeze(1)
        beta = film[:, self.hidden_dim :].unsqueeze(1)
        h_seq = h_seq * (1.0 + 0.5 * gamma) + 0.5 * beta

        for blk in self.tcn_blocks:
            h_seq = blk(h_seq)

        z_t = h_seq[:, -1, :]
        traj = compute_causal_trajectory_features(x_seq)
        m_curr = m_seq[:, -1, :]
        rel_emb = self.curr_rel_proj(torch.cat([traj["rel_curr"] * m_curr, traj["vel"] * m_curr], dim=-1))
        return {
            "z_t": z_t,
            "prov_emb": prov_emb,
            "rel_emb": rel_emb,
            "s_curr": traj["s_curr"],
            "dom_idx": dom_idx,
            "traj": traj,
        }

    def decode_forecasts(
        self,
        *,
        z_t: torch.Tensor,
        s_curr: torch.Tensor,
        dom_idx: torch.Tensor,
        dt_base: torch.Tensor,
    ) -> tuple[torch.Tensor, torch.Tensor]:
        bsz = z_t.shape[0]
        device = z_t.device
        mu_list, sig_list = [], []
        for k in self.horizons:
            k_vec = torch.full((bsz,), int(k), device=device, dtype=torch.long)
            cond = self.conditioner(k_vec, dt_base * float(k))
            hk = self.horizon_fuse(torch.cat([z_t, cond], dim=-1))
            if self.num_domains == 1:
                dmu = self.delta_mu_heads[0](hk)
                lsig = self.log_sig_heads[0](hk)
            else:
                dmu_all = torch.stack([hd(hk) for hd in self.delta_mu_heads], dim=1)  # [B, M, D]
                lsig_all = torch.stack([hd(hk) for hd in self.log_sig_heads], dim=1)
                idx_exp = dom_idx.view(bsz, 1, 1).expand(bsz, 1, self.state_dim)
                dmu = torch.gather(dmu_all, 1, idx_exp).squeeze(1)
                lsig = torch.gather(lsig_all, 1, idx_exp).squeeze(1)
            mu_list.append(s_curr + dmu)
            sig_list.append(torch.clamp(lsig, min=-6.0, max=4.0))
        return torch.stack(mu_list, dim=1), torch.stack(sig_list, dim=1)

    def forward_multitask(
        self,
        x_seq: torch.Tensor,
        mask_seq: torch.Tensor | None = None,
        provenance: torch.Tensor | None = None,
        delta_t: torch.Tensor | None = None,
    ) -> dict[str, torch.Tensor]:
        if x_seq.ndim == 2:
            x_seq = x_seq.unsqueeze(1)
        bsz = x_seq.shape[0]
        device = x_seq.device
        m_seq = torch.ones_like(x_seq) if mask_seq is None else mask_seq
        prov = torch.zeros((bsz, 4), device=device, dtype=x_seq.dtype) if provenance is None else provenance
        dt_base = torch.zeros((bsz,), device=device, dtype=x_seq.dtype) if delta_t is None else delta_t.reshape(-1)

        enc = self.encode_causal_backbone(x_seq, m_seq, prov)
        mu_future, log_sigma = self.decode_forecasts(
            z_t=enc["z_t"], s_curr=enc["s_curr"], dom_idx=enc["dom_idx"], dt_base=dt_base
        )
        curr_logit = self.curr_attack_head(torch.cat([enc["z_t"], enc["rel_emb"], enc["prov_emb"]], dim=-1))
        return {
            "mu_future": mu_future,
            "log_sigma": log_sigma,
            "curr_attack_logit": curr_logit,
        }


class UncertaintyAwareMultiDomainG3(DomainAwareTemporalG2):
    """Candidate G3: Multi-domain uncertainty, OOD distance, and pre-onset causal hazard model."""

    def __init__(
        self,
        *,
        state_dim: int = STATE_FEATURE_DIM,
        num_domains: int = 2,
        horizons: tuple[int, ...] = (1, 3, 5),
        hazard_horizons_sec: tuple[int, ...] = (30, 60, 120, 300),
        hidden_dim: int = 80,
        dropout: float = 0.15,
        use_domain_adapters: bool = True,
        use_relative_branch: bool = True,
        use_uncertainty_head: bool = True,
    ) -> None:
        super().__init__(
            state_dim=state_dim,
            num_domains=num_domains,
            horizons=horizons,
            hidden_dim=hidden_dim,
            dropout=dropout,
            use_domain_adapters=use_domain_adapters,
            use_relative_branch=use_relative_branch,
        )
        self.hazard_horizons_sec = tuple(int(h) for h in hazard_horizons_sec)
        self.use_uncertainty_head = bool(use_uncertainty_head)

        # Pre-onset monotonic cumulative hazard head (Objective C — CSE-18 & CTU-13 only)
        self.hazard_head = nn.Sequential(
            nn.Linear(self.hidden_dim + 48 + 16, 48),
            nn.LayerNorm(48),
            nn.GELU(),
            nn.Dropout(min(0.45, dropout + 0.10)),
            nn.Linear(48, len(self.hazard_horizons_sec)),
        )
        # Predictive epistemic log-variance head on current-threat logit
        self.threat_logvar_head = nn.Sequential(
            nn.Linear(self.hidden_dim + 48 + 16, 32),
            nn.GELU(),
            nn.Linear(32, 1),
        )
        # Train-only diagonal OOD statistics buffers (fit exclusively on training partition)
        self.register_buffer("train_z_mean", torch.zeros(self.state_dim, dtype=torch.float32))
        self.register_buffer("train_z_inv_std", torch.ones(self.state_dim, dtype=torch.float32))
        self.register_buffer("ood_p95", torch.tensor([2.5], dtype=torch.float32))
        self.register_buffer("ood_p99", torch.tensor([4.0], dtype=torch.float32))
        self.register_buffer("ood_fitted", torch.tensor([0], dtype=torch.uint8))

    def set_train_ood_stats(self, mean: np.ndarray, inv_std: np.ndarray, p95: float, p99: float) -> None:
        dev = self.train_z_mean.device
        self.train_z_mean.copy_(torch.as_tensor(mean, dtype=torch.float32, device=dev))
        self.train_z_inv_std.copy_(torch.as_tensor(inv_std, dtype=torch.float32, device=dev))
        self.ood_p95.fill_(float(p95))
        self.ood_p99.fill_(float(p99))
        self.ood_fitted.fill_(1)

    def compute_ood_distance(self, x_curr: torch.Tensor, m_curr: torch.Tensor) -> torch.Tensor:
        if int(self.ood_fitted.item()) == 0:
            # Zero-baseline fallback if train stats weren't attached
            return torch.sqrt(torch.mean((x_curr ** 2) * torch.clamp(m_curr, min=0.0), dim=-1))
        diff = (x_curr - self.train_z_mean.unsqueeze(0)) * self.train_z_inv_std.unsqueeze(0)
        denom = torch.clamp(m_curr.sum(dim=-1), min=1.0)
        return torch.sqrt(torch.clamp((diff ** 2 * torch.clamp(m_curr, min=0.0)).sum(dim=-1) / denom, min=0.0))

    def forward_multitask(
        self,
        x_seq: torch.Tensor,
        mask_seq: torch.Tensor | None = None,
        provenance: torch.Tensor | None = None,
        delta_t: torch.Tensor | None = None,
    ) -> dict[str, torch.Tensor]:
        if x_seq.ndim == 2:
            x_seq = x_seq.unsqueeze(1)
        bsz = x_seq.shape[0]
        device = x_seq.device
        m_seq = torch.ones_like(x_seq) if mask_seq is None else mask_seq
        prov = torch.zeros((bsz, 4), device=device, dtype=x_seq.dtype) if provenance is None else provenance
        dt_base = torch.zeros((bsz,), device=device, dtype=x_seq.dtype) if delta_t is None else delta_t.reshape(-1)

        enc = self.encode_causal_backbone(x_seq, m_seq, prov)
        mu_future, log_sigma = self.decode_forecasts(
            z_t=enc["z_t"], s_curr=enc["s_curr"], dom_idx=enc["dom_idx"], dt_base=dt_base
        )
        joint_feat = torch.cat([enc["z_t"], enc["rel_emb"], enc["prov_emb"]], dim=-1)
        curr_logit = self.curr_attack_head(joint_feat)
        haz_multi = monotonic_cumulative_logits(self.hazard_head(joint_feat))
        threat_logvar = torch.clamp(self.threat_logvar_head(joint_feat), min=-5.0, max=3.0) if self.use_uncertainty_head else torch.zeros_like(curr_logit)
        ood_dist = self.compute_ood_distance(enc["s_curr"], m_seq[:, -1, :])

        return {
            "mu_future": mu_future,
            "log_sigma": log_sigma,
            "curr_attack_logit": curr_logit,
            "hazard_logits_multi": haz_multi,
            "hazard_logit": haz_multi[:, -1:],
            "threat_logvar": threat_logvar,
            "ood_distance": ood_dist,
        }

    @torch.no_grad()
    def predict_with_mc_uncertainty(
        self,
        x_seq: torch.Tensor,
        mask_seq: torch.Tensor | None = None,
        provenance: torch.Tensor | None = None,
        delta_t: torch.Tensor | None = None,
        *,
        mc_samples: int = 5,
    ) -> dict[str, np.ndarray]:
        """Deterministic eval mean plus bounded MC-dropout epistemic standard deviation."""
        was_training = self.training
        self.eval()
        det = self.forward_multitask(x_seq, mask_seq, provenance, delta_t)

        # Enable dropout layers temporarily while preserving LayerNorm in eval
        for m in self.modules():
            if isinstance(m, nn.Dropout):
                m.train()
        curr_samples = []
        for _ in range(max(2, int(mc_samples))):
            out_s = self.forward_multitask(x_seq, mask_seq, provenance, delta_t)
            curr_samples.append(torch.sigmoid(out_s["curr_attack_logit"]).squeeze(-1))
        self.train(was_training)

        stacked = torch.stack(curr_samples, dim=0)
        epistemic_std = stacked.std(dim=0, unbiased=False).detach().cpu().numpy()
        aleatoric_mean = torch.exp(det["log_sigma"][:, 0, :]).mean(dim=-1).detach().cpu().numpy()
        return {
            "mu_future": det["mu_future"].detach().cpu().numpy(),
            "log_sigma": det["log_sigma"].detach().cpu().numpy(),
            "curr_attack_logit": det["curr_attack_logit"].squeeze(-1).detach().cpu().numpy(),
            "hazard_logits_multi": det["hazard_logits_multi"].detach().cpu().numpy(),
            "epistemic_std": epistemic_std,
            "aleatoric_sigma_mean": aleatoric_mean,
            "ood_distance": det["ood_distance"].detach().cpu().numpy(),
        }


@dataclass
class DomainCalibrationEntry:
    domain: str
    model_id: str
    method_selected: str  # temperature | platt | isotonic
    temperature: float
    platt_a: float
    platt_b: float
    thr_fpr05: float
    thr_fpr10: float
    thr_val_f1: float
    cal_ece_before: float
    cal_ece_after: float
    cal_brier_before: float
    cal_brier_after: float
    cal_n: int


def save_candidate_g_checkpoint(
    path: Path | str,
    model: nn.Module,
    config: CandidateGConfig,
    *,
    optimizer_state: dict[str, Any] | None = None,
    epoch: int = 0,
    best_val_loss: float = float("inf"),
    history: list[dict[str, Any]] | None = None,
) -> Path:
    """Atomically save a Candidate G checkpoint strictly in an isolated path."""
    target = assert_isolated_candidate_g_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    payload = {
        "config": config.to_dict(),
        "model_state": model.state_dict(),
        "epoch": int(epoch),
        "best_val_loss": float(best_val_loss),
        "history": list(history or []),
        "research_status": config.research_status,
        "can_auto_execute": False,
    }
    if optimizer_state is not None:
        payload["optimizer_state"] = optimizer_state
    with open(tmp, "wb") as fh:
        torch.save(payload, fh)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, target)
    return target


def load_candidate_g_checkpoint(
    path: Path | str,
    *,
    device: str | torch.device = "cpu",
) -> tuple[nn.Module, CandidateGConfig, dict[str, Any]]:
    """Reconstruct exact Candidate G model + config from disk checkpoint."""
    ck = torch.load(Path(path), map_location=device, weights_only=False)
    cfg_raw = dict(ck["config"])
    cfg_raw["horizons"] = tuple(cfg_raw.get("horizons", (1, 3, 5)))
    cfg_raw["hazard_horizons_sec"] = tuple(cfg_raw.get("hazard_horizons_sec", (30, 60, 120, 300)))
    cfg = CandidateGConfig(**cfg_raw)
    if cfg.arch_class == "DomainAwareTemporalG2":
        model: nn.Module = DomainAwareTemporalG2(
            state_dim=cfg.state_dim,
            num_domains=cfg.num_domains,
            horizons=cfg.horizons,
            hidden_dim=cfg.hidden_dim,
            dropout=cfg.dropout,
            use_domain_adapters=cfg.use_domain_adapters,
            use_relative_branch=cfg.use_relative_branch,
        )
    elif cfg.arch_class == "UncertaintyAwareMultiDomainG3":
        model = UncertaintyAwareMultiDomainG3(
            state_dim=cfg.state_dim,
            num_domains=cfg.num_domains,
            horizons=cfg.horizons,
            hazard_horizons_sec=cfg.hazard_horizons_sec,
            hidden_dim=cfg.hidden_dim,
            dropout=cfg.dropout,
            use_domain_adapters=cfg.use_domain_adapters,
            use_relative_branch=cfg.use_relative_branch,
            use_uncertainty_head=cfg.use_uncertainty_head,
        )
    else:
        raise ValueError(f"Unsupported Candidate G arch_class: {cfg.arch_class}")
    model.load_state_dict(ck["model_state"])
    model.to(device).eval()
    return model, cfg, ck


def select_fpr_constrained_threshold(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    *,
    max_fpr: float = 0.05,
) -> dict[str, float]:
    """Select validation-only threshold maximizing recall/F1 under FPR <= max_fpr."""
    yt = (np.asarray(y_true, dtype=np.float64).reshape(-1) >= 0.5)
    yp = np.asarray(y_prob, dtype=np.float64).reshape(-1)
    n_neg = int(np.sum(~yt))
    n_pos = int(np.sum(yt))
    if n_neg == 0 or n_pos == 0:
        return {"threshold": 0.5, "recall": 0.0, "precision": 0.0, "fpr": 0.0, "f1": 0.0}

    grid = np.unique(np.concatenate([np.linspace(0.02, 0.98, 97), np.quantile(yp, np.linspace(0.05, 0.99, 50))]))
    best: dict[str, float] | None = None
    fallback: dict[str, float] | None = None
    for thr in grid:
        pred = yp >= thr
        tp = int(np.sum(pred & yt))
        fp = int(np.sum(pred & (~yt)))
        fpr = fp / n_neg
        rec = tp / n_pos
        prec = tp / max(1, tp + fp)
        f1 = (2.0 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        row = {"threshold": round(float(thr), 4), "recall": round(rec, 6), "precision": round(prec, 6), "fpr": round(fpr, 6), "f1": round(f1, 6)}
        if fallback is None or (fpr < fallback["fpr"]) or (fpr == fallback["fpr"] and rec > fallback["recall"]):
            fallback = row
        if fpr <= max_fpr:
            if best is None or (rec > best["recall"]) or (rec == best["recall"] and f1 > best["f1"]):
                best = row
    return best if best is not None else fallback  # type: ignore[return-value]


def fit_domain_calibrators(
    calib_logits: np.ndarray,
    calib_y: np.ndarray,
) -> dict[str, Any]:
    """Fit Temperature, Platt, and Isotonic calibrators strictly on an isolated calibration split."""
    z = np.asarray(calib_logits, dtype=np.float64).reshape(-1)
    y = (np.asarray(calib_y, dtype=np.float64).reshape(-1) >= 0.5).astype(np.float64)

    temp = TemperatureCalibrator().fit(z, y, from_logits=True)
    platt = PlattCalibrator().fit(z, y, from_logits=True)
    iso = IsotonicCalibrator().fit(sigmoid_np(z), y, from_logits=False)
    return {
        "temperature": temp,
        "platt": platt,
        "isotonic": iso,
        "thr_uncal_f1": select_fpr_constrained_threshold(y, sigmoid_np(z), max_fpr=1.0),
        "thr_platt_fpr05": select_fpr_constrained_threshold(y, platt.predict_proba(z, from_logits=True), max_fpr=0.05),
        "thr_platt_fpr10": select_fpr_constrained_threshold(y, platt.predict_proba(z, from_logits=True), max_fpr=0.10),
        "thr_temp_fpr05": select_fpr_constrained_threshold(y, temp.predict_proba(z, from_logits=True), max_fpr=0.05),
        "thr_iso_fpr05": select_fpr_constrained_threshold(y, iso.predict_proba(sigmoid_np(z), from_logits=False), max_fpr=0.05),
    }


def selective_risk_coverage_curve(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    uncertainty_score: np.ndarray,
    *,
    threshold: float = 0.5,
    coverages: tuple[float, ...] = (1.0, 0.90, 0.80, 0.70, 0.60, 0.50),
) -> list[dict[str, Any]]:
    """Evaluate selective classification error & AUC across abstention coverage levels."""
    from sklearn.metrics import roc_auc_score

    yt = (np.asarray(y_true, dtype=np.int32).reshape(-1) >= 1).astype(np.int32)
    yp = np.asarray(y_prob, dtype=np.float64).reshape(-1)
    unc = np.asarray(uncertainty_score, dtype=np.float64).reshape(-1)
    order = np.argsort(unc)  # Lowest uncertainty / OOD distance kept first
    n = len(yt)
    rows: list[dict[str, Any]] = []
    for cov in coverages:
        k = max(2, min(n, int(round(n * cov))))
        keep = order[:k]
        yk, pk = yt[keep], yp[keep]
        pred = (pk >= threshold).astype(np.int32)
        err = float(np.mean(pred != yk))
        fp = int(np.sum((pred == 1) & (yk == 0)))
        tn = int(np.sum((pred == 0) & (yk == 0)))
        tp = int(np.sum((pred == 1) & (yk == 1)))
        fn = int(np.sum((pred == 0) & (yk == 1)))
        auc = float(roc_auc_score(yk, pk)) if len(np.unique(yk)) >= 2 else None
        rows.append({
            "target_coverage": cov,
            "actual_coverage": round(k / max(1, n), 4),
            "n_kept": k,
            "selective_error": round(err, 6),
            "selective_fpr": round(fp / max(1, fp + tn), 6),
            "selective_recall": round(tp / max(1, tp + fn), 6),
            "selective_roc_auc": round(auc, 6) if auc is not None else None,
        })
    return rows
