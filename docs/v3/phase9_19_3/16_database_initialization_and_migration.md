# Database Initialization & Migration

- Per-user desktop DB (`trinetra_desktop_state.sqlite`): SQLite WAL, `schema_version=1`, `PRAGMA integrity_check == 'ok'`.
- Existing developer `cyberheal.db` is **never** bundled, modified, or auto-migrated (`9/9` protected artifact SHA-256 preserved).
- Optional migration assistant (`portable_paths.py`) requires `confirmed=True`, creates timestamped backup under `backups/migration_<utc>/`, verifies SHA-256 on every copied file, preserves source untouched, and supports deterministic `rollback_migration()`.
