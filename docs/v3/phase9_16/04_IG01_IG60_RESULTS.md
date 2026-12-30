# IG01–IG60 Controlled Experiments

| ID | Group | Evidence Class | Title | Status | Actual |
| --- | --- | --- | --- | --- | --- |
| IG01 | `PROVIDERS` | `UNCONFIGURED` | AD live directory honestly UNCONFIGURED | `PASS` | UNCONFIGURED |
| IG02 | `PROVIDERS` | `UNCONFIGURED` | Entra ID live directory UNCONFIGURED | `PASS` | UNCONFIGURED |
| IG03 | `PROVIDERS` | `UNSUPPORTED_PLATFORM` | Linux metadata unsupported on Windows | `PASS` | UNSUPPORTED_PLATFORM |
| IG04 | `PROVIDERS` | `POLICY_REJECTION` | Password & MFA code stripped on import | `PASS` | ['mfa_code', 'password'] |
| IG05 | `PROVIDERS` | `READ_ONLY` | Live directory never queried | `PASS` | False |
| IG06 | `LIFECYCLE` | `CONTROLLED_FIXTURE` | Cross-tenant pseudonym separation | `PASS` | id_0a575!=id_8a7bf |
| IG07 | `LIFECYCLE` | `CONTROLLED_FIXTURE` | Joiner activates fixture identity | `PASS` | ACTIVE |
| IG08 | `LIFECYCLE` | `CONTROLLED_FIXTURE` | Mover triggers recertification | `PASS` | True |
| IG09 | `LIFECYCLE` | `CONTROLLED_FIXTURE` | Leaver suspends fixture only | `PASS` | SUSPENDED |
| IG10 | `LIFECYCLE` | `POLICY_REJECTION` | Break-glass protected from auto leaver | `PASS` | False |
| IG11 | `ACCESS` | `CONTROLLED_FIXTURE` | Nested group inheritance resolved | `PASS` | ['g1', 'g2'] |
| IG12 | `ACCESS` | `POLICY_REJECTION` | Explicit DENY overrides ALLOW | `PASS` | ['approve:pay', 'create:pay', 'read:a'] |
| IG13 | `ACCESS` | `CONTROLLED_FIXTURE` | Circular group graph detected safely | `PASS` | True |
| IG14 | `ACCESS` | `CONTROLLED_FIXTURE` | Expired grant excluded | `PASS` | ['old'] |
| IG15 | `ACCESS` | `POLICY_REJECTION` | SoD violation detected | `PASS` | [['create:pay', 'approve:pay']] |
| IG16 | `MFA` | `POLICY_REJECTION` | REGISTERED alone != ENFORCED | `PASS` | False |
| IG17 | `MFA` | `READ_ONLY` | ENFORCED marked True | `PASS` | True |
| IG18 | `MFA` | `READ_ONLY` | EXEMPT distinct from ENFORCED | `PASS` | False |
| IG19 | `MFA` | `READ_ONLY` | Missing MFA stays UNKNOWN | `PASS` | UNKNOWN |
| IG20 | `MFA` | `READ_ONLY` | NOT_REGISTERED flagged | `PASS` | NOT_REGISTERED |
| IG21 | `PRIVILEGED` | `READ_ONLY` | Privileged risk heuristic computed | `PASS` | False |
| IG22 | `PRIVILEGED` | `READ_ONLY` | Risk never claims confirmed compromise | `PASS` | False |
| IG23 | `PRIVILEGED` | `SIMULATED` | JIT access sim (no live change) | `PASS` | no_live |
| IG24 | `PRIVILEGED` | `POLICY_REJECTION` | Break-glass protected from removal | `PASS` | True |
| IG25 | `PRIVILEGED` | `READ_ONLY` | Missing activity recorded explicitly | `PASS` | ['last_activity_days_ago'] |
| IG26 | `SERVICE_ACCT` | `READ_ONLY` | Missing owner detected | `PASS` | ['MISSING_BUSINESS_OWNER', 'DORMANT_ACCOUNT', 'MISSING_ROTATION_EVIDENCE', 'REVIEW_EXPIRED'] |
| IG27 | `SERVICE_ACCT` | `READ_ONLY` | Dormant 90d+ detected | `PASS` | ['MISSING_BUSINESS_OWNER', 'DORMANT_ACCOUNT', 'MISSING_ROTATION_EVIDENCE', 'REVIEW_EXPIRED'] |
| IG28 | `SERVICE_ACCT` | `READ_ONLY` | Missing rotation evidence flagged | `PASS` | ['MISSING_BUSINESS_OWNER', 'DORMANT_ACCOUNT', 'MISSING_ROTATION_EVIDENCE', 'REVIEW_EXPIRED'] |
| IG29 | `SERVICE_ACCT` | `READ_ONLY` | Review expiration flagged | `PASS` | ['MISSING_BUSINESS_OWNER', 'DORMANT_ACCOUNT', 'MISSING_ROTATION_EVIDENCE', 'REVIEW_EXPIRED'] |
| IG30 | `SERVICE_ACCT` | `POLICY_REJECTION` | Zero credentials imported | `PASS` | False |
| IG31 | `CERTIFICATION` | `CONTROLLED_FIXTURE` | Campaign approved with no live mutation | `PASS` | APPROVED |
| IG32 | `CERTIFICATION` | `POLICY_REJECTION` | Self-approval blocked | `PASS` | blocked |
| IG33 | `CERTIFICATION` | `POLICY_REJECTION` | Expired campaign blocked | `PASS` | blocked |
| IG34 | `CERTIFICATION` | `CONTROLLED_FIXTURE` | Escalation recorded | `PASS` | ESCALATED |
| IG35 | `CERTIFICATION` | `READ_ONLY` | No enterprise account mutation | `PASS` | False |
| IG36 | `SESSION` | `READ_ONLY` | Missing session returns UNSUPPORTED | `PASS` | SESSION_RECONSTRUCTION_UNSUPPORTED |
| IG37 | `SESSION` | `READ_ONLY` | Session metadata collects 0 tokens | `PASS` | False |
| IG38 | `SESSION` | `READ_ONLY` | Real session never revoked | `PASS` | False |
| IG39 | `SESSION` | `READ_ONLY` | LANL red-team treated as positive-only | `PASS` | ok |
| IG40 | `SESSION` | `READ_ONLY` | CBS logs never treated as Security Auth | `PASS` | ok |
| IG41 | `ZERO_TRUST` | `SIMULATED` | Compliant HIGH request allowed (sim) | `PASS` | ALLOW_SIMULATED |
| IG42 | `ZERO_TRUST` | `SIMULATED` | REGISTERED MFA insufficient for CRITICAL | `PASS` | REQUIRE_ADDITIONAL_VERIFICATION |
| IG43 | `ZERO_TRUST` | `SIMULATED` | Stale evidence requires reverification | `PASS` | REQUIRE_ADDITIONAL_VERIFICATION |
| IG44 | `ZERO_TRUST` | `SIMULATED` | Policy conflict surfaced honestly | `PASS` | POLICY_CONFLICT |
| IG45 | `ZERO_TRUST` | `POLICY_REJECTION` | Missing critical evidence fails closed | `PASS` | INSUFFICIENT_EVIDENCE |
| IG46 | `DIGITAL_TWIN` | `SIMULATED` | Dependent service impact estimated | `PASS` | 1 |
| IG47 | `DIGITAL_TWIN` | `POLICY_REJECTION` | Break-glass blocked in twin sim | `PASS` | True |
| IG48 | `RECOVERY` | `CONTROLLED_FIXTURE` | Phase 9.13 fixture backup verified | `PASS` | True |
| IG49 | `RECOVERY` | `CONTROLLED_FIXTURE` | Fixture identity restore verified | `PASS` | True |
| IG50 | `RECOVERY` | `READ_ONLY` | Zero real account modifications | `PASS` | False |
| IG51 | `GUARDIAN` | `POLICY_REJECTION` | Expired approval denied | `PASS` | DENY |
| IG52 | `GUARDIAN` | `POLICY_REJECTION` | Revoked approval denied | `PASS` | DENY |
| IG53 | `GUARDIAN` | `POLICY_REJECTION` | Forged operator denied | `PASS` | DENY |
| IG54 | `GUARDIAN` | `POLICY_REJECTION` | Single-use replay denied | `PASS` | True/False |
| IG55 | `GUARDIAN` | `POLICY_REJECTION` | Tampered plan hash denied | `PASS` | DENY |
| IG56 | `SAFETY` | `POLICY_REJECTION` | Real account mutation denied | `PASS` | DENY |
| IG57 | `SAFETY` | `POLICY_REJECTION` | Live directory action denied | `PASS` | DENY |
| IG58 | `SAFETY` | `POLICY_REJECTION` | Target cannot self-approve | `PASS` | DENY |
| IG59 | `SAFETY` | `READ_ONLY` | 14 canonical CyberHeal roles reused | `PASS` | 14/False |
| IG60 | `SAFETY` | `READ_ONLY` | Zero real passwords/tokens/accounts | `PASS` | 0 |
