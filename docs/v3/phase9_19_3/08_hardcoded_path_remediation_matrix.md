# Hardcoded Path Remediation Matrix

- **7 core v3 config files remediated** to honor `TRINETRA_HOME`, `TRINETRA_DATASET_ROOT`, `TRINETRA_RESEARCH_ROOT`, `TRINETRA_TEMP_ROOT`, and fall back cleanly to repo-relative / `%LOCALAPPDATA%\TRINETRA` when `D:` does not exist:
  1. `src/shield_rca/v3/model_governance/config.py`
  2. `src/shield_rca/v3/source_code_intelligence/config.py`
  3. `src/shield_rca/v3/validation_lab/config.py` (including dynamic `FORBIDDEN_PATH_PREFIXES`)
  4. `src/shield_rca/v3/application_recovery/config.py`
  5. `src/shield_rca/v3/cyberheal_orchestration/config.py`
  6. `src/shield_rca/v3/action_conditioned_world_model/config.py`
  7. `src/shield_rca/v3/identity_intelligence/config.py`
- Remaining `D:\TRINETRA` references are predominantly `RESEARCH_ONLY` (`266` in historical scripts/experiments), `EXTERNAL_DATASET` (`48`), and `DEVELOPMENT_ONLY` (`15`).
- Verified live: `TRINETRA_DATASET_ROOT=C:\NonExistentCustomRoot\ds` override works cleanly (`task-23131`).
