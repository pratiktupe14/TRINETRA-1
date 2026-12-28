# Alembic V3 Migration Report

- Config: `alembic_v3.ini` (`path_separator = os`, `version_table = alembic_version_v3`).
- Initial revision: `v3_0001_initial` (`migrations_v3/versions/v3_0001_initial.py`).
- Verified real roundtrip: `upgrade head` -> `downgrade base` -> `upgrade head` in isolated temp SQLite.
- PostgreSQL execution pending local server installation.
