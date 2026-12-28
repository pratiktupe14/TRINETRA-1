# PostgreSQL Installation & Connectivity Status

- **Status:** `NOT_INSTALLED_PORT_5432_CLOSED`
- **Finding:** Native Windows PostgreSQL Server is not installed on this host (no `psql`/`pg_ctl`/service, port `5432` closed). Driver `psycopg 3.3.11` (`psycopg-binary`) is installed and ready.
- **Operator Step (Interactive UAC Required):** Install official PostgreSQL Windows distribution onto the data drive, bind `listen_addresses = '127.0.0.1'`, create databases `trinetra_v3` and `trinetra_v3_test` with least-privilege `trinetra_app` and `trinetra_migrator` roles, and set `TRINETRA_V3_DATABASE_URL` locally outside Git.
- PostgreSQL is honestly reported as `UNCONFIGURED` / `UNAVAILABLE` until a real server connection and transaction succeed.
