"""Causal Sequence Index Dataset, Leakage-Free Partitions & Frozen Acceptance Criteria.

Implements Phase 6.1.2 Tasks 6, 7, 8, and 11:
- CausalSequenceIndexDataset: zero-duplication PyTorch index wrapper over memmap/array states
  supporting context T=8, horizons k=(1, 3, 5), and multi-scale time/event cadences.
- MultiProtocolPartitioner: Protocols A-E with (T - 1) + k_max boundary buffers, unseen
  attack holdouts, cross-dataset isolation, and Domain A (280-D) / Domain B (65-D/31-D) separation.
- audit_split_leakage: cross-split SHA-256 near-duplicate detection on canonical normalized windows.
- FROZEN_PHASE6_BASELINE_AND_ACCEPTANCE_CONFIG: pre-registered baselines & acceptance gates.
"""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass
from typing import Any, Iterable, Sequence

import numpy as np
import torch
from torch.utils.data import Dataset

from ..network_state.state_schema import STATE_FEATURE_DIM


@dataclass(frozen=True, slots=True)
class SequenceSpec:
    """Temporal sequence generation parameters with strict causality guarantees."""

    context_len: int = 8
    horizons: tuple[int, ...] = (1, 3, 5)
    pre_onset_horizon_sec: float = 300.0

    @property
    def max_horizon(self) -> int:
        return max(self.horizons)

    @property
    def boundary_buffer(self) -> int:
        return (self.context_len - 1) + self.max_horizon


def build_split_anchors(
    split_start: int,
    split_end: int,
    spec: SequenceSpec,
) -> np.ndarray:
    """Compute exact valid anchor indices inside [split_start, split_end) without leakage.

    Guarantees both:
    - Past window [pos - T + 1, pos + 1) >= split_start
    - Future target pos + k_max < split_end
    """
    a_start = int(split_start) + int(spec.context_len) - 1
    a_end = int(split_end) - int(spec.max_horizon)
    if a_end <= a_start:
        return np.empty(0, dtype=np.int64)
    return np.arange(a_start, a_end, dtype=np.int64)


class CausalSequenceIndexDataset(Dataset):
    """Memory-efficient PyTorch Dataset indexing contiguous [N, D] states lazily.

    Never duplicates overlapping [N, T, D] context sequences on disk or in RAM.
    Enforces that pre-onset hazard targets carry valid_mask=1.0 ONLY for eligible
    timestamped observations (time_unit == 'seconds' and not inside active attacks).
    """

    def __init__(
        self,
        *,
        z_states: np.ndarray,
        masks: np.ndarray,
        provenance: np.ndarray,
        labels: np.ndarray,
        anchors: np.ndarray,
        delta_t_sec: float,
        time_unit: str,
        hazard_targets: np.ndarray | None = None,
        hazard_eligible: np.ndarray | None = None,
        spec: SequenceSpec | None = None,
    ) -> None:
        super().__init__()
        self.spec = spec or SequenceSpec()
        self.z_states = z_states
        self.masks = masks
        self.provenance = provenance
        self.labels = labels
        self.anchors = np.asarray(anchors, dtype=np.int64)
        self.delta_t_sec = float(max(0.0, delta_t_sec))
        self.time_unit = str(time_unit)

        n = len(z_states)
        if hazard_targets is not None and hazard_eligible is not None and self.time_unit == "seconds":
            self.hazard_targets = np.asarray(hazard_targets, dtype=np.float32)
            self.hazard_valid = np.asarray(hazard_eligible, dtype=np.float32)
        else:
            self.hazard_targets = np.zeros(n, dtype=np.float32)
            self.hazard_valid = np.zeros(n, dtype=np.float32)

    def __len__(self) -> int:
        return int(len(self.anchors))

    def __getitem__(self, idx: int) -> dict[str, torch.Tensor]:
        a = int(self.anchors[idx])
        t_len = self.spec.context_len
        seq_start = a - t_len + 1
        seq_end = a + 1

        x_seq = np.array(self.z_states[seq_start:seq_end], dtype=np.float32, copy=True)
        m_seq = np.array(self.masks[seq_start:seq_end], dtype=np.float32, copy=True)
        prov = np.array(self.provenance[a], dtype=np.float32, copy=True)

        k_idx = np.array([a + k for k in self.spec.horizons], dtype=np.int64)
        y_fut = np.array(self.z_states[k_idx], dtype=np.float32, copy=True)
        y_mask = np.array(self.masks[k_idx], dtype=np.float32, copy=True)

        return {
            "x_seq": torch.from_numpy(x_seq),
            "mask_seq": torch.from_numpy(m_seq),
            "provenance": torch.from_numpy(prov),
            "y_future": torch.from_numpy(y_fut),
            "y_mask": torch.from_numpy(y_mask),
            "y_curr": torch.tensor(float(self.labels[a] > 0), dtype=torch.float32),
            "y_hazard": torch.tensor(float(self.hazard_targets[a]), dtype=torch.float32),
            "hazard_valid": torch.tensor(float(self.hazard_valid[a]), dtype=torch.float32),
            "delta_t": torch.tensor(self.delta_t_sec, dtype=torch.float32),
        }

    def get_batch(self, indices: list[int] | np.ndarray) -> dict[str, torch.Tensor]:
        """Vectorized batch fetch matching default_collate([__getitem__(i) ...]) identically."""
        idx_arr = np.asarray(indices, dtype=np.int64)
        a = self.anchors[idx_arr]
        t_len = self.spec.context_len
        seq_idx = a[:, None] + np.arange(-t_len + 1, 1, dtype=np.int64)[None, :]
        fut_idx = a[:, None] + np.asarray(self.spec.horizons, dtype=np.int64)[None, :]

        x_seq = np.ascontiguousarray(self.z_states[seq_idx], dtype=np.float32)
        m_seq = np.ascontiguousarray(self.masks[seq_idx], dtype=np.float32)
        prov = np.ascontiguousarray(self.provenance[a], dtype=np.float32)
        y_fut = np.ascontiguousarray(self.z_states[fut_idx], dtype=np.float32)
        y_mask = np.ascontiguousarray(self.masks[fut_idx], dtype=np.float32)
        y_curr = (np.asarray(self.labels[a]) > 0).astype(np.float32)
        y_haz = np.ascontiguousarray(self.hazard_targets[a], dtype=np.float32)
        haz_v = np.ascontiguousarray(self.hazard_valid[a], dtype=np.float32)
        dt = np.full(len(a), self.delta_t_sec, dtype=np.float32)

        return {
            "x_seq": torch.from_numpy(x_seq),
            "mask_seq": torch.from_numpy(m_seq),
            "provenance": torch.from_numpy(prov),
            "y_future": torch.from_numpy(y_fut),
            "y_mask": torch.from_numpy(y_mask),
            "y_curr": torch.from_numpy(y_curr),
            "y_hazard": torch.from_numpy(y_haz),
            "hazard_valid": torch.from_numpy(haz_v),
            "delta_t": torch.from_numpy(dt),
        }


class MultiProtocolPartitioner:
    """Reproducible partition manager covering Protocols A-E across Domains A & B."""

    DOMAIN_A_DATASET_NAME = "DomainA_CICFlowMeter_280D"
    DOMAIN_B_DATASET_NAME = "DomainB_ArgusNetFlow_65D_31D"

    CSE2018_DAY_SPLITS: dict[str, str] = {
        "Wednesday-14-02-2018": "train",
        "Thursday-15-02-2018": "train",
        "Friday-16-02-2018": "train",
        "Thursday-22-02-2018": "val",
        "Thuesday-20-02-2018": "val",
        "Friday-23-02-2018": "known_test",
        "Wednesday-21-02-2018": "known_test",
        "Wednesday-28-02-2018": "unseen_test",
        "Thursday-01-03-2018": "unseen_test",
        "Friday-02-03-2018": "unseen_test",
    }

    CTU13_SCENARIO_SPLITS: dict[str, str] = {
        "scenario_1": "train",
        "scenario_2": "train",
        "scenario_3": "train",
        "scenario_6": "train",
        "scenario_8": "train",
        "scenario_4": "val",
        "scenario_13": "val",
        "scenario_5": "known_test",
        "scenario_9": "known_test",
        "scenario_10": "known_test",
        "scenario_11": "known_test",
        "scenario_7": "unseen_test",   # Sogou held out unseen
        "scenario_12": "unseen_test",  # NSIS.ay held out unseen
    }

    def __init__(self, seed: int = 42, spec: SequenceSpec | None = None) -> None:
        from ..evaluation.cicids2017_partitions import CicIds2017PartitionManager

        self.seed = int(seed)
        self.spec = spec or SequenceSpec()
        self._cic17_mgr = CicIds2017PartitionManager(random_seed=self.seed)

    def build_domain_a_cic17_protocol_a(self, session_counts: dict[str, int]) -> dict[str, Any]:
        """Reuse CicIds2017PartitionManager with T=8 and k in (1, 3, 5) boundary gap."""
        return self._cic17_mgr.generate_protocol_a_temporal_split(
            session_row_counts=session_counts,
            train_ratio=0.70,
            val_ratio=0.15,
            test_ratio=0.15,
            window_size=self.spec.context_len,
            max_horizon=self.spec.max_horizon,
            horizons=list(self.spec.horizons),
        )

    def build_all_protocol_specs(
        self,
        *,
        cic17_session_counts: dict[str, int],
        cic18_session_counts: dict[str, int],
        ctu13_scenario_counts: dict[str, int],
    ) -> dict[str, Any]:
        """Generate unified leakage-free partition manifest for Protocols A through E."""
        proto_a = self.build_domain_a_cic17_protocol_a(cic17_session_counts)
        proto_c_17 = self._cic17_mgr.generate_protocol_c_unseen_split()

        cse_split_summary: dict[str, list[str]] = {"train": [], "val": [], "known_test": [], "unseen_test": []}
        for sess in cic18_session_counts:
            role = self.CSE2018_DAY_SPLITS.get(sess, "unseen_test")
            cse_split_summary.setdefault(role, []).append(sess)

        ctu_split_summary: dict[str, list[str]] = {"train": [], "val": [], "known_test": [], "unseen_test": []}
        for scen in ctu13_scenario_counts:
            role = self.CTU13_SCENARIO_SPLITS.get(scen, "unseen_test")
            ctu_split_summary.setdefault(role, []).append(scen)

        return {
            "seed": self.seed,
            "sequence_spec": asdict(self.spec),
            "domain_isolation": {
                "domain_a": "CIC-IDS2017 + CSE-CIC-IDS2018 (280-D CICFlowMeter canonical states)",
                "domain_b": "CTU-13 (65-D 30s bins / 31-D flow/host Argus NetFlow; NEVER merged into 280-D)",
            },
            "protocols": {
                "protocol_a_within_dataset_forecasting": proto_a,
                "protocol_b_classification_and_rare_preservation": {
                    "strategy": "Stratified/chronological split retaining rare families (<100 obs: Heartbleed, Web Sql Injection, Infiltration) with focal/class weighting",
                    "scaler_fit_scope": "train_only",
                },
                "protocol_c_unseen_attack_family": {
                    "domain_a_cic17": proto_c_17,
                    "domain_a_cse18_unseen_days": cse_split_summary.get("unseen_test", []),
                    "domain_b_ctu13_unseen_scenarios": ctu_split_summary.get("unseen_test", []),
                },
                "protocol_d_cross_dataset_generalization": {
                    "experiments": [
                        "Train(CIC-2017 Proto A) -> ZeroShot(CSE-2018 W=20 & 30sBins)",
                        "Train(CIC-2017 + CSE-2018 Train Days) -> KnownTest(21-02, 23-02) & UnseenTest(28-02, 01-03, 02-03)",
                    ],
                    "cross_domain_boundary": "CTU-13 evaluated exclusively in Domain B NetFlow branch",
                },
                "protocol_e_pre_onset_event_forecasting": {
                    "eligible_timestamped_datasets": ["CSE-CIC-IDS2018 (12H repaired POSIX)", "CTU-13 (Argus microsecond POSIX)"],
                    "excluded_timestamp_less_datasets": ["CIC-IDS2017 archive.zip (window_step only; hazard_valid=0.0)"],
                    "horizon_seconds": self.spec.pre_onset_horizon_sec,
                    "cse18_splits": cse_split_summary,
                    "ctu13_splits": ctu_split_summary,
                },
            },
        }


def compute_window_hazard_targets(
    series: Any,
    horizon_sec: float = 300.0,
) -> tuple[np.ndarray, np.ndarray, int]:
    """Derive causal pre-onset hazard target arrays ONLY for wall-clock series."""
    from .event_registry import build_attack_event_registry, build_pre_onset_targets
    n = len(series.obs_timestamps)
    if series.time_unit != "seconds" or n == 0:
        return np.zeros(n, dtype=np.float32), np.zeros(n, dtype=bool), 0

    events = build_attack_event_registry(series, merge_gap=300.0)
    targets = build_pre_onset_targets(series, events, horizons=[float(horizon_sec)])
    y_haz = targets.y_future[float(horizon_sec)].astype(np.float32)
    elig = targets.pre_onset_eligible[float(horizon_sec)]
    return y_haz, elig, len(events)


def audit_split_leakage(
    *,
    z_states: np.ndarray,
    train_anchors: Sequence[int],
    eval_anchors: Sequence[int],
    seq_len: int = 8,
    max_horizon: int = 5,
    max_eval_sample: int = 5000,
    quant_decimals: int = 4,
) -> dict[str, Any]:
    """Verify zero index/window boundary overlap and check SHA-256 near-duplicate windows."""
    tr_idx = np.asarray(train_anchors, dtype=np.int64)
    ev_idx = np.asarray(eval_anchors, dtype=np.int64)

    # 1. Exact index interval disjointness including context & horizon spans
    tr_covered: set[int] = set()
    for a in tr_idx:
        tr_covered.update(range(int(a) - seq_len + 1, int(a) + max_horizon + 1))

    index_boundary_collisions = 0
    for a in ev_idx:
        ev_span = range(int(a) - seq_len + 1, int(a) + max_horizon + 1)
        if any(p in tr_covered for p in ev_span):
            index_boundary_collisions += 1

    # 2. Content SHA-256 near-duplicate audit between Train and Eval normalized windows
    def _hash_win(anchor: int) -> str:
        w = np.round(z_states[anchor - seq_len + 1 : anchor + 1], decimals=quant_decimals).astype(np.float32)
        return hashlib.sha256(w.tobytes()).hexdigest()

    tr_sample = tr_idx[:max_eval_sample]
    ev_sample = ev_idx[:max_eval_sample]
    tr_hashes = {_hash_win(int(a)) for a in tr_sample}
    ev_hashes = [_hash_win(int(a)) for a in ev_sample]
    dup_hits = sum(1 for h in ev_hashes if h in tr_hashes)

    return {
        "train_anchors": int(len(tr_idx)),
        "eval_anchors": int(len(ev_idx)),
        "seq_len": int(seq_len),
        "max_horizon": int(max_horizon),
        "index_boundary_collisions": int(index_boundary_collisions),
        "boundary_isolated": index_boundary_collisions == 0,
        "hashed_train_windows": int(len(tr_hashes)),
        "hashed_eval_windows": int(len(ev_hashes)),
        "quant_decimals": int(quant_decimals),
        "cross_split_exact_hash_collisions": int(dup_hits),
        "cross_split_collision_rate": round(float(dup_hits) / max(1, len(ev_hashes)), 6),
    }


FROZEN_PHASE6_BASELINE_AND_ACCEPTANCE_CONFIG: dict[str, Any] = {
    "frozen_at_phase": "6.1.2",
    "baselines": [
        "Persistence",
        "MeanStateBaseline",
        "StateResidualDynamicsModel_Production_v1",
        "GRUDynamicsWorldModel",
        "GRUAttentionDynamicsWorldModel",
        "TemporalContextResidualModel_CandidateC",
        "MultiScaleGroupGatedTCN_CandidateD",
    ],
    "evaluation_metrics": {
        "forecasting": ["MAE", "MSE", "HuberLoss", "GainVsPersistencePct"],
        "classification_and_detection": [
            "ROC_AUC",
            "PR_AUC",
            "Precision",
            "Recall",
            "Macro_F1",
            "FalseWarningsPer1kBenign",
        ],
        "event_and_pre_onset": [
            "EventRecall",
            "MedianWarningLeadTimeSec",
            "ValidationECECalibration",
            "UnseenAttackFamilyRecall",
            "CrossDatasetZeroShotMAE",
        ],
        "runtime_efficiency": [
            "InferenceLatencyP50Ms",
            "InferenceLatencyP95Ms",
            "InferenceLatencyP99Ms",
        ],
    },
    "acceptance_gates": {
        "max_model_parameters": 500_000,
        "cic2017_z_mae_target": 0.220,
        "cse2018_30s_bins_gain_vs_persistence_pct": "> 0.0",
        "protocol_c_botnet_roc_auc_min": 0.70,
        "protocol_c_botnet_pr_auc_min": 0.25,
        "false_warnings_per_1k_benign_max": 5.0,
        "validation_ece_max": 0.05,
        "conformal_90pct_shift_coverage_min": 0.85,
        "latency_p99_ms_max": 5.0,
        "negative_control_permutation_roc_auc_band": [0.45, 0.55],
    },
}
