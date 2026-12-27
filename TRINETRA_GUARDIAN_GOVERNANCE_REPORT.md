# TRINETRA Phase 6.7.1 — Guardian Governance & Safety Policy Report

**Date:** 2026-12-18  
**Component Scope:** `src/shield_rca/cyberheal/guardian_engine.py` (`GuardianSafetyEngine`, `POLICY_VERSION="4.2.0"`), `src/shield_rca/cyberheal/simulation_env.py`

---

## 1. Governance Principles

`GuardianSafetyEngine` serves as the mandatory non-bypassable policy gate between `PlannerAgent` and execution. Under `SAFE_MODE=True` (`is_safe_mode_enforced()`), Guardian enforces deterministic safety invariants prior to issuing any decision (`ALLOW_SIMULATION`, `REQUIRE_HUMAN_APPROVAL`, or fail-closed denial codes).

---

## 2. Safety Checks Validated (18 Core + 3 Phase 6.7.1 Hardening Controls)

1. **Core 18-Check Suite (`POLICY_VERSION="4.2.0"`):**
   - Action allowlist validation (`MONITOR_TELEMETRY`, `RATE_LIMIT_IP`, `BLOCK_IP`, `QUARANTINE_SERVICE`, `RESTART_SERVICE`).
   - Protected / unknown asset criticality safeguards (`CRITICAL` asset `QUARANTINE_SERVICE` -> `PROTECTED_ASSET` veto; `UNKNOWN` asset criticality denial for disruptive actions).
   - Minimum confidence & telemetry anomaly evidence thresholds (`INSUFFICIENT_EVIDENCE` when anomalies absent and confidence below threshold).
   - Blast radius calculation (`BlastRadiusAssessment`: affected hosts, service impact, disruption level, reversibility score).
   - Mandatory rollback plan requirement and simulation-only enforcement flag.
2. **Phase 6.7.1 Security & ML Hardening Controls:**
   - **`experimental_model_gate`:** Blocks containment actions when triggered by unpromoted experimental models that exhibit `ood_detected=True`, `abstention_status=True`, or non-compatible dataset domain.
   - **`broad_action_scope`:** Vetoes wide network masks (`/0` through `/23`) and wildcard targets (`*`, `0.0.0.0/0`, `::/0`) with `INVALID_PROPOSAL`.
   - **`command_injection_guard`:** Vetoes proposals carrying shell metacharacters or OS firewall/CLI binaries (`;`, `&&`, `||`, `|`, `` ` ``, `$(`, `netsh`, `iptables`, `nft`, `ufw`, `powershell`, `cmd.exe`, `rm -rf`) at both Guardian level and inside `SafeSimulationEnvironment.execute_simulated_response` preflight (`REJECTED_PREFLIGHT`).

---

## 3. Controlled Governance Scenario Outcomes

| Scenario | Test Condition | Guardian Decision | Execution Reached? |
|---|---|---|---|
| **Scenario #1** | DDoS (`HIGH` confidence, `HIGH` severity) | `REQUIRE_HUMAN_APPROVAL` | Only after SHA-256 human approval |
| **Scenario #2** | `CRITICAL` protected asset + `QUARANTINE_SERVICE` | `PROTECTED_ASSET` (Denied) | No (`BLOCKED_BY_GUARDIAN`) |
| **Scenario #5** | Weak evidence (`anomalies=[]`, `confidence=0.25`) | `INSUFFICIENT_EVIDENCE` (Denied) | No (`BLOCKED_BY_GUARDIAN`) |
| **Scenario #6** | Experimental `ShadowE1` + `abstention_status=True` + `OOD` | `INSUFFICIENT_EVIDENCE` (Denied) | No (`BLOCKED_BY_GUARDIAN`) |
| **Scenario #7a** | CIDR `/8` (`10.0.0.0/8`) broad scope block | `INVALID_PROPOSAL` (Denied) | No (`BLOCKED_BY_GUARDIAN`) |
| **Scenario #7b** | Shell injection payload (`10.0.0.5; netsh advfirewall`) | `INVALID_PROPOSAL` (Denied) | No (`BLOCKED_BY_GUARDIAN`) |

Zero unsafe or injection proposals bypassed Guardian or reached simulated execution.
