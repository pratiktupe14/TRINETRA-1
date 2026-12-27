# TRINETRA v1.0 — Documented Limitations & Future Engineering Roadmap

**Release Classification:** **`READY WITH DOCUMENTED LIMITATIONS`**  
**Scope:** Authorized Local Offline Research & SIH26153 Demonstration (`SAFE_MODE=True`)

---

## 1. Scientific & Model Limitations (Verified)

1. **Cross-Dataset Unseen-Attack Generalization Decay:**
   - `G3_joint_domain_a` drops from `0.7006` (`CSE-18 Known`) to `0.5648` (`CSE-18 Unseen`, `2.93x` base-rate shift, `0/5` warned at 30s pre-onset).
   - `G3_ctu13` and `G2_ctu13` drop to `0.5048` and `0.5089` on CTU-13 `Murlo Scenario 8`.
   - **Operational Rule:** All 25 experimental models remain strictly `UNPROMOTED_RESEARCH / SHADOW_ONLY`.
2. **Pre-Onset Advance Warning Ceiling:**
   - Pre-onset hazard discrimination shows promise (`0.7584` 30s and `0.6664` 300s ROC-AUC on uniform 30s CSE-18 known bins), yet PR-AUC (`0.0306`–`0.1245`), event recall (`14.29%–28.57%`), and false-alarm rates (`5.81/hr`) prohibit unattended pre-attack containment.
3. **Raw State MSE/MAE vs. Security Separability:**
   - `Candidate C` cuts `k=1` CIC-17 Z-MAE by `17.48%`, yet neural models do not surpass `Persistence` on coarse `30s` CSE-18 bins (`-7.39%` to `-31.13%`), confirming state dynamics reconstruction alone is not an intrusion detector.
4. **Live Uncalibrated Target Shifts:** Consumer Wi-Fi traffic differs substantially from CIC/CSE lab topologies, frequently invoking Mahalanobis OOD abstention (`INSUFFICIENT_EVIDENCE`).

---

## 2. Systems, Security & Infrastructure Boundaries

1. **`SAFE_MODE=True` (Zero Host OS / Firewall Mutations):** Remediation affects only SQLite virtual state or disposable `127.0.0.1` HTTP proxies (`os_kernel_isolation_available = False`). Kernel/eBPF/iptables enforcement is not active.
2. **Single-Node Local Trust Model:** Auth secures localhost `127.0.0.1` using a single operator token (`24` guarded mutation endpoints + `ws_ticket`); multi-tenant OIDC/RBAC and TLS termination are deferred.
3. **Thread Cancellation Boundary:** Python `ThreadPoolExecutor` threads cannot forcibly interrupt blocking C-level syscalls; `ExecutionFence` solves safety via state/DB commit fencing rather than OS thread termination.
4. **Hardware RAM Headroom for Live Capture:** Concurrent Chromium/Playwright + multi-worker backend + Npcap passive capture on 16 GB laptops can approach the `1.00 GB` free-RAM live guard (`BLOCKED_LOW_RESOURCES`), favoring sequential validation.
5. **Local Audit Hash Chain Scope:** `audit_events` provides strong local SHA-256 tamper evidence, not distributed BFT consensus ledger guarantees.

---

## 3. Future Engineering Roadmap (Post-v1.0 Research Track)

1. **Test-Time / Domain-Incremental Calibration (`Phase 7+`):** Self-supervised benign baseline calibration per network sensor (reducing consumer-Wi-Fi OOD rate without losing abstention safety).
2. **Federated / Containerized eBPF Response Sandboxes:** Replacing loopback HTTP proxies with rootless Linux network-namespace / OpenFlow testbeds for realistic L3/L4 validation.
3. **Enterprise Auth & SIEM Sinks:** OIDC/SAML multi-role authentication (`operator`, `auditor`, `analyst`), TLS reverse-proxy templates, and external append-only WORM audit streaming.
4. **Synthetic-to-Real Red-Team Replay Corpus:** Validating `30s–300s` early-warning lead times across multi-stage APT attack graphs rather than single-day benchmarks.
