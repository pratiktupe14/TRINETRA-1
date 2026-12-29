"""Stage 9.7C — Compact PyTorch neural research architectures (M5-M10).

Lazy import-safe: importing this module does NOT initialize CUDA or start training.
When GPU safety gates fail (C: < 15 GB or RAM < 4 GB), GPU training MUST NOT run!
"""

from __future__ import annotations

from typing import Any


def build_neural_architecture(arch: str, input_dim: int, *, hidden_dim: int = 16, latent_dim: int = 6) -> Any:
    """Construct compact PyTorch nn.Module for M5-M10 without allocating GPU memory."""
    import torch
    import torch.nn as nn

    a = arch.upper()
    if a == "M5_DENSE_AE":
        class DenseAE(nn.Module):
            def __init__(self) -> None:
                super().__init__()
                self.enc = nn.Sequential(nn.Linear(input_dim, hidden_dim), nn.ReLU(), nn.Linear(hidden_dim, latent_dim))
                self.dec = nn.Sequential(nn.Linear(latent_dim, hidden_dim), nn.ReLU(), nn.Linear(hidden_dim, input_dim))
            def forward(self, x: torch.Tensor) -> torch.Tensor:
                return self.dec(self.enc(x))
        return DenseAE()

    if a == "M6_LSTM_AE":
        class LstmAE(nn.Module):
            def __init__(self) -> None:
                super().__init__()
                self.enc = nn.LSTM(input_dim, hidden_dim, batch_first=True)
                self.dec = nn.LSTM(hidden_dim, input_dim, batch_first=True)
            def forward(self, x: torch.Tensor) -> torch.Tensor:
                h, _ = self.enc(x)
                out, _ = self.dec(h)
                return out
        return LstmAE()

    if a == "M7_GRU_AE":
        class GruAE(nn.Module):
            def __init__(self) -> None:
                super().__init__()
                self.enc = nn.GRU(input_dim, hidden_dim, batch_first=True)
                self.dec = nn.GRU(hidden_dim, input_dim, batch_first=True)
            def forward(self, x: torch.Tensor) -> torch.Tensor:
                h, _ = self.enc(x)
                out, _ = self.dec(h)
                return out
        return GruAE()

    if a == "M8_CAUSAL_TCN":
        class CausalTCN(nn.Module):
            def __init__(self) -> None:
                super().__init__()
                self.pad = 2
                self.conv1 = nn.Conv1d(input_dim, hidden_dim, kernel_size=3)
                self.relu = nn.ReLU()
                self.conv2 = nn.Conv1d(hidden_dim, input_dim, kernel_size=1)
            def forward(self, x: torch.Tensor) -> torch.Tensor:
                # x: [B, T, F] -> causal left-pad only so future never leaks into earlier steps!
                xt = x.transpose(1, 2)
                xp = torch.nn.functional.pad(xt, (self.pad, 0))
                y = self.conv2(self.relu(self.conv1(xp)))
                return y.transpose(1, 2)
        return CausalTCN()

    if a == "M9_TRANSFORMER":
        class CompactTransformer(nn.Module):
            def __init__(self) -> None:
                super().__init__()
                self.proj_in = nn.Linear(input_dim, hidden_dim)
                layer = nn.TransformerEncoderLayer(d_model=hidden_dim, nhead=2, dim_feedforward=hidden_dim * 2, batch_first=True)
                self.enc = nn.TransformerEncoder(layer, num_layers=1)
                self.proj_out = nn.Linear(hidden_dim, input_dim)
            def forward(self, x: torch.Tensor) -> torch.Tensor:
                t = x.size(1)
                mask = torch.triu(torch.ones(t, t, device=x.device, dtype=torch.bool), diagonal=1)
                return self.proj_out(self.enc(self.proj_in(x), mask=mask))
        return CompactTransformer()

    if a == "M10_VAE":
        class CompactVAE(nn.Module):
            def __init__(self) -> None:
                super().__init__()
                self.enc = nn.Sequential(nn.Linear(input_dim, hidden_dim), nn.ReLU())
                self.mu = nn.Linear(hidden_dim, latent_dim)
                self.logvar = nn.Linear(hidden_dim, latent_dim)
                self.dec = nn.Sequential(nn.Linear(latent_dim, hidden_dim), nn.ReLU(), nn.Linear(hidden_dim, input_dim))
            def forward(self, x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
                h = self.enc(x)
                mu, lv = self.mu(h), self.logvar(h)
                z = mu + torch.randn_like(mu) * torch.exp(0.5 * lv)
                return self.dec(z), mu, lv
        return CompactVAE()

    raise ValueError(f"Unknown neural architecture: {arch}")


def get_neural_catalog() -> list[dict[str, str]]:
    return [
        {"model_id": "M5_DENSE_AE", "family": "AUTOENCODER", "input_type": "TABULAR_VECTOR", "causal": "N/A"},
        {"model_id": "M6_LSTM_AE", "family": "RECURRENT_SEQ", "input_type": "ORDERED_SEQUENCE", "causal": "OPTIONAL"},
        {"model_id": "M7_GRU_AE", "family": "RECURRENT_SEQ", "input_type": "ORDERED_SEQUENCE", "causal": "OPTIONAL"},
        {"model_id": "M8_CAUSAL_TCN", "family": "CONVOLUTIONAL_CAUSAL", "input_type": "ORDERED_SEQUENCE", "causal": "STRICT_LEFT_PAD"},
        {"model_id": "M9_TRANSFORMER", "family": "ATTENTION_CAUSAL", "input_type": "ORDERED_SEQUENCE", "causal": "UPPER_TRI_MASK"},
        {"model_id": "M10_VAE", "family": "PROBABILISTIC_AE", "input_type": "TABULAR_VECTOR", "causal": "N/A"},
    ]
