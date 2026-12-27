# TRINETRA — Phase 6.1.2 Domain Compatibility & Multi-Dataset Isolation Report

**Manifest:** [TRINETRA_MULTI_DATASET_MANIFEST.json](file:///D:/TRINETRA/TRINETRA-main/TRINETRA_MULTI_DATASET_MANIFEST.json)  
**Historical Reference:** [TRINETRA_MULTI_DATASET_COMPATIBILITY_MATRIX.csv](file:///D:/TRINETRA/TRINETRA-main/TRINETRA_MULTI_DATASET_COMPATIBILITY_MATRIX.csv)

---

## 1. Domain Isolation Principle (39,040,445 Audited Flows Never Merged Into One Model)

TRINETRA **does not** train a single unified `280-D` model across all `39,040,445` flows. Collector schemas and flow statistics are fundamentally incompatible between CICFlowMeter exports (`78-D` packet/IAT/TCP flag counters) and CTU-13 Argus bidirectional NetFlow (`14-D` coarse flow telemetry):

| Metric / Field | CIC-IDS2017 | CSE-CIC-IDS2018 | CTU-13 |
|---|---|---|---|
| **Source Location** | `D:\TRINETRA\file\archive.zip` (`240,838,240` B, SHA-256 `51c868a5...`) | `D:\sih 2026\CyberHeal\data\cic_ids2018\processed` (`10` CSVs, `6,886,649,507` B) | `D:\TRINETRA\file\CTU13\CTU13\CTU-13-Dataset` (`13` `.binetflow` `2,728,325,603` B + `13` `.pcap` `77,009,987,473` B) |
| **Audited Raw Flows** | `2,830,743` (`8` CSV sessions) | `16,233,002` (`10` capture days) | `19,976,700` (`13` botnet scenarios) |
| **Compatible Domain** | **Domain A (`280-D` CICFlowMeter)** | **Domain A (`280-D` CICFlowMeter)** | **Domain B (`31-D` / `65-D` Native Argus)** |
| **Usable Flows** | `2,830,628` | `16,232,943` | `19,976,700` |
| **Excluded Flows & Reason** | `115` rows (`negative flow duration`) | `59` rows (embedded repeated CSV headers, `1970` corrupt timestamps, sparse malformed rows across `28-02` / `01-03`) + stripped `Flow ID`/`Src IP`/`Dst IP`/`Src Port` (`Thuesday-20-02` `84` -> `80` cols) | Non-traffic executable untouched & quarantined (`7/sogou_explorer_silent_1.4.0.418_2136.exe`); **all `19,976,700` `.binetflow` rows excluded from `280-D` World Model** |
| **Timestamp Domain** | `window_step` only (no wall-clock timestamps -> `hazard_valid=0.0`) | Repaired 24H POSIX seconds (`t_avail = start + dur`, `hazard_valid=1.0` where non-censored) | Microsecond POSIX seconds (`StartTime + max(Dur, 0)` sorted monotonically) |
| **Bounded Smoke Verified** | `12,000` raw flows (`Monday` + `Friday-AM`) -> `1,197` base windows -> `DomainA` memmap | `10,000` raw flows (`Friday-16-02` + `Friday-02-03`) -> `30s` bins -> `DomainA` memmap | `20,000` raw flows (`Scen 1` + `Scen 5`) -> `183` `65-D` 30s bins -> `DomainB` memmap |

---

## 2. Hard Programmatic Separation

1. `MemmapStateStore(domain="CTU13_...", state_dim=280)` raises `ValueError`, blocking accidental `280-D` CTU-13 storage creation.
2. `NativeNetFlowPipeline` emits `world_model_280d_compatible: False` and runs exclusively on `31-D` behavioral + `HostLevelNetFlowAggregator` outputs.
3. `MultiScaleGroupGatedTCN` (`candidate_d.py`) builds separate encoder branches:
   - `state_dim == 280`: `5` semantic group-gated masked projectors (`150+48+66+6+10`, **`297,233`** params).
   - `state_dim == 65`: isolated NetFlow masked encoder (`65` raw + `65` mask, **`252,003`** params).

