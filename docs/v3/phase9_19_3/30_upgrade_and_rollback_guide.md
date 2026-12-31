# Upgrade & Rollback Guide

- Per-user upgrades replace binaries under `%LOCALAPPDATA%\Programs\TRINETRA` while leaving `%LOCALAPPDATA%\TRINETRA\` user data untouched.
- Optional data migration uses `preview_migration()` → explicit `execute_migration(confirmed=True)` (writes timestamped backup + SHA-256 manifest) → `rollback_migration()` if needed.
- Source directories are never deleted or overwritten during migration.
