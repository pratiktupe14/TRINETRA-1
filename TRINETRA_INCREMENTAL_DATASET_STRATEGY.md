# TRINETRA — Phase 6.1.6 Incremental Multi-Stage Dataset Strategy

**Orchestrator:** `StagedDatasetMaterializer` ([memmap_streaming.py](file:///D:/TRINETRA/TRINETRA-main/src/shield_rca/forecasting_research/memmap_streaming.py))

---

## 1. Three-Stage Domain-Isolated Materialization Plan (Never 39M Flows in RAM)

| Stage | Dataset & Raw Audited Flows | Target Store on `D:` | Schema & Domain | Boundary, Holdout & Safety Rules |
|---|---|---|---|---|
| **Stage A** | **CIC-IDS2017** (`D:\TRINETRA\file\archive.zip`, `2,830,743` raw flows across `8` CSV sessions) | `stage_a_cic2017_280d` | **Domain A (`280-D`)** `window_step` (`W=20, S=10`) + missingness/protocol mask (`0.5` endpoint / `0.65` protocol certainty) | Chronological `70/15/15` Protocol A (`buffer = 12`); Protocol C unseen `Infiltration` & `Bot` held out; **`hazard_valid = 0.0`** (zero fabricated timestamps). |
| **Stage B** | **CSE-CIC-IDS2018** (`D:\sih 2026\CyberHeal\data\cic_ids2018\processed`, `16,233,002` raw flows across `10` CSVs) | `stage_b_cse2018_30sbins_280d` | **Domain A (`280-D`)** `30s` causal bins + repaired 24H POSIX seconds | Embedded header & `1970` scrubbing; `Thuesday-20-02` `4` ID/IP cols stripped; Train `[14, 15, 16 Feb]` -> Val `[20, 22 Feb]` -> Known Test `[21, 23 Feb]` -> Unseen `[28 Feb, 01, 02 Mar]`; **`hazard_valid = 1.0`** where pre-onset & non-censored. |
| **Stage C** | **CTU-13** (`D:\TRINETRA\file\CTU13\CTU13\CTU-13-Dataset`, `19,976,700` raw flows across `13` scenarios) | `stage_c_ctu13_65d` | **Domain B (`65-D`)** (`31 mean + 31 max + 3 macro`, `30s` causal bins) & `31-D` surrogate | Strictly isolated from `280-D`; Train `[1,2,3,6,8]` -> Val `[4,13]` -> Known Test `[5,9,10,11]` -> Unseen `[7 Sogou, 12 NSIS.ay]`; `7/sogou_explorer_silent_1.4.0.418_2136.exe` untouched & never executed. |

---

## 2. Fault-Tolerant Resumable Execution Protocol

1. **Per-Session Atomic Commits:** Each stage writes one session/CSV/scenario at a time and persists `checkpoint.json` atomically (`tmp -> fsync -> os.replace`), skipping already-committed sessions on resume without reprocessing.
2. **Train-Only Incremental Fitting:** `ResearchFeaturePreprocessorV2.partial_fit` consumes ONLY Stage A/B training slices (`Domain A`) and Stage C training scenarios (`Domain B`) separately before transforming any validation or test shard.
3. **Safety Gate Compliance:** Running Stages A–C for all 39M flows requires `C: >= 15.0 GB` and `RAM >= 4.0 GB` unless explicitly bounded for smoke validation (`full_corpus_mode=False`).
