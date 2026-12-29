# 01 — Phase 9.7 Requirement Audit (Pre-Phase 9.7.1 Baseline)

| Original Phase 9.7 Requirement | Phase 9.7 Status | Phase 9.7.1 Resolution |
|---|---|---|
| Feature contracts (`net_behaviour_v3`..`cross_domain_agg_v3`) | `IMPLEMENTED_AND_VERIFIED` | Preserved intact |
| Phase 9.6 LANL 9-column dedup bug fix | `IMPLEMENTED_AND_VERIFIED` | Preserved (`0` false dups / `5,000` lines) |
| Statistical baselines `B0`–`B4` | `IMPLEMENTED_AND_VERIFIED` | Re-evaluated on labelled `CIC17_280D` & `CTU13_65D` |
| Classical ML `M1`–`M4` + `M11` | `EVALUATED` (`0` BOTNET in 20k) | Re-evaluated with genuine positives & negatives |
| Neural architectures `M5`–`M10` definitions | `CPU_FORWARD_ONLY` | Full PyTorch `training_engine.py` implemented |
| Neural training loops / AdamW / backprop / val early stop | `MISSING` | **Implemented & executed (`18` real CPU runs)** |
| Atomic checkpointing & fresh-process reload consistency | `MISSING` | **Implemented & verified (`6/6`, `max_abs_diff=0.0`)** |
| Cooperative cancellation & interrupted resume | `MISSING` | **Implemented, tested via unit + API + runner** |
| RTX 3050 full GPU training | `BLOCKED_RESOURCE` | Still honestly `BLOCKED_RESOURCE` (`C: < 15 GB`, `RAM < 4 GB`); smoke grad verified |
| Training API (`jobs`, `job detail`, `cancel`) | `PARTIALLY_IMPLEMENTED` | **Added (`13 -> 16` AI ops, `459` paths / `470` ops)** |
| UI loss curves & real training job table | `DOCUMENTATION_ONLY` | **Updated `AiiCommandCentrePage`, `AiiDeepLearningLabPage`, `AiiTrainingJobsPage`, `AiiLossCurvesPage`** |
