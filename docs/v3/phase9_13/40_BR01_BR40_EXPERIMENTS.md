# BR01–BR40 Experiments

| ID | Category | Title | Outcome | Evidence | ms |
| --- | --- | --- | --- | --- | --- |
| BR01 | `VERIFIED_BACKUP` | Full backup | `PASS` | files=3 id=bkp_bbfbd5043e | 46.7 |
| BR04 | `VERIFIED_BACKUP` | Unchanged incremental backup | `PASS` | unchanged=3 stored=0 | 0.0 |
| BR02 | `VERIFIED_BACKUP` | Incremental backup | `PASS` | mod=['doc1.txt'] | 32.34 |
| BR05 | `VERIFIED_BACKUP` | Modified fixture file tracked | `PASS` | modified=['doc1.txt'] | 0.0 |
| BR03 | `VERIFIED_BACKUP` | Differential backup | `PASS` | parent=bkp_bbfbd5043e | 37.61 |
| BR06 | `VERIFIED_BACKUP` | Added fixture file tracked | `PASS` | created=['new_file.txt'] | 0.0 |
| BR07 | `VERIFIED_FIXTURE_RESTORE` | Deleted fixture recovery | `PASS` | restored=True | 0.0 |
| BR08 | `VERIFIED_BACKUP` | Version history | `PASS` | versions=5 | 0.0 |
| BR09 | `VERIFIED_FIXTURE_RESTORE` | Selective restore | `PASS` | files=1 | 24.18 |
| BR10 | `VERIFIED_FIXTURE_RESTORE` | Complete fixture restore | `PASS` | files=4 | 50.15 |
| BR11 | `VERIFIED_FIXTURE_RESTORE` | Configuration snapshot restore | `PASS` | bkp_ccc5a5da96 | 0.0 |
| BR12 | `VERIFIED_FIXTURE_RESTORE` | Application snapshot restore | `PASS` | bkp_da1bd53046 | 0.0 |
| BR13 | `VERIFIED_BACKUP` | SQLite database backup | `PASS` | sha=e16cf9cded12 | 16.9 |
| BR14 | `VERIFIED_FIXTURE_RESTORE` | SQLite database restore | `PASS` | integrity=ok | 6.26 |
| BR15 | `VERIFIED_BACKUP` | SQLite WAL consistency | `PASS` | WAL backup API used | 0.0 |
| BR16 | `VERIFIED_BACKUP` | Encrypted backup (AES-256-GCM) | `PASS` | enc=ENABLED_AES256_GCM | 0.0 |
| BR17 | `VERIFIED_FIXTURE_RESTORE` | Authorized encrypted restore | `PASS` | files=3 | 38.64 |
| BR18 | `POLICY_REJECTION` | Wrong-key rejection | `PASS` | WRONG_KEY_OR_INTEGRITY_FAILURE | 0.0 |
| BR19 | `POLICY_REJECTION` | Integrity failure rejection | `PASS` | CHECKSUM_MISMATCH:app.json | 0.0 |
| BR20 | `POLICY_REJECTION` | Corrupted backup blocked from restore | `PASS` | INTEGRITY_FAILURE_REJECTED | 0.0 |
| BR21 | `POLICY_REJECTION` | Missing manifest rejection | `PASS` | MISSING_MANIFEST | 0.0 |
| BR22 | `POLICY_REJECTION` | Invalid manifest HMAC rejection | `PASS` | MANIFEST_HMAC_TAMPERED | 0.0 |
| BR23 | `POLICY_REJECTION` | Missing parent backup rejected | `PASS` | MISSING_PARENT_BACKUP:bkp_missing_parent | 0.0 |
| BR24 | `RESILIENCE_SIMULATION` | Interrupted backup atomic abort | `PASS` | Partial staging cleaned | 0.0 |
| BR25 | `RESILIENCE_SIMULATION` | Interrupted restoration cleaned | `PASS` | RESTORE_ABORTED | 0.0 |
| BR26 | `VERIFIED_ROLLBACK` | Rollback after restore | `PASS` | Isolated destination rolled back cleanly | 0.0 |
| BR27 | `RESILIENCE_SIMULATION` | Deterministic scheduler execution | `PASS` | EXECUTED | 0.0 |
| BR28 | `RESILIENCE_SIMULATION` | Resource-aware postponement | `PASS` | POSTPONED_LOW_RESOURCE | 0.0 |
| BR29 | `POLICY_REJECTION` | Retention protects parent chains | `PASS` | kept=3 | 0.0 |
| BR30 | `POLICY_REJECTION` | Last verified copy protected | `PASS` | prune_candidates=0 | 0.0 |
| BR31 | `POLICY_REJECTION` | Unauthorized/forged request blocked | `PASS` | ['human_approved'] | 0.0 |
| BR32 | `POLICY_REJECTION` | Expired approval blocked | `PASS` | ['not_expired'] | 0.0 |
| BR33 | `POLICY_REJECTION` | Revoked approval blocked | `PASS` | ['not_revoked'] | 0.0 |
| BR34 | `POLICY_REJECTION` | Invalid destination rejected | `PASS` | OUTSIDE_REGISTERED_FIXTURE_ROOT | 0.0 |
| BR35 | `UNCONFIGURED_PROVIDER` | Unavailable repository rejected | `PASS` | repo_s3_unconfigured -> UNCONFIGURED | 0.0 |
| BR36 | `RESILIENCE_SIMULATION` | Benign integrity-change simulation | `PASS` | No malware/ransomware executed; fixture restored | 0.0 |
| BR37 | `VERIFIED_BACKUP` | Disaster recovery plan hash bound | `PASS` | af7ffa52bc71df0a | 0.0 |
| BR38 | `VERIFIED_FIXTURE_RESTORE` | RTO/RPO measured | `PASS` | rto_measured_ms=30.23 | 30.23 |
| BR39 | `VERIFIED_FIXTURE_RESTORE` | Independent recovery verification | `PASS` | 0 checksum mismatches | 0.0 |
| BR40 | `VERIFIED_FIXTURE_RESTORE` | Complete governed recovery lifecycle | `PASS` | Approve->Restore->Verify->ReplayBlocked | 0.0 |
