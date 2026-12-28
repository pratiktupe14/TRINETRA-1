# Legacy SQLite Compatibility Report

`LegacySqliteReadOnlyAdapter` opens operational `cyberheal.db` strictly with `?mode=ro`. Verified live: `257` incidents, `801` audit events (`0` broken links), `0` FK violations, `PRAGMA integrity_check=ok`, zero approval expiry side effects, SHA-256 unchanged.
