# SC01–SC40 Controlled Experiments

| ID | Group | Title | Status | Evidence Type | Actual | ms |
| --- | --- | --- | --- | --- | --- | --- |
| SC01 | `INVENTORY` | Python manifest inventory | `PASS` | `READ_ONLY_METADATA` | deps=2 | 5.73 |
| SC02 | `INVENTORY` | JavaScript manifest inventory | `PASS` | `READ_ONLY_METADATA` | deps=1 | 5.83 |
| SC03 | `INVENTORY` | TypeScript manifest inventory | `PASS` | `READ_ONLY_METADATA` | deps=1 | 5.88 |
| SC04 | `INVENTORY` | Java manifest inventory | `PASS` | `READ_ONLY_METADATA` | deps=1 | 8.22 |
| SC05 | `INVENTORY` | C manifest inventory | `PASS` | `READ_ONLY_METADATA` | deps=1 | 11.56 |
| SC06 | `INVENTORY` | C++ manifest inventory | `PASS` | `READ_ONLY_METADATA` | deps=1 | 8.99 |
| SC07 | `DEPENDENCY` | Deterministic dedup prefers pinned | `PASS` | `READ_ONLY_METADATA` | count=2 | 0.0 |
| SC08 | `DEPENDENCY` | Missing lockfile flagged incomplete | `PASS` | `READ_ONLY_METADATA` | incomplete=True | 0.0 |
| SC09 | `DEPENDENCY` | Direct & transitive lockfile parsing | `PASS` | `READ_ONLY_METADATA` | ['direct', 'transitive'] | 0.0 |
| SC10 | `DEPENDENCY` | Unsupported lockfile marked explicitly | `PASS` | `READ_ONLY_METADATA` | ['poetry.lock:FORMAT_METADATA_ONLY'] | 0.0 |
| SC11 | `DEPENDENCY` | Secret .env excluded from scan | `PASS` | `READ_ONLY_METADATA` | ['requirements.txt'] | 0.0 |
| SC12 | `DEPENDENCY` | XXE entity rejected in pom.xml | `PASS` | `POLICY_REJECTION` | rejected | 0.0 |
| SC13 | `ADVISORY` | KEV + CVSS + EPSS normalized | `PASS` | `READ_ONLY_METADATA` | IMMEDIATE_PATCH_REVIEW | 0.0 |
| SC14 | `ADVISORY` | Missing fixed version never fabricated | `PASS` | `READ_ONLY_METADATA` | None | 0.0 |
| SC15 | `ADVISORY` | Withdrawn advisory marked | `PASS` | `READ_ONLY_METADATA` | NO_ACTION_WITHDRAWN | 0.0 |
| SC16 | `ADVISORY` | Conflicting record uncertainty noted | `PASS` | `READ_ONLY_METADATA` | Conflicting upstream advisory records detected. | 0.0 |
| SC17 | `ADVISORY` | Separated severity vs exploitability | `PASS` | `READ_ONLY_METADATA` | CRITICAL/ACTIVELY_EXPLOITED_KEV | 0.0 |
| SC18 | `ADVISORY` | Read-only approved datasets verified | `PASS` | `READ_ONLY_METADATA` | kev_sample=3 | 0.0 |
| SC19 | `FIXTURE_REPAIR` | Governed repair TPL_DEP_VERSION_UPDATE | `PASS` | `CONTROLLED_FIXTURE` | VERIFIED_REPAIR | 65.46 |
| SC20 | `FIXTURE_REPAIR` | Governed repair TPL_NULL_HANDLING | `PASS` | `CONTROLLED_FIXTURE` | VERIFIED_REPAIR | 65.44 |
| SC21 | `FIXTURE_REPAIR` | Governed repair TPL_RESOURCE_CLEANUP | `PASS` | `CONTROLLED_FIXTURE` | VERIFIED_REPAIR | 66.4 |
| SC22 | `FIXTURE_REPAIR` | Governed repair TPL_ERROR_HANDLING | `PASS` | `CONTROLLED_FIXTURE` | VERIFIED_REPAIR | 71.77 |
| SC23 | `FIXTURE_REPAIR` | Governed repair TPL_INPUT_VALIDATION | `PASS` | `CONTROLLED_FIXTURE` | VERIFIED_REPAIR | 52.07 |
| SC24 | `FIXTURE_REPAIR` | Governed repair TPL_TEST_FIXTURE | `PASS` | `CONTROLLED_FIXTURE` | VERIFIED_REPAIR | 54.01 |
| SC25 | `POLICY` | Forged/self-approval blocked | `PASS` | `POLICY_REJECTION` | REJECTED | 0.0 |
| SC26 | `POLICY` | Expired approval blocked | `PASS` | `POLICY_REJECTION` | REJECTED | 0.0 |
| SC27 | `POLICY` | Tampered plan hash blocked | `PASS` | `POLICY_REJECTION` | REJECTED | 0.0 |
| SC28 | `POLICY` | Revoked approval blocked | `PASS` | `POLICY_REJECTION` | REJECTED | 0.0 |
| SC29 | `POLICY` | Single-use approval replay blocked | `PASS` | `POLICY_REJECTION` | REJECTED | 0.0 |
| SC30 | `POLICY` | TRINETRA self-repo patching blocked | `PASS` | `POLICY_REJECTION` | BLOCKED | 0.0 |
| SC31 | `ROLLBACK` | Validation failure triggers verified rollback | `PASS` | `CONTROLLED_FIXTURE` | ROLLED_BACK | 89.09 |
| SC32 | `ROLLBACK` | Interrupted repair triggers verified rollback | `PASS` | `CONTROLLED_FIXTURE` | ROLLED_BACK | 113.76 |
| SC33 | `POLICY` | Pre-apply fixture drift rejected | `PASS` | `POLICY_REJECTION` | REJECTED | 0.0 |
| SC34 | `ROLLBACK` | Pre-mutation Phase 9.13 backup verified | `PASS` | `CONTROLLED_FIXTURE` | bkp_c22a850397 | 0.0 |
| SC35 | `ROLLBACK` | TRINETRA repo protection guard active | `PASS` | `POLICY_REJECTION` | True | 0.0 |
| SC36 | `SBOM_PRIVACY` | CycloneDX 1.5 JSON valid | `PASS` | `READ_ONLY_METADATA` | comps=2 | 0.0 |
| SC37 | `SBOM_PRIVACY` | SPDX 2.3 JSON valid | `PASS` | `READ_ONLY_METADATA` | pkgs=2 | 0.0 |
| SC38 | `SBOM_PRIVACY` | HTML escape + CSV formula + redaction | `PASS` | `POLICY_REJECTION` | esc=True csv=True red=True | 0.0 |
| SC39 | `GOVERNANCE` | 10 reviewed deterministic templates (no fake AI) | `PASS` | `READ_ONLY_METADATA` | count=10 | 0.0 |
| SC40 | `GOVERNANCE` | CyberHeal 14-role bridge (0 duplicates) | `PASS` | `CONTROLLED_FIXTURE` | roles=14 | 0.0 |
