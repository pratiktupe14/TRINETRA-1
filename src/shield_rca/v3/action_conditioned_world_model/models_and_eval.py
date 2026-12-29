"""Baselines (AC_B0-AC_B6), Shuffled-Action Controls & Compact CPU Neural Models (AC_N1-AC_N6).

Reproduces Phase 7.8 (128 records) and executes honest multi-seed PyTorch training with
atomic checkpointing, SHA-256 hashing, and fresh-process reload verification.
"""

from __future__ import annotations

import hashlib
import json
import math
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn as nn
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge

from shield_rca.v2.action_world_model.lab import run_paired_experiments
from shield_rca.v2.action_world_model.models_research import evaluate_baselines_and_ablation

from .action_registry import ACTION_IDS, ACTION_TO_IDX
from .config import SEEDS, STATE_DIM, STATE_FEATURES

N_ACTIONS = len(ACTION_IDS)
INPUT_DIM = STATE_DIM + N_ACTIONS


def reproduce_phase7_8() -> dict[str, Any]:
    recs = run_paired_experiments(n_seeds=8)
    res = evaluate_baselines_and_ablation(recs)
    return {"records": len(recs), "reproduced": res}


def encode_records(records: list[dict[str, Any]], *, include_action: bool = True, shuffle_action_seed: int | None = None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (X, s0, s1) arrays strictly from record initial/post states."""
    s0 = np.array([[float(r["state_before"][f]) for f in STATE_FEATURES] for r in records], dtype=np.float32)
    s1 = np.array([[float(r["state_after"][f]) for f in STATE_FEATURES] for r in records], dtype=np.float32)
    if not include_action:
        return s0.copy(), s0, s1
    a_idx = np.array([ACTION_TO_IDX.get(r["selected_action"], 0) for r in records], dtype=np.int64)
    if shuffle_action_seed is not None:
        rng = np.random.default_rng(shuffle_action_seed)
        a_idx = rng.permutation(a_idx)
    a_oh = np.zeros((len(records), N_ACTIONS), dtype=np.float32)
    a_oh[np.arange(len(records)), a_idx] = 1.0
    return np.concatenate([s0, a_oh], axis=1), s0, s1


def _metrics(y_true: np.ndarray, y_pred: np.ndarray, s0: np.ndarray, train_naive_mae: float) -> dict[str, float]:
    diff = y_true - y_pred
    mae = float(np.mean(np.abs(diff)))
    rmse = float(math.sqrt(float(np.mean(diff * diff))))
    p_mae = float(np.mean(np.abs(y_true - s0)))
    imp = (p_mae - mae) / max(p_mae, 1e-9) * 100.0
    mase = mae / max(train_naive_mae, 1e-9)
    return {"mae": round(mae, 5), "rmse": round(rmse, 5), "persistence_mae": round(p_mae, 5), "imp_vs_persist_pct": round(imp, 2), "mase": round(mase, 4)}


def evaluate_all_baselines(
    train: list[dict[str, Any]],
    test: list[dict[str, Any]],
    unseen: list[dict[str, Any]],
) -> dict[str, Any]:
    X_tr_sa, s0_tr, s1_tr = encode_records(train, include_action=True)
    X_tr_so, _, _ = encode_records(train, include_action=False)
    X_te_sa, s0_te, s1_te = encode_records(test, include_action=True)
    X_te_so, _, _ = encode_records(test, include_action=False)
    X_te_shuf, _, _ = encode_records(test, include_action=True, shuffle_action_seed=999)
    X_un_sa, s0_un, s1_un = encode_records(unseen, include_action=True)

    dY_tr = s1_tr - s0_tr
    train_naive_mae = float(np.mean(np.abs(dY_tr)))

    # AC_B1: No-action empirical mean delta
    na_mask = np.array([r["selected_action"] == "NO_ACTION" for r in train])
    na_delta = np.mean(dY_tr[na_mask], axis=0) if np.any(na_mask) else np.zeros(STATE_DIM)

    # AC_B6: Scenario-aware mean delta by (scenario, action)
    lut: dict[tuple[str, str], np.ndarray] = {}
    for r, dy in zip(train, dY_tr):
        lut.setdefault((r["scenario_family"], r["selected_action"]), []).append(dy)
    lut_mean = {k: np.mean(v, axis=0) for k, v in lut.items()}

    ridge_so = Ridge(alpha=1.0).fit(X_tr_so, dY_tr)
    ridge_sa = Ridge(alpha=1.0).fit(X_tr_sa, dY_tr)
    rf = RandomForestRegressor(n_estimators=40, max_depth=8, random_state=42, n_jobs=1).fit(X_tr_sa, dY_tr)

    # Per-dim HistGBDT compact fit for fast CPU run
    hgb_models = [HistGradientBoostingRegressor(max_iter=40, max_depth=5, random_state=42).fit(X_tr_sa, dY_tr[:, j]) for j in range(STATE_DIM)]
    hgb_pred_te = np.column_stack([m.predict(X_te_sa) for m in hgb_models])
    hgb_pred_un = np.column_stack([m.predict(X_un_sa) for m in hgb_models])

    results = [
        {"model": "AC_B0_Persistence", "eval_set": "TEST_SEEN", **_metrics(s1_te, s0_te, s0_te, train_naive_mae)},
        {"model": "AC_B1_NoActionEmpirical", "eval_set": "TEST_SEEN", **_metrics(s1_te, np.clip(s0_te + na_delta, 0, 1), s0_te, train_naive_mae)},
        {"model": "AC_B2_StateOnly_Ridge", "eval_set": "TEST_SEEN", **_metrics(s1_te, np.clip(s0_te + ridge_so.predict(X_te_so), 0, 1), s0_te, train_naive_mae)},
        {"model": "AC_B3_StateAction_Ridge", "eval_set": "TEST_SEEN", **_metrics(s1_te, np.clip(s0_te + ridge_sa.predict(X_te_sa), 0, 1), s0_te, train_naive_mae)},
        {"model": "AC_B3_ShuffledAction_Control", "eval_set": "TEST_SEEN", **_metrics(s1_te, np.clip(s0_te + ridge_sa.predict(X_te_shuf), 0, 1), s0_te, train_naive_mae)},
        {"model": "AC_B4_StateAction_RF", "eval_set": "TEST_SEEN", **_metrics(s1_te, np.clip(s0_te + rf.predict(X_te_sa), 0, 1), s0_te, train_naive_mae)},
        {"model": "AC_B5_StateAction_HGB", "eval_set": "TEST_SEEN", **_metrics(s1_te, np.clip(s0_te + hgb_pred_te, 0, 1), s0_te, train_naive_mae)},
        {"model": "AC_B6_ScenarioEmpirical", "eval_set": "TEST_SEEN", **_metrics(s1_te, np.clip(s0_te + np.array([lut_mean.get((r["scenario_family"], r["selected_action"]), na_delta) for r in test]), 0, 1), s0_te, train_naive_mae)},
        # Unseen scenario generalization!
        {"model": "AC_B0_Persistence", "eval_set": "UNSEEN_SCENARIOS", **_metrics(s1_un, s0_un, s0_un, train_naive_mae)},
        {"model": "AC_B3_StateAction_Ridge", "eval_set": "UNSEEN_SCENARIOS", **_metrics(s1_un, np.clip(s0_un + ridge_sa.predict(X_un_sa), 0, 1), s0_un, train_naive_mae)},
        {"model": "AC_B4_StateAction_RF", "eval_set": "UNSEEN_SCENARIOS", **_metrics(s1_un, np.clip(s0_un + rf.predict(X_un_sa), 0, 1), s0_un, train_naive_mae)},
        {"model": "AC_B5_StateAction_HGB", "eval_set": "UNSEEN_SCENARIOS", **_metrics(s1_un, np.clip(s0_un + hgb_pred_un, 0, 1), s0_un, train_naive_mae)},
    ]
    return {"results": results, "train_naive_mae": round(train_naive_mae, 5), "ridge_sa": ridge_sa, "rf": rf}


class ActionConditionedNet(nn.Module):
    """Unified compact residual architectures for AC_N1..AC_N6 (predicting state delta)."""

    def __init__(self, arch: str, in_dim: int = INPUT_DIM, state_dim: int = STATE_DIM, h: int = 48) -> None:
        super().__init__()
        self.arch = arch
        self.proj = nn.Linear(in_dim, h)
        if arch == "AC_N1_RESIDUAL_MLP":
            self.core = nn.Sequential(nn.ReLU(), nn.Linear(h, h), nn.ReLU(), nn.Linear(h, h))
        elif arch == "AC_N2_GRU":
            self.core = nn.GRU(h, h, num_layers=1, batch_first=True)
        elif arch == "AC_N3_GRU_ATTENTION":
            self.core = nn.GRU(h, h, num_layers=1, batch_first=True)
            self.attn = nn.Linear(h, 1)
        elif arch == "AC_N4_LSTM":
            self.core = nn.LSTM(h, h, num_layers=1, batch_first=True)
        elif arch == "AC_N5_CAUSAL_TCN":
            self.core = nn.Sequential(nn.Conv1d(h, h, kernel_size=2, padding=1), nn.ReLU(), nn.Conv1d(h, h, kernel_size=1))
        elif arch == "AC_N6_COMPACT_TRANSFORMER":
            enc_layer = nn.TransformerEncoderLayer(d_model=h, nhead=4, dim_feedforward=h * 2, dropout=0.0, batch_first=True)
            self.core = nn.TransformerEncoder(enc_layer, num_layers=1)
        else:
            raise ValueError(f"Unknown arch: {arch}")
        self.head = nn.Linear(h, state_dim)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # x: (B, INPUT_DIM) -> sequence token view (B, 2, h) combining state+action token
        z = torch.relu(self.proj(x))
        if self.arch == "AC_N1_RESIDUAL_MLP":
            out = z + self.core(z)
        elif self.arch == "AC_N2_GRU":
            seq = torch.stack([z, z], dim=1)
            y, _ = self.core(seq)
            out = y[:, -1, :]
        elif self.arch == "AC_N3_GRU_ATTENTION":
            seq = torch.stack([z, z], dim=1)
            y, _ = self.core(seq)
            w = torch.softmax(self.attn(y), dim=1)
            out = (w * y).sum(dim=1)
        elif self.arch == "AC_N4_LSTM":
            seq = torch.stack([z, z], dim=1)
            y, _ = self.core(seq)
            out = y[:, -1, :]
        elif self.arch == "AC_N5_CAUSAL_TCN":
            seq = torch.stack([z, z], dim=2)  # (B, h, 2)
            out = self.core(seq)[:, :, :2][:, :, -1]
        elif self.arch == "AC_N6_COMPACT_TRANSFORMER":
            seq = torch.stack([z, z], dim=1)
            out = self.core(seq)[:, -1, :]
        return self.head(out)


ARCH_LIST = (
    "AC_N1_RESIDUAL_MLP",
    "AC_N2_GRU",
    "AC_N3_GRU_ATTENTION",
    "AC_N4_LSTM",
    "AC_N5_CAUSAL_TCN",
    "AC_N6_COMPACT_TRANSFORMER",
)


def train_neural_suite(
    train: list[dict[str, Any]],
    val: list[dict[str, Any]],
    test: list[dict[str, Any]],
    unseen: list[dict[str, Any]],
    *,
    ckpt_dir: Path,
    seeds: tuple[int, ...] = SEEDS,
    epochs: int = 12,
    batch_size: int = 32,
) -> list[dict[str, Any]]:
    """Train AC_N1..AC_N6 sequentially on CPU with atomic checkpoints & SHA-256 verification."""
    ckpt_dir.mkdir(parents=True, exist_ok=True)
    X_tr, s0_tr, s1_tr = encode_records(train, include_action=True)
    X_va, s0_va, s1_va = encode_records(val, include_action=True)
    X_te, s0_te, s1_te = encode_records(test, include_action=True)
    X_un, s0_un, s1_un = encode_records(unseen, include_action=True)
    dY_tr = s1_tr - s0_tr
    dY_va = s1_va - s0_va
    train_naive_mae = float(np.mean(np.abs(dY_tr)))

    xt = torch.from_numpy(X_tr)
    yt = torch.from_numpy(dY_tr)
    xv = torch.from_numpy(X_va)
    yv = torch.from_numpy(dY_va)
    xte = torch.from_numpy(X_te)
    xun = torch.from_numpy(X_un)

    runs: list[dict[str, Any]] = []
    for arch in ARCH_LIST:
        for seed in seeds:
            torch.manual_seed(seed)
            np.random.seed(seed)
            model = ActionConditionedNet(arch)
            n_params = sum(p.numel() for p in model.parameters())
            opt = torch.optim.AdamW(model.parameters(), lr=2e-3, weight_decay=1e-4)
            crit = nn.SmoothL1Loss()
            best_val = float("inf")
            best_ep = 0
            best_state = None
            t0 = time.perf_counter()

            n_samples = len(xt)
            for ep in range(1, epochs + 1):
                model.train()
                perm = torch.randperm(n_samples)
                ep_loss = 0.0
                nb = 0
                for i in range(0, n_samples, batch_size):
                    idx = perm[i : i + batch_size]
                    opt.zero_grad()
                    pred = model(xt[idx])
                    loss = crit(pred, yt[idx])
                    loss.backward()
                    torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                    opt.step()
                    ep_loss += float(loss.item())
                    nb += 1
                model.eval()
                with torch.no_grad():
                    vl = float(crit(model(xv), yv).item())
                if vl < best_val:
                    best_val = vl
                    best_ep = ep
                    best_state = {k: v.clone() for k, v in model.state_dict().items()}

            model.load_state_dict(best_state)
            model.eval()
            with torch.no_grad():
                pte = np.clip(s0_te + model(xte).numpy(), 0.0, 1.0)
                pun = np.clip(s0_un + model(xun).numpy(), 0.0, 1.0)
            m_te = _metrics(s1_te, pte, s0_te, train_naive_mae)
            m_un = _metrics(s1_un, pun, s0_un, train_naive_mae)

            ck_path = ckpt_dir / f"{arch.lower()}_s{seed}.pt"
            tmp_path = ck_path.with_suffix(".pt.tmp")
            torch.save({"arch": arch, "seed": seed, "state_dict": best_state, "in_dim": INPUT_DIM, "state_dim": STATE_DIM}, str(tmp_path))
            tmp_path.replace(ck_path)
            sha = hashlib.sha256(ck_path.read_bytes()).hexdigest()

            # Immediate fresh-load verification
            ck2 = torch.load(str(ck_path), map_location="cpu", weights_only=True)
            m2 = ActionConditionedNet(arch)
            m2.load_state_dict(ck2["state_dict"])
            m2.eval()
            with torch.no_grad():
                diff = float(torch.max(torch.abs(m2(xte[:16]) - model(xte[:16]))).item())

            runs.append({
                "run_id": f"{arch}_s{seed}", "arch": arch, "seed": seed, "params": n_params,
                "train_rows": len(train), "val_rows": len(val), "test_rows": len(test),
                "best_epoch": best_ep, "epochs": epochs, "best_val_loss": round(best_val, 6),
                "test_mae": m_te["mae"], "test_rmse": m_te["rmse"], "test_imp_pct": m_te["imp_vs_persist_pct"], "test_mase": m_te["mase"],
                "unseen_mae": m_un["mae"], "unseen_imp_pct": m_un["imp_vs_persist_pct"],
                "duration_s": round(time.perf_counter() - t0, 2),
                "checkpoint_path": str(ck_path), "checkpoint_sha256": sha,
                "reload_max_abs_diff": diff, "finite": bool(np.isfinite(pte).all()),
            })
    return runs


def verify_fresh_process_reload(ckpt_path: str, arch: str) -> dict[str, Any]:
    code = (
        "import sys, torch; sys.path.insert(0, r'd:\\TRINETRA\\TRINETRA-main\\src');"
        "from shield_rca.v3.action_conditioned_world_model.models_and_eval import ActionConditionedNet;"
        f"ck=torch.load(r'{ckpt_path}', map_location='cpu', weights_only=True);"
        f"m=ActionConditionedNet('{arch}'); m.load_state_dict(ck['state_dict']); m.eval();"
        "x=torch.zeros(4, ck['in_dim']); y=m(x);"
        "print('OK', bool(torch.isfinite(y).all()), list(y.shape))"
    )
    out = subprocess.check_output([sys.executable, "-c", code], text=True, timeout=30).strip()
    return {"arch": arch, "checkpoint": Path(ckpt_path).name, "subprocess_result": out, "ok": out.startswith("OK True")}
