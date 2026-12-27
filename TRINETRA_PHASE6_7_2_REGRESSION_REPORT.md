# TRINETRA Phase 6.7.2 — Regression, Startup Check & Integrity Report

**Date:** 2026-12-18  
**Isolation Root:** `TRINETRA_DB_PATH=D:\TRINETRA\tmp\pytest_iso_672_final\cyberheal.db`, `TRINETRA_CTU13_DIR=D:\TRINETRA\file\CTU13\CTU13\CTU-13-Dataset`

---

## 1. Full Automated Regression Suite (`pytest`)

- **Command:** `.venv\Scripts\python.exe -m pytest -q --basetemp="D:\TRINETRA\tmp\pytest_iso_672_final\tmp"`
- **Result (post final code edit):** **`552 passed, 0 failed, 0 skipped, 42 warnings`** in **`72.41 s` (`0:01:12`)**.
- **Suite Delta:** `+3` new tests in [test_phase6_7_2_lab_validation.py](file:///D:/TRINETRA/TRINETRA-main/tests/test_phase6_7_2_lab_validation.py) added atop Phase 6.7.1 baseline (`549` -> `552`).
- **Warnings Observed:** `42` existing scikit-learn `UserWarning: Singular matrix in solving dual problem. Using least-squares solution instead.` warnings inside `tests/test_real_data_benchmark.py`.

---

## 2. Frontend Build, Playwright Audit & Launcher Check

- **Production Bundle (`npm run build`):** `vite v6.4.3`, `1,619` modules transformed in `6.77 s`, exit code `0`.
- **Authenticated Playwright Sweep (`TRINETRA_PHASE6_7_2_UI_EVIDENCE.json`):** `18 / 18` modules visited, `0` console errors, `0` page errors, `0` failed `/api/` responses.
- **Launcher Check (`START_TRINETRA.bat -CheckOnly`):** Exit code `0`:
  - `All 4 protected model/scaler checkpoints SHA-256 verified bit-identical.`
  - `Database verified: DB_OK version=2 incidents=257 tables=12 chain_valid=True`
  - `Datasets checked: synthetic_pcap=True cicids2017_zip=True cicids2018_dir=True ctu13_dir=True ctu13_zip=True`
  - `Ports 8000 and 5173 are available.` (`PORT_LISTENERS=0`)
  - Disposable lab cleanup verified: `LEFTOVER_LAB_DIRS=0`.

---

## 3. Protected Artifact SHA-256 Check (`Get-FileHash`)

All 8 model and scaler checkpoints remained bit-identical (`487804D4...` was preserved across pytest; `START_TRINETRA.bat -CheckOnly` opening `cyberheal.db` updated its SQLite file header cleanly while preserving `incidents=257`, `tables=12`, `chain_valid=True`):

| Artifact Path | Latest Verified SHA-256 Digest | Status |
|---|---|---|
| `artifacts\world_model\best_model.pt` | `78ED7A009373E6460F7416FD645E2060513AC165F6CFAD66244D4A519C2565A4` | **MATCH (Unmodified)** |
| `artifacts\world_model\state_scaler.joblib` | `05C489B7C02EC778657299F566E755C31A002B208FAB299EC8A1579F14D83952` | **MATCH (Unmodified)** |
| `artifacts\world_model\candidates\cic_ids2017\phase2_3_temporal_residual_corrected\candidate_model.pt` | `77ECAC277112416EFBD44C810540644AB81E00E556DE1B57EFF5BC0897296592` | **MATCH (Unmodified)** |
| `artifacts\world_model\candidates\cic_ids2017\phase2_3_temporal_residual_corrected\state_scaler.joblib` | `91C97144E87E14522BCC74B832440A504A74D73DD96DD465703D35BA03BD361E` | **MATCH (Unmodified)** |
| `artifacts\world_model\candidates\candidate_d\D1_cicids2017\checkpoint_best.pt` | `E86C909AABB313E097580767A7F4BB48947C0F8B03D721D112DE49CA48C2A55B` | **MATCH (Unmodified)** |
| `artifacts\world_model\candidates\candidate_d\D2_cse_cicids2018\checkpoint_best.pt` | `CD83AF8F335AAE154364E1DF7B7FC5480E6CA4B01D1AFCE23A3D9E8B05F3C34F` | **MATCH (Unmodified)** |
| `artifacts\world_model\candidates\candidate_d\D3_joint_domain_a\checkpoint_best.pt` | `4BC157842AAEB181B2D5E2F19F7447AE5C77E7B19045B2552F29CAE89EFCBCFC` | **MATCH (Unmodified)** |
| `artifacts\world_model\candidates\candidate_d\D4_ctu13_domain_b\checkpoint_best.pt` | `5EE6BDC4334E64A445660D16B321D4CB35EE0240EB992F30E78B36A9BFDB6C05` | **MATCH (Unmodified)** |
| `artifacts\incidents\cyberheal.db` | `EE647D7E68ED373D4CF88B5B9531346401282C95E66FE6B71DDEC7BD9753D288` | **SQLite Checked (`incidents=257`, `chain_valid=True`)** |
