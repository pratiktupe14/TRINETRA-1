# TRINETRA Phase 6.7.2 — CyberHeal End-to-End Multi-Agent Workflow Report

**Date:** 2026-12-18  
**Workflow Topology:** `Controlled Evidence -> Commander -> Diagnosis (Intake + Sentinel) -> ThreatIntel -> Causor RCA -> Planner -> Guardian -> ApprovalGate -> LabExecutionAdapter -> IndependentLabVerifier -> FinalStatus -> RLM -> Scribe`

---

## 1. End-to-End Scenario Outcomes (`10 / 10` Passed)

Evaluated in isolated temporary SQLite (`D:\TRINETRA\tmp\phase6_7_2_iso_run\cyberheal.db`) coupled with the disposable `127.0.0.1` loopback laboratory (`LAB-E2E-672`):

| ID | Scenario | Final Incident Status | Guardian Decision | Verification Status | Total Latency (ms) |
|---|---|---|---|---|---:|
| **A** | Normal Network Activity | `RESOLVED` | `ALLOW_SIMULATION` | `VERIFIED_LAB_ISOLATED` | `1,910.48` |
| **B** | Authorized Lab Connection Restriction | `RESOLVED` | `REQUIRE_HUMAN_APPROVAL` (`APPROVED`) | `VERIFIED_LAB_ISOLATED` | `867.18` |
| **C** | Temporary Lab Service Isolation | `RESOLVED` | `REQUIRE_HUMAN_APPROVAL` (`APPROVED`) | `VERIFIED_LAB_ISOLATED` | `1,078.04` |
| **D** | Guardian Rejection (External/Broad/Shell) | `BLOCKED_BY_GUARDIAN` | `INVALID_PROPOSAL` | `NONE` | `551.47` |
| **E** | Human Approval Revocation & Refusal | `PENDING_APPROVAL` (`REVOKED` blocked resume) | `REQUIRE_HUMAN_APPROVAL` | `NONE` | `639.33` |
| **F** | Failed Independent Verification -> Auto-Rollback | `ESCALATED` | `ALLOW_SIMULATION` | `LAB_VERIFICATION_FAILED` | `799.02` |
| **G** | Duplicate Execution Prevention | Rejected Preflight (`LABEXEC-7F0D965076`) | N/A | `NONE` | `0.16` |
| **H** | Restart Recovery & State Fencing | `INTERRUPTED_BY_RESTART` | N/A | `NONE` | `3,156.36` |
| **I** | Experimental Model Abstention / OOD Gate | `BLOCKED_BY_GUARDIAN` | `INSUFFICIENT_EVIDENCE` | `NONE` | `633.42` |
| **J** | Complete Laboratory Rollback Verification | `ROLLED_BACK_LAB_ISOLATED` | N/A | `NONE` | `51.49` |

---

## 2. Cryptographic Audit Chain & Stage Telemetry (`TRINETRA_LAB_SCENARIO_RESULTS.json`)

- **Total Chained SQLite Audit Events:** `827` (`chain_valid = true`, `anomalies_detected = 0`, `tail_hash = b540ef3ab6052ac81065917030d04f093d5a1b4e282ebadc07649a952eec142e`).
- **Peak Process Memory (RSS) During Lab Runner:** `401.46 MB`.
- **Stage Latencies Across Active Workflows (`TRINETRA_DEFENSIVE_RESPONSE_BENCHMARK.csv`):**
  - `Diagnosis`: `52.99 – 193.72 ms` (`80.23 ms` mean across benchmarked runs)
  - `Planning`: `16.52 – 25.89 ms` (`14.60 ms` across all 10 scenarios)
  - `Guardian Evaluation`: `23.52 – 37.62 ms` (`19.81 ms` across all 10 scenarios)
  - `Laboratory Execution`: `53.73 – 58.66 ms` (`22.48 ms` across all 10 scenarios)
  - `Independent Lab Verification`: `30.01 – 39.19 ms` (`13.84 ms` across all 10 scenarios)

![Phase 6.7.2 Scenarios Latency](file:///D:/TRINETRA/TRINETRA-main/artifacts/phase6_7_2_charts/01_lab_scenarios_latency_and_probes.png)

![Phase 6.7.2 Stage Latency](file:///D:/TRINETRA/TRINETRA-main/artifacts/phase6_7_2_charts/02_stage_latency_and_memory.png)
