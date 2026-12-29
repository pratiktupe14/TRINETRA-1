# CyberHeal Orchestration Architecture

Implemented under `src/shield_rca/v3/cyberheal_orchestration/` with deterministic state machine, typed message bus, Commander bounded concurrency (`max_concurrent=1`), Guardian default-deny gate, independent verifier, transactional rollback, and isolated SQLite WAL persistence.
