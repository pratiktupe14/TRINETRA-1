# TRINETRA v2.0 — Offline Backup & Restoration Procedure

Because raw datasets, trained checkpoints, scalers, operational SQLite databases, and local secrets are intentionally excluded from GitHub (see `.gitignore`), maintain an encrypted offline backup (external SSD or restricted backup volume) before starting Phase 7.0+ modifications.

## 1. Assets to Back Up

| Category | Local Path(s) | Notes |
|---|---|---|
| **Operational SQLite DB** | `artifacts/incidents/cyberheal.db` (+ `-wal`/`-shm` if active) | Stop TRINETRA (`STOP_TRINETRA.bat`) before copying to ensure consistent snapshot |
| **Core World Model Checkpoints** | `artifacts/world_model/best_model.pt`, `state_scaler.joblib` | Frozen v1.0 production reference |
| **Research Candidate Checkpoints** | `artifacts/world_model/candidates/` (`C`, `D1–D4`, `E1–E3`, `F`, `G1–G3`) | Unpromoted shadow/research models |
| **Raw & Materialized Datasets** | `D:\TRINETRA\file\archive.zip`, `D:\sih 2026\CyberHeal\data\cic_ids2018\processed`, `D:\TRINETRA\file\CTU13\CTU13\CTU-13-Dataset`, `D:\TRINETRA\phase6_2_materialized` | Subject to original academic dataset licenses |
| **Local Config / Secrets** | `.env`, `artifacts/runtime_logs/.trinetra_operator_token` | Store strictly encrypted; never commit to Git |
| **Synthetic Fixture** | `tests/fixtures/synthetic_trace.pcap` | Optional; regenerable via `tests/fixtures/generate_test_pcap.py` |

## 2. Safe Snapshot Commands (Windows PowerShell)

Always shut down TRINETRA first so SQLite WAL frames are flushed:

```powershell
# 1. Stop services cleanly
.\STOP_TRINETRA.bat

# 2. Define an offline backup target (e.g., external drive E:\TRINETRA_BACKUP_v1)
$bk = "E:\TRINETRA_BACKUP_v1"
New-Item -ItemType Directory -Force "$bk\incidents", "$bk\world_model" | Out-Null

# 3. Copy database & model artifacts
Copy-Item "artifacts\incidents\cyberheal.db" "$bk\incidents\" -Force
Copy-Item "artifacts\world_model\*" "$bk\world_model\" -Recurse -Force

# 4. Verify SHA-256 digests against docs\TRINETRA_V2_LOCAL_ARTIFACT_MANIFEST.json
Get-FileHash "$bk\incidents\cyberheal.db" -Algorithm SHA256
Get-FileHash "$bk\world_model\best_model.pt" -Algorithm SHA256
```

## 3. Restoration & Integrity Check

1. Stop TRINETRA (`STOP_TRINETRA.bat`).
2. Restore files into their original paths under `D:\TRINETRA\TRINETRA-main\artifacts\`.
3. Run `START_TRINETRA.bat -CheckOnly` to verify all 4 core checkpoints, SQLite schema v2, and hash-chained `audit_events` (`chain_valid=True`).
4. Confirm SHA-256 matches `docs/TRINETRA_V2_LOCAL_ARTIFACT_MANIFEST.json`.
