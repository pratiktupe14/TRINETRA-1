"""TRINETRA Phase 6.1.2 Candidate D — MultiScaleGroupGatedTCN Architecture.

Isolated research architecture (< 500,000 parameter budget per domain) combining:
1. Domain-specific group-gated / adapter encoders with explicit missing-feature masks
   (280-D CICFlowMeter 5 semantic groups vs 65-D/31-D Native Argus NetFlow).
2. Collector/cadence provenance conditioning (4-D provenance + TimeHorizonConditioner).
3. Strictly causal multi-scale dilated 1D Temporal Convolutional Network (d=1, 2, 4).
4. Three separated prediction heads:
   - Multi-horizon future-state mean S_hat_{t+k} = S_t + delta_mu (K=3 horizons)
   - Uncertainty estimation log_sigma_{t+k} (heteroscedastic NLL / conformal scale)
   - Pre-onset attack-event hazard logit P(onset in H | S_{<=t})

Safety Governance:
- Strictly research-isolated; NEVER alters production best_model.pt or Candidate C.
- NEVER emits directives to CyberHeal ExecutorAgent.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import torch
import torch.nn as nn

from ..network_state.state_schema import STATE_FEATURE_DIM
from .loss import (
    SLICE_CONTINUOUS,
    SLICE_ENDPOINTS,
    SLICE_FLAGS,
    SLICE_MACRO,
    SLICE_SHAPE,
)
from .time_conditioning import TimeHorizonConditioner


@dataclass(frozen=True, slots=True)
class CandidateDTensorContract:
    """Explicit shape and type contract for MultiScaleGroupGatedTCN."""

    domain: str
    state_dim: int
    context_len: int = 8
    horizons: tuple[int, ...] = (1, 3, 5)
    provenance_dim: int = 4
    input_shapes: dict[str, str] | None = None
    output_shapes: dict[str, str] | None = None

    def as_dict(self) -> dict[str, Any]:
        k_len = len(self.horizons)
        return {
            "domain": self.domain,
            "state_dim": self.state_dim,
            "context_len": self.context_len,
            "horizons": list(self.horizons),
            "provenance_dim": self.provenance_dim,
            "inputs": {
                "x_seq": f"[B, {self.context_len}, {self.state_dim}] (float32, symlog + train-scaler)",
                "mask_seq": f"[B, {self.context_len}, {self.state_dim}] (float32, 1.0=observed, 0.0=missing/inferred)",
                "provenance": f"[B, {self.provenance_dim}] (float32: collector_norm, log_dt, obs_ratio, proto_cert)",
                "delta_t": "[B] (float32 seconds between context steps or cadence)",
            },
            "outputs": {
                "mu_future": f"[B, {k_len}, {self.state_dim}] (float32 predicted states for k={list(self.horizons)})",
                "log_sigma": f"[B, {k_len}, {self.state_dim}] (float32 uncertainty scale in [-6.0, 4.0])",
                "hazard_logit": "[B, 1] (float32 pre-onset logit; masked during loss when timestamp unavailable)",
            },
        }


class MaskedGroupProjector(nn.Module):
    """Projects concatenated [group_values, group_mask] cleanly into a semantic subspace."""

    def __init__(self, group_dim: int, out_dim: int) -> None:
        super().__init__()
        self.proj = nn.Sequential(
            nn.Linear(group_dim * 2, out_dim),
            nn.LayerNorm(out_dim),
            nn.GELU(),
        )

    def forward(self, vals: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
        return self.proj(torch.cat([vals, mask], dim=-1))


class CausalDilatedTCNBlock(nn.Module):
    """Strictly causal dilated 1D convolution block using explicit left-only padding."""

    def __init__(self, channels: int, kernel_size: int = 3, dilation: int = 1, dropout: float = 0.05) -> None:
        super().__init__()
        self.pad = (kernel_size - 1) * dilation
        self.conv1 = nn.Conv1d(channels, channels, kernel_size, padding=0, dilation=dilation)
        self.act1 = nn.GELU()
        self.drop1 = nn.Dropout(dropout)
        self.conv2 = nn.Conv1d(channels, channels, kernel_size, padding=0, dilation=dilation)
        self.act2 = nn.GELU()
        self.norm = nn.LayerNorm(channels)

    def forward(self, x_btc: torch.Tensor) -> torch.Tensor:
        # Input/output layout: [B, T, C]; Conv1d operates on [B, C, T]
        h = x_btc.transpose(1, 2)
        if self.pad > 0:
            h = nn.functional.pad(h, (self.pad, 0))
        h = self.drop1(self.act1(self.conv1(h)))
        if self.pad > 0:
            h = nn.functional.pad(h, (self.pad, 0))
        h = self.act2(self.conv2(h))
        out = x_btc + h.transpose(1, 2)
        return self.norm(out)


class MultiScaleGroupGatedTCN(nn.Module):
    """Candidate D: Masked Multi-Scale Group-Gated Causal TCN with Uncertainty & Hazard Heads."""

    def __init__(
        self,
        *,
        state_dim: int = STATE_FEATURE_DIM,
        horizons: tuple[int, ...] = (1, 3, 5),
        hidden_dim: int = 96,
        dropout: float = 0.05,
        provenance_dim: int = 4,
        max_horizon: int = 16,
    ) -> None:
        super().__init__()
        self.state_dim = int(state_dim)
        self.horizons = tuple(int(h) for h in horizons)
        self.num_horizons = len(self.horizons)
        self.hidden_dim = int(hidden_dim)
        self.provenance_dim = int(provenance_dim)

        self.conditioner = TimeHorizonConditioner(max_horizon=max_horizon)
        cond_dim = self.conditioner.output_dim  # 32

        self.prov_proj = nn.Sequential(
            nn.Linear(self.provenance_dim, 16),
            nn.LayerNorm(16),
            nn.GELU(),
        )

        # Domain-specific feature encoder (never cross-contaminating 280-D and 65-D/31-D)
        self.is_cic_280d = self.state_dim == STATE_FEATURE_DIM
        if self.is_cic_280d:
            self.enc_cont = MaskedGroupProjector(150, 48)
            self.enc_flags = MaskedGroupProjector(48, 32)
            self.enc_shape = MaskedGroupProjector(66, 48)
            self.enc_endpoints = MaskedGroupProjector(6, 16)
            self.enc_macro = MaskedGroupProjector(10, 16)
            proj_total_dim = 48 + 32 + 48 + 16 + 16  # 160
        else:
            self.enc_domain = MaskedGroupProjector(self.state_dim, 160)
            proj_total_dim = 160

        fusion_in = proj_total_dim + 16
        self.fusion = nn.Sequential(
            nn.Linear(fusion_in, self.hidden_dim),
            nn.LayerNorm(self.hidden_dim),
            nn.GELU(),
        )
        self.group_gate = nn.Sequential(
            nn.Linear(fusion_in, self.hidden_dim),
            nn.Sigmoid(),
        )

        # Multi-scale dilated causal convolutions (receptive field = 1 + 2*(1+2+4)*2 = 29 >= T=8)
        self.tcn_blocks = nn.ModuleList([
            CausalDilatedTCNBlock(self.hidden_dim, kernel_size=3, dilation=d, dropout=dropout)
            for d in (1, 2, 4)
        ])

        # Horizon-conditioned multi-horizon residual decoder
        self.horizon_fuse = nn.Sequential(
            nn.Linear(self.hidden_dim + cond_dim, self.hidden_dim),
            nn.LayerNorm(self.hidden_dim),
            nn.GELU(),
        )
        self.delta_mu_head = nn.Linear(self.hidden_dim, self.state_dim)
        self.log_sigma_head = nn.Linear(self.hidden_dim, self.state_dim)

        # Pre-onset attack hazard classification head
        self.hazard_head = nn.Sequential(
            nn.Linear(self.hidden_dim + 16, 32),
            nn.GELU(),
            nn.Linear(32, 1),
        )

    def _encode_steps(self, x_seq: torch.Tensor, m_seq: torch.Tensor, prov_emb: torch.Tensor) -> torch.Tensor:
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

        p_exp = prov_emb.unsqueeze(1).expand(bsz, t_len, -1)
        combined = torch.cat([h, p_exp], dim=-1)
        return self.fusion(combined) * self.group_gate(combined)

    def forward_multitask(
        self,
        x_seq: torch.Tensor,
        mask_seq: torch.Tensor | None = None,
        provenance: torch.Tensor | None = None,
        delta_t: torch.Tensor | None = None,
    ) -> dict[str, torch.Tensor]:
        """Compute multi-horizon state forecasts, uncertainty log_sigma, and hazard logit."""
        if x_seq.ndim == 2:
            x_seq = x_seq.unsqueeze(1)
        bsz, _, feat_d = x_seq.shape
        if feat_d != self.state_dim:
            raise ValueError(f"Expected state_dim={self.state_dim}, got {feat_d}")

        device = x_seq.device
        m_seq = torch.ones_like(x_seq) if mask_seq is None else (
            mask_seq.unsqueeze(1) if mask_seq.ndim == 2 else mask_seq
        )
        prov = torch.zeros((bsz, self.provenance_dim), device=device, dtype=x_seq.dtype) if provenance is None else provenance
        dt_base = torch.zeros((bsz,), device=device, dtype=x_seq.dtype) if delta_t is None else delta_t.reshape(-1)

        prov_emb = self.prov_proj(prov)
        h_seq = self._encode_steps(x_seq, m_seq, prov_emb)
        for blk in self.tcn_blocks:
            h_seq = blk(h_seq)
        z_t = h_seq[:, -1, :]  # Strictly causal final context state [B, H]
        s_curr = x_seq[:, -1, :]

        mu_list: list[torch.Tensor] = []
        sig_list: list[torch.Tensor] = []
        for k in self.horizons:
            k_vec = torch.full((bsz,), int(k), device=device, dtype=torch.long)
            dt_vec = dt_base * float(k)
            cond = self.conditioner(k_vec, dt_vec)
            h_k = self.horizon_fuse(torch.cat([z_t, cond], dim=-1))
            mu_k = s_curr + self.delta_mu_head(h_k)
            log_sig_k = torch.clamp(self.log_sigma_head(h_k), min=-6.0, max=4.0)
            mu_list.append(mu_k)
            sig_list.append(log_sig_k)

        mu_future = torch.stack(mu_list, dim=1)       # [B, K, D]
        log_sigma = torch.stack(sig_list, dim=1)      # [B, K, D]
        hazard_logit = self.hazard_head(torch.cat([z_t, prov_emb], dim=-1))  # [B, 1]

        return {
            "mu_future": mu_future,
            "log_sigma": log_sigma,
            "hazard_logit": hazard_logit,
            "latent_state": z_t,
        }

    def forward(
        self,
        current_state: torch.Tensor,
        horizon: torch.Tensor,
        delta_t: torch.Tensor,
        return_delta: bool = False,
    ) -> torch.Tensor | tuple[torch.Tensor, torch.Tensor]:
        """Drop-in World Model interface compatible with evaluator & shadow wrappers."""
        if current_state.ndim == 2:
            x_seq = current_state.unsqueeze(1)
        else:
            x_seq = current_state
        bsz = x_seq.shape[0]
        device = x_seq.device

        prov = torch.zeros((bsz, self.provenance_dim), device=device, dtype=x_seq.dtype)
        prov_emb = self.prov_proj(prov)
        h_seq = self._encode_steps(x_seq, torch.ones_like(x_seq), prov_emb)
        for blk in self.tcn_blocks:
            h_seq = blk(h_seq)
        z_t = h_seq[:, -1, :]
        cond = self.conditioner(horizon.reshape(-1), delta_t.reshape(-1))
        h_k = self.horizon_fuse(torch.cat([z_t, cond], dim=-1))
        delta = self.delta_mu_head(h_k)
        s_hat = x_seq[:, -1, :] + delta
        if return_delta:
            return s_hat, delta
        return s_hat

    def count_parameters(self) -> int:
        return int(sum(p.numel() for p in self.parameters() if p.requires_grad))

    def tensor_contract(self, domain: str, context_len: int = 8) -> dict[str, Any]:
        return CandidateDTensorContract(
            domain=domain,
            state_dim=self.state_dim,
            context_len=context_len,
            horizons=self.horizons,
            provenance_dim=self.provenance_dim,
        ).as_dict()
