# TRINETRA — Phase 6.1.4 Dataset Validation Report

**Date:** 2026-12-09  
**Corpus Scope:** `39,040,445` Audited Raw Flows (`CIC-IDS2017`, `CSE-CIC-IDS2018`, `CTU-13`)  
**Execution Scope:** **Bounded Materialized Smoke Data Verified (`124.47 MB` on `D:`); Full 39M Materialization Blocked at Resource Gate (`C: = 2.42 GB < 15.0 GB`, `RAM = 1.13 GB < 4.0 GB`)**

---

## 1. Domain & Record Accounting

| Dataset | Raw Flows Audited | Usable Flows Audited | Excluded & Reason | Timestamp & Target Validity | Materialized Smoke Rows | Full 39M Memmap |
|---|---:|---:|---|---|---:|---:|
| **CIC-IDS2017** (`D:\TRINETRA\file\archive.zip`) | `2,830,743` (`8` CSVs) | `2,830,628` | `115` negative flow duration rows | `window_step` only (`hazard_valid = 0.0`; zero fabricated timestamps) | `12,000` flows -> `1,197` base states (`280-D`) | Blocked (`0`) |
| **CSE-CIC-IDS2018** (`10` processed CSVs) | `16,233,002` | `16,232,943` | `59` header/1970/sparse rows + `4` ID/IP cols stripped | Repaired 24H POSIX seconds (`202/212` CSE-18 smoke anchors `hazard_valid=1.0`) | `10,000` flows -> `30s` bins (`280-D`) | Blocked (`0`) |
| **CTU-13** (`D:\TRINETRA\file\CTU13\CTU13\CTU-13-Dataset`) | `19,976,700` (`13` `.binetflow` + `13` `.pcap`) | `19,976,700` | `7/sogou_explorer_silent_1.4.0.418_2136.exe` untouched; **all excluded from `280-D`** | Argus microsecond `StartTime + max(Dur, 0)` sorted monotonically | `20,000` flows -> `183` `65-D` 30s bins + `31-D` check | Blocked (`0`) |

---

## 2. Scientific Validation Checks Performed

1. **Finite & Train-Only Normalization:** `ResearchFeaturePreprocessorV2` (`symlog` + masked Welford fitted strictly on `6,998` Domain A train rows and `122` Domain B train rows) yielded 100% finite outputs (`40` Domain A and `10` Domain B constant features unit-clamped cleanly; missing features masked to `0.0`).
2. **Causal Invariance:** `MultiScaleGroupGatedTCN` (`eval()` mode) showed **`0.0`** max difference at earlier context steps when perturbing future inputs `t >= 6`.
3. **Zero Boundary / Hash Leakage (Bounded Smoke Store):** Enforced `boundary_buffer = (T - 1) + k_max = 12`, resulting in **`0`** index collisions and **`0`** quantized SHA-256 cross-split collisions across `6,986` train vs `1,487` val and `1,489` test anchors ([TRINETRA_FULL_CORPUS_LEAKAGE_REPORT.json](file:///D:/TRINETRA/TRINETRA-main/TRINETRA_FULL_CORPUS_LEAKAGE_REPORT.json)).
4. **Limitation:** Full-corpus validation over all `39,040,445` flows could not run until `C:` reaches `>= 15.0 GB` free and RAM reaches `>= 4.0 GB` available.
