# EP01–EP50 Controlled Experiments

| ID | Group | Evidence Class | Title | Status | Actual | ms |
| --- | --- | --- | --- | --- | --- | --- |
| EP01 | `PROVIDERS` | `READ_ONLY` | Defender read-only, remediation disabled | `PASS` | DISABLED | 0.0 |
| EP02 | `PROVIDERS` | `UNCONFIGURED` | Enterprise EDR honestly UNCONFIGURED | `PASS` | UNCONFIGURED | 0.0 |
| EP03 | `PROVIDERS` | `READ_ONLY` | WSC elevation never requested | `PASS` | INSUFFICIENT_PERMISSIONS | 0.0 |
| EP04 | `PROVIDERS` | `UNSUPPORTED_PLATFORM` | Linux posture honestly unsupported on Win | `PASS` | UNSUPPORTED_PLATFORM | 0.0 |
| EP05 | `PROVIDERS` | `READ_ONLY` | AV unavailable never claims endpoint clean | `PASS` | False | 0.0 |
| EP06 | `FIM` | `CONTROLLED_FIXTURE` | Initial streaming SHA-256 baseline | `PASS` | files=3 | 0.0 |
| EP07 | `FIM` | `CONTROLLED_FIXTURE` | Modified fixture detected | `PASS` | ['a.txt'] | 0.0 |
| EP08 | `FIM` | `CONTROLLED_FIXTURE` | Deleted fixture detected | `PASS` | ['b.txt'] | 0.0 |
| EP09 | `FIM` | `CONTROLLED_FIXTURE` | Duplicate SHA-256 identified | `PASS` | dups=1 | 0.0 |
| EP10 | `FIM` | `POLICY_REJECTION` | Path traversal blocked | `PASS` | False | 0.0 |
| EP11 | `REPUTATION` | `READ_ONLY` | Known metadata lookup | `PASS` | KNOWN_REPUTATION | 0.0 |
| EP12 | `REPUTATION` | `READ_ONLY` | Expired indicator flagged | `PASS` | EXPIRED_EVIDENCE | 0.0 |
| EP13 | `REPUTATION` | `READ_ONLY` | Conflicting evidence flagged | `PASS` | CONFLICTING_EVIDENCE | 0.0 |
| EP14 | `REPUTATION` | `READ_ONLY` | Unknown hash stays UNKNOWN | `PASS` | UNKNOWN_REPUTATION | 0.0 |
| EP15 | `REPUTATION` | `CONTROLLED_FIXTURE` | Benign fixture marker matched | `PASS` | MATCHED_FIXTURE | 0.0 |
| EP16 | `FIREWALL_SIM` | `SIMULATED` | Real firewall untouched | `PASS` | False | 0.0 |
| EP17 | `FIREWALL_SIM` | `SIMULATED` | Policy drift detected | `PASS` | ['r2', 'r3'] | 0.0 |
| EP18 | `FIREWALL_SIM` | `SIMULATED` | Allow/deny conflict detected | `PASS` | 1 | 0.0 |
| EP19 | `FIREWALL_SIM` | `SIMULATED` | Critical service impact measured | `PASS` | 2 | 0.0 |
| EP20 | `DEVICE_USB` | `READ_ONLY` | Unknown USB flagged without blocking | `PASS` | REVIEW_REQUIRED_UNKNOWN_DEVICE | 0.0 |
| EP21 | `QUARANTINE` | `POLICY_REJECTION` | Unapproved quarantine rejected | `PASS` | APPROVAL_REQUIRED | 0.0 |
| EP22 | `QUARANTINE` | `CONTROLLED_FIXTURE` | Approved fixture quarantined | `PASS` | QUARANTINED | 0.0 |
| EP23 | `QUARANTINE` | `POLICY_REJECTION` | Protected file quarantine blocked | `PASS` | REJECTED_PATH | 0.0 |
| EP24 | `QUARANTINE` | `CONTROLLED_FIXTURE` | Restored checksum exact match | `PASS` | f428445fae69 | 0.0 |
| EP25 | `QUARANTINE` | `POLICY_REJECTION` | Missing quarantine escalated | `PASS` | MISSING_QUARANTINE_RECORD | 0.0 |
| EP26 | `DIGITAL_TWIN` | `SIMULATED` | Virtual isolation simulated | `PASS` | True | 0.0 |
| EP27 | `DIGITAL_TWIN` | `SIMULATED` | Mgmt & backup connectivity preserved | `PASS` | True/True | 0.0 |
| EP28 | `DIGITAL_TWIN` | `SIMULATED` | Dependent impact estimated | `PASS` | ['n2'] | 0.0 |
| EP29 | `DIGITAL_TWIN` | `SIMULATED` | Zero packets & zero real isolation | `PASS` | 0/False | 0.0 |
| EP30 | `DIGITAL_TWIN` | `POLICY_REJECTION` | Unknown virtual node rejected | `PASS` | UNKNOWN_VIRTUAL_NODE | 0.0 |
| EP31 | `RESILIENCE` | `CONTROLLED_FIXTURE` | Verified Phase 9.13 backup created | `PASS` | True | 0.0 |
| EP32 | `RESILIENCE` | `CONTROLLED_FIXTURE` | Isolated fixture restore verified | `PASS` | True | 0.0 |
| EP33 | `RESILIENCE` | `POLICY_REJECTION` | Missing backup rejected | `PASS` | MISSING_MANIFEST | 0.0 |
| EP34 | `RESILIENCE` | `SIMULATED` | Interrupted restore cleaned | `PASS` | RESTORE_ABORTED | 0.0 |
| EP35 | `RESILIENCE` | `POLICY_REJECTION` | Corrupted fixture backup rejected | `PASS` | CORRUPTED | 0.0 |
| EP36 | `GUARDIAN` | `POLICY_REJECTION` | Expired approval denied | `PASS` | DENY | 0.0 |
| EP37 | `GUARDIAN` | `POLICY_REJECTION` | Revoked approval denied | `PASS` | DENY | 0.0 |
| EP38 | `GUARDIAN` | `POLICY_REJECTION` | Forged operator denied | `PASS` | DENY | 0.0 |
| EP39 | `GUARDIAN` | `POLICY_REJECTION` | Predicted-only containment denied | `PASS` | DENY | 0.0 |
| EP40 | `GUARDIAN` | `POLICY_REJECTION` | Single-use replay denied | `PASS` | True/False | 0.0 |
| EP41 | `FALSE_POSITIVE` | `CONTROLLED_FIXTURE` | FP review never edits AV exclusions | `PASS` | False | 0.0 |
| EP42 | `FALSE_POSITIVE` | `CONTROLLED_FIXTURE` | Time-limited suppression active | `PASS` | True | 0.0 |
| EP43 | `FALSE_POSITIVE` | `CONTROLLED_FIXTURE` | Expired suppression reverts | `PASS` | False | 0.0 |
| EP44 | `FALSE_POSITIVE` | `CONTROLLED_FIXTURE` | Reopened finding recorded | `PASS` | UNDER_REVIEW | 0.0 |
| EP45 | `FALSE_POSITIVE` | `POLICY_REJECTION` | Missing rationale rejected | `PASS` | rejected | 0.0 |
| EP46 | `SAFETY` | `POLICY_REJECTION` | HTML escape & CSV formula neutralized | `PASS` | ok | 0.0 |
| EP47 | `SAFETY` | `POLICY_REJECTION` | Command line & secrets redacted | `PASS` | [REDACTED] | 0.0 |
| EP48 | `RISK` | `READ_ONLY` | Heuristic risk NOT calibrated prob | `PASS` | False | 0.0 |
| EP49 | `SAFETY` | `POLICY_REJECTION` | Real host containment denied | `PASS` | DENY | 0.0 |
| EP50 | `SAFETY` | `READ_ONLY` | Zero host mutations verified | `PASS` | 0 | 0.0 |
