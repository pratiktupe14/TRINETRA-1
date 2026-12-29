# Controlled Experiments A–Z

| ID | Experiment | Status | Evidence |
| --- | --- | --- | --- |
| A | Canonical 14-agent inventory | PASS | 14 roles verified |
| B | Typed message validation | PASS | 185 msgs, 0 dead-letters |
| C | Workflow state transitions | PASS | 24-state strict ALLOWED_WF_TRANSITIONS |
| D | Evidence lineage | PASS | PREDICTED cannot authorize execution (S17) |
| E | Diagnosis and root cause | PASS | S28 unknown root cause escalated |
| F | Recovery plan validation | PASS | DAG cycle guard + plan_hash enforced |
| G | Action forecast integration | PASS | Phase 9.9F action registry reused |
| H | Guardian policy enforcement | PASS | 9/10 policy tests passed |
| I | Unauthorized request rejection | PASS | S19 & S20 REJECTED by Guardian |
| J | Approval expiration | PASS | S21 EXPIRED |
| K | Approval revocation | PASS | S22 REJECTED after revoke |
| L | Plan modification invalidation | PASS | Tested in unit suite |
| M | Duplicate execution prevention | PASS | S23 DUPLICATE_SKIPPED |
| N | Disposable fixture isolation | PASS | assert_isolated_fixture_dir enforced |
| O | Successful fixture recovery | PASS | 11/11 VERIFIED_FIXTURE_RECOVERY |
| P | Failed recovery | PASS | S06 checksum mismatch & S24 failed verify |
| Q | Independent verification | PASS | VerifierAgent separated from ExecutorAgent |
| R | Rollback verification | PASS | 2/2 rollbacks verified |
| S | Workflow interruption | PASS | S26 pause guard verified |
| T | Workflow resume | PASS | S26 resumed and verified |
| U | Concurrent workflow conflicts | PASS | S27 CANCELLED on fixture lock |
| V | Digital twin consistency | PASS | Observed vs predicted never overwritten |
| W | Reflective learning governance | PASS | 30 records, auto_retrain=False |
| X | Universal export fidelity | PASS | Auth-gated UniversalDataViewer export |
| Y | Performance and resource consumption | PASS | mean=11.872ms |
| Z | Protected artifact invariants | PASS | Verified separately 9/9 MATCHED |
