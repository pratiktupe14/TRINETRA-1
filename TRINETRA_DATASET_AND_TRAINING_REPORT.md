# TRINETRA — Dataset, Training & Empirical Validation Report (Phase 5.4)

**Project:** TRINETRA — Predictive Autonomous Cyber Defence & Self-Healing System  
**Reconciled Multi-Dataset Volume:** **`39,040,445` Total Raw Network Flows** (`3` benchmark datasets, `31` sessions/scenarios + synthetic/test PCAPs + CSV + Argus NetFlow adapters)  

---

## 1. Audited Dataset Inventory & Exact Record Counts (`DATASET_INVENTORY.csv`)

| Dataset & Storage Path | Files / Scenarios | Total Bytes | Total Raw Rows | Attack / Botnet Rows | Benign / Non-Bot Rows | State Compatibility |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **`CIC-IDS2017`** (`D:\TRINETRA\file\archive.zip`, `240,838,240` bytes compressed, `sha256: 51c868a5...`) | `8` CSV sessions | `884,645,759` | **`2,830,743`** (`2,830,628` usable; `115` negative-duration discarded) | **`557,646`** (`19.70%`) | **`2,273,097`** (`2,272,982` usable) | `78-D -> 280-D` World Model Native (`W=20`, flow-order index; lacks wall-clock Timestamp) |
| **`CSE-CIC-IDS2018`** (`D:\sih 2026\CyberHeal\data\cic_ids2018\processed\*.csv`) | `10` daily CSVs | `6,886,649,507` | **`16,233,002`** | **`2,748,235`** | **`13,484,708`** | `78-D -> 280-D` (`12H` daytime wallclock rollover repaired + `30s` causal bins) |
| **`CTU-13` NetFlow** (`D:\TRINETRA\isolated_ctu13_binetflow` / `ctu13/`) | `13` Argus `.binetflow` scenarios | `2,728,325,603` | **`19,976,700`** | **`444,699`** | **`19,532,001`** | **Isolated Surrogate Boundary (`world_model_280d_compatible = False`)**: `14-D` Argus -> `31-D` flow/host (`15,802` causal `30s` `65-D` aggregates in P4.3) |
| **Grand Total Audited** | **`31` Sessions** | **`10,499,620,869`** | **`39,040,445`** | **`3,750,580`** | **`35,289,806`** | Plus test fixtures: `synthetic_trace.pcap` (`2,762` B), `test_trace.pcap` (`1,248` B) |

![Operational SQLite Telemetry & 39.04M Flow Dataset Volume](docs/assets/charts/fig5_sqlite_telemetry_and_datasets.png)

### CIC-IDS2017 Attack Distribution (`label_distribution.json`, `2,830,628` Usable Flows)
- `BENIGN`: `2,272,982` | `DoS Hulk`: `231,073` | `PortScan`: `158,930` | `DDoS`: `128,027` | `DoS GoldenEye`: `10,293` | `FTP-Patator`: `7,938` | `SSH-Patator`: `5,897` | `DoS slowloris`: `5,796` | `DoS Slowhttptest`: `5,499` | `Bot`: `1,966` | `Web Attack - Brute Force`: `1,507` | `Web Attack - XSS`: `652` | `Infiltration`: `36` | `Web Attack - Sql Injection`: `21` | `Heartbleed`: `11`.
- Protocol provenance: `1,829,401` `inferred_tcp` / `1,001,227` `unknown` (zero raw protocol columns; inferred via TCP flag heuristic); missing cells (`1,358`) and infinities (`4,376`) scrubbed cleanly; `0` duplicate drops so legitimate burst repetitions remain intact.

---

## 2. Dataset Sources, Feature Compatibility & Data Ingestion Adapters

1. **PCAP Ingestion (`PCAP` upload & `Traffic Replay Studio`):** `validate_pcap_magic()` validates 24-byte pcap/pcapng headers (`<= 25 MiB`); `scapy`-backed parser extracts flows into `CANONICAL_FEATURES` (`78-D`) -> `StateEncoder` (`280-D`), returning `NO_TRIGGER` (`risk = 0.0979`) on `tests/fixtures/synthetic_trace.pcap`.
2. **CSV Network Flow Ingestion (`CicIds2017Adapter`, `CicIds2018Adapter`):** Memory-mapped chunked streaming across 79–84 columns (`126` aliases mapped -> `67` alias + `6` derived + `5` zero-initialized unavailable columns). Repairs `CSE-CIC-IDS2018` `12H` AM/PM daytime clock rollovers and strips `Flow ID`/`Src IP`/`Dst IP` on `Thuesday-20-02` before feature extraction.
3. **Native Argus NetFlow Data (`src/shield_rca/netflow_surrogate/`):** Reads 15-column CTU-13 `.binetflow` files (`14` recommended Argus fields + `Label`), transforming directly into `31-D` flow/host behavioral vectors and `65-D` 30-second bins. Enforces `world_model_280d_compatible = False` so Native NetFlow never enters 280-D neural checkpoints.

---

## 3. Training Methodology, Chronological Splits & Leakage Controls

1. **Protocol A / B / C Strict Chronological Partitioning:**
   - **Protocol A (Train / Val / Test):** 6 CIC-IDS2017 sessions (`Monday`, `Tuesday`, `Wednesday`, `Thursday-Morning`, `Friday-DDos`, `Friday-PortScan`) partitioned chronologically: **`2,351,006` / `2,351,108`** flow rows -> **`493,539` train pairs**, **`105,627` validation pairs**, **`105,645` test pairs** (`35,208–35,215` pairs per horizon `k in {1, 3, 5}`).
   - **Protocol C (Unseen Attack Family Holdout):** Reserved sessions `Thursday-Afternoon-Infilteration` (`288,602` raw flows, `36` attack rows, `28,855` evaluated pairs) and `Friday-WorkingHours-Morning` (`191,033` raw flows, `1,966` Bot flows, `19,098` pairs).
   - **Phase 4.3 `DATASET_FORECASTING_ELIGIBILITY.csv` Boundary:**
     - `CIC-IDS2017`: *ineligible for continuous physical-second prediction* (lacks wall-clock timestamps; evaluated via discrete `k = 1, 3, 5` 10-flow windows).
     - `CSE-CIC-IDS2018`: *eligible (`H = 30s, 300s`)* after repairing 12h clock rollover (`Friday-16-02` and `Wednesday-21-02` limited pre-onset prefixes noted honestly).
     - `CTU-13`: *eligible (`H = 30s, 300s`)* via causal microsecond Argus wallclock aggregation (`65-D` 30s bins, causal `datetime64[ns]` sorting).
2. **Five Non-Negotiable Leakage Protections (Claim `SC-06`, `SC-07`):**
   - `(T - 1) + k_max` chronological buffer gaps between train, validation, and test partitions (`tests/test_no_leakage` verified).
   - `StandardScaler` fit strictly on Protocol A Train split only (`91c97144...`); never refit on val/test or unseen 2018 days.
   - Strict `t_avail = t_start + max(duration, 0)` causal availability gating (`t_cutoff < t_onset` and `current_malicious == 0` enforced for all pre-onset samples).
   - Zero IP/MAC/hostname columns in `280-D` states; removing all 22 host rolling context cols on `CTU-13` shifts `D_Causal_Logistic` AUC only `0.4512 -> 0.4334` (`VERIFIED_NO_HOST_IDENTITY_MEMORIZATION`).
   - `100x` label/score permutations, input feature shuffle, and temporal sequence shuffle collapse `ROC-AUC` strictly to `0.476–0.506` (`p <= 0.0297`).

---

## 4. Empirical Cross-Dataset, Known & Unseen Evaluation Results

### A. Cross-Dataset Forecasting Benchmark (`WORLD_MODEL_FORECAST_BENCHMARK.csv`, `Candidate C` vs Persistence & Production)

| Benchmark / Split | Regime | `k` | Pairs | Pers Z-MAE | Prod Z-MAE | Cand C Z-MAE | Gain vs Pers |
| :--- | :--- | :-: | :-: | :-: | :-: | :-: | :-: |
| `CIC-IDS2017` `Proto A Test` | `ALL_MASKED` | `1` | `35,208` | `0.248434` | `0.257852` | **`0.201683`** | **`+18.82%`** |
| `CIC-IDS2017` `Proto A Test` | `PRE_ONSET_ATTACK_TRANSITION` | `1` | `2,318` | `0.271320` | `0.279904` | **`0.222521`** | **`+17.99%`** |
| `CIC-IDS2017` `Proto A Test` | `PRE_ONSET_ATTACK_TRANSITION` | `5` | `3,902` | `0.299740` | `0.307336` | **`0.246384`** | **`+17.80%`** |
| `CIC-IDS2017` `Proto C Unseen` | `ALL_MASKED` | `1` | `47,949` | `0.310208` | `0.319229` | **`0.240222`** | **`+22.56%`** |
| `CROSS_2017_TO_2018_WIN20` | `PRE_ONSET_ATTACK_TRANSITION` | `1` | `3,549` | `0.716395` | `0.750565` | **`0.653176`** | **`+8.82%`** |
| `CROSS_2017_TO_2018_WIN20` | `ALL_MASKED` | `5` | `153,070` | `0.906214` | `0.951460` | `0.928415` | **`-2.45%`** |
| `CSE-CIC-IDS2018_30sBins` | `Known_Test_Days` (`ALL_MASKED`) | `1` | `1,824` | `4.332467` | `4.352240` | `4.464247` | **`-3.04%`** |
| `CSE-CIC-IDS2018_30sBins` | `Unseen_Holdout_Days` (`ALL_MASKED`) | `5` | `3,296` | `0.493596` | `0.500163` | `0.615219` | **`-24.64%`** |

![Cross-Dataset Forecasting & Pre-Onset Lead Times](docs/assets/charts/fig2_cross_dataset_and_pre_onset.png)

### B. Known vs. Unseen Pre-Onset Warning & False-Warning Results (Phase 4.3 `H = 300s`)

| Benchmark & Slice | Model | Warned / Eligible | Median Lead Time (s) | Families Warned vs Missed | False Warnings / 1k Obs (`/hr`) |
| :--- | :--- | :---: | :---: | :--- | :---: |
| `CSE-2018 Known_Test_Days` | `F_CandC_WM_ExAnte_Drift` | **`3 / 7` (`42.86%`)** | **`120.0s`** | Warned: `HOIC (90s)`, `Brute Force-XSS (120s)`, `LOIC-UDP (150s)` | `24.52` (`2.91/hr`; up to `46.81 FW/1k` on uncalibrated sweep / P4.3 overall) |
| `CSE-2018 Known_Test_Days` | `F_CandC_WM_Calibrated` | — | — | Calibrated threshold (`0.6731`) | `1.49 / 1k` (`0.18/hr`, `2` total) |
| `CSE-2018 Unseen_Holdout_Days` | `F_CandC_WM_ExAnte_Drift` | **`0 / 5` (`0.0%`)** | `—` | Missed: `Bot (0/1)`, `Infilteration (0/4)`; `ROC-AUC = 0.556715` | `21.05 / 1k` (`2.54/hr`) |
| `CSE-2018 Unseen_Holdout_Days` | `H_MultiSignal_WithForecast` / `D` / `G` | **`0 / 5` (`0.0%`)** | `—` | Missed all `Bot (0/1)` & `Infilteration (0/4)` | `0.0 / 1k` (`D_Causal_Logistic`) |
| `CTU-13_Native65D Known` | `G_MultiSignal_NoForecast` | **`11 / 21` (`52.4%`)** | `150–180s` | Warned: `Neris (3/5, 180s)`, `Rbot (8/15, 150s)`; Missed: `Virut (0/1)` | — |
| `CTU-13_Native65D Unseen` | `G_MultiSignal_NoForecast` & `D` | **`0 / 3` (`0.0%`)** | `—` | Missed: `NSIS.ay (0/1)`, `Sogou (0/2)` | — |

![Pre-Onset ROC-AUC & Negative Controls](docs/assets/charts/fig3_pre_onset_roc_and_negative_controls.png)

### C. Negative Control Verification (`NEGATIVE_CONTROL_RESULTS.csv`)

On `CSE-CIC-IDS2018:Known_Test_Days:H=300s` (`H_MultiSignal_WithForecast`, observed `ROC-AUC = 0.601879`):
- `Label_Permutation_100x`: mean **`0.497577`** (`std = 0.0307`, `p = 0.009901`) -> `PASS_COLLAPSED_TO_CHANCE`.
- `Score_Permutation_100x`: mean **`0.501074`** (`std = 0.0408`, `p = 0.019802`) -> `PASS_COLLAPSED_TO_CHANCE`.
- `Input_Feature_Shuffle_Before_Inference` (`25x`): mean **`0.506220`** (`p = 0.038462`) -> `PASS_COLLAPSED_TO_CHANCE`.
- `Temporal_Order_Shuffle` (`25x`): mean **`0.479558`** (`p = 0.038462`) -> `PASS_COLLAPSED_TO_CHANCE`.
- `Timestamp_DeltaT_Zero_Control`: drops `CandC_ExAnte_Drift` `0.601879 -> 0.468908` (`CLOCK_SENSITIVE`, confirming real $\Delta\tau$ dependence rather than static memorization).
