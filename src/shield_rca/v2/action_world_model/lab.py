"""Controlled Paired-Intervention Counterfactual Experiment Lab (Phase 7.8 — Scenarios A–H).

Lightweight, reproducible, zero external/host effects. Generates paired (action vs NO_ACTION)
experiences labeled honestly as SIMULATED_INTERVENTION or UNSUPPORTED_ACTION.
"""

from __future__ import annotations

import random

from .models import (
    ActionOutcomeRecord,
    CyberDigitalTwinState,
    DefensiveActionType,
    EndpointTwinState,
    EvidenceClass,
    NetworkTwinState,
    SecurityTwinState,
)


def _make_initial_state(scenario_id: str) -> CyberDigitalTwinState:
    base_net = NetworkTwinState(active_flows=12.0, anomaly_score=0.25, peer_reachable=1.0)
    base_ep = EndpointTwinState(app_healthy=1.0, service_available=1.0, config_aligned=1.0, file_integrity_ok=1.0, cpu_percent=22.0, ram_percent=48.0)
    base_sec = SecurityTwinState(contained=0.0, vuln_present=0.0, backup_verified=1.0, threat_confirmed=0.0)
    if scenario_id == "SCEN_A_APP_FAILURE":
        base_ep.app_healthy = 0.0
    elif scenario_id == "SCEN_B_SERVICE_FAILURE":
        base_ep.service_available = 0.0
    elif scenario_id == "SCEN_C_CONFIG_DRIFT":
        base_ep.config_aligned = 0.0
    elif scenario_id == "SCEN_D_CONTAINMENT":
        base_sec.threat_confirmed = 1.0
        base_net.anomaly_score = 0.85
    elif scenario_id == "SCEN_E_DATA_RESTORE":
        base_ep.file_integrity_ok = 0.0
        base_sec.backup_verified = 1.0
    elif scenario_id == "SCEN_F_CODE_PATCH":
        base_sec.vuln_present = 1.0
    elif scenario_id == "SCEN_G_VERIFY_FAIL_ROLLBACK":
        base_ep.app_healthy = 0.0
    elif scenario_id == "SCEN_H_UNSUPPORTED":
        base_sec.threat_confirmed = 1.0
    return CyberDigitalTwinState(provenance=f"counterfactual_lab:{scenario_id}", network=base_net, endpoint=base_ep, security=base_sec)


SCENARIO_PAIRED_ACTIONS: dict[str, tuple[DefensiveActionType, DefensiveActionType]] = {
    "SCEN_A_APP_FAILURE": (DefensiveActionType.NO_ACTION, DefensiveActionType.APPLICATION_RECOVERY),
    "SCEN_B_SERVICE_FAILURE": (DefensiveActionType.NO_ACTION, DefensiveActionType.SERVICE_RECOVERY),
    "SCEN_C_CONFIG_DRIFT": (DefensiveActionType.NO_ACTION, DefensiveActionType.CONFIGURATION_REPAIR),
    "SCEN_D_CONTAINMENT": (DefensiveActionType.NO_ACTION, DefensiveActionType.ENDPOINT_CONTAINMENT),
    "SCEN_E_DATA_RESTORE": (DefensiveActionType.NO_ACTION, DefensiveActionType.VERIFIED_DATA_RESTORATION),
    "SCEN_F_CODE_PATCH": (DefensiveActionType.NO_ACTION, DefensiveActionType.SECURE_CODE_PATCH),
    "SCEN_G_VERIFY_FAIL_ROLLBACK": (DefensiveActionType.NO_ACTION, DefensiveActionType.APPLICATION_RECOVERY),
    "SCEN_H_UNSUPPORTED": (DefensiveActionType.NO_ACTION, DefensiveActionType.FIREWALL_POLICY_CHANGE),
}


def run_paired_experiments(n_seeds: int = 8) -> list[ActionOutcomeRecord]:
    """Generate deterministic paired counterfactual episodes (intervention vs NO_ACTION)."""
    records: list[ActionOutcomeRecord] = []
    for scen_id, (ctrl_act, intv_act) in SCENARIO_PAIRED_ACTIONS.items():
        for seed in range(n_seeds):
            rng = random.Random(1000 + seed * 17 + hash(scen_id) % 97)
            ep_id = f"{scen_id}_S{seed}"
            for act in (ctrl_act, intv_act):
                s0 = _make_initial_state(scen_id)
                s1 = s0.model_copy(deep=True)
                verified = False
                disruption = 0.0
                dur_ms = 0.0
                rb = False
                ev_cls = EvidenceClass.SIMULATED_INTERVENTION
                fail_reason = None

                if act == DefensiveActionType.NO_ACTION:
                    verified = False
                    disruption = 0.0
                    dur_ms = 0.0
                elif scen_id == "SCEN_A_APP_FAILURE" and act == DefensiveActionType.APPLICATION_RECOVERY:
                    s1.endpoint.app_healthy = 1.0
                    verified = True
                    disruption = 0.1
                    dur_ms = 240.0 + rng.uniform(-20, 20)
                elif scen_id == "SCEN_B_SERVICE_FAILURE" and act == DefensiveActionType.SERVICE_RECOVERY:
                    s1.endpoint.service_available = 1.0
                    verified = True
                    disruption = 0.15
                    dur_ms = 310.0 + rng.uniform(-25, 25)
                elif scen_id == "SCEN_C_CONFIG_DRIFT" and act == DefensiveActionType.CONFIGURATION_REPAIR:
                    s1.endpoint.config_aligned = 1.0
                    verified = True
                    disruption = 0.05
                    dur_ms = 90.0 + rng.uniform(-10, 10)
                elif scen_id == "SCEN_D_CONTAINMENT" and act == DefensiveActionType.ENDPOINT_CONTAINMENT:
                    s1.network.peer_reachable = 0.0
                    s1.security.contained = 1.0
                    verified = True
                    disruption = 0.35
                    dur_ms = 120.0 + rng.uniform(-15, 15)
                elif scen_id == "SCEN_E_DATA_RESTORE" and act == DefensiveActionType.VERIFIED_DATA_RESTORATION:
                    s1.endpoint.file_integrity_ok = 1.0
                    verified = True
                    disruption = 0.05
                    dur_ms = 40.0 + rng.uniform(-5, 5)
                elif scen_id == "SCEN_F_CODE_PATCH" and act == DefensiveActionType.SECURE_CODE_PATCH:
                    s1.security.vuln_present = 0.0
                    verified = True
                    disruption = 0.05
                    dur_ms = 180.0 + rng.uniform(-15, 15)
                elif scen_id == "SCEN_G_VERIFY_FAIL_ROLLBACK" and act == DefensiveActionType.APPLICATION_RECOVERY:
                    verified = False
                    rb = True
                    disruption = 0.25
                    dur_ms = 270.0 + rng.uniform(-20, 20)
                    fail_reason = "verification_check_failed_rollback_triggered"
                elif scen_id == "SCEN_H_UNSUPPORTED":
                    ev_cls = EvidenceClass.UNSUPPORTED_ACTION
                    verified = False
                    fail_reason = "host_firewall_action_unsupported"

                records.append(
                    ActionOutcomeRecord(
                        episode_id=ep_id,
                        scenario_id=scen_id,
                        seed=seed,
                        initial_state=s0,
                        action=act,
                        post_state=s1,
                        verified_success=verified,
                        service_disruption=disruption,
                        recovery_duration_ms=round(dur_ms, 2),
                        rollback_triggered=rb,
                        evidence_class=ev_cls,
                        failure_reason=fail_reason,
                    )
                )
    return records
