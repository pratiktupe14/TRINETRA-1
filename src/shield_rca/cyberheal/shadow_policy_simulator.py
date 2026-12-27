"""CyberHeal Shadow-Mode Policy Gate & Blast-Radius Simulator (ACT -> VERIFY in SAFE_MODE=True).

Simulates autonomous incident containment without modifying live systems:
- Strict non-negotiable invariant: SAFE_MODE=True is enforced at all times.
- Any attempt to trigger live OS/firewall/socket commands raises a hard RuntimeError.
- Tiered governance:
    * Tier 0: OBSERVE_ONLY (below threshold)
    * Tier 1: SOC_TRIAGE_QUEUE (single-window alert above Val 1% FPR threshold)
    * Tier 2: HIGH_PRIORITY_ESCALATION (multi-window persistent or above 0.1% FPR)
    * Tier 3: SIMULATED_CONTAINMENT_PROPOSAL (always blocked in SAFE_MODE=True)
- Attaches deterministic rollback specs and post-action verification criteria.
- Computes operational blast-radius metrics across full network populations.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
import logging
import os
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

SAFE_MODE: bool = os.getenv("SAFE_MODE", "true").lower() in ("true", "1", "yes")


class PolicyTier(str, Enum):
    """Tiered governance policy gates for threat containment."""
    TIER_0_OBSERVE_ONLY = "Tier 0 — OBSERVE_ONLY"
    TIER_1_SOC_TRIAGE_QUEUE = "Tier 1 — SOC_TRIAGE_QUEUE"
    TIER_2_HIGH_PRIORITY_ESCALATION = "Tier 2 — HIGH_PRIORITY_ESCALATION"
    TIER_3_SIMULATED_CONTAINMENT_PROPOSAL = "Tier 3 — SIMULATED_CONTAINMENT_PROPOSAL"


@dataclass
class SimulatedContainmentRecord:
    """Detailed record of a shadow-simulated policy action."""
    host_addr: str
    window_idx: int
    score: float
    calibrated_threshold: float
    tier: PolicyTier
    execution_status: str  # e.g. "DRY_RUN_BLOCKED_SAFE_MODE" or "SOC_TRIAGE_QUEUED"
    safe_mode_enforced: bool
    consecutive_anomalous_windows: int
    proposed_containment_action: str
    rollback_plan: str
    verification_criteria: str
    is_true_botnet: int
    cumulative_anomalous_windows: int = 0
    incident_duration_minutes: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["tier"] = self.tier.value
        return d


class CyberHealShadowSimulator:
    """Autonomous CyberHeal Shadow Simulator with Blast-Radius Auditing."""

    def __init__(
        self,
        safe_mode: bool = True,
        blast_radius_tolerance: float = 0.0,
    ) -> None:
        """Initialize shadow simulator.

        Parameters
        ----------
        safe_mode : bool
            Must be True. Enforces dry-run block on live actuators.
        blast_radius_tolerance : float
            Maximum acceptable false containment rate for automated actions (default: 0.0 = zero benign disruption allowed).
        """
        if not safe_mode or not SAFE_MODE:
            raise RuntimeError(
                "CRITICAL VIOLATION: CyberHealShadowSimulator can ONLY be initialized with SAFE_MODE=True!"
            )
        self.safe_mode = True
        self.blast_radius_tolerance = blast_radius_tolerance
        self.host_consecutive_anomalies: Dict[str, int] = {}
        self.host_last_window_idx: Dict[str, int] = {}
        self.host_cumulative_anomalies: Dict[str, int] = {}

    def reset_state(self) -> None:
        """Clear tracking memory across independent scenarios."""
        self.host_consecutive_anomalies.clear()
        self.host_last_window_idx.clear()
        self.host_cumulative_anomalies.clear()

    def evaluate_host_window(
        self,
        src_addr: str,
        window_idx: int,
        score: float,
        tau_1pct: float,
        tau_01pct: float,
        is_botnet: int,
    ) -> SimulatedContainmentRecord:
        """Chronologically evaluate a single 5-minute host-window through the policy gate."""
        if not self.safe_mode or not SAFE_MODE:
            raise RuntimeError("CRITICAL VIOLATION: Live action attempted while SAFE_MODE must be True!")

        is_alert = (score >= tau_1pct)
        prev_consec = self.host_consecutive_anomalies.get(src_addr, 0)
        prev_widx = self.host_last_window_idx.get(src_addr, -1)
        prev_cumul = self.host_cumulative_anomalies.get(src_addr, 0)

        if is_alert:
            # Check strict consecutive temporal adjacency: must be exactly window_idx == prev_widx + 1
            if prev_widx != -1 and window_idx == prev_widx + 1:
                consec = prev_consec + 1
            else:
                consec = 1
            cumul = prev_cumul + 1
        else:
            consec = 0
            cumul = prev_cumul

        self.host_consecutive_anomalies[src_addr] = consec
        self.host_last_window_idx[src_addr] = window_idx
        self.host_cumulative_anomalies[src_addr] = cumul

        # Policy Gate Assignment
        if not is_alert:
            tier = PolicyTier.TIER_0_OBSERVE_ONLY
            exec_status = "QUIESCENT_OBSERVE"
            proposed_act = "NONE"
            rollback = "NONE"
            verify = "CONTINUE_TELEMETRY_MONITORING"
        elif consec >= 3 or (consec >= 2 and score >= tau_01pct):
            # High-confidence persistent multi-window anomaly -> Tier 3
            tier = PolicyTier.TIER_3_SIMULATED_CONTAINMENT_PROPOSAL
            exec_status = "DRY_RUN_BLOCKED_SAFE_MODE"
            proposed_act = f"DYNAMIC_ISOLATION_VLAN: Move host {src_addr} to quarantine segment"
            rollback = f"RESTORE_DEFAULT_VLAN: Re-route host {src_addr} to original subnet within < 10s"
            verify = "VERIFY_DROP_IN_ATTACK_FLOWS_AND_PRESERVE_SESSION_INTEGRITY"
        elif consec >= 2 or score >= tau_01pct:
            # Persistent anomaly or extreme single-window spike -> Tier 2
            tier = PolicyTier.TIER_2_HIGH_PRIORITY_ESCALATION
            exec_status = "SOC_HIGH_PRIORITY_DISPATCH"
            proposed_act = f"RATE_LIMIT_EGRESS_PORT: Throttle outbound bandwidth for host {src_addr}"
            rollback = f"RESTORE_LINE_RATE: Remove QoS bandwidth cap on host {src_addr}"
            verify = "VERIFY_NORMAL_BANDWIDTH_RETURN"
        else:
            # Single-window transient alert -> Tier 1
            tier = PolicyTier.TIER_1_SOC_TRIAGE_QUEUE
            exec_status = "SOC_TRIAGE_QUEUED"
            proposed_act = f"LOG_ENHANCED_PACKET_TRACE: Enable selective flow logging for {src_addr}"
            rollback = "DISABLE_TRACE_LOGGING"
            verify = "VERIFY_NO_ESCALATION_IN_NEXT_300S"

        return SimulatedContainmentRecord(
            host_addr=src_addr,
            window_idx=window_idx,
            score=round(float(score), 4),
            calibrated_threshold=round(float(tau_1pct), 4),
            tier=tier,
            execution_status=exec_status,
            safe_mode_enforced=True,
            consecutive_anomalous_windows=consec,
            proposed_containment_action=proposed_act,
            rollback_plan=rollback,
            verification_criteria=verify,
            is_true_botnet=int(is_botnet),
            cumulative_anomalous_windows=cumul,
            incident_duration_minutes=round(float(consec * 5.0), 1),
        )

    def audit_scenario_blast_radius(
        self,
        host_df: pd.DataFrame,
        tau_1pct: float,
        tau_01pct: float,
        raw_flow_count: int,
        scenario_label: str = "CTU-13 Scenario",
    ) -> Tuple[Dict[str, Any], List[SimulatedContainmentRecord]]:
        """Simulate policy gate chronologically over an entire scenario and compute blast-radius audit."""
        self.reset_state()
        records: List[SimulatedContainmentRecord] = []

        # Sort chronologically by window_idx then src_addr
        df_sorted = host_df.sort_values(by=["window_idx", "src_addr"]).reset_index(drop=True)

        for _, row in df_sorted.iterrows():
            rec = self.evaluate_host_window(
                src_addr=str(row["src_addr"]),
                window_idx=int(row["window_idx"]),
                score=float(row["host_score"]),
                tau_1pct=tau_1pct,
                tau_01pct=tau_01pct,
                is_botnet=int(row["is_botnet"]),
            )
            records.append(rec)

        # Unique botnet hosts in ground truth
        botnet_hosts_gt = set(df_sorted[df_sorted["is_botnet"] == 1]["src_addr"].unique())
        benign_hosts_gt = set(df_sorted[df_sorted["is_botnet"] == 0]["src_addr"].unique()) - botnet_hosts_gt
        n_unique_bot_hosts = len(botnet_hosts_gt)

        # Count hosts flagged by Tier
        t1_hosts = set(r.host_addr for r in records if r.tier in (PolicyTier.TIER_1_SOC_TRIAGE_QUEUE, PolicyTier.TIER_2_HIGH_PRIORITY_ESCALATION, PolicyTier.TIER_3_SIMULATED_CONTAINMENT_PROPOSAL))
        t2_hosts = set(r.host_addr for r in records if r.tier in (PolicyTier.TIER_2_HIGH_PRIORITY_ESCALATION, PolicyTier.TIER_3_SIMULATED_CONTAINMENT_PROPOSAL))
        t3_hosts = set(r.host_addr for r in records if r.tier == PolicyTier.TIER_3_SIMULATED_CONTAINMENT_PROPOSAL)

        botnet_t1 = len(botnet_hosts_gt.intersection(t1_hosts))
        botnet_t2 = len(botnet_hosts_gt.intersection(t2_hosts))
        botnet_t3 = len(botnet_hosts_gt.intersection(t3_hosts))

        # Blast Radius: Benign hosts that would have been disrupted if Tier 3 auto-blocking were enabled!
        benign_t3_disrupted = len(benign_hosts_gt.intersection(t3_hosts))

        # Alert Compression Ratio: raw alerting flows vs deduplicated host-window incidents
        total_host_windows = len(records)
        alerting_windows = sum(1 for r in records if r.tier != PolicyTier.TIER_0_OBSERVE_ONLY)
        compression_ratio = float(raw_flow_count / max(alerting_windows, 1))

        # Projected SOC load per 10,000 host windows
        soc_daily_triage_load = round((alerting_windows / max(total_host_windows, 1)) * 10000.0, 1)

        # Explicit Safety Verdict
        # Automated blocking is strictly PROHIBITED if ANY benign host is caught in Tier 3!
        if benign_t3_disrupted > 0:
            containment_verdict = "PROHIBITED (EXCESSIVE BENIGN BLAST RADIUS)"
        elif botnet_t3 > 0:
            containment_verdict = "QUALIFIED_SAFE_UNDER_HUMAN_APPROVAL"
        else:
            containment_verdict = "OBSERVE_ONLY (INSUFFICIENT AUTONOMOUS CONFIDENCE)"

        metrics = {
            "Scenario": scenario_label,
            "Total_Host_Windows": total_host_windows,
            "Alerting_Host_Windows": alerting_windows,
            "Raw_Flows_Evaluated": raw_flow_count,
            "Alert_Compression_Ratio": f"{compression_ratio:.1f} : 1",
            "Unique_Botnet_Hosts_Total": n_unique_bot_hosts,
            "Botnet_Hosts_Flagged_Tier1": botnet_t1,
            "Botnet_Hosts_Flagged_Tier2": botnet_t2,
            "Botnet_Hosts_Proposed_Tier3": botnet_t3,
            "Benign_Hosts_Disrupted_If_Tier3_AutoBlocked": benign_t3_disrupted,
            "SOC_Triage_Load_Per_10k_Windows": soc_daily_triage_load,
            "Autonomous_Containment_Verdict": containment_verdict,
        }
        return metrics, records
