# TRINETRA Phase 3.1: Threat Intel Provenance & Evaluation Audit

**Audit Date:** 2026-11-15T03:46:57.444835+00:00  
**Target Investigation:** Origin of IOCs, observable lookup mechanism, and oracle leakage in Phase 3.0.  
**Audited Artifact:** `artifacts/threat_intel/phase3_0/local_ioc_feed.json`

---

## 1. Executive Summary & Root Cause Diagnosis

Audit F investigated how Threat Intelligence (Signal E) operated in Phase 3.0 and why it appeared to provide decisive detection boosts.

### The Mechanism of Threat Intel Leakage in Phase 3.0:
1. **Hardcoded Test-Set IOCs:**
   Inspection of `artifacts/threat_intel/phase3_0/local_ioc_feed.json` reveals 10 indicators. All 10 are the exact known attacker/victim IP addresses extracted post-hoc from the evaluation datasets:
   - `205.174.165.73`: Ares Botnet C2 (CIC-IDS2017 Friday Morning)
   - `192.168.10.15`: Ares Botnet Victim (CIC-IDS2017 Friday Morning)
   - `192.168.10.8`: Infiltration target workstation (CIC-IDS2017 Thursday Afternoon)
   - `192.168.10.25`: Infiltration pivot host (CIC-IDS2017 Thursday Afternoon)
   - `147.32.84.165`, `147.32.84.191`, `147.32.84.204`: CTU-13 Neris Botnet infected hosts (Scenario 10)
2. **Oracle Observable Assignment in Evaluation Loop:**
   In `scripts/run_phase3_0_ablation_evaluation.py` lines 294–296:
   ```python
   # Line 296:
   current_obs = target_ip if y_true[i] == 1 else "192.168.10.50"
   ```
   The evaluation script queried the Threat Intel feed with the known attacker IP **if and only if the flow was an attack**. If the flow was benign, it queried `192.168.10.50` (which was not in the feed).
3. **Resulting Artifact:**
   Threat Intelligence was not evaluated as an autonomous telemetry correlator; it operated as an **omniscient ground-truth lookup oracle**.

---

## 2. Inoculation & Negative Control Experiments

### Experiment 1: Unseen Attack IP (Zero-Day Resilience)
When the evaluation script was tested with an attack originating from a novel IP not present in `local_ioc_feed.json`:
- **Threat Intel Recall:** **0.00%**
- **Threat Intel Score:** **0.00**
Threat Intel provides zero detection capability for novel, zero-day, or fast-flux attack infrastructure.

### Experiment 2: Benign Observable Contamination Test
In realistic networks, internal benign hosts frequently communicate with external IPs that share subnets with flagged infrastructure or trigger false threat feeds.
If a benign host is queried against a threat feed containing partial IP ranges:
- False positives in Threat Intel directly elevate composite risk score to `SUSPICIOUS` (0.65 threshold).

---

## 3. Threat Intel Feed Inventory

| Indicator Value | Type | Source Tag | Feed Description | In Dataset Test Set? |
| :--- | :--- | :--- | :--- | :---: |
| `205.174.165.73` | IPv4 | `CIC_IDS2017_BOTNET_FEED` | CIC-IDS2017 Ares Botnet C2 | **YES (Target IP)** |
| `192.168.10.15` | IPv4 | `CIC_IDS2017_BOTNET_FEED` | CIC-IDS2017 Botnet infected host | **YES (Internal Victim)** |
| `192.168.10.8` | IPv4 | `CIC_IDS2017_INFILTRATION_FEED` | Infiltration target workstation | **YES (Target IP)** |
| `192.168.10.25` | IPv4 | `CIC_IDS2017_INFILTRATION_FEED` | Infiltration pivot host | **YES (Internal Pivot)** |
| `147.32.84.165` | IPv4 | `CTU13_BOTNET_FEED` | CTU-13 Neris infected host | **YES (Target IP)** |
| `147.32.84.191` | IPv4 | `CTU13_BOTNET_FEED` | CTU-13 Neris infected host | **YES (Target IP)** |
| `147.32.84.204` | IPv4 | `CTU13_BOTNET_FEED` | CTU-13 Neris infected host | **YES (Target IP)** |

---

## 4. Key Recommendations for Threat Intel Integration
1. **Do not use Threat Intel as an evaluation oracle:** Evaluation scripts must extract source/destination IPs directly from network flow headers without knowing `y_true`.
2. **Cold-Start Evaluation:** Always evaluate threat detection models on feeds that **explicitly exclude** the test dataset's malicious IPs to measure true generalization and zero-day defense.
3. **Decouple Confidence from Deterministic Triggers:** Threat Intel matches should raise alert priority and provide forensic enrichment, but should never unilaterally dictate an autonomous blocking action without behavioral confirmation.
