# TRINETRA — Phase 5.2 Remaining Limitations & Honest Claim Boundaries

All items below were directly observed during Phase 5.2 isolated end-to-end validation in `D:\TRINETRA\TRINETRA-main` (`SAFE_MODE=True`) and are reported without suppression or synthetic adjustment.

---

## 1. Scientific & Predictive Model Limitations

1. **Low Sensitivity of Unscaled Live World Model on Raw CIC-IDS2017 Slices:** When un-tuned real `CIC-IDS2017` attack slices (`DDoS`, `DoS slowloris`, `PortScan`, `FTP-Patator`, `Bot`, `Infiltration`, `Web Attack - Brute Force`) are fed directly through `PredictiveService`, raw `wm_risk` scores range from `0.0543` to `0.1296` (`NO_TRIGGER` alone), requiring corroboration from Sentinel/network signals via `MultiSignalCorrelationEngine` (`SCEN-11` composite `0.7573`) to initiate autonomous/reviewed incident containment.
2. **Pre-Onset Warning False Alarm Rate & Unseen Misses (Phase 4.3 Evidence):** In [PRE_ONSET_WARNING_RESULTS.csv](file:///D:/TRINETRA/TRINETRA-main/artifacts/final_project_completion/phase4_3/PRE_ONSET_WARNING_RESULTS.csv), `F_CandC_WM_ExAnte_Drift` warned `3/7` known attacks on timestamped `CSE-CIC-IDS2018` (`HOIC = 90.0s`, `Brute Force -XSS = 120.0s`, `DDOS attack-LOIC-UDP = 150.0s`; median `120.0s` at `H=300s`) with `46.81` false warnings per `1,000` benign flows, and missed all `5/5` unseen holdout day events (`Bot`, `Infilteration`).
3. **Un-Timestamped CIC-IDS2017 Archive CSVs:** Archive CSVs in `CIC-IDS2017` lack wall-clock timestamps, preventing wall-clock TTD measurements (`POST /api/v1/predict/csv` also rejects timestamp-less CSVs with HTTP `422` unless `flow_start_time` is provided).
4. **Candidate C Remains Unpromoted:** [candidate_model.pt](file:///D:/TRINETRA/TRINETRA-main/artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/candidate_model.pt) executes strictly in `ShadowWorldModelWrapper` (`UNPROMOTED_SHADOW_ONLY`) because Botnet `ROC-AUC = 0.5604` fails the `>= 0.70` promotion gate.

---

## 2. Schema & Native NetFlow Isolation Limitations

1. **Native Argus NetFlow Schema Gap:** `CTU-13` `.binetflow` files (`14`-D raw -> `31`-D / `65`-D native features) remain strictly incompatible with the `280`-D World Model (`world_model_280d_compatible=False`, raising `InvalidStateDimensionError` if coerced). When no trained native surrogate checkpoint is loaded, analysis falls back to `UNSUPERVISED_31D_BEHAVIORAL_SCORING_NO_SURROGATE_CHECKPOINT`.
2. **Unseen Botnet Family Generalization (`CTU-13`):** In [ATTACK_CATEGORY_EVALUATION.csv](file:///D:/TRINETRA/TRINETRA-main/artifacts/final_project_completion/phase4_3/ATTACK_CATEGORY_EVALUATION.csv), `G_MultiSignal_NoForecast` achieved `Neris = 180.0s` (`3/5`) and `Rbot = 150.0s` (`8/15`), but `0/1` on `Virut` and `0/3` on unseen families (`NSIS.ay`, `Sogou`).

---

## 3. API Contract, Auth & Concurrency Edge Cases Observed

1. **`POST /approvals/{id}/execute` HTTP Status on Expired Approvals:** In [incident_approval_store.py](file:///D:/TRINETRA/TRINETRA-main/src/shield_rca/incident_approval_store.py#L186-L188), `ApprovalRecord.is_expired` requires `status == ApprovalStatus.PENDING`, and `get_approval` transitions expired records to `EXPIRED`. On `POST /api/v1/approvals/{id}/execute`, checking `status != APPROVED` before expiry returns HTTP `409` (`Approval '...' is not APPROVED`), whereas `POST /approvals/{id}/approve` returns HTTP `400` and transitions the incident to `APPROVAL_EXPIRED`, and `GuardianSafetyEngine.evaluate_proposal` returns `EXPIRED_PROPOSAL`.
2. **`TRINETRA_LOCAL_AUTH_TOKEN` WebSocket Handshake Conflict:** Setting env var `TRINETRA_LOCAL_AUTH_TOKEN` enables `verify_optional_local_token(websocket.headers)` inside [monitor_routes.py](file:///D:/TRINETRA/TRINETRA-main/configs/api/monitor_routes.py#L311), rejecting browser `new WebSocket()` connections with `403` because browser WebSocket clients cannot send custom `X-TRINETRA-Token` headers. Default `.trinetra_operator_token` file authentication avoids this while enforcing token verification on sensitive HTTP mutations.
3. **Request Schema / Enum Mismatch on `ActionSafety` and `AttackStage`:** `PredictiveStateRequest` in [models.py](file:///D:/TRINETRA/TRINETRA-main/configs/api/models.py#L124) accepts `action_safety="GUARDED"`, whereas `TriggerGate.evaluate` in [trigger_gate.py](file:///D:/TRINETRA/TRINETRA-main/src/shield_rca/world_model/trigger_gate.py#L293) raises `ValueError` (`400`) for `"GUARDED"`, accepting only `("SAFE", "RESTRICTED", "UNSAFE", "UNKNOWN")`. Similarly, `AttackStage` in [stage_mapper.py](file:///D:/TRINETRA/TRINETRA-main/src/shield_rca/world_model/stage_mapper.py#L45-L53) supports `NORMAL`, `RECONNAISSANCE`, `INITIAL_ACCESS`, `INFILTRATION`, `IMPACT`, and `UNKNOWN` (not `"EXPLOITATION"`).

---

## 4. Expected Offline Research Environment Boundaries

- **`SAFE_MODE=True` Only:** Response execution is isolated inside `SafeSimulationEnvironment` (`real_os_mutated: false`); OS firewall/NIC changes are never performed or validated for production rollout.
- **Live NIC Packet Capture Unavailable:** `libpcap` is not installed (`WARNING: No libpcap provider available ! pcap won't be used`); packet capture runs deterministically on offline `.pcap` replay files.
- **External Integrations Disabled:** Cloud Supabase auth (`/run`) returns HTTP `503` offline, and external connectors (`TRINETRA_ENABLE_OMIUM_CLOUD`, `TRINETRA_ENABLE_WINDOWS_EVENTLOG`) remain disabled.
- **`scikit-learn` Test Warnings:** `tests/test_real_data_benchmark.py` emits `42` `UserWarning: Singular matrix in solving dual problem` warnings under `Ridge` benchmark solves (`504`/`507` tests pass).
