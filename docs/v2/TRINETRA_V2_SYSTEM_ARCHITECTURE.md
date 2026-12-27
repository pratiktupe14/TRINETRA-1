# TRINETRA v2.0 — Five-Layer System Architecture

![TRINETRA v2.0 Five-Layer Architecture](trinetra_v2_five_layer_architecture.svg)

## Layer 1 — Network Intelligence (`v1.0 Active`)
Reuses existing `Npcap 1.90` / `Scapy` passive capture (authorized only), `280-D` Domain A flow-state encoder, segregated `14-D -> 31-D / 65-D` Domain B Argus NetFlow pipeline, frozen Production `StateResidualDynamicsModel`, detached `ShadowIntelligenceService` (`25` unpromoted models), EVT/GPD anomaly estimation, Mahalanobis OOD abstention, threat intelligence, and network topology.

## Layer 2 — Endpoint Intelligence (`Schema Foundation v2.0.0`)
Implemented as a strictly typed data contract in `src/shield_rca/v2/endpoint_schema.py` (`network_280d_compatible = False`) covering device identity (hashed hostname), OS info, process metadata, service health, file integrity events, network connection metadata, AV/firewall status, security events, resource utilization, timestamps, provenance, missing feature flags, and collection permission status. Active OS collectors begin in Phase `7.1`.

## Layer 3 — Predictive Defence Intelligence (`Design Only`)
Documents the planned transition from passive state forecasting $S_{t+k} = WM(S_t, H_t)$ to action-conditioned counterfactual forecasting $S_{t+k} = WM(S_t, H_t, a_t)$. No models are trained in Phase 7.0.

## Layer 4 — CyberHeal Response (`Simulation & Fail-Closed Interfaces`)
Preserves the existing **15** deterministic agent/orchestration roles without duplication, maps **12** planned v2.0 responsibilities (`agent_foundation.py`), and defines **8** pluggable adapter interfaces (`execution_adapters.py`) with `real_execution_enabled = False`.

## Layer 5 — Guardian Governance (`v4.2.0 Active + v2.0 Policy Foundation`)
Preserves all existing 19-check Guardian safety rules, SHA-256 `plan_hash` approvals, `ExecutionFence`, and hash-chained SQLite `audit_events`. Adds `GuardianV2PolicyEngine` (`guardian_v2.py`) supporting `ExecutionMode` tiers, explicit emergency-stop latches, execution-disable toggles, idempotency enforcement, and Phase 7.0 host-mode blocking.
