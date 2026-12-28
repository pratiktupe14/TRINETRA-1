# TRINETRA v3.0 — Backup & Recovery Procedure

- **Local Pre-v3 Backup Created:** Timestamped folder under the local backup root (`trinetra_v2_baseline_20261228_164455`), **`30.36 MB`**, **`24` files**, `secrets_included=False`.
- **Verified Contents:**
  - Git bundle (`git bundle verify` passed, `11.93 MB`) + refs snapshot.
  - Consistent SQLite backup created via `sqlite3.Connection.backup()`.
  - Temporary isolated SQLite restore passed (`PRAGMA integrity_check=ok`, `0` FK violations, `257` incidents).
  - `8/8` protected model/scaler backups SHA-256 verified against source & manifest.
  - Dependency manifests (`requirements.txt`, `package.json`, `package-lock.json`, `pytest.ini`, `START_TRINETRA.bat`) and dataset registry/checksum manifests.
  - Per-file `BACKUP_MANIFEST.json` SHA-256 inventory.
- **Important Classification:** `LOCAL_SAME_DRIVE_RECOVERY_BACKUP_NOT_OFF_DEVICE_DR`. A backup on the same physical disk does **not** protect against drive failure or ransomware; maintain an independent encrypted off-device backup for full disaster recovery.
- **Restore Rule:** Always restore into a **separate temporary directory** first and verify SHA-256 + `PRAGMA integrity_check` before any manual swap.
