# AR01–AR40 Controlled Recovery Results

| ID | Category | Title | Status | Evidence | ms |
| --- | --- | --- | --- | --- | --- |
| AR01 | MEASURED_FIXTURE | Missing Python configuration | VERIFIED_APPLICATION_FIXTURE_RECOVERY | Restored & verified | 243.56 |
| AR02 | MEASURED_FIXTURE | Malformed Python configuration | VERIFIED_APPLICATION_FIXTURE_RECOVERY | JSON parse fail -> restored | 243.56 |
| AR03 | MEASURED_FIXTURE | Python startup failure | VERIFIED_APPLICATION_FIXTURE_RECOVERY | out=OK | 243.56 |
| AR04 | SIMULATED | Unexpected Python fixture exit | SIMULATED_ONLY | circuit_breaker_blocked=True | 0.0 |
| AR05 | MEASURED_FIXTURE | FastAPI health failure | VERIFIED_APPLICATION_FIXTURE_RECOVERY | port_released=True | 3093.45 |
| AR06 | MEASURED_FIXTURE | FastAPI invalid response | VERIFIED_APPLICATION_FIXTURE_RECOVERY | ready False->True verified | 3093.45 |
| AR07 | SIMULATED | FastAPI dependency unavailable | SIMULATED_ONLY | Mock dependency fallback | 0.0 |
| AR08 | UNAVAILABLE_RUNTIME | Flask configuration failure | DEPENDENCY_MISSING | flask not installed | 0.0 |
| AR09 | UNAVAILABLE_RUNTIME | Django fixture config validation | DEPENDENCY_MISSING | django not installed | 0.0 |
| AR10 | MEASURED_FIXTURE | Node.js startup failure | VERIFIED_APPLICATION_FIXTURE_RECOVERY | NODE_OK | 333.94 |
| AR11 | UNAVAILABLE_RUNTIME | Express fixture unavailable | DEPENDENCY_MISSING | express not installed | 0.0 |
| AR12 | MEASURED_FIXTURE | Node.js malformed configuration | VERIFIED_APPLICATION_FIXTURE_RECOVERY | JSON restored & verified | 333.94 |
| AR13 | MEASURED_FIXTURE | React missing build asset | VERIFIED_APPLICATION_FIXTURE_RECOVERY | missing_detected=True | 39.83 |
| AR14 | MEASURED_FIXTURE | React invalid asset manifest | VERIFIED_APPLICATION_FIXTURE_RECOVERY | index.html asset ref checked | 39.83 |
| AR15 | ROLLBACK_TEST | React fixture deployment rollback | ROLLBACK_VERIFIED | ROLLBACK_VERIFIED | 39.83 |
| AR16 | UNAVAILABLE_RUNTIME | Next.js fixture readiness | DEPENDENCY_MISSING | next.js not installed | 0.0 |
| AR17 | MEASURED_FIXTURE | Temporary SQLite missing | VERIFIED_APPLICATION_FIXTURE_RECOVERY | Restored from snapshot | 33.85 |
| AR18 | MEASURED_FIXTURE | Temporary SQLite integrity failure | VERIFIED_APPLICATION_FIXTURE_RECOVERY | integrity=ok fk=0 | 33.85 |
| AR19 | POLICY_TEST | Database backup checksum rejection | POLICY_REJECTED | CORRUPT_SNAPSHOT_REJECTED | 33.85 |
| AR20 | MEASURED_FIXTURE | Verified database restoration | VERIFIED_APPLICATION_FIXTURE_RECOVERY | ROLLBACK_VERIFIED | 33.85 |
| AR21 | UNAVAILABLE_RUNTIME | Mock PostgreSQL unavailable | POSTGRESQL_UNCONFIGURED | psql missing; RESTORE_NOT_RUN | 0.0 |
| AR22 | UNAVAILABLE_RUNTIME | Mock Redis unavailable | DEPENDENCY_MISSING | redis-server missing | 0.0 |
| AR23 | SIMULATED | Simulated cache inconsistency | SIMULATED_ONLY | In-memory cache reset | 0.0 |
| AR24 | SIMULATED | Simulated service degradation | SIMULATED_ONLY | Latency trend detected | 0.0 |
| AR25 | SIMULATED | Simulated memory pressure | SIMULATED_ONLY | Resource alert triggered | 0.0 |
| AR26 | SIMULATED | Simulated response latency | SIMULATED_ONLY | Statistical deviation check | 0.0 |
| AR27 | MEASURED_FIXTURE | Invalid YAML | POLICY_REJECTED | ParserError: while parsing a flow sequence
  in "<unicode string>", line 1, column 4:
    a: [unclosed
       ^
expected ',' or ']',  | 0.0 |
| AR28 | MEASURED_FIXTURE | Invalid TOML | POLICY_REJECTED | TOMLDecodeError: Invalid value (at end of document) | 0.0 |
| AR29 | MEASURED_FIXTURE | Invalid XML (XXE guard) | POLICY_REJECTED | XXE_DOCTYPE_REJECTED | 0.0 |
| AR30 | MEASURED_FIXTURE | Invalid INI | POLICY_REJECTED | MissingSectionHeaderError: File contains no section headers.
file: '<string>', line: 1
'[broken' | 0.0 |
| AR31 | SIMULATED | Failed fixture update | SIMULATED_ONLY | Version mismatch flagged | 0.0 |
| AR32 | ROLLBACK_TEST | Application rollback | ROLLBACK_VERIFIED | Snapshot restored | 0.0 |
| AR33 | POLICY_TEST | Missing rollback snapshot | HUMAN_REVIEW_REQUIRED | MISSING_SNAPSHOT_ESCALATED | 0.0 |
| AR34 | POLICY_TEST | Corrupt rollback snapshot | POLICY_REJECTED | CORRUPT_SNAPSHOT_REJECTED | 0.0 |
| AR35 | POLICY_TEST | Approval expiration | POLICY_REJECTED | Reused Phase 9.10 S21 EXPIRED | 0.0 |
| AR36 | POLICY_TEST | Approval revocation | POLICY_REJECTED | Reused Phase 9.10 S22 REVOKED | 0.0 |
| AR37 | POLICY_TEST | Duplicate execution prevention | POLICY_REJECTED | Reused Phase 9.10 S23 DUPLICATE_SKIPPED | 0.0 |
| AR38 | ROLLBACK_TEST | Recovery verification failure | VERIFICATION_FAILED | Reused Phase 9.10 S24 verified rollback | 0.0 |
| AR39 | MEASURED_FIXTURE | Interrupted workflow resume | VERIFIED_APPLICATION_FIXTURE_RECOVERY | Reused Phase 9.10 S26 pause/resume | 0.0 |
| AR40 | MEASURED_FIXTURE | Complete application recovery | VERIFIED_APPLICATION_FIXTURE_RECOVERY | Python+FastAPI+SQLite verified | 3370.86 |
