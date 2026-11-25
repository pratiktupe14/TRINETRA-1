"""Entity / Flow-Level Behavioral & Periodicity Scorer for CIC-IDS2017.

Solves the macro-window dilution problem on fast botnets (Friday Botnet) by:
1. Extracting fine-grained flow-level timing, packet asymmetry, and periodicity features (IAT CV).
2. Tracking causal rolling per-Destination Port behavioral patterns.
3. Fitting an unsupervised detector strictly on benign traffic (Monday WorkingHours Benign or pre-attack prefixes).
4. Providing both flow-level and window-pooled continuous scores for calibrated fusion.
"""

from collections import deque
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import RobustScaler


class EntityBehaviouralScorer:
    """Computes flow-level periodicity and behavioral anomaly scores on CIC-IDS2017 telemetry."""

    FEATURE_NAMES = [
        "flow_duration_log",
        "fwd_bwd_pkt_ratio",
        "fwd_bwd_byte_ratio",
        "iat_cv",
        "fwd_iat_cv",
        "bwd_iat_cv",
        "syn_ratio",
        "fin_ratio",
        "rst_ratio",
        "psh_ratio",
        "ack_ratio",
        "active_idle_ratio",
        "log_flow_bytes_s",
        "log_flow_packets_s",
        "packet_size_variance",
        "init_win_bytes_forward",
        "is_well_known_port",
        "is_ephemeral_port",
        "dport_flow_rate",
        "dport_rolling_bytes",
    ]

    def __init__(self, port_window_k: int = 50, random_state: int = 42) -> None:
        """Initialize behavioral scorer."""
        self.port_window_k = max(10, int(port_window_k))
        self.random_state = random_state
        self.scaler = RobustScaler()
        self.model: Optional[IsolationForest] = None
        self.calibrated_threshold: float = 0.5
        self.is_fitted = False
        self.port_history: Dict[int, Tuple[deque, deque]] = {}

    def reset_port_history(self) -> None:
        """Reset rolling destination port history between sessions."""
        self.port_history.clear()

    def extract_features(
        self,
        df: pd.DataFrame,
        update_port_history: bool = True,
    ) -> np.ndarray:
        """Extract fine-grained flow and per-port behavioral features from CIC-IDS2017 DataFrame."""
        n_rows = len(df)
        if n_rows == 0:
            return np.empty((0, len(self.FEATURE_NAMES)), dtype=np.float32)

        # Normalize column names by stripping whitespace
        col_map = {c: c.strip() for c in df.columns}
        clean_df = df.rename(columns=col_map)

        # 1. Flow Duration and Timing
        dur = np.maximum(clean_df.get("Flow Duration", pd.Series(np.zeros(n_rows))).fillna(0).values.astype(np.float32), 0.0)
        flow_duration_log = np.log1p(dur)

        iat_mean = np.maximum(clean_df.get("Flow IAT Mean", pd.Series(np.zeros(n_rows))).fillna(0).values.astype(np.float32), 0.0)
        iat_std = np.maximum(clean_df.get("Flow IAT Std", pd.Series(np.zeros(n_rows))).fillna(0).values.astype(np.float32), 0.0)
        iat_cv = iat_std / (iat_mean + 1e-4)

        fwd_iat_mean = np.maximum(clean_df.get("Fwd IAT Mean", pd.Series(np.zeros(n_rows))).fillna(0).values.astype(np.float32), 0.0)
        fwd_iat_std = np.maximum(clean_df.get("Fwd IAT Std", pd.Series(np.zeros(n_rows))).fillna(0).values.astype(np.float32), 0.0)
        fwd_iat_cv = fwd_iat_std / (fwd_iat_mean + 1e-4)

        bwd_iat_mean = np.maximum(clean_df.get("Bwd IAT Mean", pd.Series(np.zeros(n_rows))).fillna(0).values.astype(np.float32), 0.0)
        bwd_iat_std = np.maximum(clean_df.get("Bwd IAT Std", pd.Series(np.zeros(n_rows))).fillna(0).values.astype(np.float32), 0.0)
        bwd_iat_cv = bwd_iat_std / (bwd_iat_mean + 1e-4)

        # 2. Packet and Byte Asymmetry
        fwd_pkts = np.maximum(clean_df.get("Total Fwd Packets", pd.Series(np.zeros(n_rows))).fillna(0).values.astype(np.float32), 0.0)
        bwd_pkts = np.maximum(clean_df.get("Total Backward Packets", pd.Series(np.zeros(n_rows))).fillna(0).values.astype(np.float32), 0.0)
        fwd_bwd_pkt_ratio = fwd_pkts / (bwd_pkts + 1.0)

        fwd_bytes = np.maximum(clean_df.get("Total Length of Fwd Packets", pd.Series(np.zeros(n_rows))).fillna(0).values.astype(np.float32), 0.0)
        bwd_bytes = np.maximum(clean_df.get("Total Length of Bwd Packets", pd.Series(np.zeros(n_rows))).fillna(0).values.astype(np.float32), 0.0)
        fwd_bwd_byte_ratio = fwd_bytes / (bwd_bytes + 1.0)

        tot_bytes = fwd_bytes + bwd_bytes

        # 3. Flag Ratios
        syn_cnt = np.maximum(clean_df.get("SYN Flag Count", pd.Series(np.zeros(n_rows))).fillna(0).values.astype(np.float32), 0.0)
        fin_cnt = np.maximum(clean_df.get("FIN Flag Count", pd.Series(np.zeros(n_rows))).fillna(0).values.astype(np.float32), 0.0)
        rst_cnt = np.maximum(clean_df.get("RST Flag Count", pd.Series(np.zeros(n_rows))).fillna(0).values.astype(np.float32), 0.0)
        psh_cnt = np.maximum(clean_df.get("PSH Flag Count", pd.Series(np.zeros(n_rows))).fillna(0).values.astype(np.float32), 0.0)
        ack_cnt = np.maximum(clean_df.get("ACK Flag Count", pd.Series(np.zeros(n_rows))).fillna(0).values.astype(np.float32), 0.0)

        syn_ratio = syn_cnt / (fwd_pkts + 1.0)
        fin_ratio = fin_cnt / (fwd_pkts + 1.0)
        rst_ratio = rst_cnt / (fwd_pkts + 1.0)
        psh_ratio = psh_cnt / (fwd_pkts + 1.0)
        ack_ratio = ack_cnt / (fwd_pkts + 1.0)

        # 4. Activity and Rate Dynamics
        active_mean = np.maximum(clean_df.get("Active Mean", pd.Series(np.zeros(n_rows))).fillna(0).values.astype(np.float32), 0.0)
        idle_mean = np.maximum(clean_df.get("Idle Mean", pd.Series(np.zeros(n_rows))).fillna(0).values.astype(np.float32), 0.0)
        active_idle_ratio = (active_mean + 1.0) / (idle_mean + 1.0)

        raw_bytes_s = clean_df.get("Flow Bytes/s", pd.Series(np.zeros(n_rows))).fillna(0).values.astype(np.float32)
        log_flow_bytes_s = np.log1p(np.maximum(raw_bytes_s, 0.0))

        raw_pkts_s = clean_df.get("Flow Packets/s", pd.Series(np.zeros(n_rows))).fillna(0).values.astype(np.float32)
        log_flow_packets_s = np.log1p(np.maximum(raw_pkts_s, 0.0))

        pkt_var = np.maximum(clean_df.get("Packet Length Variance", pd.Series(np.zeros(n_rows))).fillna(0).values.astype(np.float32), 0.0)
        packet_size_variance = np.log1p(pkt_var)

        win_fwd = np.maximum(clean_df.get("Init_Win_bytes_forward", pd.Series(np.zeros(n_rows))).fillna(0).values.astype(np.float32), 0.0)
        init_win_bytes_forward = np.log1p(win_fwd)

        # 5. Destination Port Functional Categories & Rolling Activity
        dports = clean_df.get("Destination Port", pd.Series(np.zeros(n_rows))).fillna(0).values.astype(np.int32)
        is_well_known_port = (dports < 1024).astype(np.float32)
        is_ephemeral_port = (dports >= 49152).astype(np.float32)

        dport_flow_rate = np.zeros(n_rows, dtype=np.float32)
        dport_rolling_bytes = np.zeros(n_rows, dtype=np.float32)

        k = self.port_window_k
        history = self.port_history

        for i in range(n_rows):
            dp = int(dports[i])
            b = float(tot_bytes[i])

            if dp not in history:
                if update_port_history:
                    history[dp] = (deque([i], maxlen=k), deque([b], maxlen=k))
                dport_flow_rate[i] = 1.0
                dport_rolling_bytes[i] = b
            else:
                h_idx, h_b = history[dp]
                if update_port_history:
                    h_idx.append(i)
                    h_b.append(b)

                w_len = len(h_idx)
                d_idx = max(h_idx[-1] - h_idx[0], 1)
                dport_flow_rate[i] = float(w_len) / float(d_idx)
                dport_rolling_bytes[i] = float(sum(h_b) / w_len)

        # 6. Stack into feature matrix
        feature_matrix = np.column_stack(
            [
                flow_duration_log,
                fwd_bwd_pkt_ratio,
                fwd_bwd_byte_ratio,
                iat_cv,
                fwd_iat_cv,
                bwd_iat_cv,
                syn_ratio,
                fin_ratio,
                rst_ratio,
                psh_ratio,
                ack_ratio,
                active_idle_ratio,
                log_flow_bytes_s,
                log_flow_packets_s,
                packet_size_variance,
                init_win_bytes_forward,
                is_well_known_port,
                is_ephemeral_port,
                dport_flow_rate,
                dport_rolling_bytes,
            ]
        ).astype(np.float32)

        np.nan_to_num(feature_matrix, copy=False, nan=0.0, posinf=1e6, neginf=-1e6)
        return feature_matrix

    def fit(self, X_benign: np.ndarray, target_fpr: float = 0.01) -> "EntityBehaviouralScorer":
        """Fit unsupervised model strictly on benign training flows."""
        X_clean = np.nan_to_num(X_benign, nan=0.0, posinf=1e6, neginf=-1e6)
        self.scaler.fit(X_clean)
        X_scaled = self.scaler.transform(X_clean)

        self.model = IsolationForest(
            n_estimators=100,
            max_samples=min(10000, len(X_clean)),
            contamination=target_fpr,
            random_state=self.random_state,
            n_jobs=-1,
        )
        self.model.fit(X_scaled)

        # Calibrate threshold on benign training scores
        benign_scores = -self.model.score_samples(X_scaled)
        percentile = (1.0 - target_fpr) * 100.0
        self.calibrated_threshold = float(np.percentile(benign_scores, percentile))
        self.is_fitted = True
        return self

    def score_flows(self, df: pd.DataFrame) -> np.ndarray:
        """Produce continuous anomaly scores per flow (higher = more anomalous)."""
        X = self.extract_features(df, update_port_history=True)
        if not self.is_fitted or self.model is None:
            # Fallback to robust Z-score magnitude
            return np.mean(np.abs(X), axis=1)

        X_clean = np.nan_to_num(X, nan=0.0, posinf=1e6, neginf=-1e6)
        X_scaled = self.scaler.transform(X_clean)
        raw_scores = -self.model.score_samples(X_scaled)
        return raw_scores.astype(np.float32)

    def score_macro_windows(
        self,
        df: pd.DataFrame,
        window_size: int = 20,
        stride: int = 10,
        aggregation: str = "max",
        expected_len: Optional[int] = None,
    ) -> np.ndarray:
        """Score flows and pool scores into sliding windows aligned with CleanInferenceRunner windows.

        Parameters
        ----------
        df : pd.DataFrame
            Session flow dataframe.
        window_size : int
            Number of flows per window (default: 20).
        stride : int
            Stride between consecutive windows (default: 10).
        aggregation : str
            Pooling method across window flows: 'max' (preserves sharp bursts) or 'mean'.
        expected_len : Optional[int]
            Exact expected length matching TelemetryDataset length.
        """
        flow_scores = self.score_flows(df)
        n_flows = len(flow_scores)
        window_scores: List[float] = []

        start = 0
        while start + window_size <= n_flows:
            win_flows = flow_scores[start : start + window_size]
            if aggregation == "max":
                score = float(np.max(win_flows))
            elif aggregation == "top3_mean":
                score = float(np.mean(np.sort(win_flows)[-3:]))
            else:
                score = float(np.mean(win_flows))
            window_scores.append(score)
            start += stride

        if expected_len is not None and len(window_scores) < expected_len and start < n_flows:
            win_flows = flow_scores[start:n_flows]
            if len(win_flows) > 0:
                score = float(np.max(win_flows)) if aggregation == "max" else float(np.mean(win_flows))
                window_scores.append(score)

        res = np.array(window_scores, dtype=np.float32)
        if expected_len is not None:
            if len(res) < expected_len:
                pad_val = res[-1] if len(res) > 0 else 0.0
                res = np.pad(res, (0, expected_len - len(res)), mode="constant", constant_values=pad_val)
            elif len(res) > expected_len:
                res = res[:expected_len]
        return res
