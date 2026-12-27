# TRINETRA Project Health & Honest System Limitations (Phase 6.9.1)

## 1. Operational Health & Invariants
- **Safety Posture**: `SAFE_MODE=True` and `RLM_AUTONOMOUS_MUTATION_FORBIDDEN=True` strictly enforced across backend routes, `CommanderAgent`, `GuardianSafetyEngine`, `ExecutorAgent`, `lab_executor_adapter`, and React UI.
- **Protected Checkpoint & Database Integrity**:
  - `artifacts/world_model/best_model.pt`: `78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4`
  - `artifacts/world_model/state_scaler.joblib`: `05c489b7c02ec778657299f566e755c31a002b208fab299ec8a1579f14d83952`
  - Candidate C model/scaler: `77ecac277112416efbd44c810540644ab81e00e556de1b57eff5bc0897296592` / `91c97144e87e14522bcc74b832440a504a74d73dd96dd465703d35ba03bd361e`
  - Candidate D1–D4 checkpoints: `e86c909a...`, `cd83af8f...`, `4bc15784...`, `5ee6bdc4...`
  - Operational SQLite `artifacts/incidents/cyberheal.db`: `ee647d7e68ed373d4cf88b5b9531346401282c95e66fe6b71ddec7bd9753d288` (**257 incidents**, `PRAGMA integrity_check = ok`).
- **System Performance Benchmarks** ([`TRINETRA_SYSTEM_PERFORMANCE_BENCHMARK.json`](file:///D:/TRINETRA/TRINETRA-main/TRINETRA_SYSTEM_PERFORMANCE_BENCHMARK.json)):
  - Production World Model (`k=1,3,5`): `49.45 ms` p50 (`47.47 ms` mean).
  - Shadow Candidate G3 inference: `967.30 ms` p50 (CPU isolated detached worker).
  - Guardian 18-check safety gate: `0.086 ms` p50.
  - Mean E2E latency across 20 controlled scenarios: `1,439.05 ms`.

## 2. Explicit System & Scientific Limitations (Unmodified)
1. **Experimental Models Remain Unpromoted**: Candidates C, D1–D4, E1–E3, F1–F3, and G1–G3 remain `UNPROMOTED_RESEARCH` / `SHADOW_ONLY`; cross-dataset unseen-attack generalization remains limited, and OOD abstention (`AlertLevel.INSUFFICIENT_EVIDENCE`) triggers on extreme distribution shifts.
2. **Pre-Onset Advance Warning**: Advance pre-attack forecasting (`TTD < 0`) is not established as a general capability across all attack families and datasets; live World Model signals operate alongside statistical/behavioural detectors and correlation rules.
3. **Simulation & Loopback Laboratory Boundary**: All CyberHeal responses mutate virtual SQLite control planes or disposable `127.0.0.1` user-space HTTP proxies (`os_kernel_isolation_available = False`); TRINETRA executes **0** real host firewall, OS kernel, or production network enforcement changes.
4. **Live Passive Capture Hardware Gate**: Passive Wi-Fi/interface monitoring requires explicit operator authorization plus startup physical RAM headroom (`>= 1.00 GB` free RAM). Under memory pressure during heavy multi-service sessions, the capture readiness guard cleanly reports `BLOCKED_LOW_RESOURCES` while deterministic PCAP/CSV/NetFlow replay remains available.
5. **Dual-Schema Separation**: Native Argus 14-D/31-D CTU-13 NetFlow flows remain strictly separated from the 280-D Production/Domain-A World Model and 65-D Domain-B research checkpoints.
