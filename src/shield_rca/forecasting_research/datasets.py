"""Causal, Leakage-Free Dataset Loaders for Phase 4.3 Predictive Attack Forecasting.

Supports:
1. CIC-IDS2017 (archive.zip): flow-order observation windows (W=20, S=10, 280-D).
   Explicitly documents absence of raw wall-clock timestamps and IPs.
2. CSE-CIC-IDS2018 (processed CSVs): embedded-header filtering, 1970 corruption
   removal, 12h AM/PM reconstruction (01..07 -> 13..19), strict flow completion
   availability t_avail = start + max(duration_us, 0)/1e6, chronological stable sort,
   both window-step 280-D and wall-clock 30s causal bin representations.
3. CTU-13 (Argus .binetflow): microsecond StartTime + max(Dur, 0) availability,
   chronological stable sort, 31-D NetFlowFeatureExtractor reset per scenario,
   wall-clock 30s causal network-aggregate states.
"""

from __future__ import annotations

import logging
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from ..evaluation.cicids2017_adapter import CicIds2017Adapter
from ..netflow_surrogate.feature_extractor import NetFlowFeatureExtractor
from ..network_state.state_encoder import NetworkStateEncoder
from ..network_state.state_schema import STATE_FEATURE_DIM
from ..telemetry.feature_schema import CANONICAL_FEATURES, align_dataframe_to_schema

logger = logging.getLogger(__name__)

# Drop raw IP/ID columns if present (e.g. Thuesday-20-02 in CSE-CIC-IDS2018)
PROHIBITED_ID_COLUMNS = frozenset(
    {"Flow ID", "Src IP", "Src Port", "Dst IP", "Source IP", "Destination IP", "SrcAddr", "DstAddr"}
)


def to_posix_seconds(dt_series: pd.Series | pd.DatetimeIndex) -> np.ndarray:
    """Convert pandas datetime series safely to POSIX seconds (float64).

    Explicitly casts through datetime64[ns] to guard against Pandas 3.0's
    datetime64[us] default resolution which would otherwise under-scale by 1000x.
    """
    arr = pd.to_datetime(dt_series, errors="coerce").to_numpy(dtype="datetime64[ns]")
    sec = arr.astype(np.int64).astype(np.float64) / 1e9
    invalid = np.isnat(arr)
    if np.any(invalid):
        sec[invalid] = np.nan
    return sec


@dataclass
class CausalObservationSeries:
    """Unified chronological observation stream for one session or scenario."""

    dataset: str
    session_id: str
    split_role: str
    time_unit: str  # "window_step" or "seconds"
    obs_timestamps: np.ndarray  # [N] monotonic availability times (or window indices)
    raw_states: np.ndarray  # [N, D] causal feature / state vectors at cutoff
    bin_labels: np.ndarray  # [N] 1 if any attack/botnet flow present in current obs window
    attack_fraction: np.ndarray  # [N] fraction of malicious flows in window
    dominant_category: list[str]  # [N] dominant attack label ("BENIGN"/"Normal" when 0)
    flow_counts: np.ndarray  # [N] number of flows inside observation window
    integrity_stats: dict[str, Any] = field(default_factory=dict)


def _aggregate_flow_chunk_for_encoder(
    windows: np.ndarray,
    encoder: NetworkStateEncoder,
) -> np.ndarray:
    """Encode windows using the canonical NetworkStateEncoder exact implementation."""
    if len(windows) == 0:
        return np.empty((0, STATE_FEATURE_DIM), dtype=np.float32)
    return encoder.encode_batch(windows.astype(np.float32)).states


def load_cicids2017_session_windows(
    archive_path: Path | str,
    session_name: str,
    window_size: int = 20,
    stride: int = 10,
    max_rows: int | None = None,
) -> CausalObservationSeries:
    """Stream one CIC-IDS2017 CSV from archive.zip and encode causal 280-D windows.

    Preserves exact intra-session CSV flow order without fabricating wall-clock seconds.
    """
    adapter = CicIds2017Adapter()
    encoder = NetworkStateEncoder()
    stream = adapter.stream_zip_archive(
        archive_path=Path(archive_path),
        chunksize=100_000,
        max_rows_per_file=max_rows,
        session_filter=[session_name],
    )

    state_chunks: list[np.ndarray] = []
    ts_chunks: list[np.ndarray] = []
    lbl_chunks: list[np.ndarray] = []
    frac_chunks: list[np.ndarray] = []
    cat_list: list[str] = []
    cnt_chunks: list[np.ndarray] = []

    leftover_feat: np.ndarray | None = None
    leftover_lbl: np.ndarray | None = None
    leftover_cat: list[str] = []
    global_idx = 0
    neg_dur_clipped = 0
    total_flows = 0

    for _, feat_df, meta_df, _ in stream:
        total_flows += len(feat_df)
        arr = feat_df[list(CANONICAL_FEATURES)].to_numpy(dtype=np.float32, copy=True)
        # Clamp negative durations/IATs identically to sanitized causal rules
        dur_idx = CANONICAL_FEATURES.index("flow_duration_us")
        neg_dur_clipped += int(np.sum(arr[:, dur_idx] < 0))
        arr[:, dur_idx] = np.maximum(arr[:, dur_idx], 0.0)
        lbls = meta_df["binary_label"].to_numpy(dtype=np.int64)
        cats = meta_df["attack_category"].astype(str).tolist()

        if leftover_feat is not None and len(leftover_feat) > 0:
            arr = np.vstack([leftover_feat, arr])
            lbls = np.concatenate([leftover_lbl, lbls])
            cats = leftover_cat + cats

        n_curr = len(arr)
        if n_curr < window_size:
            leftover_feat = arr
            leftover_lbl = lbls
            leftover_cat = cats
            continue

        n_win = (n_curr - window_size) // stride + 1
        next_start = n_win * stride
        win_X = np.empty((n_win, window_size, len(CANONICAL_FEATURES)), dtype=np.float32)
        win_lbl = np.empty(n_win, dtype=np.int64)
        win_frac = np.empty(n_win, dtype=np.float32)
        win_ts = np.empty(n_win, dtype=np.float64)

        for w in range(n_win):
            s0 = w * stride
            s1 = s0 + window_size
            win_X[w] = arr[s0:s1]
            sub_lbl = lbls[s0:s1]
            pos_cnt = int(np.sum(sub_lbl > 0))
            win_lbl[w] = 1 if pos_cnt > 0 else 0
            win_frac[w] = float(pos_cnt) / float(window_size)
            win_ts[w] = float(global_idx + s1 - 1)  # Completion flow index = cutoff
            if pos_cnt > 0:
                atk_cats = [cats[j] for j in range(s0, s1) if lbls[j] > 0]
                cat_list.append(max(set(atk_cats), key=atk_cats.count))
            else:
                cat_list.append("BENIGN")

        state_chunks.append(_aggregate_flow_chunk_for_encoder(win_X, encoder))
        ts_chunks.append(win_ts)
        lbl_chunks.append(win_lbl)
        frac_chunks.append(win_frac)
        cnt_chunks.append(np.full(n_win, window_size, dtype=np.int32))

        global_idx += next_start
        leftover_feat = arr[next_start:]
        leftover_lbl = lbls[next_start:]
        leftover_cat = cats[next_start:]

    if not state_chunks:
        return CausalObservationSeries(
            dataset="CIC-IDS2017",
            session_id=session_name,
            split_role="UNKNOWN",
            time_unit="window_step",
            obs_timestamps=np.empty(0, dtype=np.float64),
            raw_states=np.empty((0, STATE_FEATURE_DIM), dtype=np.float32),
            bin_labels=np.empty(0, dtype=np.int64),
            attack_fraction=np.empty(0, dtype=np.float32),
            dominant_category=[],
            flow_counts=np.empty(0, dtype=np.int32),
        )

    return CausalObservationSeries(
        dataset="CIC-IDS2017",
        session_id=session_name,
        split_role="UNKNOWN",
        time_unit="window_step",
        obs_timestamps=np.concatenate(ts_chunks),
        raw_states=np.vstack(state_chunks).astype(np.float32),
        bin_labels=np.concatenate(lbl_chunks),
        attack_fraction=np.concatenate(frac_chunks),
        dominant_category=cat_list,
        flow_counts=np.concatenate(cnt_chunks),
        integrity_stats={
            "total_flows": total_flows,
            "neg_dur_clipped": neg_dur_clipped,
            "time_note": "Observation index sequence only (no wall-clock Timestamp in archive.zip)",
        },
    )


def _normalize_2018_timestamps(ts_series: pd.Series, dur_us: np.ndarray) -> tuple[np.ndarray, np.ndarray, dict[str, int]]:
    """Reconstruct daytime 24h flow availability timestamps for CSE-CIC-IDS2018."""
    s = ts_series.astype(str)
    m_hdr = (s == "Timestamp")
    m_1970 = s.str.contains("1970", regex=False)
    dt = pd.to_datetime(s.where(~(m_hdr | m_1970)), format="%d/%m/%Y %H:%M:%S", errors="coerce")
    valid_mask = (~dt.isna()).to_numpy()

    hrs = dt.dt.hour.fillna(0).to_numpy(dtype=np.int64)
    add12 = ((hrs >= 1) & (hrs <= 7)).astype(np.int64) * 12
    dt24 = dt + pd.to_timedelta(add12, unit="h")
    t_start = to_posix_seconds(dt24)

    dur_clean = np.maximum(np.nan_to_num(dur_us, nan=0.0, posinf=0.0, neginf=0.0), 0.0) / 1e6
    t_avail = t_start + dur_clean
    stats = {
        "embedded_headers": int(m_hdr.sum()),
        "corrupt_1970": int(m_1970.sum()),
        "invalid_timestamps": int(np.sum(~valid_mask) - int(m_hdr.sum()) - int(m_1970.sum())),
    }
    return t_avail, valid_mask, stats


def load_cse_cic_ids2018_causal_bins(
    csv_path: Path | str,
    bin_seconds: float = 30.0,
    max_flows_per_file: int | None = None,
    chunksize: int = 250_000,
) -> tuple[CausalObservationSeries, CausalObservationSeries | None]:
    """Stream a CSE-CIC-IDS2018 CSV into causal 30s wall-clock 280-D bins.

    Strictly scrubs embedded headers & 1970 timestamps, removes any IP/Flow-ID cols,
    reconstructs daytime 24h wall clock (01..07 -> 13..19), computes flow completion
    time t_avail = flow_start + max(Flow_Duration, 0)/1e6, sorts chronologically,
    and aggregates each bin causally using NetworkStateEncoder.
    Also returns contiguous 280-D flow-window sample (windowed from sorted stream)
    when memory-feasible for cross-dataset Model E/F evaluation.
    """
    path = Path(csv_path)
    session_id = path.name.replace("_TrafficForML_CICFlowMeter.csv", "")

    header_cols = pd.read_csv(path, nrows=0).columns.tolist()
    keep_cols = [c for c in header_cols if c.strip() not in PROHIBITED_ID_COLUMNS]
    large_file_mode = path.stat().st_size > 1_200_000_000

    all_t_avail: list[np.ndarray] = []
    all_feat: list[np.ndarray] = []
    all_lbl: list[np.ndarray] = []
    all_cats: list[np.ndarray] = []

    tot_rows = 0
    hdr_dropped = 0
    bad1970_dropped = 0
    neg_dur_clipped = 0

    if large_file_mode:
        # Pass 1: Scan minimal timing + labels to establish chronological range [t0, t_end] without >1GB RAM
        t_min, t_max = np.inf, -np.inf
        for ch in pd.read_csv(path, usecols=["Timestamp", "Flow Duration", "Label"], chunksize=500_000, low_memory=False):
            if max_flows_per_file is not None and tot_rows >= max_flows_per_file:
                break
            if max_flows_per_file is not None:
                rem = max_flows_per_file - tot_rows
                if len(ch) > rem:
                    ch = ch.iloc[:rem]
            tot_rows += len(ch)
            dur_raw = pd.to_numeric(ch["Flow Duration"], errors="coerce").to_numpy(dtype=np.float64)
            neg_dur_clipped += int(np.sum(np.nan_to_num(dur_raw, nan=0.0) < 0.0))
            t_avail, valid_mask, tstats = _normalize_2018_timestamps(ch["Timestamp"], dur_raw)
            hdr_dropped += tstats["embedded_headers"]
            bad1970_dropped += tstats["corrupt_1970"]
            if np.any(valid_mask):
                tv = t_avail[valid_mask]
                t_min = min(t_min, float(np.min(tv)))
                t_max = max(t_max, float(np.max(tv)))

        t0 = float(t_min)
        n_bins = max(1, int(np.floor((t_max - t0) / bin_seconds)) + 1)
        bin_feat_reservoirs: list[list[np.ndarray]] = [[] for _ in range(n_bins)]
        bin_pos_counts = np.zeros(n_bins, dtype=np.int64)
        bin_tot_counts = np.zeros(n_bins, dtype=np.int32)
        bin_cat_counts: list[dict[str, int]] = [{} for _ in range(n_bins)]

        seen = 0
        for ch in pd.read_csv(path, usecols=keep_cols, chunksize=chunksize, low_memory=False):
            if max_flows_per_file is not None and seen >= max_flows_per_file:
                break
            if max_flows_per_file is not None:
                rem = max_flows_per_file - seen
                if len(ch) > rem:
                    ch = ch.iloc[:rem]
            seen += len(ch)

            dur_raw = pd.to_numeric(ch["Flow Duration"], errors="coerce").to_numpy(dtype=np.float64)
            t_avail, valid_mask, _ = _normalize_2018_timestamps(ch["Timestamp"], dur_raw)
            if not np.any(valid_mask):
                continue
            ch_clean = ch.loc[valid_mask].reset_index(drop=True)
            t_clean = t_avail[valid_mask]
            raw_cats = ch_clean["Label"].astype(str).str.strip().to_numpy()
            y_bin = (raw_cats != "Benign").astype(np.int64)

            feat_in = ch_clean.drop(columns=[c for c in ("Timestamp", "Label") if c in ch_clean.columns])
            aligned = align_dataframe_to_schema(feat_in, fill_missing_features=True, default_fill_value=0.0)
            fmat = aligned[list(CANONICAL_FEATURES)].to_numpy(dtype=np.float32, copy=True)
            for col_name in ("flow_duration_us", "flow_iat_mean", "flow_iat_std", "flow_iat_max", "flow_iat_min"):
                idx = CANONICAL_FEATURES.index(col_name)
                fmat[:, idx] = np.maximum(fmat[:, idx], 0.0)

            b_ids = np.clip(np.floor((t_clean - t0) / bin_seconds).astype(np.int64), 0, n_bins - 1)
            for b in np.unique(b_ids):
                m_b = (b_ids == b)
                cnt_b = int(np.sum(m_b))
                bin_tot_counts[b] += cnt_b
                pos_b = int(np.sum(y_bin[m_b] > 0))
                bin_pos_counts[b] += pos_b
                if pos_b > 0:
                    vals, cnts = np.unique(raw_cats[m_b][y_bin[m_b] > 0], return_counts=True)
                    d_cat = bin_cat_counts[b]
                    for v, c in zip(vals, cnts):
                        d_cat[str(v)] = d_cat.get(str(v), 0) + int(c)
                if len(bin_feat_reservoirs[b]) < 4:
                    # Keep bounded representative chronological samples per bin (<= 800 rows total)
                    bin_feat_reservoirs[b].append(fmat[m_b][:250])

        encoder = NetworkStateEncoder()
        bin_ts = t0 + (np.arange(n_bins, dtype=np.float64) + 1.0) * bin_seconds
        bin_states = np.zeros((n_bins, STATE_FEATURE_DIM), dtype=np.float32)
        bin_y = (bin_pos_counts > 0).astype(np.int64)
        bin_frac = np.where(bin_tot_counts > 0, bin_pos_counts / np.maximum(bin_tot_counts, 1), 0.0).astype(np.float32)
        bin_cats = [
            max(bin_cat_counts[b].items(), key=lambda kv: kv[1])[0] if bin_cat_counts[b] else "Benign"
            for b in range(n_bins)
        ]
        last_valid_state = np.zeros(STATE_FEATURE_DIM, dtype=np.float32)
        for b in range(n_bins):
            if not bin_feat_reservoirs[b]:
                bin_states[b] = last_valid_state * 0.5
                continue
            sub_enc = np.vstack(bin_feat_reservoirs[b])[:1000]
            st = encoder.encode_window(sub_enc, window_start=float(bin_ts[b] - bin_seconds), window_end=float(bin_ts[b])).state_vector
            bin_states[b] = st
            last_valid_state = st

        bin_series = CausalObservationSeries(
            dataset="CSE-CIC-IDS2018",
            session_id=session_id,
            split_role="UNKNOWN",
            time_unit="seconds",
            obs_timestamps=bin_ts,
            raw_states=bin_states,
            bin_labels=bin_y,
            attack_fraction=bin_frac,
            dominant_category=bin_cats,
            flow_counts=bin_tot_counts,
            integrity_stats={
                "raw_rows_read": tot_rows,
                "clean_rows": int(np.sum(bin_tot_counts)),
                "embedded_headers_dropped": hdr_dropped,
                "corrupt_1970_dropped": bad1970_dropped,
                "neg_dur_clipped": neg_dur_clipped,
                "extra_ip_cols_stripped": [c for c in header_cols if c.strip() in PROHIBITED_ID_COLUMNS],
                "bin_seconds": bin_seconds,
                "streaming_mode": "two_pass_bounded_memory",
            },
        )
        return bin_series, None

    for ch in pd.read_csv(path, usecols=keep_cols, chunksize=chunksize, low_memory=False):
        if max_flows_per_file is not None and tot_rows >= max_flows_per_file:
            break
        if max_flows_per_file is not None:
            rem = max_flows_per_file - tot_rows
            if len(ch) > rem:
                ch = ch.iloc[:rem]
        tot_rows += len(ch)

        dur_raw = pd.to_numeric(ch["Flow Duration"], errors="coerce").to_numpy(dtype=np.float64)
        neg_dur_clipped += int(np.sum(np.nan_to_num(dur_raw, nan=0.0) < 0.0))

        t_avail, valid_mask, tstats = _normalize_2018_timestamps(ch["Timestamp"], dur_raw)
        hdr_dropped += tstats["embedded_headers"]
        bad1970_dropped += tstats["corrupt_1970"]

        if not np.any(valid_mask):
            continue
        ch_clean = ch.loc[valid_mask].reset_index(drop=True)
        t_clean = t_avail[valid_mask]

        raw_cats = ch_clean["Label"].astype(str).str.strip().to_numpy()
        y_bin = (raw_cats != "Benign").astype(np.int64)

        # Strip Timestamp/Label before schema numeric alignment
        feat_in = ch_clean.drop(columns=[c for c in ("Timestamp", "Label") if c in ch_clean.columns])
        aligned = align_dataframe_to_schema(feat_in, fill_missing_features=True, default_fill_value=0.0)
        fmat = aligned[list(CANONICAL_FEATURES)].to_numpy(dtype=np.float32, copy=True)

        # Enforce non-negative timing stats after alignment
        for col_name in ("flow_duration_us", "flow_iat_mean", "flow_iat_std", "flow_iat_max", "flow_iat_min"):
            idx = CANONICAL_FEATURES.index(col_name)
            fmat[:, idx] = np.maximum(fmat[:, idx], 0.0)

        all_t_avail.append(t_clean)
        all_feat.append(fmat)
        all_lbl.append(y_bin)
        all_cats.append(raw_cats)

    if not all_feat:
        raise ValueError(f"No valid flows extracted from {path}")

    t_all = np.concatenate(all_t_avail)
    f_all = np.vstack(all_feat)
    y_all = np.concatenate(all_lbl)
    c_all = np.concatenate(all_cats)

    # Mandatory stable chronological sort by causal flow availability time
    order = np.argsort(t_all, kind="mergesort")
    t_sorted = t_all[order]
    f_sorted = f_all[order]
    y_sorted = y_all[order]
    c_sorted = c_all[order]

    # Build strict wall-clock uniform causal bins [t0, t_end]
    t0 = float(t_sorted[0])
    t_end = float(t_sorted[-1])
    n_bins = max(1, int(np.floor((t_end - t0) / bin_seconds)) + 1)
    bin_idx = np.clip(np.floor((t_sorted - t0) / bin_seconds).astype(np.int64), 0, n_bins - 1)

    encoder = NetworkStateEncoder()
    bin_ts = t0 + (np.arange(n_bins, dtype=np.float64) + 1.0) * bin_seconds
    bin_states = np.zeros((n_bins, STATE_FEATURE_DIM), dtype=np.float32)
    bin_y = np.zeros(n_bins, dtype=np.int64)
    bin_frac = np.zeros(n_bins, dtype=np.float32)
    bin_cats: list[str] = ["Benign"] * n_bins
    bin_counts = np.bincount(bin_idx, minlength=n_bins).astype(np.int32)

    # Locate contiguous bin slices directly via searchsorted on sorted bin_idx
    left_edges = np.searchsorted(bin_idx, np.arange(n_bins), side="left")
    right_edges = np.searchsorted(bin_idx, np.arange(n_bins), side="right")

    last_valid_state = np.zeros(STATE_FEATURE_DIM, dtype=np.float32)
    for b in range(n_bins):
        lo, hi = int(left_edges[b]), int(right_edges[b])
        if hi <= lo:
            # Causal carry-forward with rate columns dampened to 0 when interval had 0 completed flows
            bin_states[b] = last_valid_state * 0.5
            continue
        sub_f = f_sorted[lo:hi]
        # Downsample very dense single 30s burst above 2000 flows deterministically for state encoding
        if len(sub_f) > 2000:
            step = len(sub_f) // 2000
            sub_enc = sub_f[::step][:2000]
        else:
            sub_enc = sub_f
        st = encoder.encode_window(sub_enc, window_start=float(bin_ts[b] - bin_seconds), window_end=float(bin_ts[b])).state_vector
        bin_states[b] = st
        last_valid_state = st
        pos_cnt = int(np.sum(y_sorted[lo:hi] > 0))
        if pos_cnt > 0:
            bin_y[b] = 1
            bin_frac[b] = float(pos_cnt) / float(hi - lo)
            atk_vals, atk_cnts = np.unique(c_sorted[lo:hi][y_sorted[lo:hi] > 0], return_counts=True)
            bin_cats[b] = str(atk_vals[int(np.argmax(atk_cnts))])

    bin_series = CausalObservationSeries(
        dataset="CSE-CIC-IDS2018",
        session_id=session_id,
        split_role="UNKNOWN",
        time_unit="seconds",
        obs_timestamps=bin_ts,
        raw_states=bin_states,
        bin_labels=bin_y,
        attack_fraction=bin_frac,
        dominant_category=bin_cats,
        flow_counts=bin_counts,
        integrity_stats={
            "raw_rows_read": tot_rows,
            "clean_rows": len(t_sorted),
            "embedded_headers_dropped": hdr_dropped,
            "corrupt_1970_dropped": bad1970_dropped,
            "neg_dur_clipped": neg_dur_clipped,
            "extra_ip_cols_stripped": [c for c in header_cols if c.strip() in PROHIBITED_ID_COLUMNS],
            "bin_seconds": bin_seconds,
        },
    )

    # Also build flow-stride 280-D windows on bounded prefix/full moderate days for cross-dataset Model E/F check
    win_series: CausalObservationSeries | None = None
    max_win_flows = min(len(f_sorted), 400_000)
    if max_win_flows >= 50:
        w_size, w_stride = 20, 10
        n_w = (max_win_flows - w_size) // w_stride + 1
        win_X = np.empty((n_w, w_size, len(CANONICAL_FEATURES)), dtype=np.float32)
        w_ts = np.empty(n_w, dtype=np.float64)
        w_y = np.empty(n_w, dtype=np.int64)
        w_frac = np.empty(n_w, dtype=np.float32)
        w_cats: list[str] = ["Benign"] * n_w
        for w in range(n_w):
            s0 = w * w_stride
            s1 = s0 + w_size
            win_X[w] = f_sorted[s0:s1]
            w_ts[w] = float(t_sorted[s1 - 1])
            pos_cnt = int(np.sum(y_sorted[s0:s1] > 0))
            if pos_cnt > 0:
                w_y[w] = 1
                w_frac[w] = float(pos_cnt) / float(w_size)
                atk_vals, atk_cnts = np.unique(c_sorted[s0:s1][y_sorted[s0:s1] > 0], return_counts=True)
                w_cats[w] = str(atk_vals[int(np.argmax(atk_cnts))])
            else:
                w_y[w] = 0
                w_frac[w] = 0.0
        win_states = encoder.encode_batch(win_X).states
        win_series = CausalObservationSeries(
            dataset="CSE-CIC-IDS2018_WIN20",
            session_id=session_id,
            split_role="UNKNOWN",
            time_unit="seconds",
            obs_timestamps=w_ts,
            raw_states=win_states,
            bin_labels=w_y,
            attack_fraction=w_frac,
            dominant_category=w_cats,
            flow_counts=np.full(n_w, w_size, dtype=np.int32),
            integrity_stats={"flows_windowed": max_win_flows, "window_size": w_size, "stride": w_stride},
        )

    return bin_series, win_series


def load_ctu13_scenario_causal_bins(
    binetflow_path: Path | str,
    scenario_id: str,
    bot_family: str,
    bin_seconds: float = 30.0,
    max_flows: int | None = None,
) -> CausalObservationSeries:
    """Load one CTU-13 Argus capture into causal 30s bins using 31-D Native NetFlow physics.

    Aggregates strictly chronological NetFlowFeatureExtractor vectors (reset per scenario)
    into [N_bins, 65] statistical state representations (31 mean + 31 max + 3 macro stats).
    """
    path = Path(binetflow_path)
    df = pd.read_csv(path, nrows=max_flows, low_memory=False)

    t_start = to_posix_seconds(df["StartTime"])
    dur = np.maximum(pd.to_numeric(df["Dur"], errors="coerce").fillna(0.0).to_numpy(dtype=np.float64), 0.0)
    t_avail = t_start + dur
    valid = np.isfinite(t_avail)
    df = df.loc[valid].reset_index(drop=True)
    t_avail = t_avail[valid]

    order = np.argsort(t_avail, kind="mergesort")
    non_mono_count = int(np.sum(np.diff(t_avail) < -1e-6))
    df_sorted = df.iloc[order].reset_index(drop=True)
    t_sorted = t_avail[order]
    # Pass exact float64 POSIX timestamps to prevent Pandas 3.0 datetime64[us] under-scaling
    df_sorted["StartTime"] = t_sorted

    extractor = NetFlowFeatureExtractor(window_k=20)
    extractor.reset()
    mat_chunks: list[np.ndarray] = []
    chunk_sz = 250_000
    for c_start in range(0, len(df_sorted), chunk_sz):
        c_end = min(c_start + chunk_sz, len(df_sorted))
        m_ch, _ = extractor.extract_features(df_sorted.iloc[c_start:c_end], update_state=True)
        mat_chunks.append(m_ch)
    mat31 = np.vstack(mat_chunks) if mat_chunks else np.empty((0, len(extractor.FEATURE_NAMES)), dtype=np.float32)
    is_bot = df_sorted["Label"].astype(str).str.contains("Botnet", case=False, na=False).to_numpy(dtype=np.int64)
    src_arr = df_sorted["SrcAddr"].astype(str).to_numpy()

    t0 = float(t_sorted[0])
    t_end = float(t_sorted[-1])
    n_bins = max(1, int(np.floor((t_end - t0) / bin_seconds)) + 1)
    bin_idx = np.clip(np.floor((t_sorted - t0) / bin_seconds).astype(np.int64), 0, n_bins - 1)
    left_edges = np.searchsorted(bin_idx, np.arange(n_bins), side="left")
    right_edges = np.searchsorted(bin_idx, np.arange(n_bins), side="right")

    d_raw = mat31.shape[1]
    out_dim = d_raw * 2 + 3  # 31 mean + 31 p95/max + [log1p(flows), uniq_src_ratio, empty_flag]
    states = np.zeros((n_bins, out_dim), dtype=np.float32)
    bin_ts = t0 + (np.arange(n_bins, dtype=np.float64) + 1.0) * bin_seconds
    bin_y = np.zeros(n_bins, dtype=np.int64)
    bin_frac = np.zeros(n_bins, dtype=np.float32)
    bin_cats = ["Normal"] * n_bins
    bin_counts = np.bincount(bin_idx, minlength=n_bins).astype(np.int32)

    for b in range(n_bins):
        lo, hi = int(left_edges[b]), int(right_edges[b])
        if hi <= lo:
            if b > 0:
                states[b, :-3] = states[b - 1, :-3] * 0.5
            states[b, -1] = 1.0
            continue
        sub = mat31[lo:hi]
        states[b, :d_raw] = np.mean(sub, axis=0)
        states[b, d_raw : 2 * d_raw] = np.max(sub, axis=0)
        states[b, -3] = float(np.log1p(hi - lo))
        states[b, -2] = float(len(np.unique(src_arr[lo:hi]))) / float(max(1, hi - lo))
        states[b, -1] = 0.0
        pos_cnt = int(np.sum(is_bot[lo:hi] > 0))
        if pos_cnt > 0:
            bin_y[b] = 1
            bin_frac[b] = float(pos_cnt) / float(hi - lo)
            bin_cats[b] = bot_family

    return CausalObservationSeries(
        dataset="CTU-13",
        session_id=scenario_id,
        split_role="UNKNOWN",
        time_unit="seconds",
        obs_timestamps=bin_ts,
        raw_states=np.nan_to_num(states, nan=0.0, posinf=1e6, neginf=0.0).astype(np.float32),
        bin_labels=bin_y,
        attack_fraction=bin_frac,
        dominant_category=bin_cats,
        flow_counts=bin_counts,
        integrity_stats={
            "total_flows": len(df_sorted),
            "non_monotonic_raw_count": non_mono_count,
            "botnet_flows": int(np.sum(is_bot)),
            "unique_bot_src": int(len(np.unique(src_arr[is_bot > 0]))) if np.any(is_bot > 0) else 0,
            "bin_seconds": bin_seconds,
        },
    )
