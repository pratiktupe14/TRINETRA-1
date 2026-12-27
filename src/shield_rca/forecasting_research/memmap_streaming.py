"""Memory-Efficient Float32 Memmap Streaming & Versioned Research Preprocessor v2.0.

Implements:
1. MemmapStateStore: Disk-backed float32 state + binary observability mask + metadata
   store with checkpointed session resume (no overlapping window tensor duplication).
2. ResearchFeaturePreprocessorV2: Monotonic symlog transform, streaming Welford stats
   fitted strictly on training slices, missing-feature masks, constant-feature guards,
   and explicit collector provenance / protocol-uncertainty metadata.
3. Domain-isolated streaming ingestion helpers reusing existing CIC-2017, CSE-2018,
   and CTU-13 adapters cleanly without mixing 65-D/31-D NetFlow into 280-D states.
"""

from __future__ import annotations

import gc
import json
import os
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from ..network_state.state_schema import STATE_FEATURE_DIM


def atomic_write_json(path: Path | str, payload: Any) -> None:
    """Write JSON atomically via same-directory temporary file + os.replace."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    with open(tmp_path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp_path, target)

# Collector provenance identifiers (explicit domain & time-axis semantics)
COLLECTOR_CIC2017_FLOW_INDEX = 1
COLLECTOR_CIC2018_WALLCLOCK_12H_REPAIRED = 2
COLLECTOR_CTU13_ARGUS_WALLCLOCK = 3
COLLECTOR_PCAP_REPLAY = 4


def symlog_transform(x: np.ndarray, clip_abs: float = 1e12) -> np.ndarray:
    """Apply finite clipping followed by monotonic signed log compression."""
    arr = np.nan_to_num(x, nan=0.0, posinf=clip_abs, neginf=-clip_abs).astype(np.float64)
    arr = np.clip(arr, -clip_abs, clip_abs)
    return (np.sign(arr) * np.log1p(np.abs(arr))).astype(np.float32)


@dataclass(slots=True)
class SessionSliceMeta:
    """Recorded start/end offset of a single session inside a MemmapStateStore."""

    session_id: str
    dataset: str
    domain: str
    collector_id: int
    time_unit: str
    dt_bin_sec: float
    start_row: int
    end_row: int
    positive_rows: int
    protocol_known_fraction: float


class MemmapStateStore:
    """Disk-backed float32 base-state memmap store with checkpointed session recovery."""

    def __init__(self, store_dir: Path | str, domain: str, state_dim: int, capacity_rows: int) -> None:
        self.store_dir = Path(store_dir)
        self.store_dir.mkdir(parents=True, exist_ok=True)
        self.domain = str(domain)
        self.state_dim = int(state_dim)
        self.capacity_rows = int(capacity_rows)

        if self.domain.upper().startswith("CTU13") and self.state_dim == STATE_FEATURE_DIM:
            raise ValueError("Refusing to create a 280-D store for CTU-13 NetFlow domain.")

        self.states_path = self.store_dir / "states.f32.mmap"
        self.masks_path = self.store_dir / "masks.f32.mmap"
        self.labels_path = self.store_dir / "labels.i64.mmap"
        self.timestamps_path = self.store_dir / "timestamps.f64.mmap"
        self.provenance_path = self.store_dir / "provenance.i32.mmap"
        self.checkpoint_path = self.store_dir / "checkpoint.json"
        self.categories_path = self.store_dir / "categories.jsonl"

        self.row_cursor: int = 0
        self.sessions: list[SessionSliceMeta] = []
        self.completed_sessions: set[str] = set()

        mode = "r+" if self.checkpoint_path.exists() and self.states_path.exists() else "w+"
        if mode == "r+":
            ckpt = json.loads(self.checkpoint_path.read_text(encoding="utf-8"))
            self.capacity_rows = max(self.capacity_rows, int(ckpt["capacity_rows"]))
            self.row_cursor = int(ckpt["row_cursor"])
            self.sessions = [SessionSliceMeta(**s) for s in ckpt.get("sessions", [])]
            self.completed_sessions = {s.session_id for s in self.sessions}

        self.states_mm = np.memmap(self.states_path, dtype=np.float32, mode=mode, shape=(self.capacity_rows, self.state_dim))
        self.masks_mm = np.memmap(self.masks_path, dtype=np.float32, mode=mode, shape=(self.capacity_rows, self.state_dim))
        self.labels_mm = np.memmap(self.labels_path, dtype=np.int64, mode=mode, shape=(self.capacity_rows,))
        self.timestamps_mm = np.memmap(self.timestamps_path, dtype=np.float64, mode=mode, shape=(self.capacity_rows,))
        self.provenance_mm = np.memmap(self.provenance_path, dtype=np.int32, mode=mode, shape=(self.capacity_rows,))

    def append_session(
        self,
        *,
        session_id: str,
        dataset: str,
        collector_id: int,
        time_unit: str,
        dt_bin_sec: float,
        states: np.ndarray,
        masks: np.ndarray,
        labels: np.ndarray,
        timestamps: np.ndarray,
        categories: list[str],
        protocol_known_fraction: float = 1.0,
    ) -> SessionSliceMeta | None:
        """Append one causal session slice atomically and update checkpoint on disk."""
        if session_id in self.completed_sessions:
            return None

        n = len(states)
        if n == 0:
            self.completed_sessions.add(session_id)
            self._save_checkpoint()
            return None
        if states.shape != (n, self.state_dim) or masks.shape != (n, self.state_dim):
            raise ValueError(f"Shape mismatch appending {session_id}: states={states.shape}, masks={masks.shape}, expected D={self.state_dim}")
        if self.row_cursor + n > self.capacity_rows:
            raise MemoryError(
                f"Memmap capacity exceeded appending {session_id}: need {self.row_cursor + n} > {self.capacity_rows}"
            )

        s0, s1 = self.row_cursor, self.row_cursor + n
        clean_states = np.nan_to_num(states, nan=0.0, posinf=1e12, neginf=-1e12).astype(np.float32)
        clean_masks = np.clip(np.nan_to_num(masks, nan=0.0, posinf=1.0, neginf=0.0), 0.0, 1.0).astype(np.float32)

        self.states_mm[s0:s1] = clean_states
        self.masks_mm[s0:s1] = clean_masks
        self.labels_mm[s0:s1] = np.asarray(labels, dtype=np.int64)
        self.timestamps_mm[s0:s1] = np.asarray(timestamps, dtype=np.float64)
        self.provenance_mm[s0:s1] = int(collector_id)

        with open(self.categories_path, "a", encoding="utf-8") as fh:
            for idx, cat in enumerate(categories):
                fh.write(json.dumps({"row": s0 + idx, "session": session_id, "category": str(cat)}) + "\n")

        meta = SessionSliceMeta(
            session_id=session_id,
            dataset=dataset,
            domain=self.domain,
            collector_id=int(collector_id),
            time_unit=time_unit,
            dt_bin_sec=float(dt_bin_sec),
            start_row=s0,
            end_row=s1,
            positive_rows=int(np.sum(np.asarray(labels) > 0)),
            protocol_known_fraction=round(float(protocol_known_fraction), 6),
        )
        self.row_cursor = s1
        self.sessions.append(meta)
        self.completed_sessions.add(session_id)
        self.flush()
        self._save_checkpoint()
        return meta

    def flush(self) -> None:
        """Flush all memmap buffers to D: storage."""
        for mm in (self.states_mm, self.masks_mm, self.labels_mm, self.timestamps_mm, self.provenance_mm):
            mm.flush()

    def _save_checkpoint(self) -> None:
        payload = {
            "domain": self.domain,
            "state_dim": self.state_dim,
            "capacity_rows": self.capacity_rows,
            "row_cursor": self.row_cursor,
            "updated_at_utc": datetime.now(timezone.utc).isoformat(),
            "sessions": [asdict(s) for s in self.sessions],
        }
        atomic_write_json(self.checkpoint_path, payload)

    def read_views(self) -> dict[str, np.ndarray]:
        """Return zero-copy sliced memmap views over committed rows [0:row_cursor]."""
        n = self.row_cursor
        return {
            "states": self.states_mm[:n],
            "masks": self.masks_mm[:n],
            "labels": self.labels_mm[:n],
            "timestamps": self.timestamps_mm[:n],
            "provenance": self.provenance_mm[:n],
        }


class ResearchFeaturePreprocessorV2:
    """Versioned v2.0 preprocessor: symlog + train-only masked Welford scaling + provenance.

    Strictly fits running moments ONLY on observed values (mask > 0.5) inside designated
    training slices, preventing validation/test contamination and zero-variance NaNs.
    """

    SCHEMA_VERSION = "2.0.0-research"

    def __init__(self, feature_dim: int, *, use_symlog: bool = True, clip_z: float = 12.0) -> None:
        self.feature_dim = int(feature_dim)
        self.use_symlog = bool(use_symlog)
        self.clip_z = float(clip_z)

        self._count = np.zeros(self.feature_dim, dtype=np.float64)
        self._mean = np.zeros(self.feature_dim, dtype=np.float64)
        self._m2 = np.zeros(self.feature_dim, dtype=np.float64)
        self._fitted = False

        self.mean_ = np.zeros(self.feature_dim, dtype=np.float32)
        self.scale_ = np.ones(self.feature_dim, dtype=np.float32)
        self.constant_mask_ = np.zeros(self.feature_dim, dtype=bool)
        self.train_rows_fitted = 0

    def _pretransform(self, x: np.ndarray) -> np.ndarray:
        arr = np.nan_to_num(x, nan=0.0, posinf=1e12, neginf=-1e12).astype(np.float32)
        return symlog_transform(arr) if self.use_symlog else arr

    def partial_fit(self, x_train: np.ndarray, mask_train: np.ndarray | None = None) -> "ResearchFeaturePreprocessorV2":
        """Incrementally update masked Welford statistics on training chunks only."""
        if len(x_train) == 0:
            return self
        if x_train.shape[1] != self.feature_dim:
            raise ValueError(f"Expected feature_dim={self.feature_dim}, got {x_train.shape[1]}")

        vals = self._pretransform(x_train).astype(np.float64)
        obs = (
            (np.nan_to_num(mask_train, nan=0.0) > 0.5)
            if mask_train is not None
            else np.ones_like(vals, dtype=bool)
        )

        # Masked parallel Welford merge per batch
        batch_n = np.sum(obs, axis=0).astype(np.float64)
        valid_cols = batch_n > 0
        if np.any(valid_cols):
            masked_vals = np.where(obs, vals, 0.0)
            batch_mean = np.zeros(self.feature_dim, dtype=np.float64)
            batch_mean[valid_cols] = np.sum(masked_vals[:, valid_cols], axis=0) / batch_n[valid_cols]
            diffs = np.where(obs, vals - batch_mean[None, :], 0.0)
            batch_m2 = np.sum(diffs * diffs, axis=0)

            tot_n = self._count + batch_n
            delta = batch_mean - self._mean
            update_mask = valid_cols & (tot_n > 0)
            self._mean[update_mask] = (
                self._mean[update_mask] + delta[update_mask] * (batch_n[update_mask] / tot_n[update_mask])
            )
            self._m2[update_mask] = (
                self._m2[update_mask]
                + batch_m2[update_mask]
                + (delta[update_mask] ** 2) * (self._count[update_mask] * batch_n[update_mask] / tot_n[update_mask])
            )
            self._count = tot_n

        self.train_rows_fitted += int(len(x_train))
        self.finalize_stats()
        return self

    def finalize_stats(self) -> None:
        """Compute safe means, unit-clamped constant stds, and zero-observation fallbacks."""
        var = np.where(self._count > 1.0, self._m2 / np.maximum(self._count, 1.0), 1.0)
        std = np.sqrt(np.maximum(var, 0.0))
        self.constant_mask_ = (std < 1e-6) | (self._count <= 1.0)
        safe_std = np.where(self.constant_mask_, 1.0, std)
        self.mean_ = np.where(self._count > 0, self._mean, 0.0).astype(np.float32)
        self.scale_ = safe_std.astype(np.float32)
        self._fitted = self.train_rows_fitted > 0

    def transform(self, x: np.ndarray, mask: np.ndarray | None = None) -> np.ndarray:
        """Transform states cleanly, zeroing missing entries where mask == 0."""
        if not self._fitted:
            raise RuntimeError("ResearchFeaturePreprocessorV2 must be fitted on training data before transform().")
        vals = self._pretransform(x)
        z = (vals - self.mean_[None, :]) / self.scale_[None, :]
        z = np.clip(np.nan_to_num(z, nan=0.0, posinf=self.clip_z, neginf=-self.clip_z), -self.clip_z, self.clip_z)
        if mask is not None:
            m = np.where(np.nan_to_num(mask, nan=0.0) > 0.5, 1.0, 0.0).astype(np.float32)
            z = z * m
        return z.astype(np.float32)

    @staticmethod
    def build_provenance_vector(
        collector_id: int,
        dt_bin_sec: float,
        masks: np.ndarray,
        protocol_known_fraction: float = 1.0,
    ) -> np.ndarray:
        """Build 4-D provenance context per sample: [collector_norm, log_dt, obs_ratio, proto_cert]."""
        obs_ratio = np.mean(np.clip(masks, 0.0, 1.0), axis=-1).astype(np.float32)
        n = len(obs_ratio)
        prov = np.empty((n, 4), dtype=np.float32)
        prov[:, 0] = float(collector_id) / 4.0
        prov[:, 1] = float(np.log1p(max(0.0, dt_bin_sec)))
        prov[:, 2] = obs_ratio
        prov[:, 3] = float(np.clip(protocol_known_fraction, 0.0, 1.0))
        return prov

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.SCHEMA_VERSION,
            "feature_dim": self.feature_dim,
            "use_symlog": self.use_symlog,
            "clip_z": self.clip_z,
            "train_rows_fitted": self.train_rows_fitted,
            "constant_feature_count": int(np.sum(self.constant_mask_)),
            "count": self._count.tolist(),
            "mean": self.mean_.tolist(),
            "scale": self.scale_.tolist(),
            "constant_mask": self.constant_mask_.tolist(),
        }

    def save(self, path: Path | str) -> None:
        atomic_write_json(path, self.to_dict())

    @classmethod
    def load(cls, path: Path | str) -> "ResearchFeaturePreprocessorV2":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        obj = cls(int(data["feature_dim"]), use_symlog=bool(data["use_symlog"]), clip_z=float(data["clip_z"]))
        obj.train_rows_fitted = int(data["train_rows_fitted"])
        obj._count = np.asarray(data["count"], dtype=np.float64)
        obj.mean_ = np.asarray(data["mean"], dtype=np.float32)
        obj.scale_ = np.asarray(data["scale"], dtype=np.float32)
        obj.constant_mask_ = np.asarray(data["constant_mask"], dtype=bool)
        obj._fitted = obj.train_rows_fitted > 0
        return obj


class StagedDatasetMaterializer:
    """Resumable per-stage corpus materializer (Stage A: CIC-17, Stage B: CSE-18, Stage C: CTU-13).

    Commits one session/scenario shard at a time into disk-backed D: float32 memmaps with
    ResourceMonitor checks, adaptive chunksize, atomic checkpoint.json updates, and strict
    Domain A (280-D) vs Domain B (65-D) schema separation.
    """

    def __init__(self, output_root: Path | str, *, full_corpus_mode: bool = True) -> None:
        from .resource_preflight import ResourceMonitor

        self.output_root = Path(output_root)
        self.output_root.mkdir(parents=True, exist_ok=True)
        self.full_corpus_mode = bool(full_corpus_mode)
        self.monitor = ResourceMonitor(enforce_c_drive=full_corpus_mode)

    def run_stage_a_cic2017(
        self,
        archive_path: Path | str,
        sessions: list[str],
        *,
        max_rows_per_session: int | None = None,
        capacity_rows: int = 350_000,
    ) -> dict[str, Any]:
        """Stage A: Materialize CIC-IDS2017 sessions cleanly into Domain A 280-D memmap."""
        from .datasets import load_cicids2017_session_windows

        store = MemmapStateStore(
            self.output_root / "stage_a_cic2017_280d",
            domain="DomainA_CIC17_280D",
            state_dim=STATE_FEATURE_DIM,
            capacity_rows=capacity_rows,
        )
        cic17_mask_vec = np.ones((STATE_FEATURE_DIM,), dtype=np.float32)
        cic17_mask_vec[264:270] = 0.5  # Endpoint / protocol uncertainty provenance

        committed = 0
        halted_reason: str | None = None
        for sess in sessions:
            key = f"CIC17_{sess}"
            if key in store.completed_sessions:
                continue
            gc.collect()
            ok, reason = self.monitor.check_safe(full_corpus_mode=self.full_corpus_mode)
            if not ok:
                halted_reason = reason
                store._save_checkpoint()
                break
            self.monitor.adapt_chunksize()
            ser = load_cicids2017_session_windows(
                archive_path, sess, window_size=20, stride=10, max_rows=max_rows_per_session
            )
            masks = np.broadcast_to(cic17_mask_vec, ser.raw_states.shape).copy()
            store.append_session(
                session_id=key,
                dataset="CIC-IDS2017",
                collector_id=COLLECTOR_CIC2017_FLOW_INDEX,
                time_unit=ser.time_unit,
                dt_bin_sec=0.0,
                states=ser.raw_states,
                masks=masks,
                labels=ser.bin_labels,
                timestamps=ser.obs_timestamps,
                categories=ser.dominant_category,
                protocol_known_fraction=0.65,
            )
            committed += 1

        return {
            "stage": "Stage_A_CIC2017",
            "status": "PAUSED_BY_RESOURCE_GUARD" if halted_reason else "COMPLETED",
            "halted_reason": halted_reason,
            "sessions_committed_this_run": committed,
            "total_completed_sessions": len(store.completed_sessions),
            "total_rows_materialized": store.row_cursor,
            "drive_deltas": self.monitor.measure_drive_deltas_mb(),
        }

    def run_stage_b_cse2018(
        self,
        csv_paths: list[Path],
        *,
        max_flows_per_file: int | None = None,
        capacity_rows: int = 200_000,
    ) -> dict[str, Any]:
        """Stage B: Materialize CSE-CIC-IDS2018 30s causal bins into Domain A 280-D memmap."""
        from .datasets import load_cse_cic_ids2018_causal_bins

        store = MemmapStateStore(
            self.output_root / "stage_b_cse2018_30sbins_280d",
            domain="DomainA_CSE18_30s_280D",
            state_dim=STATE_FEATURE_DIM,
            capacity_rows=capacity_rows,
        )
        committed = 0
        halted_reason: str | None = None
        for p in csv_paths:
            sid = p.name.replace("_TrafficForML_CICFlowMeter.csv", "")
            key = f"CSE18_{sid}"
            if key in store.completed_sessions:
                continue
            gc.collect()
            ok, reason = self.monitor.check_safe(full_corpus_mode=self.full_corpus_mode)
            if not ok:
                halted_reason = reason
                store._save_checkpoint()
                break
            ch = self.monitor.adapt_chunksize()
            bin_ser, _ = load_cse_cic_ids2018_causal_bins(
                p, bin_seconds=30.0, max_flows_per_file=max_flows_per_file, chunksize=ch
            )
            store.append_session(
                session_id=key,
                dataset="CSE-CIC-IDS2018",
                collector_id=COLLECTOR_CIC2018_WALLCLOCK_12H_REPAIRED,
                time_unit=bin_ser.time_unit,
                dt_bin_sec=30.0,
                states=bin_ser.raw_states,
                masks=np.ones_like(bin_ser.raw_states, dtype=np.float32),
                labels=bin_ser.bin_labels,
                timestamps=bin_ser.obs_timestamps,
                categories=bin_ser.dominant_category,
                protocol_known_fraction=1.0,
            )
            committed += 1

        return {
            "stage": "Stage_B_CSE2018",
            "status": "PAUSED_BY_RESOURCE_GUARD" if halted_reason else "COMPLETED",
            "halted_reason": halted_reason,
            "sessions_committed_this_run": committed,
            "total_completed_sessions": len(store.completed_sessions),
            "total_rows_materialized": store.row_cursor,
            "drive_deltas": self.monitor.measure_drive_deltas_mb(),
        }

    def run_stage_c_ctu13(
        self,
        binetflow_specs: list[tuple[Path, str, str]],
        *,
        max_flows_per_scenario: int | None = None,
        capacity_rows: int = 80_000,
    ) -> dict[str, Any]:
        """Stage C: Materialize CTU-13 Argus NetFlow strictly into Domain B 65-D memmap."""
        from .datasets import load_ctu13_scenario_causal_bins

        store = MemmapStateStore(
            self.output_root / "stage_c_ctu13_65d",
            domain="CTU13_65D",
            state_dim=65,
            capacity_rows=capacity_rows,
        )
        committed = 0
        halted_reason: str | None = None
        for bf_path, scen_id, bot_fam in binetflow_specs:
            key = f"CTU13_{scen_id}"
            if key in store.completed_sessions:
                continue
            gc.collect()
            ok, reason = self.monitor.check_safe(full_corpus_mode=self.full_corpus_mode)
            if not ok:
                halted_reason = reason
                store._save_checkpoint()
                break
            self.monitor.adapt_chunksize()
            ser = load_ctu13_scenario_causal_bins(
                bf_path,
                scenario_id=scen_id,
                bot_family=bot_fam,
                bin_seconds=30.0,
                max_flows=max_flows_per_scenario,
            )
            store.append_session(
                session_id=key,
                dataset="CTU-13",
                collector_id=COLLECTOR_CTU13_ARGUS_WALLCLOCK,
                time_unit=ser.time_unit,
                dt_bin_sec=30.0,
                states=ser.raw_states,
                masks=np.ones_like(ser.raw_states, dtype=np.float32),
                labels=ser.bin_labels,
                timestamps=ser.obs_timestamps,
                categories=ser.dominant_category,
                protocol_known_fraction=1.0,
            )
            committed += 1

        return {
            "stage": "Stage_C_CTU13_DomainB_65D",
            "status": "PAUSED_BY_RESOURCE_GUARD" if halted_reason else "COMPLETED",
            "halted_reason": halted_reason,
            "sessions_committed_this_run": committed,
            "total_completed_sessions": len(store.completed_sessions),
            "total_rows_materialized": store.row_cursor,
            "drive_deltas": self.monitor.measure_drive_deltas_mb(),
        }
