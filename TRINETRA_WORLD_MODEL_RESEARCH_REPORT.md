# TRINETRA — World Model Research & Technical Report (Phase 5.4)

**Project:** TRINETRA — Predictive Autonomous Cyber Defence & Self-Healing System  
**Active Production Checkpoint:** `artifacts/world_model/best_model.pt` (`StateResidualDynamicsModel`, `143,816` params, `sha256: 78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4`)  
**Best Research Candidate (UNPROMOTED):** `Candidate C` — `TemporalContextResidualModel` (`195,912` params, `sha256: 77ecac277112416efbd44c810540644ab81e00e556de1b57eff5bc0897296592`)  

> [!IMPORTANT]
> **Strict Governance Separation:** Candidate C achieved `+19.85%` Z-MAE improvement over the frozen production model on CIC-IDS2017 (`p_Holm = 0.0150`) and `+17.48%` over Persistence, yet **Candidate C has NOT been promoted**. It remains strictly isolated in `SHADOW_EVALUATION` because it failed pre-registered Protocol C downstream detection criteria (`Botnet ROC-AUC = 0.5604 < 0.70`, `precision = 15.17% < 25%`, `FPR = 1.42% > 1.00%`).

---

## 1. Canonical Feature & State Representation (`78-D -> 280-D`)

### A. 78-Dimensional Network Flow Features (`src/shield_rca/telemetry/feature_schema.py`)
Version `1.0.0` defines **`CANONICAL_FEATURE_DIM = 78`** alphabetically sorted numerical CICFlowMeter-compatible features extracted deterministically per completed bidirectional flow (packet lengths, IAT stats, byte/packet rates, TCP flag counters `SYN`/`ACK`/`FIN`/`PSH`/`RST`/`URG`/`ECE`/`CWR`, `active_*`/`idle_*`, subflow & bulk stats, `dst_port`, `src_port`, `protocol`).
- In CIC-IDS2017 ingestion (`feature_mapping_report.json`): **`67` alias mappings** (`126` alias strings verified) + **`6` derived formulas** (`*_pkt_len_var`, `flow_iat_total`, zero-duration-guarded `fwd/bwd_bytes_per_s`) + **`5` unavailable** columns handled safely (`src_port`, `protocol` via TCP-flag heuristic, `*_pkt_len_skew = 0.0`).
- **Strictly excluded from 280-D state inputs:** zero IP addresses, zero MAC addresses, zero hostnames, zero ground-truth labels.

### B. 280-Dimensional Asymmetric State Schema (`src/shield_rca/network_state/state_schema.py`)
Every window `W = 20` flows (`stride = 10` for CIC-IDS2017 windows) maps $X_{t-T+1:t} \in \mathbb{R}^{T \times 78}$ deterministically into $S_t \in \mathbb{R}^{280}$ across **`5` canonical groups** (explicitly **NOT** `4 x 70-D`):

| # | Architectural Group | Base Features | Temporal Aggregations | Total Dims | Slice Range |
| :-: | :--- | :---: | :--- | :-: | :---: |
| 1 | `GROUP_CONTINUOUS` | `30` | `mean, std, max, last, trend` (`5`) | **`150`** | `[0 : 150)` |
| 2 | `GROUP_TCP_FLAGS` | `12` | `mean, max, last, delta` (`4`) | **`48`** | `[150 : 198)` |
| 3 | `GROUP_SHAPE` | `33` | `mean, last` (`2`) | **`66`** | `[198 : 264)` |
| 4 | `GROUP_ENDPOINT_DERIVED` | — | `endpoint_last_dst_port`, `endpoint_last_protocol`, `endpoint_unique_dst_ports`, `endpoint_unique_src_ports`, `endpoint_tcp_ratio`, `endpoint_udp_ratio` | **`6`** | `[264 : 270)` |
| 5 | `GROUP_MACRO_INDICATORS` | — | `macro_total_bytes`, `macro_total_packets`, `macro_duration_sum_s`, `macro_mean_byte_rate`, `macro_mean_packet_rate`, `macro_down_up_ratio`, `macro_syn_ack_ratio` (bounded `<=100.0` in P2.3), `macro_rst_ratio`, `macro_port_dispersion`, `macro_flow_density` (bounded `<=1000.0` in P2.3) | **`10`** | `[270 : 280)` |
| **Total** | **`STATE_FEATURE_DIM`** | — | **Zero IP/MAC/hostname/label dimensions** | **`280`** | `[0 : 280)` |

---

## 2. Temporal Windows & Multi-Horizon Residual Formulation

All TRINETRA World Models predict continuous future state evolution conditioned on discrete forecast horizon $k \in \{1, 3, 5\}$ (up to `max_horizon = 16`) and elapsed wall-clock delta $\Delta\tau$ via `TimeHorizonConditioner` ($\mathbb{R}^{32}$ conditioning vector):
$$\hat{S}_{t+k} = S_t + \Delta\hat{S}_{\theta}(S_t, k, \Delta\tau) \in \mathbb{R}^{280}$$
Training optimizes `WorldModelLoss` combining smooth Huber loss (`beta`) and MAE (`validation best_val_loss = 0.002600` on synthetic baseline `best_model.pt`; `train_huber = 0.1404`, `val_huber = 0.1079` at epoch 6 for `Candidate C`).

---

## 3. Compared World Model Architectures (`MODEL_COMPARISON_METRICS.csv`)

Evaluated identically across **`105,645`** CIC-IDS2017 Protocol A Holdout pairs ($k \in \{1, 3, 5\}$, Z-standardized space using Candidate C's `StandardScaler`):

| Architecture / Model | Params | Normalization Domain | Protocol A `Z-MAE` | `Z-MSE` | Gain vs Prod | Gain vs Pers | P50 / P99 Latency (ms) | Status |
| :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **`TemporalContextResidualModel` (Candidate C P2.3)** | `195,912` | Protocol A Train `StandardScaler` (`F275/276` bounded) | **`0.235423`** | `1.041171` | **`+19.85%`** | **`+17.48%`** | `1.318 / 3.008` | `UNPROMOTED` (Shadow Only) |
| `TemporalContextResidualModel` (P2.1 Pre-F276 Fix) | `195,912` | Protocol A Train `StandardScaler` | `0.240844` | `1.044120` | `+18.00%` | `+15.58%` | `0.665 / 1.407` | Superseded Research |
| `GRUAttentionDynamicsWorldModel` (P2.1) | `324,936` | Sequence `T=5`, GRU + `TemporalAttention` | `0.241468` | `1.070616` | `+17.79%` | `+15.36%` | `0.711 / 1.922` | Experimental Research |
| `GRUDynamicsWorldModel` (P2.1) | `291,912` | Sequence `T=5`, 2-layer GRU | `0.243309` | `1.068122` | `+17.17%` | `+14.71%` | `0.536 / 1.974` | Experimental Research |
| `LinearDynamicsBaseline` (Ridge $\alpha=10$) | `79,240` | Standardized linear operator | `0.272413` | **`0.852366`** | `+7.26%` | `+4.51%` | `0.123 / 0.175` | Statistical Baseline |
| `PersistenceBaseline` ($\hat{S}_{t+k} = S_t$) | `0` | Identity copy | `0.285287` | `1.303944` | `+2.87%` | `0.00%` | `0.0001 / 0.0002` | Reference Lower Bound |
| **`StateResidualDynamicsModel` (`best_model.pt`)** | **`143,816`** | Synthetic-trained (`unscaled` in `PredictiveService`) | `0.293729` | `1.303554` | `0.00%` | `-2.96%` | `0.764 / 2.086` | **`ACTIVE` Production** |

- **`TemporalContextResidualModel` Group Projection Mechanics (`candidates.py`):** Projects each canonical group independently (`150->64`, `48->64`, `66->64`, `6->32`, `10->32` = `256-D`), concatenates the `32-D` conditioning vector, applies adaptive sigmoid feature gating (`fusion * gate`), and passes through `num_blocks = 2` Pre-LayerNorm `ResidualBlock` layers (`hidden_dim = 128` in saved P2.3 config) to emit $\Delta\hat{S}$.
- **`GRUDynamicsWorldModel` & `GRUAttentionDynamicsWorldModel`:** Project `[N, T, 280]` (`T=5`) sequences into `128-D` hidden state via 2-layer GRU (`dropout=0.05`); the attention variant pools `gru_out` using scaled dot-product `TemporalAttention` over past steps before delta decoding.

![Phase 4.1 7-Model Z-MAE & Horizon Decomposition](docs/assets/charts/fig1_world_model_comparison.png)

---

## 4. Candidate C Training & `StandardScaler` Governance Forensics

1. **Candidate C Phase 2.3 Training (`experiment_manifest.json`, `training_history_metrics.json`):**
   - **Data:** Real CIC-IDS2017 Protocol A sessions (`2,351,108` flow records -> **`493,539` train pairs** and **`105,627` validation pairs**; `batch_size = 128`, `lr = 0.001`, `weight_decay = 1e-4`, `seed = 42`).
   - **Fix for Feature 276 (`macro_syn_ack_ratio`):** Phase 2.2 exposed `/ 1e-6` explosion producing `3,433.14` benign residual; Phase 2.3 clamped Feature 276 (`<= 100.0`) & Feature 275 (`<= 1000.0`), reducing Thursday Infiltration Feature 276 benign error by **`99.99%`** to `0.3402` (`mean_residual_benign = 0.2243`, `mean_residual_attack = 0.5571`, `divergence = 2.484x`).
   - **Convergence:** Across 6 epochs (`208.56s` total): Train Huber `0.1601 -> 0.1404`, Val Huber `0.1159 -> 0.1079`, Val Z-MAE `0.2508 -> 0.2326`.
2. **Preprocessing Compatibility Warning (`StandardScaler` Divergence):**
   - `artifacts/world_model/state_scaler.joblib` (`05c489b7...`) vs. Candidate C `state_scaler.joblib` (`91c97144...`) exhibits a **`max_mean_diff = 118,100,000.0` (`1.181e8`)** (both are scikit-learn `StandardScaler`, not `RobustScaler`).
   - Because frozen `best_model.pt` was trained on zero-mean unit-scale synthetic data while `PredictiveService` sends raw physical `S_t`, its raw outputs on real CIC-IDS2017/2018 slices (`Demo A`: `0.0683–0.0979`, `Demo B`: `0.0728`, `SCEN-01..08`: `0.0543–0.1296`) stay compressed below Trigger Gate review thresholds (`0.35`).

![Protocol C Detection Gates & Candidate C 6-Epoch Training Convergence](docs/assets/charts/fig4_protocol_c_gates_and_training.png)

---

## 5. Downstream Pipeline: Error, Risk, Stage Mapping, XAI, Trigger Gate & Shadow

1. **Prediction Error & Horizons (`HORIZON_WISE_FORECAST_METRICS.csv`):** Candidate C lowers Z-MAE across every horizon vs Production & Persistence (`k=1`: `0.201662` vs `0.257819`/`0.248401`; `k=3`: `0.251110` vs `0.310084`/`0.302201`; `k=5`: `0.253497` vs `0.313283`/`0.305260`), with sharpest gains in Continuous (`0.2486` vs `0.3387`) and TCP Flags (`0.2008` vs `0.2274`).
2. **Risk Estimation (`PredictiveRiskEstimator`, `risk_estimator.py`):** Computes group-weighted relative/L1/L2 state deviations (`continuous: 0.20`, `flags: 0.30`, `shape: 0.10`, `endpoints: 0.20`, `macro: 0.20`) bounded strictly in `[0.0, 1.0]` (`risk_score=0.0` at zero drift), plus multi-horizon trajectory peak and escalation flag (`is_escalating`).
3. **Attack Stage Mapping (`AttackStageMapper`, `stage_mapper.py`):** Translates trajectory deltas across **6 network-observable stages** (`NORMAL`, `RECONNAISSANCE`, `INITIAL_ACCESS`, `INFILTRATION`, `IMPACT`, `UNKNOWN`). Host-internal stages (`Execution`, `Persistence`, `Privilege Escalation`, `Defense Evasion`, host `Credential Access`, local `Collection`) are explicitly listed in `UNSUPPORTED_STAGES`, and `mitre_technique` defaults to `None` rather than fabricated guesses.
4. **Explainability (`ForecastExplainabilityEngine`, `explainability.py`):** Computes deterministic **State Delta Attribution** (`NOT SHAP`) decomposing $\Delta_i = \hat{S}_{t+k,i} - S_{t,i}$ across top-$k$ features (`INCREASE`/`DECREASE`/`UNCHANGED`, `relative_share`) and `5` feature groups.
5. **Predictive Trigger Gate (`PredictiveTriggerGate`, `trigger_gate.py`):** Evaluates `risk_score` (`auto >= 0.75`, `review >= 0.35`), `confidence >= 0.75`, `evidence_strength >= 0.60`, `asset_criticality <= MEDIUM`, `ActionSafety`, and `AttackStage`. Phase 5.3 added `ActionSafety.GUARDED` (never auto-triggers -> `HUMAN_REVIEW`) and `normalize_attack_stage_name` (`C2_COMMUNICATION -> INFILTRATION`, `RECON_OR_SCAN -> RECONNAISSANCE`, `IMPACT_OR_EXFIL -> IMPACT`, `EXPLOITATION -> UNKNOWN`).
6. **Shadow Inference & Governance (`shadow_wrapper.py`, `registry.py`):** `ShadowWorldModelWrapper` operates read-only on deep copies with zero live actuation authority; `ModelRegistry` enforces gates `G1–G7` requiring **`+5%` Z-MAE (`PASS`)**, **`p_Holm <= 0.05` (`PASS`, `0.0150`)**, **`Botnet ROC-AUC >= 0.70` (`FAIL`: `0.5604`)**, **`Precision >= 0.25` (`FAIL`: `0.1517`/`0.0412`)**, and **`Botnet FPR <= 0.01` (`FAIL`: `0.0142`)** — formally holding Candidate C **`UNPROMOTED`**.
