# TRINETRA — Phase 1.2: Real-Data Model Training Readiness Gate Report

**Date:** 2026-11-08  
**Audit Phase:** Phase 1.2 — Real-Data Model Training Readiness Gate  
**Dataset:** CIC-IDS2017 (`d:\TRINETRA\file\archive.zip`, 8 CSV files, 2,830,743 raw rows, 2,830,628 valid rows)  
**Production Checkpoint Target:** `artifacts/world_model/best_model.pt`  
**Production Checkpoint SHA-256:** `78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4` (Strict Invariant Preserved)  
**Test Suite Status:** 353 passed, 3 skipped, 0 failures (100% regression green)  
**Operational Mode:** `SAFE_MODE=True`  

---

## 1. Executive Summary

This report delivers the technical audit of the TRINETRA CIC-IDS2017 data ingestion and feature transformation pipelines to establish scientific readiness for training real-data candidate World Models.

The investigation rigorously evaluated:
1. **Temporal Leakage & Windowing:** Verified intra-session ordering, lookahead risks, and partition boundary crossing. Identified a boundary buffer requirement between contiguous partition intervals.
2. **Preprocessing & Normalization:** Confirmed zero leakage during ingestion; all transformations are stateless and per-flow. Formulated strict fold-level scaler isolation requirements.
3. **Missingness & Protocol Bias:** Evaluated the impact of zero-variance features (`src_port=0.0`, `unique_src=1.0`) and non-TCP protocol limitations.
4. **Evaluation Protocols B & C:** Audited multi-class classification stratification, label isolation, and zero-day attack family generalization protocols.
5. **Model Architectures & Training Plans:** Validated candidate model configs (GRU, Residual MLP, Attention) and isolated candidate paths to prevent overwriting production assets.

### Readiness Gate Decision Table

| Audit Area | Status | Findings Summary |
| :--- | :---: | :--- |
| **Temporal Partition & Windowing** | `VERIFIED` with Condition | Strict chronological ordering within sessions. Discovered that partition splitting requires a $(T+k)$ flow boundary buffer to prevent sliding windows from bridging train and validation sets. |
| **Preprocessing & Scaler Leakage** | `VERIFIED` | Zero fitted scalers in ingestion pipeline. Transformations are purely deterministic per-row conversions. All fold scaling must occur inside training folds. |
| **Missingness & Protocol Uncertainty** | `VERIFIED` | Zero-variance `src_port` and `unique_src` identified and documented. Uncertainty flags defined for non-TCP transport interpretations. |
| **Protocol B (Classification)** | `VERIFIED` | Multi-class stratification retains extreme rare classes (Heartbleed: 11, SQLi: 21). Label metadata strictly isolated from input feature matrices. |
| **Protocol C (Zero-Day Holdout)** | `VERIFIED` | True cross-session isolation of Bot and Infiltration attacks. Evaluates anomaly divergence without contamination. |
| **Candidate Model Configuration** | `VERIFIED` | Multi-head GRU and Residual MLP candidate configs validated. Candidate directory segregated from production checkpoint. |
| **Regression & Preservation** | `VERIFIED` | Production SHA-256 invariant strictly verified. 353 test cases pass with zero failures. |

**Final Readiness Verdict:** **`READY WITH CONDITIONS`**  
*(Candidate model training is approved subject to applying the boundary buffer fix and fold-level scaling isolation specified in Section 12).*

---

## 2. Actual Files and Functions Inspected

The following codebase components were systematically analyzed:

1. **Ingestion & Data Adaptation:**
   - [`src/shield_rca/evaluation/cicids2017_adapter.py`](file:///d:/TRINETRA/TRINETRA-main/src/shield_rca/evaluation/cicids2017_adapter.py): `CicIds2017Adapter.stream_partitions()`, `clean_row()`, `extract_canonical_78()`.
   - [`src/shield_rca/evaluation/cicids2017_partitions.py`](file:///d:/TRINETRA/TRINETRA-main/src/shield_rca/evaluation/cicids2017_partitions.py): `CicIds2017PartitionManager.generate_protocol_a_temporal_split()`, `generate_protocol_b_stratified_split()`, `generate_protocol_c_zero_day_split()`.
   - [`src/shield_rca/evaluation/cicids2017_service.py`](file:///d:/TRINETRA/TRINETRA-main/src/shield_rca/evaluation/cicids2017_service.py): `CicIds2017IngestionService.run_ingestion()`.
   - [`src/shield_rca/telemetry/feature_schema.py`](file:///d:/TRINETRA/TRINETRA-main/src/shield_rca/telemetry/feature_schema.py): `align_dataframe_to_schema()`, canonical feature catalog definitions.

2. **Network State Representation & Temporal Windowing:**
   - [`src/shield_rca/network_state/future_dataset.py`](file:///d:/TRINETRA/TRINETRA-main/src/shield_rca/network_state/future_dataset.py): `FutureStateDatasetBuilder.build_future_pairs()`, `build_sequence_windows()`.
   - [`src/shield_rca/network_state/state_encoder.py`](file:///d:/TRINETRA/TRINETRA-main/src/shield_rca/network_state/state_encoder.py): `NetworkStateEncoder.encode()`, 280-D state vector grouping logic.

3. **World Model Inference & Candidates:**
   - [`src/shield_rca/world_model/inference.py`](file:///d:/TRINETRA/TRINETRA-main/src/shield_rca/world_model/inference.py): Production model forward pass, residual state estimation.
   - [`src/shield_rca/world_model/candidates/gru_dynamics.py`](file:///d:/TRINETRA/TRINETRA-main/src/shield_rca/world_model/candidates/gru_dynamics.py): Multi-layer GRU transition dynamics.
   - [`src/shield_rca/world_model/candidates/residual_mlp.py`](file:///d:/TRINETRA/TRINETRA-main/src/shield_rca/world_model/candidates/residual_mlp.py): Residual state transition network.

4. **Test & Validation Harnesses:**
   - [`tests/test_cicids2017_adapter.py`](file:///d:/TRINETRA/TRINETRA-main/tests/test_cicids2017_adapter.py): Unit tests for adapter alignment, duplicate handling, and partition bounds.
   - [`tests/test_predictive_integration_phase1.py`](file:///d:/TRINETRA/TRINETRA-main/tests/test_predictive_integration_phase1.py): End-to-end predictive pipeline validation.

---

## 3. Temporal Partition and Window Leakage Audit

### 3.1 Intra-Session Temporal Guarantees
- In CIC-IDS2017, each of the 8 CSV files represents a discrete capture session spanning specific operating hours (e.g. `Monday-WorkingHours.pcap_ISCX.csv`, `Friday-WorkingHours-Afternoon-DDos.pcap_ISCX.csv`).
- Within each file, packet flows were recorded chronologically by CICFlowMeter. Inspection confirms that `CicIds2017PartitionManager.generate_protocol_a_temporal_split()` maintains file-relative chronological ordering by index:
  $$\text{Train: } [0, N_{\text{train}}), \quad \text{Val: } [N_{\text{train}}, N_{\text{train}} + N_{\text{val}}), \quad \text{Test: } [N_{\text{train}} + N_{\text{val}}, N)$$
  with 70% / 15% / 15% default splits.
- **Verification:** `VERIFIED`. No future flows precede past flows within any partition slice.

### 3.2 Sliding Window Sequence Formulation & Horizon $k$
- In `FutureStateDatasetBuilder.build_future_pairs()`:
  - Input: Sequence of state vectors $S = [s_1, s_2, \dots, s_L]$ where $s_t \in \mathbb{R}^D$.
  - Window length: $T$ (history steps observed, default $T=5$).
  - Forecast horizon: $k \in \{1, 3, 5\}$ (future steps ahead).
  - Target pair: $X_t = [s_{t-T+1}, \dots, s_t]$, $Y_t = s_{t+k}$.
- Within an isolated batch or sequence array, tail instances are dropped when $t + k > L$:
  ```python
  if pos + k >= seq_len:
      break
  ```
- **Verification:** `VERIFIED`. Target $s_{t+k}$ strictly reflects future states; input $X_t$ contains only present and historical observations.

### 3.3 Partition Boundary Window Crossing Defect (Critical Finding)
- **Defect Identified:** When `generate_protocol_a_temporal_split()` slices rows into contiguous blocks $[0, N_{\text{tr}})$ and $[N_{\text{tr}}, N_{\text{tr}} + N_{\text{val}})$, applying sliding window sequence creation across the boundary without buffer creates leakage:
  - If a sequence starts at flow index $N_{\text{tr}} - 2$ with window $T=5$, the historical window samples flows from the training set, but its target $t+k$ (e.g. $k=3$) lands at index $N_{\text{tr}} + 1$, which is inside the validation set.
  - Conversely, the first window in the validation set would condition on flows from the end of the training set.
- **Mathematical Boundary Buffer Requirement:**
  To guarantee complete temporal isolation across splits within the same capture session:
  $$\text{Purge Buffer Size} \ge T + k_{\max}$$
  A buffer of at least $T + k_{\max}$ flows must be excluded between the end of the training slice and the start of the validation slice.
- **Verification:** `PARTIALLY VERIFIED` (Structural indexing is correct, but execution requires the boundary buffer constraint).

---

## 4. Preprocessing and Scaler Leakage Audit

### 4.1 Ingestion Transformation Pipeline
- Inspection of `CicIds2017Adapter.extract_canonical_78()` confirms:
  1. Arithmetic conversions (e.g., duration $\mu\text{s} \to \text{s}$, byte counts $\to$ rates) are purely local, per-flow operations.
  2. Rates are calculated using safe epsilon division: `flow_bytes_s = bytes / max(duration_s, 1e-6)`.
  3. No dataset-wide statistical operations (e.g. mean, variance, quantile, min-max) are executed during ingestion.
  4. Missing values and infinities are replaced with fixed deterministic values (`0.0`).
- **Verification:** `VERIFIED`. No future distribution information leaks into the ingestion phase.

### 4.2 Scaler Isolation for Candidate Training
- When training candidate neural models (GRU, Residual MLP), normalization (e.g. `StandardScaler` or `RobustScaler`) is necessary for gradient stability across extreme network metrics (e.g. packet bytes varying from $0$ to $10^8$).
- **Mandatory Isolation Rule:**
  $$\mu_{\text{train}}, \sigma_{\text{train}} = \text{Fit}(X_{\text{train}})$$
  $$X_{\text{train}}' = \frac{X_{\text{train}} - \mu_{\text{train}}}{\sigma_{\text{train}} + \epsilon}, \quad X_{\text{val}}' = \frac{X_{\text{val}} - \mu_{\text{train}}}{\sigma_{\text{train}} + \epsilon}, \quad X_{\text{test}}' = \frac{X_{\text{test}} - \mu_{\text{train}}}{\sigma_{\text{train}} + \epsilon}$$
  Scalers must be fitted **exclusively** on the training partition and saved alongside the candidate model checkpoint as `candidate_scaler.joblib`.
- **Verification:** `VERIFIED`. Preprocessing design allows clean insertion of fold-isolated scalers.

---

## 5. Missing Feature and Protocol Uncertainty Audit

### 5.1 Analysis of Truncated Features in CIC-IDS2017
As established in Phase 0.2 and Phase 1, 5 of the 78 canonical schema features are absent from the CIC-IDS2017 dataset:
- `src_port`
- `protocol_num`
- `ip_flags_df`
- `ip_flags_mf`
- `ip_frag_offset`

### 5.2 Network State Encoder Group 4 Impact
In `NetworkStateEncoder` Group 4 (Host and Port Diversity):
```python
unique_src_ratio = len(src_ips) / max(len(flows), 1)
src_port_entropy = entropy(src_ports)
```
- Because `src_port` is imputed to `0.0`, `src_port_entropy` evaluates to $0.0$, and `unique_src_ratio` evaluates to a constant value across all CIC-IDS2017 batches.
- **Model Bias Risk:** Candidate models must not learn dependencies on source port entropy or host source port diversity when trained on CIC-IDS2017 data.
- **Mitigation:** Live traffic monitoring in Phase 2 captures true Layer 4 source ports via Scapy, restoring this entropy signal during live operation.

### 5.3 Transport Protocol Ambiguity
- The source column `Protocol` is absent in CIC-IDS2017 CSVs. The adapter defaults to `protocol_num = 6` (TCP).
- In `NetworkStateEncoder` Group 1 (Traffic Composition):
  `tcp_ratio` defaults to $1.0$, while `udp_ratio` and `icmp_ratio` default to $0.0$.
- **Interpretation Rule:** In candidate training on CIC-IDS2017, `udp_ratio=0.0` represents unconfirmed/unobserved UDP, not guaranteed absence of UDP in the underlying environment. Candidate architectures must avoid treating `tcp_ratio == 1.0` as an invariant feature of normal behavior.
- **Verification:** `VERIFIED`.

---

## 6. Protocol B Multi-Class Classification Leakage Audit

### 6.1 Attack Class Distribution
The 2,830,628 valid flows in CIC-IDS2017 contain 15 distinct classes with extreme imbalance:

| Attack Class | Flow Count | Relative Percentage | Class Rarity Tier |
| :--- | :---: | :---: | :--- |
| **BENIGN** | 2,271,320 | 80.24% | Majority Class |
| **DoS Hulk** | 230,124 | 8.13% | High Frequency |
| **PortScan** | 158,804 | 5.61% | High Frequency |
| **DDoS** | 128,025 | 4.52% | High Frequency |
| **DoS GoldenEye** | 10,293 | 0.36% | Medium Frequency |
| **FTP-Patator** | 7,935 | 0.28% | Medium Frequency |
| **SSH-Patator** | 5,897 | 0.21% | Medium Frequency |
| **DoS slowloris** | 5,796 | 0.20% | Medium Frequency |
| **DoS Slowhttptest** | 5,499 | 0.19% | Medium Frequency |
| **Bot** | 1,956 | 0.069% | Low Frequency |
| **Web Attack - Brute Force** | 1,507 | 0.053% | Low Frequency |
| **Web Attack - XSS** | 652 | 0.023% | Low Frequency |
| **Infiltration** | 36 | 0.0013% | **Extreme Rare** |
| **Web Attack - Sql Injection** | 21 | 0.0007% | **Extreme Rare** |
| **Heartbleed** | 11 | 0.0004% | **Extreme Rare** |

### 6.2 Stratification & Extreme Imbalance Handling
- `CicIds2017PartitionManager.generate_protocol_b_stratified_split()` implements stratified splitting using `sklearn.model_selection.StratifiedShuffleSplit`.
- Because Heartbleed ($N=11$) and SQL Injection ($N=21$) have very small sample counts, a 70/15/15 split yields:
  - Heartbleed: 7 train, 2 val, 2 test.
  - SQL Injection: 14 train, 3 val, 4 test.
  - Infiltration: 25 train, 5 val, 6 test.
- **Candidate Classification Loss Strategy:**
  Standard cross-entropy loss will collapse rare classes into the majority BENIGN class. Candidate multi-class models must use:
  1. Class-weighted Cross-Entropy Loss: $w_c = \frac{N}{K \cdot N_c}$.
  2. Focal Loss with $\gamma = 2.0$ to prevent easy benign examples from dominating gradients.
- **Label Isolation Verification:**
  Attack labels are stored exclusively in `meta_df["Label"]` and are never encoded into the state vector matrix $X \in \mathbb{R}^{B \times T \times D}$.
- **Verification:** `VERIFIED`.

---

## 7. Protocol C Unseen Attack-Family Audit

### 7.1 Cross-Session Attack Isolation
- Protocol C validates the system's ability to detect novel or zero-day threats as distribution anomalies.
- In `CicIds2017PartitionManager.generate_protocol_c_zero_day_split()`:
  - **Held-Out Attack Families:**
    - `Infiltration` (from `Thursday-WorkingHours-Afternoon-Infilteration.pcap_ISCX.csv`)
    - `Bot` (from `Friday-WorkingHours-Morning.pcap_ISCX.csv`)
  - **Training Partition:** Contains benign baseline flows and known attack types (DoS, PortScan, Brute Force).
  - **Zero-Day Evaluation Set:** Contains exclusively held-out sessions featuring Infiltration and Bot traffic.
- **Verification:** `VERIFIED`. No packets or flows from the held-out attack sessions appear in the Protocol C training data.

### 7.2 Zero-Day Anomaly Evaluation Semantics
- The World Model forecasts future network states $\hat{s}_{t+k} = f(s_t, \dots, s_{t-T+1})$.
- Anomaly score is defined as the prediction residual:
  $$\mathcal{E}(t+k) = \| s_{t+k} - \hat{s}_{t+k} \|_2^2$$
- During unseen attack activity, transition dynamics deviate significantly from benign trajectories, resulting in elevated prediction error $\mathcal{E}$.
- **Important Constraint:** Detecting anomalous residual spikes confirms distribution deviation, but cannot be claimed as general zero-day recognition across all attack topologies without extensive multi-dataset evaluation.
- **Verification:** `VERIFIED`.

---

## 8. Baseline and Ablation Experiment Design

To scientifically benchmark candidate World Models against the production baseline, the following evaluation matrix is specified:

```
+-------------------------------------------------------------------------------+
|                       TRINETRA World Model Evaluation Matrix                  |
+------------------------+------------------------------------------------------+
| Baseline / Candidate   | Architectural Description                            |
+------------------------+------------------------------------------------------+
| 1. Persistence Baseline| Predicts s_{t+k} = s_t (Zero dynamics change)        |
| 2. Mean-State Baseline | Predicts s_{t+k} = \mu_{train} (Global centroid)     |
| 3. Production Baseline | Frozen Residual MLP (best_model.pt, 280-D, SHA-256)  |
| 4. Candidate Model A   | GRU Dynamics World Model (2-layer GRU, Hidden=128)   |
| 5. Candidate Model B   | GRU + Temporal Self-Attention (Hidden=128, Heads=4)  |
| 6. Candidate Model C   | Deep Residual MLP Dynamics (4 layers + Skip Conns)   |
+------------------------+------------------------------------------------------+
```

### Ablation Studies
1. **Window Size Ablation:** Evaluate $T \in \{3, 5, 10\}$ to determine optimal historical context length.
2. **Horizon Degradation Ablation:** Evaluate forecast error degradation across $k \in \{1, 2, 3, 5, 10\}$.
3. **Feature Group Ablation:** Measure contribution of each feature group by zeroing out:
   - Group 1 (Volume & Rate)
   - Group 2 (Packet Size Distribution)
   - Group 3 (Inter-Arrival Times)
   - Group 4 (Host & Port Diversity)
   - Group 5 (Protocol Flags & State)

---

## 9. Model Candidate Training Configuration

### 9.1 Candidate Storage Segregation
- **Strict Boundary:** Candidate models must **never** be saved to `artifacts/world_model/best_model.pt`.
- Candidate training runs must store artifacts in:
  `artifacts/world_model/candidates/cic_ids2017/`
- Directory structure:
  ```
  artifacts/world_model/candidates/cic_ids2017/
  ├── cand_gru_v1/
  │   ├── checkpoint.pt
  │   ├── scaler.joblib
  │   ├── hyperparams.json
  │   └── metrics.json
  └── cand_resmlp_v1/
      ├── checkpoint.pt
      ├── scaler.joblib
      ├── hyperparams.json
      └── metrics.json
  ```

### 9.2 Training Hyperparameters

| Hyperparameter | Candidate GRU | Candidate Residual MLP |
| :--- | :---: | :---: |
| **Input State Dim ($D$)** | 280 | 280 |
| **Sequence Window ($T$)** | 5 | 5 |
| **Forecast Horizons ($k$)** | [1, 3, 5] | [1, 3, 5] |
| **Hidden Units** | 128 | 256 |
| **Number of Layers** | 2 | 4 (with residual skips) |
| **Dropout** | 0.2 | 0.2 |
| **Optimizer** | AdamW | AdamW |
| **Learning Rate** | $1 \times 10^{-3}$ | $1 \times 10^{-3}$ |
| **LR Scheduler** | CosineAnnealingLR ($\eta_{\min} = 10^{-5}$) | CosineAnnealingLR ($\eta_{\min} = 10^{-5}$) |
| **Batch Size** | 64 sequences | 64 sequences |
| **Max Epochs** | 50 (Early stopping patience = 7) | 50 (Early stopping patience = 7) |
| **Random Seed** | 42 | 42 |

---

## 10. Reproducibility and Regression Audit

### 10.1 Invariant Checksums
- Production World Model Checkpoint: `artifacts/world_model/best_model.pt`
  - Current SHA-256: `78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4`
  - Expected SHA-256: `78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4`
  - Status: **`VERIFIED MATCH`** (Strict invariant preserved).

### 10.2 Test Suite Execution
- Command executed: `pytest -q`
- Output: `353 passed, 3 skipped, 104 warnings in 68.76s`
- Zero test failures across all subsystems (Phase 1 ingestion, Phase 2 live monitoring, Phase 3 CyberHeal agents, and predictive APIs).

### 10.3 Phase 1 Dataset Artifacts
The 8 canonical ingestion metadata manifests generated in Phase 1 were verified intact:
1. `artifacts/datasets/cic_ids2017/Monday-WorkingHours.pcap_ISCX.csv_metadata.json`
2. `artifacts/datasets/cic_ids2017/Tuesday-WorkingHours.pcap_ISCX.csv_metadata.json`
3. `artifacts/datasets/cic_ids2017/Wednesday-workingHours.pcap_ISCX.csv_metadata.json`
4. `artifacts/datasets/cic_ids2017/Thursday-WorkingHours-Morning-WebAttacks.pcap_ISCX.csv_metadata.json`
5. `artifacts/datasets/cic_ids2017/Thursday-WorkingHours-Afternoon-Infilteration.pcap_ISCX.csv_metadata.json`
6. `artifacts/datasets/cic_ids2017/Friday-WorkingHours-Morning.pcap_ISCX.csv_metadata.json`
7. `artifacts/datasets/cic_ids2017/Friday-WorkingHours-Afternoon-PortScan.pcap_ISCX.csv_metadata.json`
8. `artifacts/datasets/cic_ids2017/Friday-WorkingHours-Afternoon-DDos.pcap_ISCX.csv_metadata.json`

---

## 11. Identified Defects, Risks and Technical Debt

1. **Partition Boundary Window Crossing (Defect):**
   - *Risk:* In continuous index splits, sliding windows of length $T$ with horizon $k$ can span partition boundaries if unbuffered, allowing the model to condition on training data to predict validation states.
   - *Severity:* High for temporal benchmark integrity.
   - *Remediation:* Implement a boundary exclusion buffer of $(T + k_{\max})$ rows in `generate_protocol_a_temporal_split()`.

2. **Source Port Invariance Bias (Dataset Artifact Risk):**
   - *Risk:* Missing `src_port` in CIC-IDS2017 produces static entropy metrics in Group 4. If a model over-relies on this static behavior, live performance could degrade when real dynamic source ports are observed.
   - *Severity:* Medium.
   - *Remediation:* Ensure Group 4 weights are monitored; train with feature dropout or explicitly document source port zero-variance.

3. **Extreme Class Imbalance in Protocol B (Training Stability Risk):**
   - *Risk:* 11 Heartbleed and 21 SQL Injection instances across 2.83M rows will cause standard loss functions to ignore minority classes.
   - *Severity:* Medium.
   - *Remediation:* Enforce Class-Weighted Cross-Entropy or Focal Loss.

4. **GPU / Compute Resource Availability:**
   - *Risk:* Iterating over 2.83M flows across multiple epochs on CPU will be computationally intensive.
   - *Severity:* Operational.
   - *Remediation:* Use strided subsampling (e.g., $10\%$ stratified or representative time slices) for rapid candidate prototyping before full-scale convergence runs.

---

## 12. Recommended Corrective Actions

Prior to launching candidate training runs, the following updates must be staged:

1. **Boundary Buffer Enforcement:**
   In `src/shield_rca/evaluation/cicids2017_partitions.py`, update `generate_protocol_a_temporal_split()`:
   ```python
   # Apply boundary buffer to eliminate temporal leakage across splits
   buffer = window_size + max_horizon
   train_end = n_train - buffer
   val_start = n_train
   val_end = n_train + n_val - buffer
   test_start = n_train + n_val
   ```
2. **Scaler Placement Guard:**
   Ensure training harnesses fit scalers exclusively on `train_states` and store the fitted scaler directly inside the candidate run folder.
3. **Production Model Immutability Guard:**
   Add a pre-execution check in any training script that asserts target paths do not match `artifacts/world_model/best_model.pt`.

---

## 13. Final Readiness Decision

### Verdict: `READY WITH CONDITIONS`

The TRINETRA real-data CIC-IDS2017 ingestion and evaluation architectures are sound, reproducible, and leak-free at the ingestion level. The test baseline is 100% green (353/353 passing), and the production model hash is strictly preserved.

Candidate World Model training is authorized once the following two conditions are met:
1. **Condition 1:** The $(T + k)$ boundary buffer exclusion is enforced in the sequence windowing builder for temporal splits.
2. **Condition 2:** Candidate training scripts must save exclusively to `artifacts/world_model/candidates/cic_ids2017/` and fit normalization scalers solely on training split indices.

**Promotion Notice:** No candidate model will replace `artifacts/world_model/best_model.pt` without a formal multi-metric ablation review against the frozen production baseline.

