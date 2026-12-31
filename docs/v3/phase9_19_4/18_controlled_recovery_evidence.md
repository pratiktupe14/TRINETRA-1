# Phase 9.19.4 — 18 Controlled Recovery Evidence

All recovery tests executed strictly against **benign disposable local fixtures** in isolated temp directories. Classification: **`CONTROLLED_FIXTURE`** (never claimed as operational host self-healing or clean-guest verification).

| Scenario | Classification | Identified | Identify (ms) | Recover (ms) | Verify (ms) | Rollback (ms) | Outcome | Evidence Complete |
|---|---|---|---:|---:|---:|---:|---|---|
| `missing_app_config` | `CONTROLLED_FIXTURE` | True | 0.165 | 0.454 | 2.749 | 0.000 | `RECOVERED_VERIFIED` | True |
| `invalid_json_config` | `CONTROLLED_FIXTURE` | True | 4.323 | 1.333 | 2.064 | 0.000 | `RECOVERED_VERIFIED` | True |
| `missing_fixture_file` | `CONTROLLED_FIXTURE` | True | 0.142 | 0.738 | 5.628 | 0.000 | `RECOVERED_VERIFIED` | True |
| `corrupted_sqlite_backup_restore` | `CONTROLLED_FIXTURE` | True | 2.990 | 0.727 | 3.324 | 0.000 | `RECOVERED_VERIFIED` | True |
| `corrupted_config_copy` | `CONTROLLED_FIXTURE` | True | 14.049 | 0.756 | 11.220 | 0.000 | `RECOVERED_VERIFIED` | True |
| `rollback_after_failed_verification` | `CONTROLLED_FIXTURE` | True | 0.001 | 0.371 | 14.063 | 13.201 | `ROLLED_BACK_VERIFIED` | True |

Zero physical-host services, firewall rules, registry keys, or operational `cyberheal.db` records were modified.
