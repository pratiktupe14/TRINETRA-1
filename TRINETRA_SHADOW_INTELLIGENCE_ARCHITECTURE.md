# TRINETRA — Shadow Intelligence Architecture

**Phase:** 6.5 — Controlled Shadow Intelligence Integration  
**Primary Modules:**
- `src/shield_rca/world_model/research_registry.py`
- `src/shield_rca/world_model/shadow_intelligence_service.py`
- `src/shield_rca/world_model/shadow_telemetry_store.py`
- `src/shield_rca/world_model/candidate_d.py`, `candidate_e.py`, `candidate_f.py`, `probability_calibration.py`, `alert_policy.py`, `risk_intelligence.py`

---

## 1. Dual-Path Architecture (Production vs Shadow)

```
Recorded Telemetry / PCAP Replay Window
   │
   ├──► [Production Path — INVARIANT]
   │      PredictiveService -> best_model.pt + state_scaler.joblib
   │      -> PredictiveRiskEstimator -> AttackStageMapper -> PredictiveTriggerGate
   │      -> cyberheal.db (existing operational pipeline, SAFE_MODE=True)
   │
   └──► [Shadow Path — DEFAULT DISABLED, RESEARCH ONLY]
          Detached Read-Only State Copy (observe_replay_window_nonblocking)
          -> Bounded Queue (maxsize=64, drop on backpressure, never blocks production)
          -> ShadowIntelligenceService (Lazy LRU Model Cache, max 2 models, CPU-first)
             ├─ Domain Router:
             │    • cse18 (280-D, 30s bins)  -> E2_domain_aware_joint_ep1 + D2 + F3_MoE
             │    • ctu13 (65-D native)     -> E3_wbce_ctu13 + D4 + F3_MoE
             │    • cic17 / pcap_280d       -> E1_cic17_fusion + D1 (wall-clock hazards DISABLED -> None)
             ├─ ResearchModelRegistry: SHA-256 integrity + dim/domain/scaler compatibility gates
             ├─ AdvancedRiskIntelligenceEngine: separates current_attack_prob vs future_attack_prob
             │    vs network_anomaly_score; causal historical residual; abstention gate; deterministic XAI
             └─ ShadowTelemetryStore (isolated artifacts/shadow_intelligence/shadow_telemetry.db)
```

---

## 2. Safety & Resource Governance Controls

- **Default Disabled (`enabled=False`):** Must be explicitly enabled via operator-authenticated `POST /api/v1/shadow/enable`.
- **Emergency Kill-Switch (`emergency_shutdown`):** Immediately locks execution (`emergency_locked=True`), drains active queue, unloads cached experimental PyTorch checkpoints, and logs a hash-linked control event.
- **Bounded Memory / Hardware Budget:** Lazy LRU cache holds at most `2` experimental PyTorch models simultaneously on CPU (`+20.27 MB` RSS delta observed during 120-window multi-domain replay), preserving the 6 GB RTX 3050 VRAM and 16 GB laptop RAM.
- **Resource Guard:** Rejects/pauses shadow evaluations cleanly with `PAUSED_RESOURCE_GUARD` when system free RAM drops below `min_free_ram_gb=0.40 GB` without throwing exceptions into production.
- **No Fabricated Predictions:** When wall-clock onset timestamps are unavailable (`cic17`, `pcap_280d`, or `observation_ts=None`), `hazard_30s..300s` and `future_attack_prob` are set strictly to `None` (`UNSUPPORTED_NO_WALLCLOCK_TIMESTAMPS`), and `model_disagreement` evaluates strictly over active valid experts.
