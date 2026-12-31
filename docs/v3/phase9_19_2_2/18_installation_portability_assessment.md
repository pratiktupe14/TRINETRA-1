# Installation Portability Assessment

- **Hardcoded `D:\TRINETRA` paths found:** **`136` files / `363` occurrences**
  - `src/`: `33` files
  - `configs/`: `21` files
  - `scripts/`: `82` files
- **Top 25 files:**

| File | `D:\TRINETRA` Occurrences |
| --- | ---: |
| `src\shield_rca\v3\validation_lab\config.py` | 14 |
| `scripts\trinetra_d_env.ps1` | 13 |
| `scripts\run_phase6_2_pipeline.py` | 11 |
| `scripts\run_phase6_8_2_training_and_eval.py` | 10 |
| `scripts\validate_phase6_1_2_pipeline.py` | 10 |
| `src\shield_rca\v3\incident_intelligence\domain_bridges.py` | 10 |
| `scripts\run_phase6_3_pipeline.py` | 9 |
| `scripts\gen_part4.py` | 8 |
| `scripts\run_phase4_1_audit_inventory.py` | 7 |
| `scripts\gen_part1.py` | 6 |
| `scripts\run_phase6_8_2_audit_and_prep.py` | 6 |
| `scripts\run_phase9_9f1_audit.py` | 6 |
| `scripts\validate_phase6_1_6_pipeline.py` | 6 |
| `src\shield_rca\v3\model_governance\config.py` | 6 |
| `scripts\run_phase4_1_benchmark.py` | 5 |
| `scripts\run_phase6_4_pipeline.py` | 5 |
| `scripts\run_phase6_8_2_benchmark_and_plots.py` | 5 |
| `scripts\run_phase9_18_1.py` | 5 |
| `scripts\run_phase9_9e1_reconciliation.py` | 5 |
| `scripts\verify_cuda_and_benchmark.py` | 5 |
| `src\shield_rca\v3\action_conditioned_world_model\config.py` | 5 |
| `src\shield_rca\v3\cyberheal_orchestration\config.py` | 5 |
| `src\shield_rca\v3\model_governance\registry_and_lineage.py` | 5 |
| `configs\api\shadow_routes.py` | 4 |
| `configs\api\v3_model_governance_routes.py` | 4 |

- **Recommendation:** Introduce a single `TRINETRA_DATA_DIR` / `TRINETRA_HOME` path resolver defaulting to `%LOCALAPPDATA%\TRINETRA` (with `D:\TRINETRA` allowed as a developer override) before building any installer.
