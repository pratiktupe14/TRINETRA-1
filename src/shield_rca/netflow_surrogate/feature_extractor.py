"""Causal Per-Flow & Per-SrcAddr Behavioral Feature Extractor for 14-D Argus / NetFlow.

Extracts strictly causal numeric features per flow using ONLY the 14 raw Argus columns:
StartTime, Dur, Proto, SrcAddr, Sport, Dir, DstAddr, Dport, State, sTos, dTos, TotPkts, TotBytes, SrcBytes.

Non-Negotiable Safety & Anti-Leakage Invariants:
1. Zero IP Address Memorization: SrcAddr and DstAddr are strictly grouping keys, NEVER output features.
2. Zero Port Literal Memorization: Sport and Dport are categorized into functional ranges (well-known, registered, ephemeral).
3. Strict Causality: Rolling host statistics at time t use ONLY flows with timestamp <= t (zero future lookahead).
4. Determinism: Produces bit-identical feature arrays given the same input stream.
"""

from collections import OrderedDict, deque
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd


class NetFlowFeatureExtractor:
    """Extracts strictly causal flow-level physics and per-host behavioral features."""

    FEATURE_NAMES = [
        # Flow physics (16 features)
        "log_dur",
        "log_tot_pkts",
        "log_tot_bytes",
        "log_src_bytes",
        "log_dst_bytes",
        "src_byte_ratio",
        "bytes_per_pkt",
        "pkts_per_sec",
        "bytes_per_sec",
        "is_tcp",
        "is_udp",
        "is_icmp",
        "is_bidirectional",
        "is_well_known_dport",
        "is_registered_dport",
        "is_ephemeral_sport",
        # Coarse state flags (4 features)
        "state_con",
        "state_req",
        "state_rst",
        "state_fin",
        # Causal per-SrcAddr rolling host context (11 features)
        "host_flow_rate",
        "host_fanout_unique_dst",
        "host_fanout_unique_dport",
        "host_fanout_ratio",
        "host_iat_mean",
        "host_iat_std",
        "host_iat_cv",
        "host_rolling_bytes_mean",
        "host_rolling_bytes_std",
        "host_rolling_src_ratio_mean",
        "host_unanswered_ratio",
    ]

    def __init__(self, window_k: int = 30, max_tracked_hosts: int = 15000) -> None:
        """Initialize feature extractor with rolling history window size K and LRU host capacity."""
        self.window_k = max(5, int(window_k))
        self.max_tracked_hosts = max(1000, int(max_tracked_hosts))
        self.host_history: OrderedDict[str, deque] = OrderedDict()

    def reset(self) -> None:
        """Clear rolling host history between independent evaluation folds or scenarios."""
        self.host_history.clear()

    @staticmethod
    def _parse_port(val: Any) -> int:
        """Safely parse port string/int to port integer 0-65535."""
        if val is None or pd.isna(val):
            return 0
        s = str(val).strip().lower()
        if not s:
            return 0
        service_map = {
            "http": 80,
            "https": 443,
            "domain": 53,
            "dns": 53,
            "smtp": 25,
            "ssh": 22,
            "telnet": 23,
            "ftp": 21,
            "ftp-data": 20,
            "ntp": 123,
            "snmp": 161,
            "netbios-ns": 137,
            "netbios-dgm": 138,
            "netbios-ssn": 139,
            "microsoft-ds": 445,
            "irc": 6667,
        }
        if s in service_map:
            return service_map[s]
        if s.startswith("0x"):
            try:
                return max(0, min(int(s, 16), 65535))
            except ValueError:
                return 0
        try:
            return max(0, min(int(float(s)), 65535))
        except (ValueError, TypeError):
            return 0

    def extract_features(
        self,
        df: pd.DataFrame,
        update_state: bool = True,
    ) -> Tuple[np.ndarray, List[str]]:
        """Extract continuous feature matrix [N, D] from raw Argus DataFrame.

        Parameters
        ----------
        df : pd.DataFrame
            DataFrame containing 14 raw Argus columns.
        update_state : bool
            Whether to update rolling host history as flows are processed.

        Returns
        -------
        Tuple[np.ndarray, List[str]]
            Extracted float32 feature array of shape (N, 31) and list of feature names.
        """
        n_rows = len(df)
        if n_rows == 0:
            return np.empty((0, len(self.FEATURE_NAMES)), dtype=np.float32), list(self.FEATURE_NAMES)

        # 1. Parse timestamps
        if "StartTime" in df.columns:
            st = df["StartTime"]
            if pd.api.types.is_datetime64_any_dtype(st):
                ts = st.values.astype("int64") / 1e9
            elif pd.api.types.is_numeric_dtype(st):
                ts = st.values.astype("float64")
            else:
                try:
                    ts = pd.to_datetime(st, format="%Y/%m/%d %H:%M:%S.%f", errors="coerce")
                    if ts.isna().any():
                        ts = pd.to_datetime(st, format="mixed").values.astype("int64") / 1e9
                    else:
                        ts = ts.values.astype("int64") / 1e9
                except Exception:
                    ts = np.arange(n_rows, dtype=np.float64)
        else:
            ts = np.arange(n_rows, dtype=np.float64)

        # 2. Extract and sanitize flow metrics
        dur_col = df["Dur"] if "Dur" in df.columns else pd.Series(np.zeros(n_rows))
        dur = np.maximum(dur_col.fillna(0).values.astype(np.float32), 0.0)

        tot_pkts_col = df["TotPkts"] if "TotPkts" in df.columns else pd.Series(np.zeros(n_rows))
        tot_pkts = np.maximum(tot_pkts_col.fillna(0).values.astype(np.float32), 0.0)

        tot_bytes_col = df["TotBytes"] if "TotBytes" in df.columns else pd.Series(np.zeros(n_rows))
        tot_bytes = np.maximum(tot_bytes_col.fillna(0).values.astype(np.float32), 0.0)

        src_bytes_col = df["SrcBytes"] if "SrcBytes" in df.columns else pd.Series(np.zeros(n_rows))
        src_bytes = np.maximum(src_bytes_col.fillna(0).values.astype(np.float32), 0.0)
        dst_bytes = np.maximum(tot_bytes - src_bytes, 0.0)

        # Flow physics
        log_dur = np.log1p(dur)
        log_tot_pkts = np.log1p(tot_pkts)
        log_tot_bytes = np.log1p(tot_bytes)
        log_src_bytes = np.log1p(src_bytes)
        log_dst_bytes = np.log1p(dst_bytes)
        src_byte_ratio = src_bytes / (tot_bytes + 1.0)
        bytes_per_pkt = tot_bytes / np.maximum(tot_pkts, 1.0)
        pkts_per_sec = tot_pkts / np.maximum(dur, 1e-4)
        bytes_per_sec = tot_bytes / np.maximum(dur, 1e-4)

        # Protocol flags
        proto_col = df["Proto"] if "Proto" in df.columns else pd.Series([""] * n_rows)
        proto_series = proto_col.fillna("").astype(str).str.lower()
        is_tcp = (proto_series == "tcp").values.astype(np.float32)
        is_udp = (proto_series == "udp").values.astype(np.float32)
        is_icmp = (proto_series == "icmp").values.astype(np.float32)

        # Direction flag
        dir_col = df["Dir"] if "Dir" in df.columns else pd.Series([""] * n_rows)
        dir_series = dir_col.fillna("").astype(str)
        is_bidirectional = (dir_series.str.contains("<") & dir_series.str.contains(">")).values.astype(np.float32)

        # Functional port categories (ZERO port literals as continuous IDs)
        dports_raw = df["Dport"].values if "Dport" in df.columns else np.zeros(n_rows)
        sports_raw = df["Sport"].values if "Sport" in df.columns else np.zeros(n_rows)

        dports = np.array([self._parse_port(p) for p in dports_raw], dtype=np.int32)
        sports = np.array([self._parse_port(p) for p in sports_raw], dtype=np.int32)

        is_well_known_dport = (dports < 1024).astype(np.float32)
        is_registered_dport = ((dports >= 1024) & (dports < 49152)).astype(np.float32)
        is_ephemeral_sport = (sports >= 49152).astype(np.float32)

        # State flags
        state_col = df["State"] if "State" in df.columns else pd.Series([""] * n_rows)
        state_series = state_col.fillna("").astype(str).str.upper()
        state_con = state_series.str.contains("CON").values.astype(np.float32)
        state_req = (state_series.str.contains("REQ") | state_series.str.contains("INT")).values.astype(np.float32)
        state_rst = state_series.str.contains("RST").values.astype(np.float32)
        state_fin = state_series.str.contains("FIN").values.astype(np.float32)

        # 3. Causal Rolling Host Context
        src_addrs = df["SrcAddr"].fillna("0.0.0.0").astype(str).values if "SrcAddr" in df.columns else np.full(n_rows, "host")
        dst_addrs = df["DstAddr"].fillna("0.0.0.0").astype(str).values if "DstAddr" in df.columns else np.full(n_rows, "dst")

        host_flow_rate = np.zeros(n_rows, dtype=np.float32)
        host_fanout_unique_dst = np.zeros(n_rows, dtype=np.float32)
        host_fanout_unique_dport = np.zeros(n_rows, dtype=np.float32)
        host_fanout_ratio = np.zeros(n_rows, dtype=np.float32)
        host_iat_mean = np.zeros(n_rows, dtype=np.float32)
        host_iat_std = np.zeros(n_rows, dtype=np.float32)
        host_iat_cv = np.zeros(n_rows, dtype=np.float32)
        host_rolling_bytes_mean = np.zeros(n_rows, dtype=np.float32)
        host_rolling_bytes_std = np.zeros(n_rows, dtype=np.float32)
        host_rolling_src_ratio_mean = np.zeros(n_rows, dtype=np.float32)
        host_unanswered_ratio = np.zeros(n_rows, dtype=np.float32)

        k = self.window_k
        history = self.host_history
        max_h = self.max_tracked_hosts

        # Enforce chronological ordering across flows; if unsorted, process via stable argsort
        # while writing output features back into their exact original row positions.
        is_sorted = bool(np.all(ts[:-1] <= ts[1:])) if n_rows > 1 else True
        eval_indices = np.arange(n_rows) if is_sorted else np.argsort(ts, kind="mergesort")

        for idx_pos in range(n_rows):
            i = int(eval_indices[idx_pos])
            src = src_addrs[i]
            t = ts[i]
            dst = dst_addrs[i]
            dp = dports[i]
            b = tot_bytes[i]
            sr = src_byte_ratio[i]
            un = 1.0 if dst_bytes[i] == 0 else 0.0

            h_entry = history.get(src)
            if h_entry is None:
                if update_state:
                    if len(history) >= max_h:
                        history.popitem(last=False)
                    h_entry = deque(maxlen=k)
                    history[src] = h_entry
                    h_entry.append((t, dst, dp, b, sr, un))

                host_flow_rate[i] = 1.0
                host_fanout_unique_dst[i] = 1.0
                host_fanout_unique_dport[i] = 1.0
                host_fanout_ratio[i] = 1.0
                host_iat_mean[i] = 0.0
                host_iat_std[i] = 0.0
                host_iat_cv[i] = 0.0
                host_rolling_bytes_mean[i] = b
                host_rolling_bytes_std[i] = 0.0
                host_rolling_src_ratio_mean[i] = sr
                host_unanswered_ratio[i] = un
            else:
                if update_state:
                    history.move_to_end(src)
                    h_entry.append((t, dst, dp, b, sr, un))

                w_len = len(h_entry)
                dt = max(float(h_entry[-1][0] - h_entry[0][0]), 0.0)
                host_flow_rate[i] = float(w_len) / max(dt, 0.1)

                u_dst = len({item[1] for item in h_entry})
                u_dp = len({item[2] for item in h_entry})
                host_fanout_unique_dst[i] = float(u_dst)
                host_fanout_unique_dport[i] = float(u_dp)
                host_fanout_ratio[i] = float(u_dst) / float(w_len)

                if w_len > 1:
                    iats = [max(float(h_entry[j][0] - h_entry[j - 1][0]), 0.0) for j in range(1, w_len)]
                    m_iat = max(float(sum(iats) / len(iats)), 0.0)
                    var_iat = max(float(sum((x - m_iat) ** 2 for x in iats) / len(iats)), 0.0)
                    s_iat = var_iat ** 0.5
                    host_iat_mean[i] = float(m_iat)
                    host_iat_std[i] = float(s_iat)
                    host_iat_cv[i] = float(s_iat / max(m_iat, 1e-4))

                tot_b = sum(item[3] for item in h_entry)
                m_b = tot_b / w_len
                host_rolling_bytes_mean[i] = float(m_b)
                var_b = max(float(sum((item[3] - m_b) ** 2 for item in h_entry) / w_len), 0.0)
                host_rolling_bytes_std[i] = float(var_b ** 0.5)
                host_rolling_src_ratio_mean[i] = float(sum(item[4] for item in h_entry) / w_len)
                host_unanswered_ratio[i] = float(sum(item[5] for item in h_entry) / w_len)

        # 4. Assemble into pre-allocated feature matrix (zero double-allocation)
        feature_matrix = np.empty((n_rows, len(self.FEATURE_NAMES)), dtype=np.float32)
        feature_matrix[:, 0] = log_dur
        feature_matrix[:, 1] = log_tot_pkts
        feature_matrix[:, 2] = log_tot_bytes
        feature_matrix[:, 3] = log_src_bytes
        feature_matrix[:, 4] = log_dst_bytes
        feature_matrix[:, 5] = src_byte_ratio
        feature_matrix[:, 6] = bytes_per_pkt
        feature_matrix[:, 7] = pkts_per_sec
        feature_matrix[:, 8] = bytes_per_sec
        feature_matrix[:, 9] = is_tcp
        feature_matrix[:, 10] = is_udp
        feature_matrix[:, 11] = is_icmp
        feature_matrix[:, 12] = is_bidirectional
        feature_matrix[:, 13] = is_well_known_dport
        feature_matrix[:, 14] = is_registered_dport
        feature_matrix[:, 15] = is_ephemeral_sport
        feature_matrix[:, 16] = state_con
        feature_matrix[:, 17] = state_req
        feature_matrix[:, 18] = state_rst
        feature_matrix[:, 19] = state_fin
        feature_matrix[:, 20] = host_flow_rate
        feature_matrix[:, 21] = host_fanout_unique_dst
        feature_matrix[:, 22] = host_fanout_unique_dport
        feature_matrix[:, 23] = host_fanout_ratio
        feature_matrix[:, 24] = host_iat_mean
        feature_matrix[:, 25] = host_iat_std
        feature_matrix[:, 26] = host_iat_cv
        feature_matrix[:, 27] = host_rolling_bytes_mean
        feature_matrix[:, 28] = host_rolling_bytes_std
        feature_matrix[:, 29] = host_rolling_src_ratio_mean
        feature_matrix[:, 30] = host_unanswered_ratio

        # Anti-leakage verification: Confirm zero NaN, inf, or negative physical values
        feature_matrix = np.maximum(feature_matrix, 0.0)
        np.nan_to_num(feature_matrix, copy=False, nan=0.0, posinf=1e6, neginf=0.0)

        return feature_matrix, list(self.FEATURE_NAMES)
