# TRINETRA v2.0 — Action-Conditioned World Model Research Design (`Phase 7.8 Planned`)

**Status:** **DESIGN ONLY — Zero models trained, evaluated, or promoted in Phase 7.0.**

## 1. Formulation Shift
- **Current v1.0 Passive Model:** $\hat{S}_{t+k|t} = f_{\theta}(S_t, H_t)$
- **Planned v2.0 Action-Conditioned Model:** $\hat{S}_{t+k|t, a} = f_{\theta}(S_t, H_t, a_t, m_t)$, where $a_t$ is an **authorized typed candidate action** (e.g., `NO_ACTION`, `MONITOR_TELEMETRY`, `RATE_LIMIT_IP`, `BLOCK_IP`, `ENDPOINT_ISOLATE`) plus target/context embedding, and $m_t$ encodes missingness/provenance.

## 2. Why Passive Datasets Alone Are Insufficient
Historical passive corpora (`CIC-IDS2017`, `CSE-CIC-IDS2018`, `CTU-13`) record attacks *without* controlled defensive interventions, rollback logs, or counterfactual outcomes. Training an action-conditioned model purely on observational logs would confuse correlation with intervention effect.

## 3. Controlled Laboratory Intervention Data Collection Plan
Collect paired `(S_t, H_t, a_t, S_{t+k}^{observed}, availability_delta, residual_risk, rollback_outcome)` tuples inside isolated disposable lab runs (Phase 7.0+ harness / future VM lab) comparing:
1. `No-action` baseline
2. `Static response policy`
3. `Rule-based response selection`
4. `Action-conditioned World Model` (with calibrated epistemic uncertainty & OOD abstention)

## 4. Safety Invariant
Model predictions remain strictly **advisory** inside `GuardianV2PolicyEngine` and can never bypass human authorization or execute real host actions automatically.
