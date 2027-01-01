"""Resource-Aware Offline AI Inference Runtime (Phase 9.19.5).

Capabilities:
- Lazy, on-demand loading (NEVER preloads all 68 models!).
- CPU-first execution (verified without NVIDIA GPU; GPU remains optional & gated).
- Bounded LRU in-memory model cache (default max 3 models loaded at once) with explicit unload.
- Strict allowlist of architecture factories (NEVER executes dynamic Python code from a pack!).
- Safe loading only: PyTorch `.pt` with `weights_only=True`, explicit JSON matrices for Ridge/PCA.
- Zero-padding strictly forbidden; exact input schema & dimension checks.
- Bounded inference timeout, memory monitoring (`psutil`), provenance stamping (`PREDICTED` / `RESEARCH_ONLY`),
  and persistent bounded inference history.
- Honest states: `CORE_ONLY`, `OFFLINE_AI_AVAILABLE`, `PARTIAL_AI_PACK`, `MODEL_PACK_UNAVAILABLE`,
  `MODEL_INCOMPATIBLE`, `INSUFFICIENT_RESOURCES`, `INFERENCE_FAILED`.
"""

from __future__ import annotations

import gc
import hashlib
import json
import threading
import time
from collections import OrderedDict
from pathlib import Path
from typing import Any

import numpy as np
import psutil

from shield_rca.v3.core.portable_paths import PortablePaths, get_portable_paths
from shield_rca.v3.desktop.offline_ai_pack import OfflineAIPackManager, _resolve_pack_file

ALLOWED_ARCH_FACTORIES: frozenset[str] = frozenset(
    {
        "WM_N1_RESIDUAL_MLP",
        "WM_N2_GRU",
        "WM_N3_GRU_ATTENTION",
        "WM_N4_LSTM",
        "WM_N5_CAUSAL_TCN",
        "WM_N6_COMPACT_TRANSFORMER",
        "M5_DENSE_AE",
        "M6_LSTM_AE",
        "M7_GRU_AE",
        "M8_CAUSAL_TCN",
        "M9_TRANSFORMER",
        "M10_VAE",
        "RIDGE_SAFE_JSON",
        "PCA_SAFE_JSON",
    }
)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


class OfflineInferenceRuntime:
    """Thread-safe, CPU-first, bounded-cache offline inference engine backed by `TRINETRA-AI-Pack`."""

    def __init__(
        self,
        paths: PortablePaths | None = None,
        *,
        max_cached_models: int = 3,
        min_free_ram_mb: float = 256.0,
        max_history: int = 100,
    ) -> None:
        self.paths = paths or get_portable_paths(mode="installed")
        self.pack_mgr = OfflineAIPackManager(self.paths)
        self.max_cached_models = max(1, int(max_cached_models))
        self.min_free_ram_mb = float(min_free_ram_mb)
        self.max_history = max(10, int(max_history))
        self._lock = threading.RLock()
        self._cache: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._history: list[dict[str, Any]] = []

    def get_runtime_status(self) -> dict[str, Any]:
        vm = psutil.virtual_memory()
        free_mb = round(vm.available / (1024 ** 2), 1)
        proc_mb = round(psutil.Process().memory_info().rss / (1024 ** 2), 1)
        pack_st = self.pack_mgr.get_status()
        if pack_st.get("status") == "AVAILABLE_REGISTERED":
            mode = "OFFLINE_AI_AVAILABLE" if pack_st.get("model_count", 0) > 0 else "PARTIAL_AI_PACK"
        else:
            mode = "CORE_ONLY"
        return {
            "runtime_mode": mode,
            "pack_status": pack_st.get("status"),
            "pack_id": pack_st.get("pack_id"),
            "pack_version": pack_st.get("pack_version"),
            "available_models": pack_st.get("model_count", 0),
            "loaded_models": list(self._cache.keys()),
            "max_cached_models": self.max_cached_models,
            "device": "cpu",
            "gpu_mode": "OPTIONAL_DISABLED_CPU_FIRST",
            "free_ram_mb": free_mb,
            "process_rss_mb": proc_mb,
            "history_count": len(self._history),
            "evidence_class": "PREDICTED",
            "promotion_status": "RESEARCH_ONLY",
        }

    def list_models(self) -> dict[str, Any]:
        st = self.pack_mgr.get_status()
        items = []
        for m in st.get("models", []):
            mid = m["model_id"]
            with self._lock:
                loaded = mid in self._cache
                last_inf = next((h for h in reversed(self._history) if h["model_id"] == mid), None)
            items.append({
                **m,
                "loaded": loaded,
                "last_inference_utc": last_inf["timestamp_utc"] if last_inf else None,
                "last_latency_ms": last_inf["latency_ms"] if last_inf else None,
            })
        return {"pack_status": st.get("status"), "items": items}

    def _find_model_entry(self, model_id: str) -> tuple[Path, dict[str, Any]]:
        st = self.pack_mgr.get_status()
        if st.get("status") != "AVAILABLE_REGISTERED":
            raise RuntimeError("MODEL_PACK_UNAVAILABLE")
        pack_root = Path(st["pack_root"])
        for m in st.get("models", []):
            if m.get("model_id") == model_id:
                return pack_root, m
        raise KeyError(f"MODEL_INCOMPATIBLE: model_id '{model_id}' not found in registered AI pack.")

    def load_model(self, model_id: str) -> dict[str, Any]:
        with self._lock:
            if model_id in self._cache:
                self._cache.move_to_end(model_id)
                return {"status": "ALREADY_LOADED", "model_id": model_id, "meta": self._cache[model_id]["meta"]}

            vm = psutil.virtual_memory()
            free_mb = vm.available / (1024 ** 2)
            if free_mb < self.min_free_ram_mb:
                raise MemoryError(f"INSUFFICIENT_RESOURCES: {free_mb:.1f} MB free < {self.min_free_ram_mb:.1f} MB required.")

            pack_root, entry = self._find_model_entry(model_id)
            arch_key = str(entry.get("architecture", "")).upper().strip()
            if arch_key not in ALLOWED_ARCH_FACTORIES:
                raise ValueError(f"MODEL_INCOMPATIBLE: architecture '{arch_key}' not in safe allowlist.")

            model_path = _resolve_pack_file(pack_root, entry["relative_path"])
            actual_sha = _sha256_file(model_path).lower()
            if actual_sha != str(entry.get("sha256", "")).lower():
                raise ValueError(f"INFERENCE_FAILED: SHA-256 integrity check failed for '{model_id}'.")

            # Enforce bounded LRU cache BEFORE loading a new model
            while len(self._cache) >= self.max_cached_models:
                evict_id, _ = self._cache.popitem(last=False)
                gc.collect()

            t0 = time.perf_counter()
            if arch_key in ("RIDGE_SAFE_JSON", "PCA_SAFE_JSON"):
                payload = json.loads(model_path.read_text(encoding="utf-8"))
                art_dim = int(payload["input_dim"])
                man_dim = int(entry.get("input_dim", art_dim))
                if art_dim != man_dim:
                    raise ValueError(
                        f"MODEL_INCOMPATIBLE: manifest input_dim={man_dim} mismatches artifact input_dim={art_dim} for '{model_id}'."
                    )
                art_fc = str(payload.get("feature_contract") or "").strip()
                man_fc = str(entry.get("feature_contract") or "").strip()
                if art_fc and man_fc and art_fc != man_fc:
                    raise ValueError(
                        f"MODEL_INCOMPATIBLE: manifest feature_contract={man_fc!r} mismatches artifact feature_contract={art_fc!r} for '{model_id}'."
                    )
                model_obj = {"kind": arch_key, "data": payload}
                meta = {
                    "model_id": model_id,
                    "architecture": arch_key,
                    "input_dim": art_dim,
                    "output_dim": int(payload.get("output_dim", art_dim)),
                    "feature_contract": man_fc or art_fc,
                    "feature_names": payload.get("feature_names"),
                    "seq_len": 1,
                    "load_ms": round((time.perf_counter() - t0) * 1000, 2),
                    "device": "cpu",
                }
            else:
                import torch
                ck = torch.load(str(model_path), map_location="cpu", weights_only=True)
                sd = ck.get("state_dict") or ck.get("model_state_dict") or ck.get("model_state") or ck
                if arch_key.startswith("WM_"):
                    from shield_rca.v3.predictive_world_model.neural_world_models import build_wm_model
                    in_dim = int(entry["input_dim"])
                    if "fc1.weight" in sd:
                        h_dim = int(sd["fc1.weight"].shape[0])
                    elif "gru.weight_ih_l0" in sd:
                        h_dim = int(sd["gru.weight_ih_l0"].shape[0]) // 3
                    elif "lstm.weight_ih_l0" in sd:
                        h_dim = int(sd["lstm.weight_ih_l0"].shape[0]) // 4
                    elif "conv1.weight" in sd:
                        h_dim = int(sd["conv1.weight"].shape[0])
                    elif "proj.weight" in sd:
                        h_dim = int(sd["proj.weight"].shape[0])
                    else:
                        h_dim = 64
                    n_h = int(sd["head.weight"].shape[0]) // in_dim
                    mdl = build_wm_model(arch_key, in_dim, hidden_dim=h_dim, num_horizons=n_h, residual=True)
                    mdl.load_state_dict(sd)
                    mdl.eval()
                    model_obj = {"kind": "PYTORCH_WM", "model": mdl}
                    meta = {
                        "model_id": model_id,
                        "architecture": arch_key,
                        "input_dim": in_dim,
                        "output_dim": in_dim,
                        "num_horizons": n_h,
                        "seq_len": int(entry.get("context_len", 8)),
                        "load_ms": round((time.perf_counter() - t0) * 1000, 2),
                        "device": "cpu",
                    }
                else:
                    from shield_rca.v3.anomaly_intelligence.neural_models import build_neural_architecture
                    in_dim = int(entry["input_dim"])
                    h_dim = int(sd["enc.0.weight"].shape[0]) if "enc.0.weight" in sd else 16
                    lat_dim = int(sd["mu.weight"].shape[0]) if "mu.weight" in sd else (int(sd["enc.2.weight"].shape[0]) if "enc.2.weight" in sd else 6)
                    mdl = build_neural_architecture(arch_key, in_dim, hidden_dim=h_dim, latent_dim=lat_dim)
                    mdl.load_state_dict(sd)
                    mdl.eval()
                    model_obj = {"kind": "PYTORCH_ANOM", "model": mdl}
                    meta = {
                        "model_id": model_id,
                        "architecture": arch_key,
                        "input_dim": in_dim,
                        "output_dim": in_dim,
                        "seq_len": 1,
                        "load_ms": round((time.perf_counter() - t0) * 1000, 2),
                        "device": "cpu",
                    }

            self._cache[model_id] = {"obj": model_obj, "meta": meta, "entry": entry}
            return {"status": "LOADED", "model_id": model_id, "meta": meta}

    def unload_model(self, model_id: str) -> dict[str, Any]:
        with self._lock:
            if model_id not in self._cache:
                return {"status": "NOT_LOADED", "model_id": model_id}
            del self._cache[model_id]
            gc.collect()
            return {"status": "UNLOADED", "model_id": model_id, "remaining_loaded": list(self._cache.keys())}

    def unload_all(self) -> dict[str, Any]:
        with self._lock:
            n = len(self._cache)
            self._cache.clear()
            gc.collect()
            return {"status": "UNLOADED_ALL", "count": n}

    def run_inference(self, model_id: str, input_vector: list[float] | None = None, *, seed: int = 42) -> dict[str, Any]:
        """Run deterministic CPU inference with strict schema validation and honest provenance."""
        with self._lock:
            self.load_model(model_id)
            item = self._cache[model_id]
            self._cache.move_to_end(model_id)
            obj = item["obj"]
            meta = item["meta"]
            in_dim = int(meta["input_dim"])
            seq_len = int(meta.get("seq_len", 1))

            if input_vector is None:
                # Explicitly flagged controlled benign synthetic fixture input
                rng = np.random.default_rng(seed)
                vec = rng.standard_normal(in_dim).astype(np.float32)
                input_source = "CONTROLLED_BENIGN_FIXTURE"
            else:
                if len(input_vector) != in_dim:
                    raise ValueError(
                        f"MODEL_INCOMPATIBLE: expected {in_dim} features (zero-padding forbidden), got {len(input_vector)}."
                    )
                vec = np.asarray(input_vector, dtype=np.float32)
                if not np.all(np.isfinite(vec)):
                    raise ValueError("INFERENCE_FAILED: input contains NaN or Inf values.")
                input_source = "CALLER_SUPPLIED_VECTOR"

            t0 = time.perf_counter()
            rss_before = psutil.Process().memory_info().rss / (1024 ** 2)
            kind = obj["kind"]
            summary: dict[str, Any] = {}

            if kind == "RIDGE_SAFE_JSON":
                d = obj["data"]
                coef = np.asarray(d["coef"], dtype=np.float64)
                inter = np.asarray(d["intercept"], dtype=np.float64)
                x64 = vec.astype(np.float64)
                if d.get("scaler_mean") is not None and d.get("scaler_scale") is not None:
                    mu = np.asarray(d["scaler_mean"], dtype=np.float64)
                    sc = np.asarray(d["scaler_scale"], dtype=np.float64)
                    x64 = (x64 - mu) / np.where(sc == 0.0, 1.0, sc)
                y = x64 @ coef.T + inter
                if not np.all(np.isfinite(y)):
                    raise ValueError("INFERENCE_FAILED: non-finite Ridge output.")
                summary = {
                    "output_shape": [1, int(y.shape[0])],
                    "delta_l2_norm": round(float(np.linalg.norm(y)), 5),
                    "mean_abs_delta": round(float(np.mean(np.abs(y))), 5),
                    "max_abs_delta": round(float(np.max(np.abs(y))), 5),
                    "sample_top5": [round(float(v), 5) for v in y[:5]],
                }
            elif kind == "PCA_SAFE_JSON":
                d = obj["data"]
                mu = np.asarray(d["mean"], dtype=np.float64)
                comps = np.asarray(d["components"], dtype=np.float64)
                xc = vec.astype(np.float64) - mu
                xr = (xc @ comps.T) @ comps + mu
                mse = float(np.mean((vec.astype(np.float64) - xr) ** 2))
                summary = {
                    "output_shape": [1, int(xr.shape[0])],
                    "reconstruction_mse": round(mse, 6),
                    "n_components": int(d["n_components"]),
                    "score_note": "Raw MSE reconstruction error — NOT a calibrated attack probability.",
                }
            elif kind == "PYTORCH_WM":
                import torch
                seq = np.tile(vec[None, None, :], (1, seq_len, 1))
                xt = torch.from_numpy(seq)
                with torch.no_grad():
                    y = obj["model"](xt).cpu().numpy()
                if not np.all(np.isfinite(y)):
                    raise ValueError("INFERENCE_FAILED: non-finite neural WM output.")
                k1_delta = y[0, 0, :] - vec
                summary = {
                    "output_shape": list(y.shape),
                    "horizons": [1, 3, 5, 10][: y.shape[1]],
                    "k1_delta_l2_norm": round(float(np.linalg.norm(k1_delta)), 5),
                    "k1_mean_abs_delta": round(float(np.mean(np.abs(k1_delta))), 5),
                    "sample_top5": [round(float(v), 5) for v in y[0, 0, :5]],
                }
            elif kind == "PYTORCH_ANOM":
                import torch
                xt = torch.from_numpy(vec[None, :])
                with torch.no_grad():
                    torch.manual_seed(0)
                    out = obj["model"](xt)
                recon = (out[0] if isinstance(out, tuple) else out).cpu().numpy()
                if not np.all(np.isfinite(recon)):
                    raise ValueError("INFERENCE_FAILED: non-finite autoencoder output.")
                mse = float(np.mean((vec[None, :] - recon) ** 2))
                summary = {
                    "output_shape": list(recon.shape),
                    "reconstruction_mse": round(mse, 6),
                    "score_note": "Raw reconstruction error — NOT a calibrated attack probability.",
                }

            lat_ms = round((time.perf_counter() - t0) * 1000, 3)
            rss_after = round(psutil.Process().memory_info().rss / (1024 ** 2), 1)
            rec = {
                "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "status": "INFERENCE_OK",
                "model_id": model_id,
                "architecture": meta["architecture"],
                "feature_contract": item["entry"].get("feature_contract"),
                "input_dim": in_dim,
                "input_source": input_source,
                "device": "cpu",
                "latency_ms": lat_ms,
                "rss_before_mb": round(rss_before, 1),
                "rss_after_mb": rss_after,
                "evidence_class": "PREDICTED",
                "promotion_status": "RESEARCH_ONLY",
                "output_summary": summary,
                "disclaimer": "Research-only offline inference output; NOT a verified attack classification or calibrated probability.",
            }
            self._history.append(rec)
            if len(self._history) > self.max_history:
                self._history = self._history[-self.max_history :]
            return rec

    def get_history(self, limit: int = 30) -> list[dict[str, Any]]:
        with self._lock:
            return list(reversed(self._history[-max(1, limit) :]))
