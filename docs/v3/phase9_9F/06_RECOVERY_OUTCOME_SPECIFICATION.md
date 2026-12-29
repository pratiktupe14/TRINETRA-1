# Recovery Outcome Data Specification

Root: `D:\TRINETRA\dataset\09_recovery_outcome\`. Enforces SQLite `CHECK (NOT (evidence_class IN ('SYNTHETIC_SIMULATED','PREDICTED') AND recovery_status='OPERATIONALLY_VERIFIED'))`. Preserves failures, partial recoveries, and rollbacks.
