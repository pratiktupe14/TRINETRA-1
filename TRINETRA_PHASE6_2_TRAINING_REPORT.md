# TRINETRA — Phase 6.2 Multi-Dataset World Model Training & Evaluation Report

**Date:** 2026-12-16 (`2026-12-16T15:56Z`)  
**Workspace:** `D:\TRINETRA\TRINETRA-main`  
**Training Environment:** `D:\TRINETRA\.venv_cuda` (`NVIDIA GeForce RTX 3050 6GB Laptop GPU`, `FP32`, `batch_size=64`, `grad_accum=4`, `effective_batch=256`, `AdamW`, `lr=3e-4`, `weight_decay=1e-4`, `grad_clip=1.0`, `ReduceLROnPlateau`, `early_stopping_patience=5`)  
**Candidate Status:** **TRAINED UNPROMOTED RESEARCH (`SAFE_MODE=True`, `candidate_c_promoted=False`, `candidate_d_promoted=False`)**  
**Scientific Verdict:** **`TRAINING COMPLETED WITH SCIENTIFIC LIMITATIONS`**

---

## 1. Full Corpus Materialization & Leakage Audit

All `39,040,445` audited raw flows across three authentic datasets were materialized onto `D:\TRINETRA\phase6_2_materialized` (`2.16 GB`) with strict domain separation (`Domain A: 280-D CICFlowMeter`, `Domain B: 65-D CTU-13 NetFlow`):

| Dataset | Domain | Raw Flows | Usable Flows | Materialized States / Bins | Train Seq | Val Seq | Known Test Seq | Unseen Test Seq | Hazard-Eligible (Pos) | Leakage Collisions |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **CIC-IDS2017** | Domain A `280-D` | `2,830,743` | `2,830,628` | `283,052` (10-flow windows) | `198,036` | `42,359` | `42,369` | `47,935` | `0 (0)` (no timestamps) | **`0`** |
| **CSE-CIC-IDS2018** | Domain A `280-D` | `16,233,002` | `16,232,943` | `10,569` (30s bins) | `2,835` | `2,517` | `1,810` | `3,287` | `7,810 (257)` (`26` events) | **`0`** |
| **CTU-13** | Domain B `65-D` | `19,976,700` | `19,976,700` | `15,802` (30s bins) | `11,794` | `2,444` | `1,241` | `167` | `7,579 (1,004)` (`105` events) | **`0`** |

- Zero CTU-13 rows entered the 280-D Domain A pipeline (`zero_ctu13_into_280d_enforced=true`).
- CIC-IDS2017 received zero wall-clock hazard labels (`cic17_hazard_valid_all_zero=true`).
- Zero boundary collisions and zero cross-split exact hash collisions across all evaluated splits ([TRINETRA_FULL_CORPUS_LEAKAGE_AUDIT.json](file:///D:/TRINETRA/TRINETRA-main/TRINETRA_FULL_CORPUS_LEAKAGE_AUDIT.json)).

---

## 2. Candidate D Architecture & GPU Training Summary (`D1–D4`)

`MultiScaleGroupGatedTCN` (`T=8`, causal horizons `k=(1, 3, 5)`, `symlog` + train-only normalization + missingness masks + heteroscedastic `log_sigma` + masked `H=300s` hazard head):

| Exp | Dataset & Domain | Params (FP32 / Ckpt MB) | Outcome & Epochs | Best Val Loss | Total Train Time | Mean / Peak Throughput | Peak VRAM | Peak GPU Util / Temp |
|---|---|---:|---|---:|---:|---:|---:|---:|
| **D1** | CIC-IDS2017 (`280-D`) | `297,233` (`1.1339` / `3.461 MB`) | `COMPLETED_REQUESTED_EPOCHS` (`30/30`, best ep 27) | `0.172573` | `3,036.0 s` | `2,207.54` / `2,824.0 sps` | `31.21 MB` | `45%` / `56°C` |
| **D2** | CSE-CIC-IDS2018 (`280-D 30sBins`) | `297,233` (`1.1339` / `3.489 MB`) | `EARLY_STOPPED` (`28/30`, best ep 23) | `0.273577` | `73.72 s` | `1,191.23` / `1,561.5 sps` | `31.26 MB` | `44%` / `51°C` |
| **D3** | Joint Domain A (`50/50 Weighted`) | `297,233` (`1.1339` / `3.485 MB`) | `EARLY_STOPPED` (`17/30`, best ep 12) | `0.204595` | `2,086.78 s` | `2,083.85` / `2,855.6 sps` | `31.26 MB` | `46%` / `55°C` |
| **D4** | CTU-13 Domain B (`65-D 30sBins`) | `252,003` (`0.9613` / `2.950 MB`) | `EARLY_STOPPED` (`15/30`, best ep 10) | `0.136303` | `109.38 s` | `1,973.74` / `2,154.3 sps` | `27.11 MB` | `40%` / `52°C` |

---

## 3. Held-Out Forecasting, Uncertainty & Latency Evaluation

> **Normalization Compatibility Note:** `Production v1` (`0.293729`) and `Candidate C` (`0.235423`, `+17.48%` vs Persistence) were evaluated in `StandardScaler v1` raw space on `CIC-IDS2017 Protocol A`. `Candidate D` experiments (`D1–D4`) operate in `symlog + ResearchFeaturePreprocessorV2` Z-space and are compared against their own in-space **Persistence** and **Mean-State** baselines as well as relative gain over Persistence.

| Model / Experiment | Eval Split (`N`) | `k=1` MAE | `k=1` MSE | `k=1` RMSE | `k=1` Huber | Persistence MAE | Mean-State MAE | Gain vs Pers | `k=3` / `k=5` MAE | 90% Gaussian PI Cov | CPU / GPU `p50` ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **D1** | CIC-17 ProtoA Test (`42,369`) | `0.358893` | `0.374367` | `0.611855` | `0.155159` | `0.431384` | `0.593333` | **`+16.80%`** | `0.463847` / `0.474274` | `71.98%` | `2.8487` / `4.4386` |
| **D1** | CIC-17 ProtoC Unseen (`47,935`) | `0.363996` | `0.401140` | `0.633356` | `0.161595` | `0.475088` | `0.662546` | **`+23.38%`** | `0.486058` / `0.510934` | `75.73%` | `2.2985` / `3.9902` |
| **D2** | CSE-18 Known Test (`1,810`) | `0.396004` | `0.872286` | `0.933963` | `0.213002` | `0.337493` | `0.713373` | **`-17.34%`** | `0.428456` / `0.424460` | `80.72%` | `2.6031` / `4.0741` |
| **D2** | CSE-18 Unseen Test (`3,287`) | `0.391883` | `0.620273` | `0.787574` | `0.199245` | `0.367923` | `0.492972` | **`-6.51%`** | `0.404283` / `0.405731` | `76.50%` | `2.5669` / `4.6065` |
| **D3** | CIC-17 Test (`42,369`) | `0.396883` | `0.420715` | `0.648625` | `0.173041` | `0.426368` | `0.590571` | **`+6.92%`** | `0.493576` / `0.509772` | `74.70%` | `2.4942` / `4.0617` |
| **D3** | CSE-18 Known Test (`1,810`) | `0.563997` | `2.008888` | `1.417352` | `0.346516` | `0.430653` | `0.989922` | **`-30.96%`** | `0.600633` / `0.606214` | `40.36%` | `2.5076` / `4.1737` |
| **D3** | CSE-18 Unseen Test (`3,287`) | `0.480462` | `1.418104` | `1.190842` | `0.278615` | `0.436569` | `0.786984` | **`-10.05%`** | `0.470147` / `0.479797` | `41.51%` | `2.5509` / `3.3869` |
| **D4** | CTU-13 Known Test (`1,241`) | `0.280691` | `0.269874` | `0.519494` | `0.104344` | `0.295141` | `0.582306` | **`+4.90%`** | `0.313669` / `0.328375` | `62.91%` | `3.0437` / `2.9434` |
| **D4** | CTU-13 Unseen Test (`167`) | `0.280855` | `0.205978` | `0.453849` | `0.094404` | `0.297287` | `0.538232` | **`+5.53%`** | `0.303198` / `0.321475` | `61.70%` | `2.1290` / `2.8795` |

---

## 4. Security Discrimination & Pre-Onset Hazard Evaluation (`H=300s`)

Evaluating raw predictive state drift (`||mu_{t+1|t} - S_t||_1`) for current/post-onset detection and the causal hazard head for pre-onset `H=300s` warning (calibrated threshold at 98th percentile of split benign scores -> `~2%` FPR):

| Exp | Split | Drift ROC-AUC | Drift PR-AUC | Drift Prec / Rec / Macro-F1 / FPR | Hazard Eligible (`Pos`) | Hazard ROC-AUC | Hazard PR-AUC | Hazard Recall@98p / Prec | Hazard ECE |
|---|---|---:|---:|---|---:|---:|---:|---|---:|
| **D1** | CIC-17 ProtoA Test | `0.374591` | `0.207479` | `0.0549 / 0.0032 / 0.4206 / 0.0200` | `0` | N/A | N/A | N/A | N/A |
| **D1** | CIC-17 ProtoC Unseen | `0.540683` | `0.038322` | `0.0128 / 0.0064 / 0.4894 / 0.0200` | `0` | N/A | N/A | N/A | N/A |
| **D2** | CSE-18 Known Test | `0.639620` | `0.287251` | `0.2791 / 0.0400 / 0.4863 / 0.0205` | `1,412 (70)` | `0.503492` | `0.052798` | `0.0000 / 0.0000` | `0.026272` |
| **D2** | CSE-18 Unseen Test | `0.456239` | `0.361391` | `0.0682 / 0.0023 / 0.3769 / 0.0204` | `1,992 (50)` | `0.564068` | `0.032045` | `0.0000 / 0.0000` | `0.006558` |
| **D3** | CIC-17 Test | `0.379578` | `0.210603` | `0.0634 / 0.0037 / 0.4211 / 0.0200` | `0` | N/A | N/A | N/A | N/A |
| **D3** | CSE-18 Known Test | `0.463927` | `0.166608` | `0.0313 / 0.0033 / 0.4528 / 0.0205` | `1,412 (70)` | **`0.657686`** | `0.089898` | `0.0571 / 0.1290` | `0.060330` |
| **D3** | CSE-18 Unseen Test | `0.531627` | `0.417193` | `0.4058 / 0.0219 / 0.3972 / 0.0204` | `1,992 (50)` | **`0.647209`** | `0.040065` | `0.0200 / 0.0250` | `0.025071` |
| **D4** | CTU-13 Known Test | `0.506856` | `0.429033` | `0.5833 / 0.0425 / 0.4146 / 0.0201` | `670 (207)` | `0.393381` | `0.252184` | `0.0048 / 0.0909` | `0.261361` |
| **D4** | CTU-13 Unseen Test | `0.480032` | `0.642770` | `0.3333 / 0.0089 / 0.2507 / 0.0364` | `25 (20)` | `0.300000` | `0.696179` | `0.0000 / 0.0000` | `0.704425` |

---

## 5. Honest Scientific Findings & Limitations

1. **Forecasting Error ≠ Attack Prediction:** Even when `D1` beats Persistence by **`+16.80%`** (`CIC-17` Test) and **`+23.38%`** (`CIC-17` Unseen) and `D4` beats Persistence by **`+4.90%` / `+5.53%`** across `CTU-13` Known/Unseen, raw one-step drift magnitude `||mu_{t+1|t} - S_t||_1` remains close to random for post-onset attack separation (`ROC-AUC 0.37–0.64`, recall `0.2%–4.3%`).
2. **Cross-Cadence Domain Shift in Joint Domain A (`D3` vs `D2`):** Combining 10-flow windows (`CIC-17`) with 30s wall-clock bins (`CSE-18`) at a 50/50 gradient weight degraded `CSE-18` `k=1` state forecasting (`-30.96%` Known, `-10.05%` Unseen), yet paradoxically yielded Candidate D's strongest pre-onset `H=300s` hazard discrimination on `CSE-18` (**`ROC-AUC 0.6577` Known / `0.6472` Unseen**, `ECE 0.0251–0.0603`).
3. **Unseen Generalization & Sample Limits on `CSE-18` & `CTU-13`:** `D2` suffered from small sample count (`2,835` training 30s bins over 3 days), failing to beat Persistence (`-17.34%` / `-6.51%`). `D4` Unseen contained only `25` hazard-eligible bins (`20` pre-onset positives), causing extreme variance (`ROC-AUC 0.3000`, `ECE 0.7044`).
4. **Uncertainty Calibration Required:** Raw Gaussian 90% PI coverage landed at **`40.36%–80.72%`**, confirming systematic under-coverage requiring post-hoc **conformal calibration** in Phase 6.3.
5. **Promotion Decision:** Candidate D fails mandatory promotion thresholds and remains strictly **UNPROMOTED RESEARCH** inside `artifacts/world_model/candidates/candidate_d/`.
