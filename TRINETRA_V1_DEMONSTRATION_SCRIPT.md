# TRINETRA v1.0 — Demonstration & Presentation Scripts

**Measured Verification Basis:** `TRINETRA_V1_DEMO_RESULTS.json` (`6/6` demos passed, `SAFE_MODE=True`)

---

## 1. Two-Minute Executive Elevator Pitch

> "SIH26153 challenges us to predict network attacks from traffic before critical impact. Existing ML detectors fail in two ways: they hide distribution shift behind bloated accuracy metrics, and blindly connecting them to firewalls causes self-inflicted outages.
>
> **TRINETRA v1.0** solves both problems honestly. First, it encodes bidirectional traffic into a canonical **280-dimensional zero-IP network state**—kept strictly separate from unidirectional **CTU-13 Argus NetFlow** telemetry—and evaluates **26 registered models** across **39 million real network flows** (`CIC-IDS2017`, `CSE-CIC-IDS2018`, `CTU-13`). Candidate `G3` achieves **`0.8094` CIC-17 Strict ROC-AUC** and **`0.7584` 30-second pre-onset hazard AUC** while **automatically abstaining (`INSUFFICIENT_EVIDENCE`)** when traffic goes out-of-distribution instead of guessing!
>
> Second, correlated alerts flow into **CyberHeal**, our **15-component LangGraph orchestrator** guarded by a **non-bypassable 19-check Guardian Safety Engine**, **SHA-256 human-approval locks**, **isolated `127.0.0.1` loopback remediation (`HTTP 403` containment -> `HTTP 200` rollback verification)**, and a **12-table tamper-evident SQLite audit chain** inside an **18-module enterprise React SOC console**—with **zero unsafe OS mutations (`SAFE_MODE=True`)**."

---

## 2. Five-Minute Live Jury Walkthrough (`127.0.0.1:5173`)

1. **[0:00–0:45] Preflight & Health:** Show terminal `START_TRINETRA.bat -CheckOnly` (`DB_OK version=2 incidents=257`) and React **System Health** (`Npcap 1.90`, `RTX 3050`, `SAFE_MODE=True`, zero broken dependencies).
2. **[0:45–1:45] Monitoring & Replay (`DEMO-1`, `DEMO-2`):** Open **Network Topology** (`73` discovered nodes) and **Traffic Replay Studio**, replay `synthetic_trace.pcap`, then switch to **World Model (`8` Tabs -> Candidate G Tab)** to show frozen Production predictions vs Shadow `G3` calibrated probability and OOD abstention.
3. **[1:45–2:45] Threat Correlation & Domain Boundary (`DEMO-3`):** Open **Threat Intelligence** to show 6-signal correlation and verify that Native `31-D` Argus NetFlow reports `world_model_280d_compatible = False` cleanly.
4. **[2:45–4:00] Multi-Agent Investigation & Human Approval (`DEMO-4`, `DEMO-5`):** Open **Incident Management (`11` Tabs)** -> **Guardian & Safety** -> **Human Approvals**. Approve a pending SHA-256 `plan_hash` action, inspect simulated / `127.0.0.1` Lab **HTTP `403` block** -> **Verifier `TRR` check** -> **Auto-Rollback to `HTTP 200`**.
5. **[4:00–5:00] Offline RLM & Tamper-Evident Audit (`DEMO-6`):** Open **Reports & Audit** to show SHA-256 linked `audit_events` (`chain_valid=True`) and `INC-DBG` historical exclusion in RLM.

---

## 3. Ten-Minute Technical Architecture Deep Dive

Follows the 6 automated demonstrations recorded in `TRINETRA_V1_DEMO_RESULTS.json`:
- `DEMO-1` (**Network Monitoring & Topology**, `1,238.97 ms`): `8` Windows interfaces detected, `73` topology nodes, monitor status `IDLE` cleanly verified.
- `DEMO-2` (**World Model Predictions & Uncertainty**, `948.51 ms`): Production `k=1` risk `0.0979` (`RECONNAISSANCE`), detached shadow `G3` current threat probability `0.415083`, Mahalanobis OOD abstention `True`.
- `DEMO-3` (**Threat Detection & Incident Investigation**, `98.75 ms`): Correlation case `CASE-855264CB` (`HIGH_CONFIDENCE_THREAT`, composite score `0.768`), Argus `netflow_280d_compatible: false`.
- `DEMO-4` (**Multi-Agent CyberHeal Response**, `999.26 ms`): Full deterministic agent graph -> `RESOLVED`, `10` agent steps recorded in SQLite, Threat Reduction Ratio `0.800`.
- `DEMO-5` (**Guardian, Human Approval & Rollback**, `1,491.91 ms`): `APPR-19CBC04C` human-approved inside `127.0.0.1` disposable lab -> `RESOLVED` -> `rolled_back: true`, `host_firewall_modifications: 0`.
- `DEMO-6` (**Reflective Learning Governance**, `10.90 ms`): `HISTORICAL_DATASET` tagging verified, `0` debug records eligible for retrieval (`INC-DBG` excluded), `autonomous_policy_mutation: false`.
