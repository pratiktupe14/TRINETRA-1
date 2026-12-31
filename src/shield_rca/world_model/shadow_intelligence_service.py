"""TRINETRA Phase 6.5 Controlled Shadow Intelligence Inference Service.

Strict Production vs Shadow Isolation:
- Disabled by default (`enabled=False`) until explicitly enabled for offline replay.
- Dedicated research path: ResearchModelRegistry + Candidate D/E/F + AdvancedRiskIntelligenceEngine
  -> isolated `ShadowTelemetryStore` (`shadow_telemetry.db`).
- Zero write paths into `cyberheal.db`, `PredictiveTriggerGate`, `ExecutorAgent`, or live monitoring outputs.
- Bounded LRU checkpoint cache (max 2 PyTorch models loaded simultaneously) & CPU-first execution
  to protect the 6 GB laptop RTX 3050 / 16 GB RAM budget.
- Emergency shutdown clears active queues, unloads experimental models, and locks shadow execution.
"""

from __future__ import annotations

import hashlib
import logging
import math
import pickle
import queue
import threading
import time
from collections import OrderedDict, deque
from pathlib import Path
from typing import Any

import numpy as np
import psutil
import torch

from .alert_policy import AlertLevel, AlertPolicyConfig
from .candidate_d import MultiScaleGroupGatedTCN
from .candidate_e import (
    DomainAwarePredictiveWorldModel,
    EventAwareHazardTCN,
    ForecastHazardFusionTCN,
)
from .candidate_f import build_fusion_matrix
from .candidate_g import (
    DomainAwareTemporalG2,
    UncertaintyAwareMultiDomainG3,
)
from .candidates import TemporalContextResidualModel
from .model import StateResidualDynamicsModel
from .domain_compatibility import DomainCompatibilityAssessor
from .inference_preprocessor import (
    CandidateInferencePreprocessor,
    DoubleTransformationError,
    FeatureOrderError,
)
from .research_registry import (
    ArtifactIntegrityError,
    ModelCompatibilityError,
    ResearchModelRegistry,
)
from .risk_intelligence import (
    AdvancedRiskIntelligenceEngine,
    RiskIntelligenceInput,
    summarize_canonical_group_deltas,
)
from .shadow_telemetry_store import DEFAULT_SHADOW_DB_PATH, ShadowTelemetryStore
from .statistical_baseline import IndependentStatisticalMonitor

logger = logging.getLogger(__name__)


class ShadowServiceError(RuntimeError):
    """Raised on explicit control/validation failures inside ShadowIntelligenceService."""


class ShadowIntelligenceService:
    """Isolated research-only inference engine supporting lazy model loading and bounded queues."""

    SUPPORTED_DOMAINS: frozenset[str] = frozenset({"cic17", "cse18", "ctu13", "pcap_280d", "live_280d", "joint_domain_a", "production"})

    def __init__(
        self,
        *,
        repo_root: Path | str = ".",
        db_path: Path | str = DEFAULT_SHADOW_DB_PATH,
        enabled: bool = False,
        max_queue_size: int = 64,
        max_loaded_models: int = 2,
        inference_timeout_s: float = 2.0,
        min_free_ram_gb: float = 0.40,
        device: str = "cpu",
        microbatch_size: int = 32,
    ) -> None:
        self.repo_root = Path(repo_root).resolve()
        self.registry = ResearchModelRegistry(self.repo_root)
        self.store = ShadowTelemetryStore(db_path=db_path)

        self._enabled: bool = bool(enabled)
        self._emergency_locked: bool = False
        self._emergency_reason: str | None = None
        self._lock = threading.RLock()

        self.max_queue_size = max(1, int(max_queue_size))
        self.max_loaded_models = max(1, int(max_loaded_models))
        self.inference_timeout_s = max(0.05, float(inference_timeout_s))
        self.min_free_ram_gb = max(0.10, float(min_free_ram_gb))
        self.microbatch_size = max(1, min(64, int(microbatch_size)))
        self.device = torch.device(device if (device == "cpu" or torch.cuda.is_available()) else "cpu")

        self._model_cache: OrderedDict[str, tuple[torch.nn.Module, str]] = OrderedDict()
        self._prep_cache: dict[str, CandidateInferencePreprocessor] = {}
        self._compat_verified: set[tuple[str, int, str]] = set()
        self._cand_f_bundle: dict[str, Any] | None = None
        self._cand_f_loaded: bool = False

        self._queue: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=self.max_queue_size)
        self._worker_stop = threading.Event()
        self._worker_thread: threading.Thread | None = None

        # Per-session causal rolling buffers (8-step window + last step's predicted mu_{t+1|t})
        self._session_windows: dict[str, deque[np.ndarray]] = {}
        self._session_last_pred: dict[str, tuple[str, np.ndarray]] = {}
        self._risk_engine = AdvancedRiskIntelligenceEngine(policy_config=AlertPolicyConfig(high_threshold=0.60, persistence_steps=2))
        self._stat_monitor = IndependentStatisticalMonitor(ewma_alpha=0.15)
        self._domain_assessor = DomainCompatibilityAssessor()

        # Operational runtime telemetry
        self._latencies_ms: deque[float] = deque(maxlen=500)
        self._batch_sizes: deque[int] = deque(maxlen=200)
        self.total_requests: int = 0
        self.completed_predictions: int = 0
        self.abstained_count: int = 0
        self.ood_count: int = 0
        self.error_count: int = 0
        self.dropped_queue_full: int = 0
        self.compatibility_failures: int = 0
        self.last_error: str | None = None
        self.last_error_ts: float | None = None
        self.last_preprocessing_summary: dict[str, Any] | None = None
        self.last_domain_assessment: dict[str, Any] | None = None
        self._simulated_resource_override: dict[str, Any] | None = None

    # ------------------------------------------------------------------
    # Lifecycle & Safety Controls
    # ------------------------------------------------------------------

    @property
    def enabled(self) -> bool:
        return self._enabled and not self._emergency_locked

    def enable(self, *, actor: str = "operator", reason: str = "Offline replay shadow analysis enabled") -> dict[str, Any]:
        with self._lock:
            if self._emergency_locked:
                raise ShadowServiceError(
                    f"Shadow mode is locked by emergency shutdown ({self._emergency_reason}). Clear emergency lock first."
                )
            self._enabled = True
            self._ensure_worker()
            self.store.record_control_event(event_type="SHADOW_ENABLED", actor=actor, reason=reason)
        return self.get_status()

    def disable(self, *, actor: str = "operator", reason: str = "Operator disabled shadow inference") -> dict[str, Any]:
        with self._lock:
            self._enabled = False
            self._drain_queue()
            self.store.record_control_event(event_type="SHADOW_DISABLED", actor=actor, reason=reason)
        return self.get_status()

    def emergency_shutdown(self, *, actor: str = "operator", reason: str = "Emergency shadow shutdown invoked") -> dict[str, Any]:
        with self._lock:
            self._enabled = False
            self._emergency_locked = True
            self._emergency_reason = reason
            dropped = self._drain_queue()
            self._model_cache.clear()
            self._cand_f_bundle = None
            self._cand_f_loaded = False
            self._session_windows.clear()
            self._session_last_pred.clear()
            self.store.record_control_event(
                event_type="EMERGENCY_SHADOW_SHUTDOWN",
                actor=actor,
                reason=reason,
                details={"dropped_queued_items": dropped},
            )
        return self.get_status()

    def clear_emergency_shutdown(self, *, actor: str = "operator", reason: str = "Operator cleared emergency lock") -> dict[str, Any]:
        with self._lock:
            self._emergency_locked = False
            self._emergency_reason = None
            self.store.record_control_event(event_type="EMERGENCY_LOCK_CLEARED", actor=actor, reason=reason)
        return self.get_status()

    def _drain_queue(self) -> int:
        n = 0
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
                self._queue.task_done()
                n += 1
            except queue.Empty:
                break
        return n

    def _ensure_worker(self) -> None:
        if self._worker_thread is not None and self._worker_thread.is_alive():
            return
        self._worker_stop.clear()
        self._worker_thread = threading.Thread(target=self._worker_loop, name="trinetra-shadow-worker", daemon=True)
        self._worker_thread.start()

    def _worker_loop(self) -> None:
        while not self._worker_stop.is_set():
            try:
                first_job = self._queue.get(timeout=0.25)
            except queue.Empty:
                continue

            jobs = [first_job]
            # Drain up to microbatch_size-1 queued windows immediately for vectorized inference
            while len(jobs) < self.microbatch_size and not self._worker_stop.is_set():
                try:
                    jobs.append(self._queue.get_nowait())
                except queue.Empty:
                    break

            try:
                if self.enabled:
                    self._process_queued_microbatch(jobs)
            except Exception as exc:
                self.error_count += len(jobs)
                self.last_error = str(exc)
                self.last_error_ts = time.time()
            finally:
                for _ in jobs:
                    self._queue.task_done()

    def _process_queued_microbatch(self, jobs: list[dict[str, Any]]) -> None:
        """Group queued jobs by domain & run batched forward + single SQLite transaction."""
        if len(jobs) == 1:
            self.evaluate_sync(**jobs[0])
            return

        # Group preserving relative causal order per (domain, replay_session_id)
        grouped: dict[str, list[dict[str, Any]]] = {}
        for job in jobs:
            dom = str(job.get("domain", "pcap_280d"))
            grouped.setdefault(dom, []).append(job)

        for dom, dom_jobs in grouped.items():
            if len(dom_jobs) == 1:
                self.evaluate_sync(**dom_jobs[0])
            else:
                self._evaluate_microbatch_same_domain(dom_jobs)

    # ------------------------------------------------------------------
    # Lazy Integrity-Validated Model Loading (Bounded LRU Cache)
    # ------------------------------------------------------------------

    def _load_preprocessor_cached(self, model_id: str) -> CandidateInferencePreprocessor:
        with self._lock:
            if model_id in self._prep_cache:
                return self._prep_cache[model_id]
            prep = CandidateInferencePreprocessor.from_registry(model_id, self.registry)
            self._prep_cache[model_id] = prep
            return prep

    def _validate_compatibility_cached(self, *, model_id: str, feature_dim: int, domain_key: str) -> None:
        key = (model_id, int(feature_dim), str(domain_key))
        if key in self._compat_verified:
            # Verify entry path did not change at runtime (test fault-injection safety)
            entry = self.registry.get_model(model_id)
            if entry.artifact_present:
                return
        self.registry.validate_compatibility(model_id=model_id, feature_dim=feature_dim, domain=domain_key)
        self._compat_verified.add(key)

    def _load_model_cached(self, model_id: str) -> tuple[torch.nn.Module, str]:
        with self._lock:
            if model_id in self._model_cache:
                self._model_cache.move_to_end(model_id)
                return self._model_cache[model_id]

            entry = self.registry.get_model(model_id)
            ver = self.registry.verify_integrity(model_id)
            ckpt_p = Path(entry.checkpoint_path) if Path(entry.checkpoint_path).is_absolute() else (self.repo_root / entry.checkpoint_path)

            ck = torch.load(ckpt_p, map_location=self.device, weights_only=False)
            arch = entry.architecture
            dim = entry.feature_dim
            cfg = ck.get("config") if isinstance(ck, dict) and isinstance(ck.get("config"), dict) else {}
            if "UncertaintyAwareMultiDomainG3" in arch or cfg.get("arch_class") == "UncertaintyAwareMultiDomainG3":
                mod: torch.nn.Module = UncertaintyAwareMultiDomainG3(
                    state_dim=int(cfg.get("state_dim", dim)),
                    num_domains=int(cfg.get("num_domains", 2 if "joint" in entry.domain else 1)),
                    horizons=tuple(cfg.get("horizons", (1, 3, 5))),
                    hazard_horizons_sec=tuple(cfg.get("hazard_horizons_sec", (30, 60, 120, 300))),
                    hidden_dim=int(cfg.get("hidden_dim", 80)),
                    dropout=float(cfg.get("dropout", 0.15)),
                    use_domain_adapters=bool(cfg.get("use_domain_adapters", True)),
                    use_relative_branch=bool(cfg.get("use_relative_branch", True)),
                    use_uncertainty_head=bool(cfg.get("use_uncertainty_head", True)),
                )
            elif "DomainAwareTemporalG2" in arch or cfg.get("arch_class") == "DomainAwareTemporalG2":
                mod = DomainAwareTemporalG2(
                    state_dim=int(cfg.get("state_dim", dim)),
                    num_domains=int(cfg.get("num_domains", 2 if ("JointA" in arch or "joint" in entry.domain) else 1)),
                    horizons=tuple(cfg.get("horizons", (1, 3, 5))),
                    hidden_dim=int(cfg.get("hidden_dim", 80)),
                    dropout=float(cfg.get("dropout", 0.15)),
                    use_domain_adapters=bool(cfg.get("use_domain_adapters", True)),
                    use_relative_branch=bool(cfg.get("use_relative_branch", True)),
                )
            elif "TemporalContextResidualModel" in arch:
                sd_peek = ck["model_state"] if isinstance(ck, dict) and "model_state" in ck else ck
                hid = int(sd_peek["fusion.0.weight"].shape[0]) if isinstance(sd_peek, dict) and "fusion.0.weight" in sd_peek else int(cfg.get("hidden_dim", 128))
                nblocks = sum(1 for k in sd_peek.keys() if k.startswith("blocks.") and k.endswith(".norm.weight")) if isinstance(sd_peek, dict) else 2
                mod = TemporalContextResidualModel(state_dim=dim, hidden_dim=hid, num_blocks=max(1, nblocks))
            elif "ResidualMLP" in arch or "StateResidualDynamicsModel" in arch:
                sd_peek = ck["model_state"] if isinstance(ck, dict) and "model_state" in ck else ck
                hid = int(sd_peek["input_proj.0.weight"].shape[0]) if isinstance(sd_peek, dict) and "input_proj.0.weight" in sd_peek else int(cfg.get("hidden_dim", 256))
                nblocks = sum(1 for k in sd_peek.keys() if k.startswith("blocks.") and k.endswith(".norm.weight")) if isinstance(sd_peek, dict) else 2
                mod = StateResidualDynamicsModel(state_dim=dim, hidden_dim=hid, num_blocks=max(1, nblocks))
            elif "ForecastHazardFusionTCN" in arch:
                mod = ForecastHazardFusionTCN(state_dim=dim, horizons=(1, 3, 5))
            elif "DomainAwarePredictiveWorldModel" in arch:
                mod = DomainAwarePredictiveWorldModel(state_dim=dim, horizons=(1, 3, 5))
            elif "EventAwareHazardTCN" in arch:
                mod = EventAwareHazardTCN(state_dim=dim, horizons=(1, 3, 5))
            elif "MultiScaleGroupGatedTCN" in arch:
                mod = MultiScaleGroupGatedTCN(state_dim=dim, horizons=(1, 3, 5))
            else:
                raise ModelCompatibilityError(f"Unsupported architecture '{arch}' for shadow PyTorch loader")

            if isinstance(ck, dict) and "model_state" in ck:
                state_dict = ck["model_state"]
            elif isinstance(ck, dict) and "model_state_dict" in ck:
                state_dict = ck["model_state_dict"]
            else:
                state_dict = ck
            mod.load_state_dict(state_dict)
            mod.to(self.device).eval()

            while len(self._model_cache) >= self.max_loaded_models:
                self._model_cache.popitem(last=False)
            self._model_cache[model_id] = (mod, ver["checkpoint_sha256"])
            return mod, ver["checkpoint_sha256"]

    def _load_cand_f_bundle(self) -> dict[str, Any] | None:
        with self._lock:
            if self._cand_f_loaded:
                return self._cand_f_bundle
            try:
                entry = self.registry.get_model("F3_MoE")
                self.registry.verify_integrity("F3_MoE")
                pkl_p = self.repo_root / entry.checkpoint_path
                with pkl_p.open("rb") as fh:
                    self._cand_f_bundle = pickle.load(fh)
                self._cand_f_loaded = True
            except Exception as exc:
                self.last_error = f"Candidate F bundle unavailable: {exc}"
                self.last_error_ts = time.time()
                self._cand_f_bundle = None
            return self._cand_f_bundle

    # ------------------------------------------------------------------
    # Domain Routing & Non-Blocking Replay Observation
    # ------------------------------------------------------------------

    @staticmethod
    def _route_models_for_domain(domain: str) -> dict[str, Any]:
        d = str(domain or "").strip().lower()
        if d == "cse18":
            return {
                "primary_id": "E2_domain_aware_joint_ep1",
                "forecast_id": "D2_cse_cicids2018",
                "domain_key": "cse18",
                "has_wallclock_horizons": True,
                "expected_dim": 280,
                "schema": "v2_280d_symlog",
            }
        if d == "ctu13":
            return {
                "primary_id": "E3_wbce_ctu13",
                "forecast_id": "D4_ctu13_domain_b",
                "domain_key": "ctu13",
                "has_wallclock_horizons": True,
                "expected_dim": 65,
                "schema": "ctu13_native_65d",
            }
        if d == "joint_domain_a":
            return {
                "primary_id": "G3_joint_domain_a",
                "forecast_id": "D2_cse_cicids2018",
                "domain_key": "cse18",
                "reported_domain": "joint_domain_a",
                "has_wallclock_horizons": True,
                "expected_dim": 280,
                "schema": "v2_280d_symlog",
            }
        if d == "production":
            return {
                "primary_id": "prod_world_model",
                "forecast_id": "D1_cicids2017",
                "domain_key": "production",
                "reported_domain": "production",
                "has_wallclock_horizons": False,
                "hazard_disabled_reason": "PRODUCTION_REFERENCE_NO_WALLCLOCK_HAZARD",
                "expected_dim": 280,
                "schema": "prod_280d_std",
            }
        if d in ("cic17", "pcap_280d", "live_280d"):
            is_live = d == "live_280d"
            return {
                "primary_id": "E1_cic17_fusion",
                "forecast_id": "D1_cicids2017",
                "domain_key": "cic17",
                "reported_domain": "live_280d" if is_live else ("pcap_280d" if d == "pcap_280d" else "cic17"),
                "has_wallclock_horizons": False,
                "hazard_disabled_reason": (
                    "UNSUPPORTED_LIVE_DOMAIN_NO_WALLCLOCK_TRAINING"
                    if is_live
                    else "UNSUPPORTED_NO_WALLCLOCK_TIMESTAMPS"
                ),
                "expected_dim": 280,
                "schema": "v2_280d_symlog",
            }
        raise ModelCompatibilityError(f"Unsupported shadow inference domain '{domain}'")

    def _trim_cache_if_low_ram(self) -> int:
        """Proactively trim cached experimental models when host free RAM gets tight."""
        if self._simulated_resource_override is not None:
            ram_gb = float(self._simulated_resource_override.get("ram_free_gb", 4.0))
        else:
            ram_gb = psutil.virtual_memory().available / (1024 ** 3)
        evicted = 0
        if ram_gb < 0.65:
            with self._lock:
                while len(self._model_cache) > 1:
                    self._model_cache.popitem(last=False)
                    evicted += 1
        return evicted

    def _check_resources(self) -> tuple[bool, str]:
        if self._simulated_resource_override is not None:
            ram_gb = float(self._simulated_resource_override.get("ram_free_gb", 4.0))
            gpu_ok = bool(self._simulated_resource_override.get("gpu_ok", True))
            if ram_gb < self.min_free_ram_gb:
                return False, f"Low RAM resource guard triggered ({ram_gb:.2f} GB < {self.min_free_ram_gb:.2f} GB)"
            if not gpu_ok and self.device.type == "cuda":
                return False, "GPU unavailable while CUDA selected"
            return True, "OK"

        ram_gb = psutil.virtual_memory().available / (1024 ** 3)
        if ram_gb < self.min_free_ram_gb:
            return False, f"Low RAM resource guard triggered ({ram_gb:.2f} GB < {self.min_free_ram_gb:.2f} GB)"
        return True, "OK"

    def observe_replay_window_nonblocking(
        self,
        *,
        state_vector: np.ndarray,
        replay_session_id: str,
        source_dataset: str = "pcap_replay",
        domain: str = "pcap_280d",
        observation_ts: float | None = None,
        live_metadata: dict[str, Any] | None = None,
    ) -> bool:
        """Queue a detached read-only state copy when Shadow mode is enabled. Never affects caller."""
        if not self.enabled:
            return False
        try:
            vec_copy = np.array(state_vector, dtype=np.float32, copy=True)
            self._queue.put_nowait({
                "state_input": vec_copy,
                "domain": domain,
                "replay_session_id": replay_session_id,
                "source_dataset": source_dataset,
                "observation_ts": observation_ts,
                "has_valid_timestamps": False if domain in ("cic17", "pcap_280d", "live_280d") else True,
                "live_metadata": dict(live_metadata) if live_metadata else None,
            })
            self._ensure_worker()
            return True
        except queue.Full:
            self.dropped_queue_full += 1
            return False
        except Exception as exc:
            self.error_count += 1
            self.last_error = str(exc)
            return False

    # ------------------------------------------------------------------
    # Core Isolated Evaluation Engine
    # ------------------------------------------------------------------

    def evaluate_sync(
        self,
        *,
        state_input: np.ndarray,
        domain: str,
        replay_session_id: str = "manual_shadow_eval",
        source_dataset: str = "recorded_replay",
        observation_ts: float | None = None,
        has_valid_timestamps: bool | None = None,
        obs_mask: np.ndarray | None = None,
        model_override_id: str | None = None,
        statistical_prob_override: float | None = None,
        observed_host_criticality: float | None = None,
        force_evaluate_when_disabled: bool = False,
        input_stage: str = "raw_state",
        feature_names: list[str] | tuple[str, ...] | None = None,
        live_metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Run isolated shadow preprocessing, statistical baseline, inference, calibration & storage."""
        res_list = self._evaluate_microbatch_same_domain(
            [
                {
                    "state_input": state_input,
                    "domain": domain,
                    "replay_session_id": replay_session_id,
                    "source_dataset": source_dataset,
                    "observation_ts": observation_ts,
                    "has_valid_timestamps": has_valid_timestamps,
                    "obs_mask": obs_mask,
                    "model_override_id": model_override_id,
                    "statistical_prob_override": statistical_prob_override,
                    "observed_host_criticality": observed_host_criticality,
                    "force_evaluate_when_disabled": force_evaluate_when_disabled,
                    "input_stage": input_stage,
                    "feature_names": feature_names,
                    "live_metadata": live_metadata,
                }
            ]
        )
        return res_list[0]

    def _evaluate_microbatch_same_domain(self, jobs: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Vectorized micro-batch execution for 1..microbatch_size jobs under strict guards."""
        if not jobs:
            return []
        t_start = time.perf_counter()
        n_jobs = len(jobs)
        self.total_requests += n_jobs

        first = jobs[0]
        force_eval = bool(first.get("force_evaluate_when_disabled", False))
        if not self.enabled and not force_eval:
            return [
                {
                    "evaluation_status": "SHADOW_DISABLED",
                    "reason": self._emergency_reason or "Shadow intelligence is disabled by default.",
                    "production_unaffected": True,
                    "safe_mode_enforced": True,
                }
                for _ in jobs
            ]

        res_ok, res_msg = self._check_resources()
        if not res_ok:
            self._trim_cache_if_low_ram()
            self.error_count += n_jobs
            self.last_error = res_msg
            return [
                {
                    "evaluation_status": "PAUSED_RESOURCE_GUARD",
                    "model_id": first.get("model_override_id"),
                    "reason": res_msg,
                    "alert_recommendation": AlertLevel.INSUFFICIENT_EVIDENCE.value,
                    "abstention_status": True,
                    "production_unaffected": True,
                    "safe_mode_enforced": True,
                }
                for _ in jobs
            ]
        self._trim_cache_if_low_ram()

        domain = str(first.get("domain", "pcap_280d"))
        try:
            route = self._route_models_for_domain(domain)
            primary_id = str(first.get("model_override_id") or route["primary_id"])
            forecast_id = str(route["forecast_id"])
            exp_dim = int(route["expected_dim"])

            # Integrity, schema, and preprocessor contract enforcement BEFORE any inference
            self._validate_compatibility_cached(
                model_id=primary_id,
                feature_dim=exp_dim,
                domain_key=route["domain_key"],
            )
            prep_main = self._load_preprocessor_cached(primary_id)
            prep_d = prep_main if forecast_id == primary_id else self._load_preprocessor_cached(forecast_id)
            mod_main, mod_sha = self._load_model_cached(primary_id)
            mod_d, _ = self._load_model_cached(forecast_id)

            # Build per-job [8, D] raw windows & masks causally in arrival order
            raw_seqs: list[np.ndarray] = []
            raw_masks: list[np.ndarray] = []
            for job in jobs:
                in_stage = str(job.get("input_stage", "raw_state"))
                if in_stage != "raw_state":
                    raise DoubleTransformationError(
                        f"Refusing double transformation for input_stage='{in_stage}'."
                    )
                prep_main.validate_feature_order(job.get("feature_names"))

                arr = np.asarray(job["state_input"], dtype=np.float32)
                sess_id = str(job.get("replay_session_id", "manual_shadow_eval"))
                if arr.ndim == 1:
                    if len(arr) != exp_dim:
                        raise ModelCompatibilityError(
                            f"Expected {exp_dim}-D state vector for domain '{domain}', got {len(arr)}-D"
                        )
                    with self._lock:
                        dq = self._session_windows.setdefault(sess_id, deque(maxlen=8))
                        dq.append(arr.copy())
                        hist = list(dq)
                    while len(hist) < 8:
                        hist.insert(0, hist[0])
                    x_raw = np.stack(hist, axis=0)
                elif arr.ndim == 2:
                    if arr.shape[1] != exp_dim:
                        raise ModelCompatibilityError(
                            f"Expected (*, {exp_dim}) state sequence for domain '{domain}', got {arr.shape}"
                        )
                    x_raw = arr[-8:]
                    if len(x_raw) < 8:
                        pad = np.repeat(x_raw[:1], 8 - len(x_raw), axis=0)
                        x_raw = np.vstack([pad, x_raw])
                else:
                    raise ModelCompatibilityError(f"Expected 1D or 2D array, got shape {arr.shape}")

                if not np.all(np.isfinite(x_raw)):
                    raise ValueError("Non-finite values (NaN or Inf) detected in shadow telemetry input")

                om = job.get("obs_mask")
                if om is not None:
                    m_raw = np.asarray(om, dtype=np.float32)
                    if m_raw.ndim == 1:
                        m_raw = np.broadcast_to(m_raw[None, :], (8, exp_dim)).copy()
                    elif m_raw.shape != (8, exp_dim):
                        m_raw = np.ones((8, exp_dim), dtype=np.float32)
                else:
                    m_raw = np.ones((8, exp_dim), dtype=np.float32)
                raw_seqs.append(x_raw)
                raw_masks.append(m_raw)

            x_raw_stack = np.stack(raw_seqs, axis=0)  # (B, 8, D)
            m_raw_stack = np.stack(raw_masks, axis=0)  # (B, 8, D)

            # Vectorized training-contract preprocessing across all (B*8) steps
            prep_res = prep_main.transform(
                x_raw_stack.reshape(-1, exp_dim),
                obs_mask=m_raw_stack.reshape(-1, exp_dim),
                input_stage="raw_state",
            )
            x_z = prep_res.transformed.reshape(n_jobs, 8, exp_dim)
            m_eff = prep_res.effective_mask.reshape(n_jobs, 8, exp_dim)

            if prep_d is prep_main:
                x_z_d = x_z
                m_eff_d = m_eff
            else:
                prep_res_d = prep_d.transform(
                    x_raw_stack.reshape(-1, exp_dim),
                    obs_mask=m_raw_stack.reshape(-1, exp_dim),
                    input_stage="raw_state",
                )
                x_z_d = prep_res_d.transformed.reshape(n_jobs, 8, exp_dim)
                m_eff_d = prep_res_d.effective_mask.reshape(n_jobs, 8, exp_dim)

            prov_single = (
                np.array([0.333, 0.0, 1.0, 0.65], dtype=np.float32) if route["domain_key"] == "cic17"
                else (np.array([0.667, 0.5, 1.0, 1.0], dtype=np.float32) if route["domain_key"] == "cse18"
                      else np.array([1.0, 1.0, 1.0, 1.0], dtype=np.float32))
            )
            dt_val = 30.0 if route["domain_key"] == "cse18" else (300.0 if route["domain_key"] == "ctu13" else 0.0)
            prov_batch = np.broadcast_to(prov_single[None, :], (n_jobs, 4)).copy()
            dt_batch = np.full((n_jobs,), dt_val, dtype=np.float32)

            with torch.inference_mode():
                xb = torch.from_numpy(x_z).to(self.device)
                mb = torch.from_numpy(m_eff).to(self.device)
                pb = torch.from_numpy(prov_batch).to(self.device)
                dtb = torch.from_numpy(dt_batch).to(self.device)

                if hasattr(mod_main, "forward_multitask"):
                    out_m = mod_main.forward_multitask(xb, mb, pb, dtb)
                else:
                    k1 = torch.ones((n_jobs,), dtype=torch.long, device=self.device)
                    pred_m, _delta_m = mod_main(xb[:, -1, :], k1, dtb, return_delta=True)
                    out_m = {"mu_future": pred_m.unsqueeze(1)}
                if mod_d is mod_main:
                    out_d = out_m
                elif x_z_d is x_z:
                    out_d = mod_d.forward_multitask(xb, mb, pb, dtb)
                else:
                    out_d = mod_d.forward_multitask(
                        torch.from_numpy(x_z_d).to(self.device),
                        torch.from_numpy(m_eff_d).to(self.device),
                        pb,
                        dtb,
                    )

                if (time.perf_counter() - t_start) > self.inference_timeout_s * max(1, min(4, n_jobs)):
                    raise TimeoutError(f"Shadow inference exceeded timeout {self.inference_timeout_s}s")

                mu1_batch = out_m["mu_future"][:, 0, :].detach().cpu().numpy()
                if "log_sigma" in out_m:
                    sig1_batch = torch.mean(torch.exp(out_m["log_sigma"][:, 0, :]), dim=-1).detach().cpu().numpy()
                else:
                    sig1_batch = np.full((n_jobs,), 0.25, dtype=np.float32)
                d_mu1_batch = out_d["mu_future"][:, 0, :].detach().cpu().numpy()

                if "curr_attack_logit" in out_m:
                    curr_prob_batch = torch.sigmoid(out_m["curr_attack_logit"].reshape(-1)).detach().cpu().numpy()
                else:
                    curr_prob_batch = np.full((n_jobs,), 0.5, dtype=np.float32)

                if "hazard_logits_multi" in out_m:
                    haz_multi_batch = torch.sigmoid(out_m["hazard_logits_multi"]).detach().cpu().numpy()
                elif "hazard_logit" in out_m:
                    h_s = torch.sigmoid(out_m["hazard_logit"].reshape(-1)).detach().cpu().numpy()
                    haz_multi_batch = np.repeat(h_s[:, None], 4, axis=1)
                else:
                    haz_multi_batch = np.zeros((n_jobs, 4), dtype=np.float32)

            # Independent causal statistical baseline over preprocessed z vectors (replaces self-echoing stat_p)
            stat_by_idx: dict[int, Any] = {}
            sess_indices: dict[str, list[int]] = {}
            for idx, job in enumerate(jobs):
                sid = str(job.get("replay_session_id", "manual_shadow_eval"))
                sess_indices.setdefault(sid, []).append(idx)
            for sid, idxs in sess_indices.items():
                sb_list = self._stat_monitor.score_batch(
                    z_curr=x_z[idxs, -1, :],
                    effective_mask=m_eff[idxs, -1, :],
                    session_id=sid,
                )
                for local_i, g_idx in enumerate(idxs):
                    stat_by_idx[g_idx] = sb_list[local_i]

            # Per-item forecast residual, domain compatibility, OOD check & vectorized fusion arrays
            f_scores = np.empty(n_jobs, dtype=np.float64)
            causal_res_arr = np.empty(n_jobs, dtype=np.float64)
            stat_probs = np.empty(n_jobs, dtype=np.float64)
            missing_fracs = np.empty(n_jobs, dtype=np.float64)
            ts_valids: list[bool] = []
            dom_assessments: list[Any] = []

            for i, job in enumerate(jobs):
                sid = str(job.get("replay_session_id", "manual_shadow_eval"))
                curr_z = x_z[i, -1, :]
                mu1 = mu1_batch[i]
                d_mu1 = d_mu1_batch[i]
                sig1 = float(sig1_batch[i])
                f_score = float(np.mean(np.abs(d_mu1 - x_z_d[i, -1, :])))

                with self._lock:
                    prev_pair = self._session_last_pred.get(sid)
                    c_res = float(np.mean(np.abs(curr_z - prev_pair[1]))) if (prev_pair is not None and prev_pair[1].shape == curr_z.shape) else 0.0
                    self._session_last_pred[sid] = (route["domain_key"], mu1.copy())

                f_scores[i] = f_score
                causal_res_arr[i] = c_res
                raw_m_frac = float(1.0 - np.mean(m_raw_stack[i]))
                missing_fracs[i] = raw_m_frac

                stat_override = job.get("statistical_prob_override")
                stat_out = stat_by_idx[i]
                stat_probs[i] = float(stat_override) if stat_override is not None else float(stat_out.statistical_anomaly_score)

                obs_ts = job.get("observation_ts")
                h_ts_flag = job.get("has_valid_timestamps")
                ts_v = bool(route["has_wallclock_horizons"] and (h_ts_flag is not False) and (obs_ts is not None))
                ts_valids.append(ts_v)

                dom_a = self._domain_assessor.assess_row(
                    prep_res=prep_res,
                    z_row=curr_z,
                    effective_mask_row=m_eff[i, -1, :],
                    raw_row=x_raw_stack[i, -1, :],
                    uncertainty=sig1,
                    domain_requested=domain,
                    live_metadata=job.get("live_metadata"),
                )
                dom_assessments.append(dom_a)

            # Batched Candidate F3 Mixture-of-Experts forward pass
            bundle = self._load_cand_f_bundle()
            f3_curr: np.ndarray | None = None
            f3_fut: np.ndarray | None = None
            if bundle is not None and "f3_moe" in bundle:
                f3 = bundle["f3_moe"]
                dcomps = np.array([da.domain_compatibility for da in dom_assessments], dtype=np.float64)
                hvalid = np.array([1.0 if tv else 0.0 for tv in ts_valids], dtype=np.float64)
                X_f, exp_f, _ = build_fusion_matrix(
                    forecast_score=f_scores,
                    causal_hist_residual=causal_res_arr,
                    current_attack_prob=curr_prob_batch.astype(np.float64),
                    hazard_multi=haz_multi_batch.astype(np.float64),
                    stat_clf_prob=stat_probs,
                    forecast_uncertainty=sig1_batch.astype(np.float64),
                    missing_feature_fraction=missing_fracs,
                    domain_compatibility=dcomps,
                    domains=[route["domain_key"]] * n_jobs,
                    hazard_head_valid=hvalid,
                )
                f3_out = f3.predict(X=X_f, experts=exp_f, domains=[route["domain_key"]] * n_jobs)
                f3_curr = np.asarray(f3_out["current_threat_prob"], dtype=np.float64)
                f3_fut = np.asarray(f3_out["future_attack_prob"], dtype=np.float64)

            batch_total_ms = (time.perf_counter() - t_start) * 1000.0
            per_item_ms = batch_total_ms / float(n_jobs)
            self._batch_sizes.append(n_jobs)

            records: list[dict[str, Any]] = []
            for i, job in enumerate(jobs):
                sid = str(job.get("replay_session_id", "manual_shadow_eval"))
                src_ds = str(job.get("source_dataset", "recorded_replay"))
                obs_ts = job.get("observation_ts")
                curr_prob = float(curr_prob_batch[i])
                haz_multi = haz_multi_batch[i]
                sig1 = float(sig1_batch[i])
                mu1 = mu1_batch[i]
                f_score = float(f_scores[i])
                causal_hist_res = float(causal_res_arr[i])
                stat_p = float(stat_probs[i])
                stat_out = stat_by_idx[i]
                dom_a = dom_assessments[i]
                ts_valid = ts_valids[i]
                missing_frac = float(missing_fracs[i])

                cal_probs: dict[str, float] | None = None
                if f3_curr is not None and f3_fut is not None:
                    cal_probs = {
                        "current_threat_prob": float(f3_curr[i]),
                        "future_attack_prob": float(f3_fut[i]) if ts_valid else float(f3_curr[i]),
                    }

                obs_g, pred_g = summarize_canonical_group_deltas(x_z[i, -2, :], x_z[i, -1, :], mu1, m_eff[i, -1, :])
                mh_map = (
                    {
                        "30s": round(float(haz_multi[0]), 6),
                        "60s": round(float(haz_multi[1]), 6),
                        "120s": round(float(haz_multi[2]), 6),
                        "300s": round(float(haz_multi[3]), 6),
                    }
                    if ts_valid
                    else {}
                )

                ri_out = self._risk_engine.assess(
                    RiskIntelligenceInput(
                        forecast_score=f_score,
                        causal_historical_residual=causal_hist_res,
                        current_attack_prob=curr_prob,
                        multi_horizon_hazard_probs=mh_map,
                        statistical_classifier_prob=stat_p,
                        forecast_uncertainty=sig1,
                        missing_feature_fraction=missing_frac,
                        domain_compatibility=dom_a.domain_compatibility,
                        domain_name=route["domain_key"],
                        hazard_head_valid=ts_valid,
                        observed_host_criticality=job.get("observed_host_criticality"),
                        feature_group_deltas=pred_g,
                        observed_group_deltas=obs_g,
                    ),
                    step_idx=self.completed_predictions,
                    session_id=sid,
                    calibrated_model_probs=cal_probs,
                )

                # Enforce non-bypassable domain / OOD abstention gate
                final_abstain = bool(ri_out.abstention_status or dom_a.force_abstain)
                abs_reasons = list(ri_out.explanation.abstention_reasons)
                if dom_a.force_abstain and dom_a.abstain_reason and dom_a.abstain_reason not in abs_reasons:
                    abs_reasons.append(dom_a.abstain_reason)
                final_alert = AlertLevel.INSUFFICIENT_EVIDENCE.value if final_abstain else ri_out.recommended_alert_level

                self._latencies_ms.append(per_item_ms)
                self.completed_predictions += 1
                if final_abstain:
                    self.abstained_count += 1
                if dom_a.ood_detected:
                    self.ood_count += 1

                mu_mean = float(np.mean(mu1))
                half_w = 1.645 * sig1

                exp_dict = ri_out.explanation.to_dict()
                exp_dict["abstention_reasons"] = abs_reasons
                # Clarify model #2 in explanation as independent non-probability statistical baseline
                for cm in exp_dict.get("contributing_models", []):
                    if str(cm.get("model", "")).startswith("StatisticalBaseline"):
                        cm["model"] = "IndependentStatisticalBaseline(MAD+EWMA)"
                        cm["role"] = "non_prob_statistical_anomaly"
                exp_dict["hazard_status"] = "SUPPORTED_WALLCLOCK" if ts_valid else route.get("hazard_disabled_reason", "UNSUPPORTED_NO_WALLCLOCK_TIMESTAMPS")
                exp_dict["ood_detected"] = bool(dom_a.ood_detected)
                exp_dict["ood_score"] = dom_a.ood_score
                exp_dict["compatibility_status"] = dom_a.compatibility_status
                exp_dict["domain_compatibility"] = dom_a.domain_compatibility
                exp_dict["domain_assessment"] = dom_a.to_dict()
                exp_dict["preprocessing"] = prep_res.summary_dict()
                exp_dict["statistical_baseline"] = stat_out.to_dict()
                exp_dict["feature_missing_fraction"] = round(missing_frac, 4)
                exp_dict["microbatch_size"] = n_jobs

                self.last_preprocessing_summary = exp_dict["preprocessing"]
                self.last_domain_assessment = exp_dict["domain_assessment"]

                records.append({
                    "replay_session_id": sid,
                    "source_dataset": src_ds,
                    "domain": route.get("reported_domain", route["domain_key"]),
                    "observation_ts": obs_ts,
                    "model_id": f"{primary_id}+F3_MoE" if cal_probs else primary_id,
                    "model_sha256": mod_sha,
                    "scaler_version": f"{prep_res.contract.schema_version}:{prep_res.contract.scaler_kind}",
                    "feature_schema_version": route["schema"],
                    "current_attack_prob": ri_out.current_threat_prob,
                    "hazard_30s": mh_map.get("30s"),
                    "hazard_60s": mh_map.get("60s"),
                    "hazard_120s": mh_map.get("120s"),
                    "hazard_300s": mh_map.get("300s"),
                    "hazard_status": exp_dict["hazard_status"],
                    "future_attack_prob": ri_out.future_attack_prob if ts_valid else None,
                    "network_anomaly_score": ri_out.network_anomaly_score,
                    "statistical_anomaly_score": stat_p,
                    "forecast_score": round(f_score, 6),
                    "causal_hist_residual": round(causal_hist_res, 6),
                    "uncertainty": round(sig1, 6),
                    "interval_low_mean": round(mu_mean - half_w, 6),
                    "interval_high_mean": round(mu_mean + half_w, 6),
                    "operational_risk": ri_out.operational_risk,
                    "evidence_reliability": ri_out.evidence_reliability,
                    "model_disagreement": ri_out.model_disagreement,
                    "alert_recommendation": final_alert,
                    "abstention_status": final_abstain,
                    "abstention_reason": "; ".join(abs_reasons) or None,
                    "latency_ms": round(per_item_ms, 4),
                    "evaluation_status": "OK_RESEARCH_ONLY",
                    "explanation": exp_dict,
                    "production_unaffected": True,
                    "safe_mode_enforced": True,
                })

            return self.store.record_predictions_batch(records)

        except (ModelCompatibilityError, ArtifactIntegrityError) as exc:
            self.compatibility_failures += n_jobs
            self.error_count += n_jobs
            self.last_error = str(exc)
            self.last_error_ts = time.time()
            self.store.record_control_event(event_type="COMPATIBILITY_OR_INTEGRITY_REJECTED", actor="shadow_service", reason=str(exc), details={"domain": domain})
            return [
                {
                    "evaluation_status": "EVALUATION_REJECTED",
                    "reason": str(exc),
                    "alert_recommendation": AlertLevel.INSUFFICIENT_EVIDENCE.value,
                    "abstention_status": True,
                    "production_unaffected": True,
                }
                for _ in jobs
            ]
        except Exception as exc:
            if n_jobs > 1:
                # Isolate malformed entry inside mixed batch gracefully
                return [self.evaluate_sync(**job) for job in jobs]
            self.error_count += 1
            self.last_error = str(exc)
            self.last_error_ts = time.time()
            return [
                {
                    "evaluation_status": "EVALUATION_ERROR",
                    "reason": str(exc),
                    "alert_recommendation": AlertLevel.INSUFFICIENT_EVIDENCE.value,
                    "abstention_status": True,
                    "production_unaffected": True,
                }
            ]

    # ------------------------------------------------------------------
    # Diagnostics & Health
    # ------------------------------------------------------------------

    def get_status(self) -> dict[str, Any]:
        lats = list(self._latencies_ms)
        bsizes = list(self._batch_sizes)
        vm = psutil.virtual_memory()
        counts = self.store.counts()
        q_sz = self._queue.qsize()
        tot_attempted = self.completed_predictions + self.dropped_queue_full
        cov_pct = round((self.completed_predictions / float(tot_attempted)) * 100.0, 2) if tot_attempted > 0 else 100.0
        return {
            "enabled": self._enabled,
            "effective_active": self.enabled,
            "emergency_locked": self._emergency_locked,
            "emergency_reason": self._emergency_reason,
            "safe_mode_enforced": True,
            "production_isolation_enforced": True,
            "queue_size": q_sz,
            "max_queue_size": self.max_queue_size,
            "queue_utilization_pct": round((q_sz / float(self.max_queue_size)) * 100.0, 2),
            "microbatch_size": self.microbatch_size,
            "mean_microbatch_size": round(float(np.mean(bsizes)), 2) if bsizes else 0.0,
            "loaded_models": list(self._model_cache.keys()),
            "preprocessors_loaded": list(self._prep_cache.keys()),
            "max_loaded_models": self.max_loaded_models,
            "candidate_f_loaded": self._cand_f_loaded,
            "device": str(self.device),
            "total_requests": self.total_requests,
            "completed_predictions": self.completed_predictions,
            "abstained_count": self.abstained_count,
            "ood_count": self.ood_count,
            "error_count": self.error_count,
            "compatibility_failures": self.compatibility_failures,
            "dropped_queue_full": self.dropped_queue_full,
            "coverage_pct": cov_pct,
            "last_error": self.last_error,
            "last_preprocessing": self.last_preprocessing_summary,
            "last_domain_assessment": self.last_domain_assessment,
            "latency_p50_ms": round(float(np.percentile(lats, 50)), 4) if lats else None,
            "latency_p95_ms": round(float(np.percentile(lats, 95)), 4) if lats else None,
            "latency_p99_ms": round(float(np.percentile(lats, 99)), 4) if lats else None,
            "resources": {
                "ram_available_gb": round(vm.available / (1024 ** 3), 2),
                "ram_percent_used": round(float(vm.percent), 1),
                "cpu_percent": psutil.cpu_percent(interval=0.05),
                "disk_free_gb": round(psutil.disk_usage(str(self.repo_root)).free / (1024 ** 3), 2),
                "cuda_available": bool(torch.cuda.is_available()),
            },
            "storage": counts,
        }

    def evaluate_batch(
        self,
        *,
        windows: list[np.ndarray],
        domain: str,
        replay_session_id: str = "batch_shadow",
        source_dataset: str = "batch_eval",
        timestamps: list[float | None] | None = None,
    ) -> list[dict[str, Any]]:
        """Evaluate up to 32 telemetry windows in a single batched forward + DB transaction."""
        ts_list = timestamps or [None] * len(windows)
        jobs = [
            {
                "state_input": win,
                "domain": domain,
                "replay_session_id": replay_session_id,
                "source_dataset": source_dataset,
                "observation_ts": ts_list[idx] if idx < len(ts_list) else None,
            }
            for idx, win in enumerate(windows[:32])
        ]
        return self._evaluate_microbatch_same_domain(jobs)


def compare_replay_vs_live_state_vectors(replay_vec: np.ndarray, live_vec: np.ndarray) -> dict[str, Any]:
    """Verify exact 280-D parity & distribution drift between recorded replay and live encoding."""
    a = np.asarray(replay_vec, dtype=np.float32)
    b = np.asarray(live_vec, dtype=np.float32)
    if a.shape != (280,) or b.shape != (280,):
        raise ModelCompatibilityError(f"Expected (280,) state vectors, got {a.shape} and {b.shape}")
    if not (np.all(np.isfinite(a)) and np.all(np.isfinite(b))):
        raise ValueError("Non-finite entries encountered in state vector parity comparison")
    diff = np.abs(a - b)
    na = float(np.linalg.norm(a))
    nb = float(np.linalg.norm(b))
    cos = float(np.dot(a, b) / (na * nb)) if (na > 1e-9 and nb > 1e-9) else (1.0 if np.allclose(a, b) else 0.0)
    return {
        "dimension": 280,
        "exact_match": bool(np.allclose(a, b, atol=1e-5)),
        "max_abs_diff": round(float(np.max(diff)), 6),
        "mean_abs_diff": round(float(np.mean(diff)), 6),
        "l2_drift": round(float(np.linalg.norm(a - b)), 6),
        "cosine_similarity": round(cos, 6),
        "group_mae": {
            "continuous_150d": round(float(np.mean(diff[:150])), 6),
            "tcp_flags_48d": round(float(np.mean(diff[150:198])), 6),
            "shape_66d": round(float(np.mean(diff[198:264])), 6),
            "endpoint_6d": round(float(np.mean(diff[264:270])), 6),
            "macro_10d": round(float(np.mean(diff[270:280])), 6),
        },
    }


shadow_intelligence_service = ShadowIntelligenceService()
