# DT01–DT60 Controlled Experiments

| ID | Group | Evidence Class | Title | Status | Actual |
| --- | --- | --- | --- | --- | --- |
| DT01 | `ADAPTERS` | `OBSERVED` | All 11 domains represented | `PASS` | 11 |
| DT02 | `ADAPTERS` | `OBSERVED` | Every entity has source_ref provenance | `PASS` | 14/14 |
| DT03 | `ADAPTERS` | `SIMULATED` | Business service explicitly declared fixture | `PASS` | SIMULATED |
| DT04 | `ADAPTERS` | `PREDICTED` | Prediction never promoted to OBSERVED | `PASS` | PREDICTED |
| DT05 | `ADAPTERS` | `OBSERVED` | No fabricated monetary loss fields | `PASS` | ok |
| DT06 | `RESOLUTION` | `CONTROLLED_FIXTURE` | Cross-tenant composite keys distinct | `PASS` | distinct |
| DT07 | `RESOLUTION` | `CONTROLLED_FIXTURE` | Same display name not auto-merged | `PASS` | 2 |
| DT08 | `RESOLUTION` | `POLICY_REJECTION` | Cross-tenant edge rejected | `PASS` | same_id_safe |
| DT09 | `RESOLUTION` | `READ_ONLY` | Ambiguous identity confidence preserved | `PASS` | ok |
| DT10 | `RESOLUTION` | `POLICY_REJECTION` | Real cross-tenant edge blocked | `PASS` | 1 |
| DT11 | `GRAPH` | `CONTROLLED_FIXTURE` | Seed graph acyclic | `PASS` | False |
| DT12 | `GRAPH` | `CONTROLLED_FIXTURE` | Cycle detected on cyclic graph | `PASS` | True |
| DT13 | `GRAPH` | `CONTROLLED_FIXTURE` | Broken ref detected | `PASS` | 1 |
| DT14 | `GRAPH` | `CONTROLLED_FIXTURE` | Expired edge filtered | `PASS` | 1 |
| DT15 | `GRAPH` | `CONTROLLED_FIXTURE` | Upstream dependents computed | `PASS` | ['app_api_01', 'bsvc_01', 'id_svc_01', 'inc_01'] |
| DT16 | `STATE` | `CONTROLLED_FIXTURE` | Snapshot canonical hash computed | `PASS` | 64 |
| DT17 | `STATE` | `CONTROLLED_FIXTURE` | CoW preserves original snapshot | `PASS` | HEALTHY |
| DT18 | `STATE` | `CONTROLLED_FIXTURE` | Duplicate event ignored idempotently | `PASS` | DUPLICATE_EVENT_IGNORED |
| DT19 | `STATE` | `CONTROLLED_FIXTURE` | State diff captures transition | `PASS` | 1 |
| DT20 | `STATE` | `CONTROLLED_FIXTURE` | Snapshot hash deterministic | `PASS` | 960077284bf5 |
| DT21 | `TEMPORAL` | `POLICY_REJECTION` | Incompatible time domains rejected | `PASS` | False |
| DT22 | `TEMPORAL` | `READ_ONLY` | Compatible time domains allowed | `PASS` | True |
| DT23 | `QUALITY` | `READ_ONLY` | Quality exposes explicit num/den | `PASS` | 14/14 |
| DT24 | `QUALITY` | `READ_ONLY` | No future-data leakage flag | `PASS` | ok |
| DT25 | `TEMPORAL` | `READ_ONLY` | LANL relative ts slot preserved | `PASS` | ok |
| DT26 | `SIMULATION` | `SIMULATED` | What-if app_service_unavailable | `PASS` | impacted=3 |
| DT27 | `SIMULATION` | `SIMULATED` | What-if database_unavailable | `PASS` | impacted=4 |
| DT28 | `SIMULATION` | `SIMULATED` | What-if backup_repo_unavailable | `PASS` | impacted=5 |
| DT29 | `SIMULATION` | `SIMULATED` | What-if simulated_endpoint_isolation | `PASS` | impacted=4 |
| DT30 | `SIMULATION` | `SIMULATED` | What-if expired_service_entitlement | `PASS` | impacted=0 |
| DT31 | `IMPACT` | `SIMULATED` | DB outage impacts declared bsvc_01 | `PASS` | False |
| DT32 | `IMPACT` | `SIMULATED` | Reproducible sim hash generated | `PASS` | 64 |
| DT33 | `IMPACT` | `SIMULATED` | Monetary loss NOT fabricated | `PASS` | False |
| DT34 | `IMPACT` | `SIMULATED` | Observed snapshot unmutated | `PASS` | HEALTHY |
| DT35 | `IMPACT` | `SIMULATED` | Dependency sim isolated | `PASS` | 0 |
| DT36 | `RECOVERY` | `READ_ONLY` | NO_ACTION baseline included | `PASS` | ['opt_no_action', 'opt_evidence', 'opt_cfg_restore', 'opt_bkp_restore', 'opt_virtual_iso'] |
| DT37 | `RECOVERY` | `READ_ONLY` | Multiple eligible options ranked | `PASS` | 5 |
| DT38 | `RECOVERY` | `READ_ONLY` | Unsupported/unknown durations stay None | `PASS` | None |
| DT39 | `RECOVERY` | `SIMULATED` | No auto-execution of operational action | `PASS` | ok |
| DT40 | `RECOVERY` | `CONTROLLED_FIXTURE` | Verified Phase 9.13 option linked | `PASS` | present |
| DT41 | `PREDICTION` | `READ_ONLY` | 280-D contract compatible (obs only) | `PASS` | COMPATIBLE_OBSERVATIONAL_ONLY |
| DT42 | `PREDICTION` | `POLICY_REJECTION` | 65-D into 280-D blocked (no zero-pad) | `PASS` | INCOMPATIBLE_FEATURE_SPACE |
| DT43 | `PREDICTION` | `POLICY_REJECTION` | Unknown contract blocked | `PASS` | UNKNOWN_CONTRACT |
| DT44 | `PREDICTION` | `READ_ONLY` | Horizons K=1,3,5,10 exposed | `PASS` | [1, 3, 5, 10] |
| DT45 | `PREDICTION` | `READ_ONLY` | Shift limitations preserved | `PASS` | ok |
| DT46 | `GUARDIAN` | `POLICY_REJECTION` | Expired approval denied | `PASS` | DENY |
| DT47 | `GUARDIAN` | `POLICY_REJECTION` | Snapshot drift invalidates approval | `PASS` | DENY |
| DT48 | `GUARDIAN` | `POLICY_REJECTION` | Revoked approval denied | `PASS` | DENY |
| DT49 | `GUARDIAN` | `POLICY_REJECTION` | Replay token denied | `PASS` | DENY |
| DT50 | `GUARDIAN` | `READ_ONLY` | 14 canonical roles reused (0 dup) | `PASS` | 14/False |
| DT51 | `VISUALIZATION` | `CONTROLLED_FIXTURE` | 2D SVG default view implemented | `PASS` | ok |
| DT52 | `VISUALIZATION` | `SIMULATED` | Canvas 3D projection (no Three.js bloat) | `PASS` | ok |
| DT53 | `VISUALIZATION` | `READ_ONLY` | Table alternative available | `PASS` | ok |
| DT54 | `VISUALIZATION` | `READ_ONLY` | Backend vs UI subset separated | `PASS` | ok |
| DT55 | `VISUALIZATION` | `POLICY_REJECTION` | Unsupported sim scenario rejected | `PASS` | rejected |
| DT56 | `SAFETY` | `POLICY_REJECTION` | Real host execution denied | `PASS` | DENY |
| DT57 | `SAFETY` | `POLICY_REJECTION` | Offensive route discovery disabled | `PASS` | ok |
| DT58 | `SAFETY` | `READ_ONLY` | Scalability benchmarks executed | `PASS` | 5 |
| DT59 | `SAFETY` | `READ_ONLY` | Zero packets & zero host cmds | `PASS` | 0/0 |
| DT60 | `SAFETY` | `READ_ONLY` | Zero duplicate source datasets | `PASS` | ok |
