# Phase 9.19.4 — 11 Complete 68-Model Inventory

Full machine-readable inventory saved to:
- `docs/v3/phase9_19_4/models_68_inventory.csv`
- `docs/v3/phase9_19_4/models_68_inventory.json`

## Summary Counts (Measured Directly on Disk)
| Metric | Count |
|---|---:|
| Models registered (`trinetra_mlg_v3.sqlite`) | **68** |
| Physically available on development host | **68** |
| SHA-256 verified matching registry | **68** |
| Included in Core installer (`TRINETRA-Core`) | **0** (by design — clean separation) |
| Included in shipped optional AI pack | **0** (`AI_PACK_AVAILABLE = false` until operator packs/registers) |
| Safe `torch.load(..., weights_only=True)` load-verified (`.pt`) | **63** (`0` failures) |
| Legacy `.joblib` (require allowlist or JSON export for AI Pack) | **5** (`M1_IsolationForest`, `M2_LOF_Novelty`, `M3_OneClassSVM`, `M4_PCA_Reconstruction`, `RidgeResidualBaseline`) |
| Missing on development host | **0** |
| Full CPU forward-pass inference verified (this pass) | **1** (`world_model_best_model` — `StateResidualDynamicsModel`) |

## Breakdown by Source Group
| Source Group | Found / Registered | Primary Format |
|---|---:|---|
| `PHASE_9_9F_ACTION_WM` | 18 / 18 | `.pt` |
| `PHASE_9_9D_PREDICTIVE` | 18 / 18 | `.pt` |
| `PHASE_9_7_1_ANOMALY` | 18 / 18 | `.pt` |
| `PROTECTED_OPERATIONAL_OR_HISTORICAL` | 6 / 6 | `.pt` |
| `PHASE_9_7_CLASSICAL` | 4 / 4 | `.joblib` |
| `PHASE_9_9D_TCN_ABLATION` | 3 / 3 | `.pt` |
| `PHASE_9_9BC_STATISTICAL` | 1 / 1 | `.joblib` |

Metadata registration is **never** counted as AI inference functionality. All non-production artifacts remain `RESEARCH_ONLY`.
