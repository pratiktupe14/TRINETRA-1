"""TRINETRA Phase 6.3 Candidate E — Predictive Security Intelligence Architectures.

Implements three isolated, strictly causal research models (< 500K params per model)
improving upon Candidate D:
- Candidate E1 (`ForecastHazardFusionTCN`): Multi-scale forecasting fused with predicted
  future state-change patterns, causal velocity/acceleration/relative-z trajectories, and
  predicted uncertainty (ZERO realized future residuals used as inputs).
- Candidate E2 (`DomainAwarePredictiveWorldModel`): Negative-transfer guarded Joint Domain A
  architecture featuring domain-specific affine input adapters, FiLM cadence conditioning,
  and separated CIC-IDS2017 (10-flow) vs CSE-CIC-IDS2018 (30s-bin) output residual heads.
- Candidate E3 (`EventAwareHazardTCN`): Dual-branch (absolute + strictly causal within-context
  relative deviation) architecture with cumulative monotonic multi-horizon pre-onset hazard
  outputs for H=(30, 60, 120, 300)s, invariant to scenario-level baseline offsets.

Governance:
- Strictly research-isolated under `artifacts/world_model/candidates/candidate_e/`.
- Never modifies production `best_model.pt`, Candidate C, Candidate D, or CyberHeal thresholds.
"""

from __future__ import annotations

from typing import Any

import torch
import torch.nn as nn
import torch.nn.functional as F

from ..network_state.state_schema import STATE_FEATURE_DIM
from .candidate_d import CausalDilatedTCNBlock, MaskedGroupProjector
from .loss import (
    SLICE_CONTINUOUS,
    SLICE_ENDPOINTS,
    SLICE_FLAGS,
    SLICE_MACRO,
    SLICE_SHAPE,
)
from .time_conditioning import TimeHorizonConditioner


def compute_causal_trajectory_features(x_seq: torch.Tensor) -> dict[str, torch.Tensor]:
    """Extract strictly causal trajectory features from observation window [B, T, D]."""
    bsz, t_len, dim = x_seq.shape
    s_curr = x_seq[:, -1, :]
    s_prev1 = x_seq[:, -2, :] if t_len >= 2 else s_curr
    s_prev2 = x_seq[:, -3, :] if t_len >= 3 else s_prev1
    vel = s_curr - s_prev1
    accel = (s_curr - s_prev1) - (s_prev1 - s_prev2)

    if t_len >= 2:
        hist = x_seq[:, :-1, :]
        h_mean = hist.mean(dim=1)
        h_std = hist.std(dim=1, unbiased=False) + 0.15
    else:
        h_mean = s_curr
        h_std = torch.ones_like(s_curr) * 0.15
    rel_curr = torch.clamp((s_curr - h_mean) / h_std, min=-10.0, max=10.0)
    win_std = x_seq.std(dim=1, unbiased=False)
    return {
        "s_curr": s_curr,
        "vel": vel,
        "accel": accel,
        "rel_curr": rel_curr,
        "win_std": win_std,
    }


def compute_causal_stepwise_relative(x_seq: torch.Tensor) -> torch.Tensor:
    """Compute strictly causal within-window relative deviations [B, T, D] at every step t."""
    bsz, t_len, dim = x_seq.shape
    out = torch.zeros_like(x_seq)
    for t in range(1, t_len):
        hist = x_seq[:, :t, :]
        mu_t = hist.mean(dim=1)
        sd_t = hist.std(dim=1, unbiased=False) + 0.20
        out[:, t, :] = torch.clamp((x_seq[:, t, :] - mu_t) / sd_t, min=-8.0, max=8.0)
    return out


def monotonic_cumulative_logits(raw_logits: torch.Tensor) -> torch.Tensor:
    """Enforce l_0 <= l_1 <= ... <= l_{M-1} so P(onset <= H_m) is non-decreasing with H_m."""
    if raw_logits.shape[-1] <= 1:
        return raw_logits
    cols = [raw_logits[:, 0]]
    for j in range(1, raw_logits.shape[-1]):
        cols.append(cols[-1] + F.softplus(raw_logits[:, j]))
    return torch.stack(cols, dim=-1)


class _SemanticStateEncoder(nn.Module):
    """Domain-separated masked state encoder (280-D semantic groups vs 65-D Domain B)."""

    def __init__(self, state_dim: int, hidden_dim: int) -> None:
        super().__init__()
        self.state_dim = int(state_dim)
        self.is_cic_280d = self.state_dim == STATE_FEATURE_DIM
        if self.is_cic_280d:
            self.enc_cont = MaskedGroupProjector(150, 48)
            self.enc_flags = MaskedGroupProjector(48, 32)
            self.enc_shape = MaskedGroupProjector(66, 48)
            self.enc_endpoints = MaskedGroupProjector(6, 16)
            self.enc_macro = MaskedGroupProjector(10, 16)
            proj_total_dim = 160
        else:
            self.enc_domain = MaskedGroupProjector(self.state_dim, 160)
            proj_total_dim = 160

        self.prov_proj = nn.Sequential(
            nn.Linear(4, 16),
            nn.LayerNorm(16),
            nn.GELU(),
        )
        fusion_in = proj_total_dim + 16
        self.fusion = nn.Sequential(
            nn.Linear(fusion_in, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.GELU(),
        )
        self.group_gate = nn.Sequential(
            nn.Linear(fusion_in, hidden_dim),
            nn.Sigmoid(),
        )

    def forward(
        self,
        x_seq: torch.Tensor,
        m_seq: torch.Tensor,
        prov: torch.Tensor,
    ) -> tuple[torch.Tensor, torch.Tensor]:
        bsz, t_len, _ = x_seq.shape
        if self.is_cic_280d:
            h = torch.cat([
                self.enc_cont(x_seq[:, :, SLICE_CONTINUOUS], m_seq[:, :, SLICE_CONTINUOUS]),
                self.enc_flags(x_seq[:, :, SLICE_FLAGS], m_seq[:, :, SLICE_FLAGS]),
                self.enc_shape(x_seq[:, :, SLICE_SHAPE], m_seq[:, :, SLICE_SHAPE]),
                self.enc_endpoints(x_seq[:, :, SLICE_ENDPOINTS], m_seq[:, :, SLICE_ENDPOINTS]),
                self.enc_macro(x_seq[:, :, SLICE_MACRO], m_seq[:, :, SLICE_MACRO]),
            ], dim=-1)
        else:
            h = self.enc_domain(x_seq, m_seq)

        prov_emb = self.prov_proj(prov)
        p_exp = prov_emb.unsqueeze(1).expand(bsz, t_len, -1)
        comb = torch.cat([h, p_exp], dim=-1)
        return self.fusion(comb) * self.group_gate(comb), prov_emb


class ForecastHazardFusionTCN(nn.Module):
    """Candidate E1: Forecast + Causal Trajectory + Predicted-Uncertainty Hazard Fusion."""

    def __init__(
        self,
        *,
        state_dim: int = STATE_FEATURE_DIM,
        horizons: tuple[int, ...] = (1, 3, 5),
        hazard_horizons_sec: tuple[int, ...] = (30, 60, 120, 300),
        hidden_dim: int = 96,
        dropout: float = 0.10,
    ) -> None:
        super().__init__()
        self.state_dim = int(state_dim)
        self.horizons = tuple(int(h) for h in horizons)
        self.hazard_horizons_sec = tuple(int(h) for h in hazard_horizons_sec)
        self.hidden_dim = int(hidden_dim)

        self.encoder = _SemanticStateEncoder(self.state_dim, self.hidden_dim)
        self.tcn_blocks = nn.ModuleList([
            CausalDilatedTCNBlock(self.hidden_dim, kernel_size=3, dilation=d, dropout=dropout)
            for d in (1, 2, 4)
        ])
        self.conditioner = TimeHorizonConditioner(max_horizon=16)
        self.horizon_fuse = nn.Sequential(
            nn.Linear(self.hidden_dim + self.conditioner.output_dim, self.hidden_dim),
            nn.LayerNorm(self.hidden_dim),
            nn.GELU(),
        )
        self.delta_mu_head = nn.Linear(self.hidden_dim, self.state_dim)
        self.log_sigma_head = nn.Linear(self.hidden_dim, self.state_dim)

        # Causal summary fusion: encoder(rel_curr, vel, pred_delta_mu_k1, pred_sigma_k1) -> 48-D
        self.traj_proj = nn.Sequential(
            nn.Linear(self.state_dim * 4, 64),
            nn.LayerNorm(64),
            nn.GELU(),
            nn.Dropout(dropout),
        )
        # Scalar risk summary stats (6-D: drift_k1, mean_sig, max_rel_z, vel_norm, accel_norm, obs_ratio)
        self.fusion_hazard = nn.Sequential(
            nn.Linear(self.hidden_dim + 16 + 64 + 6, 64),
            nn.LayerNorm(64),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(64, len(self.hazard_horizons_sec)),
        )
        self.curr_attack_head = nn.Sequential(
            nn.Linear(self.hidden_dim + 64, 32),
            nn.GELU(),
            nn.Linear(32, 1),
        )

    def count_parameters(self) -> int:
        return sum(p.numel() for p in self.parameters() if p.requires_grad)

    def forward_multitask(
        self,
        x_seq: torch.Tensor,
        mask_seq: torch.Tensor | None = None,
        provenance: torch.Tensor | None = None,
        delta_t: torch.Tensor | None = None,
    ) -> dict[str, torch.Tensor]:
        if x_seq.ndim == 2:
            x_seq = x_seq.unsqueeze(1)
        bsz, _, _ = x_seq.shape
        device = x_seq.device
        m_seq = torch.ones_like(x_seq) if mask_seq is None else mask_seq
        prov = torch.zeros((bsz, 4), device=device, dtype=x_seq.dtype) if provenance is None else provenance
        dt_base = torch.zeros((bsz,), device=device, dtype=x_seq.dtype) if delta_t is None else delta_t.reshape(-1)

        h_seq, prov_emb = self.encoder(x_seq, m_seq, prov)
        for blk in self.tcn_blocks:
            h_seq = blk(h_seq)
        z_t = h_seq[:, -1, :]

        traj = compute_causal_trajectory_features(x_seq)
        s_curr = traj["s_curr"]

        mu_list, sig_list, delta_list = [], [], []
        for k in self.horizons:
            k_vec = torch.full((bsz,), int(k), device=device, dtype=torch.long)
            cond = self.conditioner(k_vec, dt_base * float(k))
            hk = self.horizon_fuse(torch.cat([z_t, cond], dim=-1))
            dmu = self.delta_mu_head(hk)
            lsig = torch.clamp(self.log_sigma_head(hk), min=-6.0, max=4.0)
            delta_list.append(dmu)
            mu_list.append(s_curr + dmu)
            sig_list.append(lsig)

        mu_future = torch.stack(mu_list, dim=1)
        log_sigma = torch.stack(sig_list, dim=1)

        # Predicted trajectory + uncertainty signals available strictly at time `t`
        dmu_k1 = delta_list[0]
        sig_k1 = torch.exp(log_sigma[:, 0, :])
        m_curr = m_seq[:, -1, :]
        traj_vec = torch.cat([
            traj["rel_curr"] * m_curr,
            traj["vel"] * m_curr,
            dmu_k1 * m_curr,
            torch.log1p(sig_k1) * m_curr,
        ], dim=-1)
        traj_emb = self.traj_proj(traj_vec)

        den = m_curr.sum(dim=1, keepdim=True).clamp(min=1.0)
        stat_vec = torch.cat([
            (torch.abs(dmu_k1) * m_curr).sum(dim=1, keepdim=True) / den,
            (sig_k1 * m_curr).sum(dim=1, keepdim=True) / den,
            (torch.abs(traj["rel_curr"]) * m_curr).sum(dim=1, keepdim=True) / den,
            (torch.abs(traj["vel"]) * m_curr).sum(dim=1, keepdim=True) / den,
            (torch.abs(traj["accel"]) * m_curr).sum(dim=1, keepdim=True) / den,
            m_curr.mean(dim=1, keepdim=True),
        ], dim=-1)

        raw_haz = self.fusion_hazard(torch.cat([z_t, prov_emb, traj_emb, stat_vec], dim=-1))
        haz_multi = monotonic_cumulative_logits(raw_haz)
        curr_logit = self.curr_attack_head(torch.cat([z_t, traj_emb], dim=-1))

        return {
            "mu_future": mu_future,
            "log_sigma": log_sigma,
            "hazard_logits_multi": haz_multi,        # [B, 4] for H=(30,60,120,300)s
            "hazard_logit": haz_multi[:, -1:],       # [B, 1] H=300s scalar compatibility
            "curr_attack_logit": curr_logit,         # [B, 1] current-window attack head
        }


class DomainAwarePredictiveWorldModel(nn.Module):
    """Candidate E2: Negative-Transfer Guarded Joint Domain A (CIC-17 + CSE-18)."""

    def __init__(
        self,
        *,
        state_dim: int = STATE_FEATURE_DIM,
        horizons: tuple[int, ...] = (1, 3, 5),
        hazard_horizons_sec: tuple[int, ...] = (30, 60, 120, 300),
        hidden_dim: int = 96,
        dropout: float = 0.15,
    ) -> None:
        super().__init__()
        self.state_dim = int(state_dim)
        self.horizons = tuple(int(h) for h in horizons)
        self.hazard_horizons_sec = tuple(int(h) for h in hazard_horizons_sec)
        self.hidden_dim = int(hidden_dim)

        # Per-domain learnable diagonal affine adapters (0=CIC17 10-flow, 1=CSE18 30s-bin)
        self.dom_scale = nn.Parameter(torch.ones(2, self.state_dim))
        self.dom_shift = nn.Parameter(torch.zeros(2, self.state_dim))

        self.encoder = _SemanticStateEncoder(self.state_dim, self.hidden_dim)
        self.film_mod = nn.Sequential(
            nn.Linear(4, self.hidden_dim * 2),
            nn.Tanh(),
        )
        self.tcn_blocks = nn.ModuleList([
            CausalDilatedTCNBlock(self.hidden_dim, kernel_size=3, dilation=d, dropout=dropout)
            for d in (1, 2, 4)
        ])
        self.conditioner = TimeHorizonConditioner(max_horizon=16)
        self.horizon_fuse = nn.Sequential(
            nn.Linear(self.hidden_dim + self.conditioner.output_dim, self.hidden_dim),
            nn.LayerNorm(self.hidden_dim),
            nn.GELU(),
        )

        # Separated Domain Output Heads preventing 10-flow cadence from overwriting 30s-bin dynamics
        self.delta_mu_cic17 = nn.Linear(self.hidden_dim, self.state_dim)
        self.log_sig_cic17 = nn.Linear(self.hidden_dim, self.state_dim)
        self.delta_mu_cse18 = nn.Linear(self.hidden_dim, self.state_dim)
        self.log_sig_cse18 = nn.Linear(self.hidden_dim, self.state_dim)

        self.rel_proj = nn.Sequential(
            nn.Linear(self.state_dim * 2, 48),
            nn.LayerNorm(48),
            nn.GELU(),
            nn.Dropout(dropout + 0.10),
        )
        self.hazard_head = nn.Sequential(
            nn.Linear(self.hidden_dim + 48, 48),
            nn.LayerNorm(48),
            nn.GELU(),
            nn.Dropout(dropout + 0.10),
            nn.Linear(48, len(self.hazard_horizons_sec)),
        )
        self.curr_attack_head = nn.Linear(self.hidden_dim + 48, 1)

    def count_parameters(self) -> int:
        return sum(p.numel() for p in self.parameters() if p.requires_grad)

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

        # Collector_norm >= 0.5 corresponds to CSE-18 (collector=2/3=0.667 vs CIC-17 collector=1/3=0.333)
        is_cse18 = (prov[:, 0] > 0.5).to(dtype=x_seq.dtype)
        dom_idx = is_cse18.long()  # [B] in {0, 1}

        sc = self.dom_scale[dom_idx].unsqueeze(1)
        sh = self.dom_shift[dom_idx].unsqueeze(1)
        x_adapted = x_seq * sc + sh

        h_seq, _ = self.encoder(x_adapted, m_seq, prov)
        film = self.film_mod(prov)
        gamma, beta = film[:, : self.hidden_dim].unsqueeze(1), film[:, self.hidden_dim :].unsqueeze(1)
        h_seq = h_seq * (1.0 + 0.5 * gamma) + 0.5 * beta

        for blk in self.tcn_blocks:
            h_seq = blk(h_seq)
        z_t = h_seq[:, -1, :]

        traj = compute_causal_trajectory_features(x_seq)
        s_curr = traj["s_curr"]
        w_cse = is_cse18.view(bsz, 1)
        w_cic = 1.0 - w_cse

        mu_list, sig_list = [], []
        for k in self.horizons:
            k_vec = torch.full((bsz,), int(k), device=device, dtype=torch.long)
            cond = self.conditioner(k_vec, dt_base * float(k))
            hk = self.horizon_fuse(torch.cat([z_t, cond], dim=-1))
            dmu = w_cic * self.delta_mu_cic17(hk) + w_cse * self.delta_mu_cse18(hk)
            lsig = w_cic * self.log_sig_cic17(hk) + w_cse * self.log_sig_cse18(hk)
            mu_list.append(s_curr + dmu)
            sig_list.append(torch.clamp(lsig, min=-6.0, max=4.0))

        mu_future = torch.stack(mu_list, dim=1)
        log_sigma = torch.stack(sig_list, dim=1)

        m_curr = m_seq[:, -1, :]
        rel_emb = self.rel_proj(torch.cat([traj["rel_curr"] * m_curr, traj["vel"] * m_curr], dim=-1))
        comb = torch.cat([z_t, rel_emb], dim=-1)
        haz_multi = monotonic_cumulative_logits(self.hazard_head(comb))
        curr_logit = self.curr_attack_head(comb)

        return {
            "mu_future": mu_future,
            "log_sigma": log_sigma,
            "hazard_logits_multi": haz_multi,
            "hazard_logit": haz_multi[:, -1:],
            "curr_attack_logit": curr_logit,
        }


class EventAwareHazardTCN(nn.Module):
    """Candidate E3: Dual-Branch (Absolute + Causal Relative Deviation) Pre-Onset Specialist."""

    def __init__(
        self,
        *,
        state_dim: int = STATE_FEATURE_DIM,
        horizons: tuple[int, ...] = (1, 3, 5),
        hazard_horizons_sec: tuple[int, ...] = (30, 60, 120, 300),
        hidden_dim: int = 80,
        dropout: float = 0.20,
    ) -> None:
        super().__init__()
        self.state_dim = int(state_dim)
        self.horizons = tuple(int(h) for h in horizons)
        self.hazard_horizons_sec = tuple(int(h) for h in hazard_horizons_sec)
        self.hidden_dim = int(hidden_dim)

        self.abs_encoder = _SemanticStateEncoder(self.state_dim, self.hidden_dim)
        self.rel_step_proj = nn.Sequential(
            nn.Linear(self.state_dim * 2, self.hidden_dim),
            nn.LayerNorm(self.hidden_dim),
            nn.GELU(),
        )
        self.branch_fuse = nn.Sequential(
            nn.Linear(self.hidden_dim * 2, self.hidden_dim),
            nn.LayerNorm(self.hidden_dim),
            nn.GELU(),
        )
        self.tcn_blocks = nn.ModuleList([
            CausalDilatedTCNBlock(self.hidden_dim, kernel_size=3, dilation=d, dropout=dropout)
            for d in (1, 2, 4)
        ])
        self.conditioner = TimeHorizonConditioner(max_horizon=16)
        self.horizon_fuse = nn.Sequential(
            nn.Linear(self.hidden_dim + self.conditioner.output_dim, self.hidden_dim),
            nn.LayerNorm(self.hidden_dim),
            nn.GELU(),
        )
        self.delta_mu_head = nn.Linear(self.hidden_dim, self.state_dim)
        self.log_sigma_head = nn.Linear(self.hidden_dim, self.state_dim)

        # Attention pooling across context steps over causal hidden states
        self.attn_score = nn.Linear(self.hidden_dim, 1)
        self.haz_traj_proj = nn.Sequential(
            nn.Linear(self.state_dim * 3, 48),
            nn.LayerNorm(48),
            nn.GELU(),
            nn.Dropout(dropout),
        )
        self.hazard_head = nn.Sequential(
            nn.Linear(self.hidden_dim * 2 + 48, 48),
            nn.LayerNorm(48),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(48, len(self.hazard_horizons_sec)),
        )
        self.curr_attack_head = nn.Linear(self.hidden_dim * 2 + 48, 1)

    def count_parameters(self) -> int:
        return sum(p.numel() for p in self.parameters() if p.requires_grad)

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

        h_abs, _ = self.abs_encoder(x_seq, m_seq, prov)
        x_rel_seq = compute_causal_stepwise_relative(x_seq)
        h_rel = self.rel_step_proj(torch.cat([x_rel_seq * m_seq, m_seq], dim=-1))
        h_seq = self.branch_fuse(torch.cat([h_abs, h_rel], dim=-1))

        for blk in self.tcn_blocks:
            h_seq = blk(h_seq)
        z_t = h_seq[:, -1, :]

        # Strictly causal attention over past context T steps
        attn_w = torch.softmax(self.attn_score(h_seq), dim=1)  # [B, T, 1]
        z_pool = (h_seq * attn_w).sum(dim=1)

        traj = compute_causal_trajectory_features(x_seq)
        s_curr = traj["s_curr"]
        mu_list, sig_list = [], []
        for k in self.horizons:
            k_vec = torch.full((bsz,), int(k), device=device, dtype=torch.long)
            cond = self.conditioner(k_vec, dt_base * float(k))
            hk = self.horizon_fuse(torch.cat([z_t, cond], dim=-1))
            mu_list.append(s_curr + self.delta_mu_head(hk))
            sig_list.append(torch.clamp(self.log_sigma_head(hk), min=-6.0, max=4.0))

        mu_future = torch.stack(mu_list, dim=1)
        log_sigma = torch.stack(sig_list, dim=1)

        m_curr = m_seq[:, -1, :]
        htraj = self.haz_traj_proj(torch.cat([
            traj["rel_curr"] * m_curr,
            traj["vel"] * m_curr,
            traj["win_std"] * m_curr,
        ], dim=-1))
        h_feat = torch.cat([z_t, z_pool, htraj], dim=-1)
        haz_multi = monotonic_cumulative_logits(self.hazard_head(h_feat))
        curr_logit = self.curr_attack_head(h_feat)

        return {
            "mu_future": mu_future,
            "log_sigma": log_sigma,
            "hazard_logits_multi": haz_multi,
            "hazard_logit": haz_multi[:, -1:],
            "curr_attack_logit": curr_logit,
        }


def focal_binary_cross_entropy_with_logits(
    logits: torch.Tensor,
    targets: torch.Tensor,
    alpha: float = 0.75,
    gamma: float = 2.0,
) -> torch.Tensor:
    """Element-wise focal BCE loss with logits for severe class imbalance."""
    bce = F.binary_cross_entropy_with_logits(logits, targets, reduction="none")
    prob = torch.sigmoid(logits)
    p_t = prob * targets + (1.0 - prob) * (1.0 - targets)
    alpha_t = alpha * targets + (1.0 - alpha) * (1.0 - targets)
    modulating = torch.pow((1.0 - p_t).clamp(min=1e-6), gamma)
    return alpha_t * modulating * bce
