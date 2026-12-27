# TRINETRA — Phase 6.1.3 Full Corpus Materialization Report

**Status:** **`STOPPED_BEFORE_FULL_MATERIALIZATION_RESOURCE_BLOCKER`**  
**Date:** 2026-12-09  
**Preflight Verdict:** **`BLOCKED BY HARDWARE RESOURCES`**

---

## 1. Gate Enforcement (No Full Materialization Run)

Per Phase 6.1.3 Task 2 & Task 3 governance:
- **Required Minimums:** `C:` free `>= 15.0 GB`, Available Physical RAM `>= 4.0 GB`.
- **Live Preflight Measurements:** `C:` free = **`0.19 GB`**, Available Physical RAM = **`1.32 GB`**, `D:` free = **`59.86 GB`**.
- **Action Taken:** Full `39,040,445`-flow streaming materialization into `D:` memmaps was **cleanly halted before launching** so OS stability and virtual memory commit were not jeopardized.

---

## 2. Corpus Accounting & Storage Projection

| Domain & Dataset | Audited Raw Flows | Usable Flows | Excluded Flows & Reason | Target Representation | Compact `D:` Memmap Estimate (GB) | Status |
|---|---:|---:|---|---|---:|---|
| **Domain A — CIC-IDS2017** (`archive.zip`) | `2,830,743` | `2,830,628` | `115` negative-duration rows | `280-D` float32 states + `280-D` mask | `0.634` | Bounded smoke verified (`12k` flows); full halted |
| **Domain A — CSE-CIC-IDS2018** (`10` CSVs) | `16,233,002` | `16,232,943` | `59` header/1970/malformed rows + `4` ID/IP cols stripped | `280-D` `W=20` & `30s` bins + mask | `3.748` | Bounded smoke verified (`10k` flows); full halted |
| **Domain B — CTU-13** (`13` `.binetflow`) | `19,976,700` | `19,976,700` | `7/sogou_explorer_silent_1.4.0.418_2136.exe` untouched; **all rows excluded from `280-D`** | `65-D` 30s bins + `31-D` flow/host | `0.0234` (`4.954` opt. flow) | Bounded smoke verified (`20k` flows); full halted |
| **Staging / Metadata / Indices** | — | — | — | `checkpoint.json`, scalers, anchors | `1.500` | Fits comfortably in `59.86 GB` `D:` free |
| **Total Compact Footprint** | **`39,040,445`** | **`39,040,271` (Domain-Split)** | Never trained as one merged `280-D` model | Lazy index (`0` dense `[N,T,D]` dumps) | **`5.91`** (`17.53` avoided) | Ready once `C:` & RAM pass preflight |

---

## 3. Verified Bounded Smoke Materialization (Carried Forward Unchanged)

- **Domain A Bounded Store:** `20,492` normalized `280-D` states (`CIC-IDS2017` `Monday` + `Friday-AM` + `CSE-CIC-IDS2018` `Friday-16-02` + `Friday-02-03`), `6,986` train / `1,487` val / `1,489` test anchors, `202` CSE-18 hazard-valid pre-onset anchors, `0` boundary/hash leakage.
- **Domain B Bounded Store:** `183` normalized `65-D` 30s causal bin states (`Scenario 1 Neris` + `Scenario 5 Virut`), strictly isolated from `280-D`.
