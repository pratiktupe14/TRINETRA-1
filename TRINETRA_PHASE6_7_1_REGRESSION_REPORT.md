# TRINETRA Phase 6.7.1 — Regression, Protected Integrity & Launcher Check Report

**Date:** 2026-12-18  
**Execution Scope:** Full repository test suite in database-isolated environment (`TRINETRA_DB_PATH=D:\TRINETRA\tmp\pytest_iso_671b\cyberheal.db`, `TRINETRA_SHADOW_DB_PATH=D:\TRINETRA\tmp\pytest_iso_671b\shadow.db`, `TRINETRA_CTU13_DIR=D:\TRINETRA\file\CTU13\CTU13\CTU-13-Dataset`), `npm run build`, Playwright UI audit, and 9 protected artifact SHA-256 verifications.

---

## 1. Automated Regression Summary (`pytest`)

- **Command:** `.venv\Scripts\python.exe -m pytest -q --basetemp="D:\TRINETRA\tmp\pytest_iso_671b\tmp"`
- **Result:** **`549 passed, 0 failed, 0 skipped, 42 warnings`** in **`70.41 s` (`0:01:10`)** (Exit code `0`).
- **Baseline Delta:** `+3` new tests added in `tests/test_phase6_7_1_cyberheal_validation.py` over the Phase 6.6.3 baseline of `546` passing tests.
- **Note on Phase 5.1 Auth Inventory Test (`tests/test_phase5_1_corrections.py`):** Updated expected count from `22` to `23` sensitive mutation endpoints (`14 core + 6 shadow + 2 live capture + 1 Phase 6.7.1 approval revoke`) after confirming all `23` routes enforce `401 Unauthorized` without `X-TRINETRA-Token`.
- **Warnings Observed:** `42` `UserWarning: Singular matrix in solving dual problem. Using least-squares solution instead.` warnings emitted from `sklearn/linear_model/_ridge.py:266` inside `tests/test_real_data_benchmark.py`.

---

## 2. Phase 6.7.1 Specific Test Verification (`tests/test_phase6_7_1_cyberheal_validation.py`)

All `3` test functions in `tests/test_phase6_7_1_cyberheal_validation.py` passed within the full `549`-test run:
1. `test_guardian_blocks_experimental_ood_abstained_broad_and_shell_cmd`: Confirms `GuardianSafetyEngine` and `SafeSimulationEnvironment` preflight reject experimental OOD/abstained triggers, broad `/8` CIDR scopes, wildcards (`*`), and shell command injection strings (`; netsh advfirewall`).
2. `test_approval_revoke_lifecycle_and_api_enforcement`: Confirms `ApprovalStatus.REVOKED`, `IncidentApprovalStore.revoke(...)`, `POST /api/v1/approvals/{approval_id}/revoke` `401` unauthenticated rejection, and `200` authenticated revocation.
3. `test_14_cyberheal_scenarios_end_to_end_isolated`: Executes all core CyberHeal lifecycle scenarios in temporary SQLite isolation including auto-rollback on low TRR verification failure and real `ThreadPoolExecutor` timeout fail-closed escalation (`agent_timeout_s=0.05`) followed by clean `ScribeAgent` hash-chained closure.

---

## 3. Protected Artifact SHA-256 Verification

Verified immediately after `pytest` completion via PowerShell `Get-FileHash -Algorithm SHA256`:

| Artifact Path | Preserved SHA-256 Digest | Status |
|---|---|---|
| `artifacts\incidents\cyberheal.db` | `487804D4D0B0FBD9CEB9B436137E838E5816B8F36458C660DF6DE7630114924E` | **MATCH (Unmodified)** |
| `artifacts\world_model\best_model.pt` | `78ED7A009373E6460F7416FD645E2060513AC165F6CFAD66244D4A519C2565A4` | **MATCH (Unmodified)** |
| `artifacts\world_model\state_scaler.joblib` | `05C489B7C02EC778657299F566E755C31A002B208FAB299EC8A1579F14D83952` | **MATCH (Unmodified)** |
| `artifacts\world_model\candidates\cic_ids2017\phase2_3_temporal_residual_corrected\candidate_model.pt` | `77ECAC277112416EFBD44C810540644AB81E00E556DE1B57EFF5BC0897296592` | **MATCH (Unmodified)** |
| `artifacts\world_model\candidates\cic_ids2017\phase2_3_temporal_residual_corrected\state_scaler.joblib` | `91C97144E87E14522BCC74B832440A504A74D73DD96DD465703D35BA03BD361E` | **MATCH (Unmodified)** |
| `artifacts\world_model\candidates\candidate_d\D1_cicids2017\checkpoint_best.pt` | `E86C909AABB313E097580767A7F4BB48947C0F8B03D721D112DE49CA48C2A55B` | **MATCH (Unmodified)** |
| `artifacts\world_model\candidates\candidate_d\D2_cse_cicids2018\checkpoint_best.pt` | `CD83AF8F335AAE154364E1DF7B7FC5480E6CA4B01D1AFCE23A3D9E8B05F3C34F` | **MATCH (Unmodified)** |
| `artifacts\world_model\candidates\candidate_d\D3_joint_domain_a\checkpoint_best.pt` | `4BC157842AAEB181B2D5E2F19F7447AE5C77E7B19045B2552F29CAE89EFCBCFC` | **MATCH (Unmodified)** |
| `artifacts\world_model\candidates\candidate_d\D4_ctu13_domain_b\checkpoint_best.pt` | `5EE6BDC4334E64A445660D16B321D4CB35EE0240EB992F30E78B36A9BFDB6C05` | **MATCH (Unmodified)** |

---

## 4. Non-Zero Port Check Resolution (Phase 6.6.3 Follow-Up)

Verified during Phase 6.7.1 cleanup that Windows PowerShell 5.1 emits exit code `1` when `Get-NetTCPConnection -LocalPort 8000,4173,5173` finds zero matching open sockets (`PREV_PORT_LISTENERS=0`). Wrapping with `@(Get-NetTCPConnection ...).Count` cleanly returns `PORT_LISTENERS=0` with exit code `0`.

---

## 5. Production Frontend Build & Launcher Check (`START_TRINETRA.bat -CheckOnly`)

- **Command:** `npm run build` (`vite v6.4.3`) -> `1,619` modules transformed in `6.96 s`, exit code `0`.
- **Command:** `cmd /c "START_TRINETRA.bat -CheckOnly"` -> Exit code `0`:
  - `Python verified: 3.12.10`, `Node.js (v24.15.0)`
  - `All 4 protected model/scaler checkpoints SHA-256 verified bit-identical.`
  - `Database verified: DB_OK version=2 incidents=257 tables=12 chain_valid=True`
  - `Datasets checked: synthetic_pcap=True cicids2017_zip=True cicids2018_dir=True ctu13_dir=True ctu13_zip=True`
  - `Ports 8000 and 5173 are available.`
  - `[CHECK_ONLY] All startup prerequisites satisfied. Exiting cleanly without spawning servers.`
