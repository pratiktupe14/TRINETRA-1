"""Host-Level SOC Alert Aggregator for CTU-13 Telemetry.

Translates single-flow anomaly scores into enterprise host-window alerts:
1. Partitions traffic into causal, chronological (SrcAddr, 5-minute window) entities.
2. Aggregates continuous flow scores per host-window via p95 or max pooling.
3. Sets host-window ground truth = 1 if and only if that host originated botnet traffic in that window.
4. Calculates enterprise SOC metrics:
   - Unique Botnet Hosts Detected (Host Detection Rate)
   - Host-Window ROC-AUC and PR-AUC
   - Host-Recall @ 1.0% and 0.1% FPR
   - False Alarm Host-Windows per 1000 Benign Host-Windows
"""

from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, confusion_matrix, roc_auc_score, roc_curve


class HostLevelAggregator:
    """Aggregates flow-level anomaly detections into host-window SOC triage alerts."""

    def __init__(
        self,
        window_seconds: float = 300.0,
        aggregation: str = "p95",
        min_flows: int = 1,
    ) -> None:
        """Initialize host-level aggregator.

        Parameters
        ----------
        window_seconds : float
            Length of each time window in seconds (default: 300.0s = 5 minutes).
        aggregation : str
            Pooling method for flow scores: 'p95' (robust high quantile) or 'max'.
        min_flows : int
            Minimum flows required to report a host window (default: 1).
        """
        self.window_seconds = float(window_seconds)
        self.aggregation = aggregation
        self.min_flows = int(min_flows)

    @staticmethod
    def parse_timestamps(time_series: pd.Series) -> np.ndarray:
        """Parse CTU-13 StartTime strings into relative epoch seconds."""
        ts_dt = pd.to_datetime(time_series)
        # In pandas 2.0+, ts_dt can be datetime64[us] or datetime64[ns].
        # Explicitly convert to datetime64[ns] before dividing by 1e9 to avoid microsecond truncation.
        sec = ts_dt.to_numpy(dtype="datetime64[ns]").astype(np.float64) / 1e9
        return sec

    def aggregate_flows(
        self,
        start_times: np.ndarray,
        src_addrs: np.ndarray,
        flow_scores: np.ndarray,
        is_botnet: np.ndarray,
        scenario_start_epoch: Optional[float] = None,
        features: Optional[np.ndarray] = None,
    ) -> pd.DataFrame:
        """Aggregate flow-level predictions into causal (SrcAddr, 5-min window) records.

        Parameters
        ----------
        start_times : np.ndarray
            POSIX timestamps in seconds.
        src_addrs : np.ndarray
            Source IP addresses (strings).
        flow_scores : np.ndarray
            Continuous flow anomaly scores.
        is_botnet : np.ndarray
            Binary flow labels (1 for botnet, 0 for benign/background).
        scenario_start_epoch : Optional[float]
            Fixed scenario start epoch in seconds. If None, uses min(start_times).
        features : Optional[np.ndarray]
            Flow features array (N, D) to aggregate into host-window feature vectors.

        Returns
        -------
        pd.DataFrame with columns: ['src_addr', 'window_idx', 'host_score', 'is_botnet', 'flow_count',
                                    'window_start_sec', 'window_end_sec', 'first_flow_time', 'last_flow_time']
        """
        n_flows = len(src_addrs)
        cols = [
            "src_addr", "window_idx", "host_score", "is_botnet", "flow_count",
            "window_start_sec", "window_end_sec", "first_flow_time", "last_flow_time"
        ]
        if n_flows == 0:
            return pd.DataFrame(columns=cols)

        t_min = float(scenario_start_epoch if scenario_start_epoch is not None else np.min(start_times))
        rel_times = start_times - t_min
        win_indices = np.floor(rel_times / self.window_seconds).astype(int)

        df_flows = pd.DataFrame({
            "src_addr": src_addrs,
            "window_idx": win_indices,
            "score": flow_scores,
            "is_botnet": is_botnet.astype(int),
            "start_time": start_times,
        })

        if self.aggregation == "max":
            score_agg = ("score", "max")
            g = df_flows.groupby(["src_addr", "window_idx"], sort=True)
            host_windows = g.agg(
                host_score=score_agg,
                is_botnet=("is_botnet", "max"),
                flow_count=("score", "count"),
                first_flow_time=("start_time", "min"),
                last_flow_time=("start_time", "max"),
            ).reset_index()
        elif self.aggregation == "mean":
            score_agg = ("score", "mean")
            g = df_flows.groupby(["src_addr", "window_idx"], sort=True)
            host_windows = g.agg(
                host_score=score_agg,
                is_botnet=("is_botnet", "max"),
                flow_count=("score", "count"),
                first_flow_time=("start_time", "min"),
                last_flow_time=("start_time", "max"),
            ).reset_index()
        elif self.aggregation == "top3_mean":
            df_sorted = df_flows.sort_values(by="score", ascending=False)
            df_top3 = df_sorted.groupby(["src_addr", "window_idx"], sort=False).head(3)
            g = df_flows.groupby(["src_addr", "window_idx"], sort=True)
            host_windows = g.agg(
                is_botnet=("is_botnet", "max"),
                flow_count=("score", "count"),
                first_flow_time=("start_time", "min"),
                last_flow_time=("start_time", "max"),
            ).reset_index()
            top3_s = df_top3.groupby(["src_addr", "window_idx"], sort=True)["score"].mean().reset_index()
            top3_s.rename(columns={"score": "host_score"}, inplace=True)
            host_windows = pd.merge(host_windows, top3_s, on=["src_addr", "window_idx"], how="left")
        else:
            score_agg = ("score", lambda x: float(np.percentile(x, 95.0)))
            g = df_flows.groupby(["src_addr", "window_idx"], sort=True)
            host_windows = g.agg(
                host_score=score_agg,
                is_botnet=("is_botnet", "max"),
                flow_count=("score", "count"),
                first_flow_time=("start_time", "min"),
                last_flow_time=("start_time", "max"),
            ).reset_index()

        host_windows["window_start_sec"] = t_min + host_windows["window_idx"] * self.window_seconds
        host_windows["window_end_sec"] = host_windows["window_start_sec"] + self.window_seconds

        if self.min_flows > 1:
            host_windows = host_windows[host_windows["flow_count"] >= self.min_flows].reset_index(drop=True)

        return host_windows

    def evaluate_host_windows(
        self,
        host_df: pd.DataFrame,
        flow_calibrated_threshold: float,
    ) -> Dict[str, Any]:
        """Compute SOC triage operational metrics on aggregated host windows."""
        if len(host_df) == 0:
            return {}

        y_true = host_df["is_botnet"].to_numpy(dtype=int)
        scores = host_df["host_score"].to_numpy(dtype=float)
        src_addrs = host_df["src_addr"].to_numpy()

        n_total = len(y_true)
        n_bot_win = int(np.sum(y_true == 1))
        n_ben_win = n_total - n_bot_win

        # Unique botnet hosts in ground truth
        botnet_hosts_all = set(src_addrs[y_true == 1])
        n_unique_bot_hosts = len(botnet_hosts_all)

        # Host detection: hosts with at least 1 alert
        alerts = (scores >= flow_calibrated_threshold).astype(int)
        alert_hosts = set(src_addrs[alerts == 1])
        botnet_hosts_detected = botnet_hosts_all.intersection(alert_hosts)
        n_unique_bot_detected = len(botnet_hosts_detected)
        host_detection_rate = float(n_unique_bot_detected / max(n_unique_bot_hosts, 1))

        # Discrimination metrics
        try:
            roc_auc = float(roc_auc_score(y_true, scores)) if len(np.unique(y_true)) > 1 else 0.50
            pr_auc = float(average_precision_score(y_true, scores)) if len(np.unique(y_true)) > 1 else (n_bot_win / max(n_total, 1))
        except Exception:
            roc_auc = 0.50
            pr_auc = 0.0

        # Recall at target FPR
        r_at_1 = 0.0
        r_at_01 = 0.0
        if len(np.unique(y_true)) > 1:
            fpr_arr, tpr_arr, _ = roc_curve(y_true, scores)
            idx_1 = np.where(fpr_arr <= 0.010)[0]
            r_at_1 = float(tpr_arr[idx_1[-1]]) if len(idx_1) > 0 else 0.0
            idx_01 = np.where(fpr_arr <= 0.001)[0]
            r_at_01 = float(tpr_arr[idx_01[-1]]) if len(idx_01) > 0 else 0.0

        # Confusion matrix at threshold
        cm = confusion_matrix(y_true, alerts, labels=[0, 1])
        tn, fp, fn, tp = cm.ravel()
        fpr = float(fp) / max(fp + tn, 1)
        false_alarms_per_1000 = float(fpr * 1000.0)

        # Time-to-First-Detection (TTD) metrics
        ttd_min_list: List[float] = []
        causal_ttd_list: List[float] = []
        win_lag_list: List[int] = []
        never_detected = 0

        for h in botnet_hosts_all:
            h_bot_df = host_df[(host_df["src_addr"] == h) & (host_df["is_botnet"] == 1)].sort_values(by="window_idx")
            if len(h_bot_df) == 0:
                continue
            first_bot_win = h_bot_df.iloc[0]
            t_first_bot = float(first_bot_win["first_flow_time"]) if "first_flow_time" in first_bot_win else float(first_bot_win["window_start_sec"] if "window_start_sec" in first_bot_win else first_bot_win["window_idx"] * self.window_seconds)
            first_bot_widx = int(first_bot_win["window_idx"])

            h_alert_df = host_df[(host_df["src_addr"] == h) & (host_df["host_score"] >= flow_calibrated_threshold)].sort_values(by="window_idx")
            if len(h_alert_df) > 0:
                first_alert_win = h_alert_df.iloc[0]
                first_alert_widx = int(first_alert_win["window_idx"])
                t_alert_end = float(first_alert_win["window_end_sec"]) if "window_end_sec" in first_alert_win else float((first_alert_widx + 1) * self.window_seconds)
                t_first_alert = float(first_alert_win["first_flow_time"]) if "first_flow_time" in first_alert_win else float(first_alert_win["window_start_sec"] if "window_start_sec" in first_alert_win else first_alert_widx * self.window_seconds)

                # Causal window TTD: from first bot flow until end of alerting tumbling window
                causal_ttd_sec = max(0.0, t_alert_end - t_first_bot)
                causal_ttd_list.append(round(causal_ttd_sec / 60.0, 2))

                # Window index lag
                win_lag = max(0, first_alert_widx - first_bot_widx)
                win_lag_list.append(win_lag)

                # Flow-time difference (legacy metric)
                ttd_sec = max(0.0, t_first_alert - t_first_bot)
                ttd_min_list.append(round(ttd_sec / 60.0, 2))
            else:
                never_detected += 1

        med_ttd = float(np.median(ttd_min_list)) if len(ttd_min_list) > 0 else 0.0
        mean_ttd = float(np.mean(ttd_min_list)) if len(ttd_min_list) > 0 else 0.0
        min_ttd = float(np.min(ttd_min_list)) if len(ttd_min_list) > 0 else 0.0
        max_ttd = float(np.max(ttd_min_list)) if len(ttd_min_list) > 0 else 0.0

        causal_ttd_mean = float(np.mean(causal_ttd_list)) if len(causal_ttd_list) > 0 else 0.0
        causal_ttd_median = float(np.median(causal_ttd_list)) if len(causal_ttd_list) > 0 else 0.0
        win_lag_mean = float(np.mean(win_lag_list)) if len(win_lag_list) > 0 else 0.0

        return {
            "Total_Host_Windows": n_total,
            "Botnet_Host_Windows": n_bot_win,
            "Benign_Host_Windows": n_ben_win,
            "Unique_Botnet_Hosts": n_unique_bot_hosts,
            "Unique_Botnet_Hosts_Detected": n_unique_bot_detected,
            "Host_Detection_Rate": f"{host_detection_rate * 100.0:.2f}%",
            "Host_Window_ROC_AUC": round(roc_auc, 4),
            "Host_Window_PR_AUC": round(pr_auc, 4),
            "Host_Recall@1%FPR": f"{r_at_1 * 100.0:.2f}%",
            "Host_Recall@0.1%FPR": f"{r_at_01 * 100.0:.2f}%",
            "False_Alarm_Host_Windows_Per_1000_Benign_Host_Windows": round(false_alarms_per_1000, 2),
            "Causal_Window_TTD_Min": round(causal_ttd_mean, 2),
            "Median_Causal_Window_TTD_Min": round(causal_ttd_median, 2),
            "Window_Index_Lag": round(win_lag_mean, 2),
            "Median_TTD_Minutes": round(med_ttd, 2),
            "Mean_TTD_Minutes": round(mean_ttd, 2),
            "Min_TTD_Minutes": round(min_ttd, 2),
            "Max_TTD_Minutes": round(max_ttd, 2),
            "Never_Detected_Hosts": never_detected,
        }
