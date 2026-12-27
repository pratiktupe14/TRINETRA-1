"""Causal Attack Event & Onset Registry for Phase 4.3.

Separates genuine pre-onset windows (before malicious flows arrive and currently benign)
from already-active / post-onset windows, and protects against right-censored tails.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np

from .datasets import CausalObservationSeries


def map_category_to_stage(category: str) -> str:
    """Map dataset attack category conservatively to defensive stage taxonomy."""
    c = str(category).strip().lower()
    if c in ("benign", "normal", "background", ""):
        return "NORMAL"
    if "portscan" in c or "scan" in c:
        return "RECONNAISSANCE"
    if "brute" in c or "patator" in c or "web attack" in c or "xss" in c or "sql" in c:
        return "INITIAL_ACCESS"
    if "infilt" in c:
        return "INFILTRATION"
    if "bot" in c or "neris" in c or "rbot" in c or "virut" in c or "menti" in c or "sogou" in c or "murlo" in c or "nsis" in c:
        return "COMMAND_AND_CONTROL"
    if "dos" in c or "ddos" in c or "hulk" in c or "goldeneye" in c or "slow" in c or "heartbleed" in c or "hoic" in c or "loic" in c:
        return "IMPACT"
    return "UNKNOWN"


@dataclass(frozen=True, slots=True)
class AttackEvent:
    """Ground-truth chronological attack episode derived causally from session telemetry."""

    event_id: str
    dataset: str
    session_id: str
    attack_family: str
    attack_stage: str
    time_unit: str  # "window_step" or "seconds"
    onset_ts: float
    onset_obs_idx: int
    end_ts: float
    end_obs_idx: int
    duration_span: float
    positive_obs_count: int
    preceding_clean_obs: int
    preceding_clean_span: float
    split_name: str = "FULL"
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def build_attack_event_registry(
    series: CausalObservationSeries,
    merge_gap: float = 300.0,
    merge_gap_obs: int = 20,
    split_ranges: dict[str, tuple[int, int]] | None = None,
) -> list[AttackEvent]:
    """Group positive attack observations into distinct AttackEvent episodes.

    For wall-clock series (`time_unit == 'seconds'`), nearby attack bursts separated by
    < `merge_gap` seconds belong to the same episode.
    For flow-index series (`time_unit == 'window_step'`), bursts separated by
    < `merge_gap_obs` observation steps belong to the same episode.
    """
    pos_idx = np.flatnonzero(series.bin_labels > 0)
    if len(pos_idx) == 0:
        return []

    events: list[AttackEvent] = []
    # Identify episode cut boundaries
    cuts: list[int] = [0]
    for j in range(1, len(pos_idx)):
        prev_i = int(pos_idx[j - 1])
        curr_i = int(pos_idx[j])
        if series.time_unit == "seconds":
            gap_exceeded = (float(series.obs_timestamps[curr_i]) - float(series.obs_timestamps[prev_i])) >= merge_gap
        else:
            gap_exceeded = (curr_i - prev_i) > merge_gap_obs
        if gap_exceeded:
            cuts.append(j)
    cuts.append(len(pos_idx))

    prev_end_idx = -1
    t_session_start = float(series.obs_timestamps[0])

    for ep_num in range(len(cuts) - 1):
        sl = pos_idx[cuts[ep_num] : cuts[ep_num + 1]]
        onset_i = int(sl[0])
        end_i = int(sl[-1])
        onset_t = float(series.obs_timestamps[onset_i])
        end_t = float(series.obs_timestamps[end_i])

        cats = [series.dominant_category[int(k)] for k in sl if series.dominant_category[int(k)] not in ("BENIGN", "Normal", "Benign")]
        fam = max(set(cats), key=cats.count) if cats else str(series.dominant_category[onset_i])
        stage = map_category_to_stage(fam)

        clean_obs = onset_i - (prev_end_idx + 1)
        if prev_end_idx >= 0:
            clean_span = max(0.0, onset_t - float(series.obs_timestamps[prev_end_idx]))
        else:
            clean_span = max(0.0, onset_t - t_session_start)

        split_name = "FULL"
        if split_ranges:
            for sp_name, (lo, hi) in split_ranges.items():
                if lo <= onset_i < hi:
                    split_name = sp_name
                    break

        events.append(
            AttackEvent(
                event_id=f"{series.dataset}:{series.session_id}:EP{ep_num + 1:02d}",
                dataset=series.dataset,
                session_id=series.session_id,
                attack_family=fam,
                attack_stage=stage,
                time_unit=series.time_unit,
                onset_ts=onset_t,
                onset_obs_idx=onset_i,
                end_ts=end_t,
                end_obs_idx=end_i,
                duration_span=max(0.0, end_t - onset_t),
                positive_obs_count=int(len(sl)),
                preceding_clean_obs=max(0, int(clean_obs)),
                preceding_clean_span=float(clean_span),
                split_name=split_name,
            )
        )
        prev_end_idx = end_i

    return events


@dataclass
class PreOnsetTargetMatrix:
    """Strictly aligned future attack-onset target arrays for one session & horizons."""

    pre_onset_eligible: dict[Any, np.ndarray]  # horizon -> bool mask [N]
    y_future: dict[Any, np.ndarray]  # horizon -> int64 {0, 1} [N]
    next_event_idx: np.ndarray  # [N] index of next AttackEvent (-1 if none after i)
    time_to_next_onset: np.ndarray  # [N] positive lead span to next onset (inf if none)
    post_onset_active_mask: np.ndarray  # [N] bool mask where obs is inside/after active attack


def build_pre_onset_targets(
    series: CausalObservationSeries,
    events: list[AttackEvent],
    horizons: list[float] | list[int],
) -> PreOnsetTargetMatrix:
    """Construct causal pre-onset target labels Y_{i, H} without future leakage or right censoring.

    Rules enforced:
    1. Observation `i` is eligible for pre-onset forecasting ONLY IF:
       - `series.bin_labels[i] == 0` (currently benign at cutoff `i`)
       - `i` does NOT lie inside any active event `[ev.onset_obs_idx, ev.end_obs_idx]`
       - Remaining session duration after `i` is at least `H` (prevents false negatives at session tail)
    2. `y_future[H][i] == 1` iff an `AttackEvent` onset occurs strictly AFTER cutoff `i` and
       at or before `cutoff + H`.
    """
    n = len(series.obs_timestamps)
    ts = series.obs_timestamps
    active = np.zeros(n, dtype=bool)
    active |= (series.bin_labels > 0)
    for ev in events:
        active[ev.onset_obs_idx : ev.end_obs_idx + 1] = True

    next_ev_arr = np.full(n, -1, dtype=np.int64)
    tt_next = np.full(n, np.inf, dtype=np.float64)

    onset_indices = np.array([ev.onset_obs_idx for ev in events], dtype=np.int64) if events else np.empty(0, dtype=np.int64)
    onset_times = np.array([ev.onset_ts for ev in events], dtype=np.float64) if events else np.empty(0, dtype=np.float64)

    for i in range(n):
        if len(onset_indices) == 0:
            continue
        pos = int(np.searchsorted(onset_indices, i, side="right"))
        if pos < len(onset_indices):
            next_ev_arr[i] = pos
            if series.time_unit == "seconds":
                tt_next[i] = float(onset_times[pos] - ts[i])
            else:
                tt_next[i] = float(onset_indices[pos] - i)

    pre_eligible: dict[Any, np.ndarray] = {}
    y_fut: dict[Any, np.ndarray] = {}
    t_last = float(ts[-1]) if n > 0 else 0.0

    for h in horizons:
        h_val = float(h)
        if series.time_unit == "seconds":
            not_censored = (t_last - ts) >= h_val
            lead_hits = (tt_next > 0.0) & (tt_next <= h_val)
        else:
            idx_arr = np.arange(n, dtype=np.float64)
            not_censored = ((n - 1) - idx_arr) >= h_val
            lead_hits = (tt_next > 0.0) & (tt_next <= h_val)

        elig = (~active) & not_censored
        # Also include event-hit windows even near end if the event already occurs before t_last
        #Wait: keep strict censoring rule (`not_censored`) so positives/negatives have identical horizon support!
        y = np.where(elig & lead_hits, 1, 0).astype(np.int64)
        pre_eligible[h] = elig
        y_fut[h] = y

    return PreOnsetTargetMatrix(
        pre_onset_eligible=pre_eligible,
        y_future=y_fut,
        next_event_idx=next_ev_arr,
        time_to_next_onset=tt_next,
        post_onset_active_mask=active,
    )
