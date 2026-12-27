# TRINETRA v1.0 — Smart India Hackathon (`SIH26153`) Presentation Deck

**Problem Statement:** SIH26153 — AI Based Network Attack Forecasting from Network Traffic Data  
**Tagline:** *Predictive 280-D Network Dynamics + Uncertainty-Aware Abstention + Non-Bypassable CyberHeal Governance*

---

## Slide 1 — Problem Statement & Why Existing SOCs Struggle
- **Challenge:** Signature IDS detects threats *after* exploitation; naive black-box ML suffers cross-dataset collapse (`2.9x` prevalence shifts, uncalibrated alerts) and risks catastrophic self-DoS if hooked directly to firewalls.
- **Our Goal:** Predict evolving network state trajectories before attack saturation, quantify when an AI model *does not know* (OOD abstention), and route alerts through deterministic multi-agent RCA + cryptographically locked human governance.

---

## Slide 2 — The TRINETRA Three-Layer Innovation
1. **Domain-Separated Dual Telemetry Engine:** `280-D` canonical zero-IP Domain A World Model (`CIC-17`, `CSE-18`, Live Wi-Fi) kept 100% isolated from `14-D -> 31-D / 65-D` Domain B Argus NetFlow (`CTU-13`).
2. **Causal Multi-Horizon & Uncertainty Research (`C`–`G3`):** `26/26` versioned models in shadow isolation; `G3` achieves `0.8094` CIC-17 Strict ROC-AUC & `0.7584` 30s pre-onset hazard with automatic Mahalanobis OOD abstention.
3. **CyberHeal Self-Healing Control Plane (`SAFE_MODE=True`):** **15** multi-agent roles + **19-check non-bypassable Guardian Engine** + **SHA-256 Human Approval** + **Disposable `127.0.0.1` Lab Verification (`TRR`) & Auto-Rollback**.

---

## Slide 3 — Complete End-to-End Architecture
![TRINETRA Architecture](artifacts/phase6_9_3_charts/03_trinetra_v1_architecture.svg)
- Observe (`Npcap 1.90` / `PCAP` / `CSV` / `NetFlow`) -> Encode (`280-D` / `31-D`) -> Forecast & Shadow Eval -> `6-Signal Correlation` -> `CyberHeal LangGraph (11 Nodes)` -> `Guardian 19 Checks` -> `Approval CAS` -> `SafeSim / 127.0.0.1 Lab` -> `WAL SQLite v2 (12 Tables) + React 18 (18 Modules)`.

---

## Slide 4 — Scientific Rigor & Empirical Benchmark (`39,040,445` Flows)
![Candidate G Comparison](artifacts/phase6_9_3_charts/02_candidate_g_discrimination_and_ece.png)
- **Raw Corpus Audited:** `2,830,743` (`CIC-17`) + `16,233,002` (`CSE-18`) + `19,976,700` (`CTU-13`) = **`39,040,445` flows**.
- **Forecasting vs Detection Honesty:** `Candidate C` cuts `k=1` Z-MAE `-17.48%` vs persistence (`0.235423`), while **`0/25` experimental models** are promoted because cross-day unseen generalization (`0.5648`) and botnet transfer (`0.5048`) remain an open research frontier.

---

## Slide 5 — CyberHeal Safety Guarantees & Guardian Gate
- **Zero Unapproved Blocking:** `SAFE_MODE=True` invariant; experimental/OOD triggers strictly downgraded to `MONITOR_TELEMETRY` or refused.
- **Anti-Injection & Anti-Broad-Scope:** `/0`–`/23` CIDRs, wildcards, and shell tokens rejected before execution (`GuardianSafetyEngine`).
- **Cryptographic Locking & Timeout Fencing:** SHA-256 `plan_hash` mismatch returns conflict; expired/revoked approvals return `HTTP 410`; slow workers cannot commit stale outcomes (`ExecutionFence`).

---

## Slide 6 — Live Demonstration Evidence & Verification Summary
![Six Demos Latency](artifacts/phase6_9_3_charts/01_six_controlled_demos_latency.png)
- **Controlled Security Scenarios:** `20/20` passed (`0` host firewall mutations).
- **v1.0 Six Live Pipeline Demos:** `6/6` passed (`DEMO-1` Monitoring/Topology `73` nodes through `DEMO-6` RLM Governance).
- **Enterprise React 18 Light-Theme UI:** `18/18` verified modules, `1,619` Vite build modules, `126` HTTP endpoints + `1` ticket-authenticated WebSocket, `12` WAL SQLite tables (`257` operational incidents preserved).

---

## Slide 7 — Honest Scope & Enterprise Roadmap
- **Current Posture:** **READY WITH DOCUMENTED LIMITATIONS** — Ideal offline research testbed & competition demonstrator (`SAFE_MODE=True`).
- **Future Engineering Roadmap (Phase 7+):** Kernel/eBPF or container network namespace integration behind opt-in policy flags, federated domain adaptation for unseen botnets, multi-tenant OIDC/RBAC.
