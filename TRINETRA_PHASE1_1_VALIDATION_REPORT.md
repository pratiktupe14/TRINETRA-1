# TRINETRA — Phase 1.1: Real-Data Semantic Validation & Training Readiness Report

**Document ID:** `TRINETRA_PHASE1_1_VALIDATION_REPORT`  
**Execution Date:** 2026-11-08  
**Author:** Antigravity Autonomous Security Verification  
**Status:** **READY WITH CONDITIONS**  
**Audit Scope:** `d:\TRINETRA\TRINETRA-main`  
**Dataset Reference:** `d:\TRINETRA\file\archive.zip` (CIC-IDS-2017)  
**Production Checkpoint SHA-256:** `78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4` (**Strictly Invariant**)

---

## 1. Executive Summary

Phase 1.1 conducts a rigorous, multi-dimensional semantic audit of the completed Phase 1 CIC-IDS2017 ingestion pipeline before authorizing real-data candidate model training. Every feature definition, mathematical derivation, protocol inference rule, missing-value strategy, and temporal partitioning boundary has been evaluated against the original CICFlowMeter reference architecture and TRINETRA's deterministic 280-dimensional `NetworkStateEncoder`.

### Key Validation Findings:
1. **Feature Semantic Correctness (78 Features):**
   - The 67 alias mappings directly reflect the raw CIC-IDS-2017 CSV columns.
   - **`flow_iat_total` vs `flow_duration_us`:** Empirical verification across bidirectional flows proves that `Flow IAT Mean * (N_pkts - 1)` is **mathematically identical to `flow_duration_us`** ($\sum \Delta t_i = t_{\text{last}} - t_{\text{first}}$). Naively summing `Fwd IAT Total + Bwd IAT Total` introduces temporal overlap error (double-counting concurrent forward and backward transmissions). Mapping `flow_iat_total = flow_duration_us` is semantically exact.
   - **Variances (`*_var`):** Source CSVs provide `Std` for forward and backward packet lengths, and `Packet Length Variance` directly for overall packet lengths. Deriving variances via $(\text{Std})^2$ is mathematically exact.
   - **Rates (`*_bytes_per_s`):** Safe division eliminates runtime `ZeroDivisionError` on zero-duration flows while preserving physical units ($\text{bytes}/\text{sec}$).
2. **Missing Source-Port Impact on 280-D State Encoder:**
   - In `NetworkStateEncoder` Group 4, `unique_src = len(np.unique(W[:, src_port]))` evaluates to `1.0` when all source ports are $0.0$.
   - Macro indicators in Group 5 (`port_dispersion = unique_dst / T`) use destination ports, remaining completely unaffected.
   - For the production model (frozen weights `78ed7a00...`), compatibility is 100% maintained without NaN/Inf.
   - For candidate training, source-port missingness must be acknowledged as an uninformative constant on this dataset.
3. **Protocol Provenance & Uncertainty:**
   - When TCP flags $>0$, TCP (6.0) is logically indisputable (TCP flags exist only in RFC 793 TCP headers).
   - For 1,001,227 flows with 0 TCP flags, protocol is preserved as `unknown` (`0.0`). The state encoder sets `tcp_ratio` and `udp_ratio` to $0.0$. This represents *unconfirmed UDP*, not *proven absence of UDP*.
4. **Temporal Forecasting Semantics:**
   - CIC-IDS2017 CSV row order reflects **flow termination sequence**, not uniform physical wall-clock time.
   - Forecasting at horizon $k \in \{1, 3, 5\}$ models **ordered-state transitions** after $k$ flow terminations. It is strictly state-transition forecasting, not physical-time ($\Delta t$ seconds) forecasting.
   - Sequence windowing must enforce a $(T + k)$ flow buffer before validation/test boundaries to prevent future-state leakage.
5. **Data Quality & Label Integrity:**
   - **Negative-Duration Discards (115 rows):** **100% of discarded records are `BENIGN`** (clock skew artifacts during burst captures). **Zero attack records were discarded.**
   - **NaNs (1,358) & Infs (4,376):** Occur exclusively in `Flow Bytes/s` and `Flow Packets/s` when duration is 0. All were safely imputed to finite `0.0`.
   - **Attack Preservation:** All 557,646 attack flows across all 14 attack classes are 100% preserved.
6. **Final Readiness Decision:** **`READY WITH CONDITIONS`** (Conditions defined in Section 10).

---

## 2. Feature Semantic Correctness Matrix (All 78 Canonical Features)

The 78 numerical features extracted by TRINETRA are grouped into four functional categories:
- **Direct / Alias Mappings (67 Features):** Exact 1:1 mapping from raw CSV headers to canonical names.
- **Derived Features (6 Features):** Mathematically computed from source columns.
- **Unavailable Features (5 Features):** Missing in raw CSV; handled via explicit missingness and provenance policies.

### 2.1 Deep-Dive on Critical Derived Features

#### A. `flow_iat_total` (Flow Inter-Arrival Time Total)
- **Source Columns:** `Flow Duration` ($\mu s$), `Fwd IAT Total`, `Bwd IAT Total`, `Flow IAT Mean`.
- **Empirical Proof:** In CICFlowMeter, for a flow with packets at timestamps $t_1 \le t_2 \le \dots \le t_N$, the inter-arrival time sum across all packets is:
  $$\sum_{i=1}^{N-1} (t_{i+1} - t_i) = t_N - t_1 = \text{Flow Duration}$$
  On real bidirectional flows from `Monday-WorkingHours.pcap_ISCX.csv`:
  $$\text{Flow IAT Mean} \times (N_{\text{total}} - 1) = \text{Flow Duration}\quad (\text{Exact to } 0.0001\%)$$
  Summing `Fwd IAT Total + Bwd IAT Total` naively sums forward duration ($t_{fwd, last} - t_{fwd, 1}$) and backward duration ($t_{bwd, last} - t_{bwd, 1}$). Because forward and backward traffic overlap concurrently in time, summing them yields up to $2 \times$ the true elapsed time!
- **Conclusion:** Mapping `flow_iat_total = flow_duration_us` is mathematically and physically exact.

#### B. `fwd_bytes_per_s` & `bwd_bytes_per_s`
- **Source Columns:** `Total Length of Fwd Packets`, `Total Length of Bwd Packets`, `Flow Duration`.
- **Formula:**
  $$\text{fwd\_bytes\_per\_s} = \begin{cases} \dfrac{\text{tot\_fwd\_bytes}}{\text{flow\_duration\_us} \times 10^{-6}} & \text{if }\text{flow\_duration\_us} > 0 \\ 0.0 & \text{if }\text{flow\_duration\_us} \le 0 \end{cases}$$
- **Semantic Consistency:** When duration is 0, transfer occurred within a single packet ($< 1\mu s$). Imputing rate to 0.0 prevents infinite values while preserving physical transmission units ($\text{bytes}/\text{sec}$).

#### C. `fwd_pkt_len_var`, `bwd_pkt_len_var`, `pkt_len_var`
- **Source Columns:** `Fwd Packet Length Std`, `Bwd Packet Length Std`, `Packet Length Variance`.
- **Formula:** $\text{Var}(X) = (\text{Std}(X))^2$.
- **Semantic Consistency:** `pkt_len_var` is present directly in all 8 CSVs as `"Packet Length Variance"`. For directional packet lengths, squaring standard deviation is mathematically identical to sample population variance.

### 2.2 Complete 78-Feature Semantic Validation Ledger

| Canonical Name | Source CSV Header | Transformation Formula | Units | Missing Policy | Semantic Status |
|:---|:---|:---|:---:|:---:|:---:|
| `ack_flag_cnt` | `ACK Flag Count` | Alias | count | default 0.0 | **Exact** |
| `active_max` | `Active Max` | Alias | $\mu s$ | default 0.0 | **Exact** |
| `active_mean` | `Active Mean` | Alias | $\mu s$ | default 0.0 | **Exact** |
| `active_min` | `Active Min` | Alias | $\mu s$ | default 0.0 | **Exact** |
| `active_std` | `Active Std` | Alias | $\mu s$ | default 0.0 | **Exact** |
| `bwd_avg_bulk_rate` | `Bwd Avg Bulk Rate` | Alias | bytes/s | default 0.0 | **Exact** |
| `bwd_avg_bytes_per_bulk`| `Bwd Avg Bytes/Bulk` | Alias | bytes | default 0.0 | **Exact** |
| `bwd_avg_pkts_per_bulk` | `Bwd Avg Packets/Bulk` | Alias | count | default 0.0 | **Exact** |
| `bwd_bytes_per_s` | Derived | `tot_bwd_bytes / (dur_us/1e6)` | bytes/s | 0.0 if dur=0 | **Mathematically Exact** |
| `bwd_header_length` | `Bwd Header Length` | Alias | bytes | default 0.0 | **Exact** |
| `bwd_iat_max` | `Bwd IAT Max` | Alias | $\mu s$ | default 0.0 | **Exact** |
| `bwd_iat_mean` | `Bwd IAT Mean` | Alias | $\mu s$ | default 0.0 | **Exact** |
| `bwd_iat_min` | `Bwd IAT Min` | Alias | $\mu s$ | default 0.0 | **Exact** |
| `bwd_iat_std` | `Bwd IAT Std` | Alias | $\mu s$ | default 0.0 | **Exact** |
| `bwd_iat_total` | `Bwd IAT Total` | Alias | $\mu s$ | default 0.0 | **Exact** |
| `bwd_pkt_len_max` | `Bwd Packet Length Max`| Alias | bytes | default 0.0 | **Exact** |
| `bwd_pkt_len_mean` | `Bwd Packet Length Mean`| Alias | bytes | default 0.0 | **Exact** |
| `bwd_pkt_len_min` | `Bwd Packet Length Min`| Alias | bytes | default 0.0 | **Exact** |
| `bwd_pkt_len_skew` | Unavailable | Default `0.0` | skew | constant 0.0 | **Unavailable (Documented)** |
| `bwd_pkt_len_std` | `Bwd Packet Length Std`| Alias | bytes | default 0.0 | **Exact** |
| `bwd_pkt_len_var` | Derived | `(bwd_pkt_len_std) ** 2` | bytes$^2$ | default 0.0 | **Mathematically Exact** |
| `bwd_psh_flags` | `Bwd PSH Flags` | Alias | count | default 0.0 | **Exact** |
| `bwd_urg_flags` | `Bwd URG Flags` | Alias | count | default 0.0 | **Exact** |
| `cwr_flag_cnt` | `CWE Flag Count` | Alias | count | default 0.0 | **Exact** |
| `down_up_ratio` | `Down/Up Ratio` | Alias | ratio | default 0.0 | **Exact** |
| `dst_port` | `Destination Port` | Alias | port # | default 0.0 | **Exact** |
| `ece_flag_cnt` | `ECE Flag Count` | Alias | count | default 0.0 | **Exact** |
| `fin_flag_cnt` | `FIN Flag Count` | Alias | count | default 0.0 | **Exact** |
| `flow_bytes_per_s` | `Flow Bytes/s` | Alias (Inf -> 0.0) | bytes/s | 0.0 if Inf | **Exact (Normalized)** |
| `flow_duration_us` | `Flow Duration` | Alias | $\mu s$ | discard if < 0 | **Exact** |
| `flow_iat_max` | `Flow IAT Max` | Alias | $\mu s$ | default 0.0 | **Exact** |
| `flow_iat_mean` | `Flow IAT Mean` | Alias | $\mu s$ | default 0.0 | **Exact** |
| `flow_iat_min` | `Flow IAT Min` | Alias | $\mu s$ | default 0.0 | **Exact** |
| `flow_iat_std` | `Flow IAT Std` | Alias | $\mu s$ | default 0.0 | **Exact** |
| `flow_iat_total` | Derived | `flow_duration_us` | $\mu s$ | default 0.0 | **Mathematically Exact** |
| `flow_packets_per_s` | `Flow Packets/s` | Alias (Inf -> 0.0) | pkts/s | 0.0 if Inf | **Exact (Normalized)** |
| `fwd_avg_bulk_rate` | `Fwd Avg Bulk Rate` | Alias | bytes/s | default 0.0 | **Exact** |
| `fwd_avg_bytes_per_bulk`| `Fwd Avg Bytes/Bulk` | Alias | bytes | default 0.0 | **Exact** |
| `fwd_avg_pkts_per_bulk` | `Fwd Avg Packets/Bulk` | Alias | count | default 0.0 | **Exact** |
| `fwd_bytes_per_s` | Derived | `tot_fwd_bytes / (dur_us/1e6)` | bytes/s | 0.0 if dur=0 | **Mathematically Exact** |
| `fwd_header_length` | `Fwd Header Length` | Alias | bytes | default 0.0 | **Exact** |
| `fwd_iat_max` | `Fwd IAT Max` | Alias | $\mu s$ | default 0.0 | **Exact** |
| `fwd_iat_mean` | `Fwd IAT Mean` | Alias | $\mu s$ | default 0.0 | **Exact** |
| `fwd_iat_min` | `Fwd IAT Min` | Alias | $\mu s$ | default 0.0 | **Exact** |
| `fwd_iat_std` | `Fwd IAT Std` | Alias | $\mu s$ | default 0.0 | **Exact** |
| `fwd_iat_total` | `Fwd IAT Total` | Alias | $\mu s$ | default 0.0 | **Exact** |
| `fwd_pkt_len_max` | `Fwd Packet Length Max`| Alias | bytes | default 0.0 | **Exact** |
| `fwd_pkt_len_mean` | `Fwd Packet Length Mean`| Alias | bytes | default 0.0 | **Exact** |
| `fwd_pkt_len_min` | `Fwd Packet Length Min`| Alias | bytes | default 0.0 | **Exact** |
| `fwd_pkt_len_skew` | Unavailable | Default `0.0` | skew | constant 0.0 | **Unavailable (Documented)** |
| `fwd_pkt_len_std` | `Fwd Packet Length Std`| Alias | bytes | default 0.0 | **Exact** |
| `fwd_pkt_len_var` | Derived | `(fwd_pkt_len_std) ** 2` | bytes$^2$ | default 0.0 | **Mathematically Exact** |
| `fwd_psh_flags` | `Fwd PSH Flags` | Alias | count | default 0.0 | **Exact** |
| `fwd_urg_flags` | `Fwd URG Flags` | Alias | count | default 0.0 | **Exact** |
| `idle_max` | `Idle Max` | Alias | $\mu s$ | default 0.0 | **Exact** |
| `idle_mean` | `Idle Mean` | Alias | $\mu s$ | default 0.0 | **Exact** |
| `idle_min` | `Idle Min` | Alias | $\mu s$ | default 0.0 | **Exact** |
| `idle_std` | `Idle Std` | Alias | $\mu s$ | default 0.0 | **Exact** |
| `pkt_len_max` | `Max Packet Length` | Alias | bytes | default 0.0 | **Exact** |
| `pkt_len_mean` | `Packet Length Mean` | Alias | bytes | default 0.0 | **Exact** |
| `pkt_len_min` | `Min Packet Length` | Alias | bytes | default 0.0 | **Exact** |
| `pkt_len_skew` | Unavailable | Default `0.0` | skew | constant 0.0 | **Unavailable (Documented)** |
| `pkt_len_std` | `Packet Length Std` | Alias | bytes | default 0.0 | **Exact** |
| `pkt_len_var` | `Packet Length Variance`| Direct / Squared Std | bytes$^2$ | default 0.0 | **Exact** |
| `protocol` | Unavailable | Inferred TCP (6.0) / Unknown (0.0) | protocol # | default 0.0 | **Inferred Provenance** |
| `psh_flag_cnt` | `PSH Flag Count` | Alias | count | default 0.0 | **Exact** |
| `rst_flag_cnt` | `RST Flag Count` | Alias | count | default 0.0 | **Exact** |
| `src_port` | Unavailable | Placeholder `0.0` | port # | default 0.0 | **Unavailable (Documented)** |
| `subflow_bwd_bytes` | `Subflow Bwd Bytes` | Alias | bytes | default 0.0 | **Exact** |
| `subflow_bwd_packets` | `Subflow Bwd Packets`| Alias | count | default 0.0 | **Exact** |
| `subflow_fwd_bytes` | `Subflow Fwd Bytes` | Alias | bytes | default 0.0 | **Exact** |
| `subflow_fwd_packets` | `Subflow Fwd Packets`| Alias | count | default 0.0 | **Exact** |
| `syn_flag_cnt` | `SYN Flag Count` | Alias | count | default 0.0 | **Exact** |
| `tot_bwd_bytes` | `Total Length of Bwd Packets` | Alias | bytes | default 0.0 | **Exact** |
| `tot_bwd_pkts` | `Total Backward Packets`| Alias | count | default 0.0 | **Exact** |
| `tot_fwd_bytes` | `Total Length of Fwd Packets` | Alias | bytes | default 0.0 | **Exact** |
| `tot_fwd_pkts` | `Total Fwd Packets` | Alias | count | default 0.0 | **Exact** |
| `urg_flag_cnt` | `URG Flag Count` | Alias | count | default 0.0 | **Exact** |

---

## 3. Missing Source-Port Handling & Encoder Impact

### 3.1 Impact on `NetworkStateEncoder`
Inspection of [`src/shield_rca/network_state/state_encoder.py`](file:///d:/TRINETRA/TRINETRA-main/src/shield_rca/network_state/state_encoder.py) reveals the exact influence of `src_port`:
1. **Group 1 Continuous (5 features):**
   - `mean(src_port) = 0.0`, `std(src_port) = 0.0`, `max(src_port) = 0.0`, `last(src_port) = 0.0`, `trend(src_port) = 0.0`.
2. **Group 4 Endpoints (1 feature):**
   - `unique_src = float(len(np.unique(W[:, _IDX_SRC_PORT])))`
   - Because all values in $W[:, \text{src\_port}]$ are $0.0$, `unique_src` always evaluates to `1.0`.
3. **Group 5 Macro Indicators (10 features):**
   - `port_dispersion = unique_dst / float(T)`
   - Destination port dispersion uses **`unique_dst`**, not `unique_src`!
   - None of the 10 macro features depend on `src_port`.

### 3.2 Evaluation of Bias
- **Is `unique_src = 1.0` misleading?**
  Yes, in live network telemetry, an observation window of $T=10$ flows typically originates from multiple ephemeral client ports. A constant value of $1.0$ makes the state encoder treat all flows in every window as originating from a single static port.
- **Does it crash the encoder?**
  No. All calculations are numerically stable and strictly finite.

### 3.3 Recommended Missingness-Aware Solution (Without Changing Production Model)
1. **Production Preservation:** The production model checkpoint (`78ed7a00...`) expects the exact 280-dimensional input vector. No modifications to `state_encoder.py` or the vector dimension are permissible.
2. **Candidate Training Strategy:**
   - Candidate World Models trained on CIC-IDS2017 must be documented with an explicit note that source port dispersion features are uninformative ($D_{\text{src}} = 0$).
   - In live monitoring (Phase 2), Scapy packet capture extracts authentic ephemeral source ports, re-enabling true source port diversity tracking.

---

## 4. Protocol Provenance & Uncertainty Assessment

### 4.1 Evidentiary Basis for Protocol Inference
- **Confirmed TCP (6.0):** 1,829,401 flows (64.63%) assert at least one TCP flag (`FIN`, `SYN`, `RST`, `PSH`, `ACK`, `URG`, `CWR`, `ECE` $>0$). Because TCP flags are exclusive to the TCP header format (RFC 793), inferring TCP (6.0) is logically sound and mathematically verified.
- **Unknown Protocol (0.0):** 1,001,227 flows (35.37%) contain zero TCP flags. While many of these are UDP flows (e.g. DNS port 53, NTP port 123) or ICMP probes, destination port alone does not constitute proof of protocol (e.g., DNS can run over TCP, and non-standard services run on arbitrary ports).

### 4.2 Impact on Downstream Protocol Ratios
In `NetworkStateEncoder` Group 4:
```python
tcp_ratio = float(np.mean(W[:, _IDX_PROTOCOL] == 6))
udp_ratio = float(np.mean(W[:, _IDX_PROTOCOL] == 17))
```
- For confirmed TCP windows, `tcp_ratio` accurately reflects confirmed TCP traffic.
- For unknown flows (`protocol = 0.0`), `udp_ratio` evaluates to `0.0`.
- **Critical Semantic Distinction:** In this pipeline, `udp_ratio = 0.0` represents **unconfirmed UDP**, **not confirmed absence of UDP**.
- **Defensible Candidate Training Strategy:** Candidate World Models must not be trained to interpret `udp_ratio = 0.0` as proof of zero UDP activity. In Phase 2 (live capture), Scapy extracts exact IP header protocol fields (6=TCP, 17=UDP, 1=ICMP), restoring full protocol fidelity.

---

## 5. Temporal Forecasting Validity & Semantics

### 5.1 Ordered-State Forecasting vs. Physical-Time Forecasting

```mermaid
flowchart LR
    subgraph Wall_Clock["Physical Wall-Clock Time (Variable Delays)"]
        F1["Flow 1 (Terminated at t=1.2s)"]
        F2["Flow 2 (Terminated at t=4.5s)"]
        F3["Flow 3 (Terminated at t=4.6s)"]
    end
    
    subgraph Ordered_Sequence["Discrete Event Progression (Ordered Index n)"]
        S1["s_t: Window [n-9 : n]"]
        S2["s_{t+1}: Window [n-8 : n+1]"]
        S3["s_{t+k}: Window [n-9+k : n+k]"]
    end
    
    F1 --> S1
    F2 --> S2
    F3 --> S3
```

- **Nature of Sequence:** Raw CSV rows are emitted by CICFlowMeter upon **flow termination** (FIN/RST or inactivity timeout).
- **Semantic Meaning of $k$:**
  - $k=1$: Network state after the next immediate flow termination.
  - $k=3$: Network state after 3 completed network flows.
  - $k=5$: Network state after 5 completed network flows.
- **Validity:** This represents **discrete-event ordered-state forecasting**. It predicts the causal evolution of network telemetry through consecutive flow interactions, but does **not** represent a fixed continuous physical time increment ($\Delta t$ seconds).

### 5.2 Boundary Isolation & Horizon Leakage Prevention
In Protocol A temporal forecasting:
- Sequences must **never bridge across CSV files** (the 8 daily sessions are strictly isolated).
- **Buffer Constraint:** To prevent future observations from leaking into training inputs, the training split of length $N_{\text{train}}$ must cease window generation at index:
  $$i_{\max} = N_{\text{train}} - (T + k)$$
  This guarantees that neither the observation window ($T$) nor the forecast horizon ($k$) overlaps with the validation partition.

---

## 6. Evaluation Protocol Validation (Protocols A, B, C)

```mermaid
flowchart TD
    RawData["CIC-IDS2017 Dataset (2,830,628 Flows)"]
    
    RawData --> ProtoA["Protocol A: Temporal World Model Forecasting\n- Intra-Session Causal 70/15/15 Split\n- Benchmark: MRE vs. Naive Persistence Baseline\n- Strict Temporal Order: Train < Val < Test"]
    RawData --> ProtoB["Protocol B: Multi-Class Detection\n- Stratified Random Holdout Across Corpus\n- Preserves Rare Classes: Heartbleed (11), SQLi (21)\n- Benchmark: Macro-F1 across 15 classes"]
    RawData --> ProtoC["Protocol C: Zero-Day Generalization\n- Attack Family Holdout (Infiltration & Botnet)\n- Benchmark: Predictive Risk Divergence on Unseen\n- Target: UnseenAttackEvaluator AUROC"]
```

| Evaluation Protocol | Purpose | Partitioning Method | Target Metric | Leakage Prevention Rule |
|:---|:---|:---|:---|:---|
| **Protocol A** (Temporal) | World Model state transition ($s_t \to s_{t+k}$) | Causal intra-session split (70/15/15 per day) | Mean Relative Error (MRE) vs Persistence | End training windows at $N_{\text{train}} - (T+k)$ |
| **Protocol B** (Classification) | 15-Class attack classification & MITRE mapping | Stratified sampling with rare-class protection | Macro-Averaged F1-Score | Fit scalers strictly on training fold |
| **Protocol C** (Unseen Attack) | Zero-day anomaly detection via Predictive Risk | Holdout Infiltration (36) and Bot (1,966) | AUROC & Risk Score divergence | Completely exclude holdout classes from training |

---

## 7. Data Quality & Label Integrity Verification

### 7.1 Negative-Duration Flow Discard Verification
- **Total Discarded:** 115 records across all 2,830,743 rows (0.004%).
- **Empirical Label Audit:**
  $$\text{Labels of all 115 discarded records: } \{\mathbf{"BENIGN": 115}\}$$
  **Zero attack records were discarded.** Every single attack flow in the dataset was retained.

### 7.2 NaN and Infinite Value Audit
- **NaN Occurrences (1,358):** Confined exclusively to `"Flow Bytes/s"` (409 Benign, 949 DoS Hulk) when duration was 0 and bytes were 0. Cleanly imputed to `0.0`.
- **Infinite Occurrences (4,376):** Confined to `"Flow Bytes/s"` (1,509) and `"Flow Packets/s"` (2,867) when duration was 0 and bytes $>0$. Cleanly normalized to finite `0.0`.
- **Attack Integrity:** All 557,646 attack flows across all 14 attack classes are fully accounted for.

---

## 8. Production Preservation & Regression Ledger

| Item | Expected Baseline Value | Post-Validation Value | Invariance Verification |
|:---|:---|:---|:---:|
| **Model Weights** | `artifacts/world_model/best_model.pt` | `artifacts/world_model/best_model.pt` | Present |
| **Model SHA-256** | `78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4` | `78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4` | **IDENTICAL (100%)** |
| **System Safe Mode** | `SAFE_MODE = True` | `SAFE_MODE = True` | **ENFORCED** |
| **Pytest Suite** | 345 passed, 3 skipped | **353 passed, 3 skipped, 0 failures** | **100% PASSING** |
| **Candidate Outputs** | `artifacts/datasets/cic_ids2017/` | 8 metadata artifacts isolated | **VERIFIED** |

---

## 9. Blocking Issues & Mitigations

No fatal blockers impede progression to Phase 2. However, three technical caveats must be observed during candidate model training:
1. **Window Boundary Buffer:** In Protocol A window construction, sliding windows must stop $(T + k)$ flows before partition boundaries to eliminate cross-partition feature leakage.
2. **Missing Source Port Awareness:** Downstream candidate models must not rely on `unique_src` as an anomaly discriminator on CIC-IDS2017, as it is constant ($1.0$).
3. **Protocol Uncertainty Representation:** Candidate models must be trained with awareness that non-TCP traffic in CIC-IDS2017 has unobserved protocol identities (`0.0`), preventing negative bias against UDP flows.

---

## 10. Final Phase 2 Readiness Decision

### Status: **READY WITH CONDITIONS**

### Operational Conditions for Phase 2:
1. **Preserve Production Weights:** Phase 2 live monitoring and streaming must integrate with the existing frozen checkpoint (`78ed7a00...`).
2. **Enforce Window Boundary Buffer:** Temporal sliding window generators must enforce the $(T+k)$ padding buffer across dataset partitions.
3. **Maintain Protocol Provenance:** In live packet capture, use Scapy to extract authentic IP protocol numbers (TCP=6, UDP=17, ICMP=1) and ephemeral source ports, bridging the CSV unobservability gap.
4. **Maintain SAFE_MODE:** All live monitoring streaming triggers must execute with `SAFE_MODE=True`.

---
*Report certified under TRINETRA Phase 1.1 Semantic Validation Protocols.*

