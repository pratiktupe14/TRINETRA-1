# TRINETRA v2.0 — Containment Recommendation Report (Phase 7.6)

- **Categories (`ContainmentCategory`):** `MONITOR_ONLY`, `INVESTIGATE_DEVICE`, `APPLICATION_LEVEL_LAB_CONTAINMENT`, `MANAGED_ENDPOINT_ISOLATION_PROPOSAL`, `AUTHORIZED_NETWORK_SEGMENTATION_PROPOSAL`, `RECOVERY_ASSESSMENT`, `MANAGED_ENDPOINT_REINTEGRATION_PROPOSAL`, `HUMAN_ESCALATION`.
- **Proportionality:** Every `ContainmentProposal` carries a canonical SHA-256 `plan_hash`, `max_duration_sec`, `idempotency_key`, `verification_conditions`, `reintegration_plan`, and explicit `approval_ref`.
