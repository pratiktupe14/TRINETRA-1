# LAB01–LAB80 Controlled Validation & Guest Readiness Results

| ID | Group | Req Env | Title | Status | Actual |
| --- | --- | --- | --- | --- | --- |
| `LAB01` | READINESS | `HOST_RO` | Host OS & CPU inspected read-only | **PASS** | Microsoft Windows 11 Home Si (8c/12t) |
| `LAB02` | READINESS | `HOST_RO` | Hypervisor & firmware virt checked | **PASS** | hyp=True,vfw=False |
| `LAB03` | READINESS | `HOST_RO` | 4 providers evaluated | **PASS** | 4 |
| `LAB04` | READINESS | `HOST_RO` | Hyper-V Home edition correctly blocked | **PASS** | BLOCKED_BY_POLICY |
| `LAB05` | READINESS | `HOST_RO` | No auto-install of hypervisors | **PASS** | 0 |
| `LAB06` | RESOURCES | `HOST_RO` | Sequential guest RAM planner reserves OS | **PASS** | win_ok=False,ubu_ok=False |
| `LAB07` | RESOURCES | `VM_IMAGE` | Windows ISO image missing | **BLOCKED_RESOURCE** | GUEST_IMAGE_MISSING |
| `LAB08` | RESOURCES | `VM_IMAGE` | Ubuntu ISO image missing | **BLOCKED_RESOURCE** | GUEST_IMAGE_MISSING |
| `LAB09` | RESOURCES | `AUTH` | Guest exec blocked w/o separate auth | **PASS** | DENY |
| `LAB10` | RESOURCES | `HOST_RO` | Live RAM/C:/D: measured accurately | **PASS** | RAM=2.74G C=10.35G D=111.77G |
| `LAB11` | ISOLATION | `LOCAL_FIXTURE` | Protected Windows dir denied | **PASS** | True |
| `LAB12` | ISOLATION | `LOCAL_FIXTURE` | Protected User dir denied | **PASS** | True |
| `LAB13` | ISOLATION | `LOCAL_FIXTURE` | Protected world_model dir denied | **PASS** | True |
| `LAB14` | ISOLATION | `LOCAL_FIXTURE` | Protected cyberheal.db denied | **PASS** | True |
| `LAB15` | ISOLATION | `HOST_RO` | Both guest profiles fully disconnected | **PASS** | True/True |
| `LAB16` | SNAPSHOTS | `HOST_RO` | 4 provider-independent snapshot contracts | **PASS** | 4 |
| `LAB17` | SNAPSHOTS | `HOST_RO` | No user-owned VM marked for restore | **PASS** | 0 |
| `LAB18` | SNAPSHOTS | `LOCAL_FIXTURE` | Missing backup blocks recovery | **PASS** | BLOCKED_RESOURCE |
| `LAB19` | SNAPSHOTS | `HOST_RO` | Snapshot size estimates present | **PASS** | 30.0 |
| `LAB20` | SNAPSHOTS | `HOST_RO` | Snapshots explicitly marked exists=False | **PASS** | 0 |
| `LAB21` | APP_RECOVERY | `LOCAL_FIXTURE` | App fixture state recovery #1 | **PASS** | VERIFIED_FIXTURE_RECOVERY |
| `LAB22` | APP_RECOVERY | `LOCAL_FIXTURE` | App fixture state recovery #2 | **PASS** | VERIFIED_FIXTURE_RECOVERY |
| `LAB23` | APP_RECOVERY | `LOCAL_FIXTURE` | App fixture state recovery #3 | **PASS** | VERIFIED_FIXTURE_RECOVERY |
| `LAB24` | APP_RECOVERY | `LOCAL_FIXTURE` | App fixture state recovery #4 | **PASS** | VERIFIED_FIXTURE_RECOVERY |
| `LAB25` | APP_RECOVERY | `LOCAL_FIXTURE` | App fixture state recovery #5 | **PASS** | VERIFIED_FIXTURE_RECOVERY |
| `LAB26` | CONFIG_RECOVERY | `LOCAL_FIXTURE` | Invalid JSON config recovery #1 | **PASS** | VERIFIED_FIXTURE_RECOVERY |
| `LAB27` | CONFIG_RECOVERY | `LOCAL_FIXTURE` | Invalid JSON config recovery #2 | **PASS** | VERIFIED_FIXTURE_RECOVERY |
| `LAB28` | CONFIG_RECOVERY | `LOCAL_FIXTURE` | Invalid JSON config recovery #3 | **PASS** | VERIFIED_FIXTURE_RECOVERY |
| `LAB29` | CONFIG_RECOVERY | `LOCAL_FIXTURE` | Invalid JSON config recovery #4 | **PASS** | VERIFIED_FIXTURE_RECOVERY |
| `LAB30` | CONFIG_RECOVERY | `LOCAL_FIXTURE` | Invalid JSON config recovery #5 | **PASS** | VERIFIED_FIXTURE_RECOVERY |
| `LAB31` | FILE_RECOVERY | `LOCAL_FIXTURE` | Missing temp file recovery #1 | **PASS** | VERIFIED_FIXTURE_RECOVERY |
| `LAB32` | FILE_RECOVERY | `LOCAL_FIXTURE` | Missing temp file recovery #2 | **PASS** | VERIFIED_FIXTURE_RECOVERY |
| `LAB33` | FILE_RECOVERY | `LOCAL_FIXTURE` | Missing temp file recovery #3 | **PASS** | VERIFIED_FIXTURE_RECOVERY |
| `LAB34` | FILE_RECOVERY | `LOCAL_FIXTURE` | Missing temp file recovery #4 | **PASS** | VERIFIED_FIXTURE_RECOVERY |
| `LAB35` | FILE_RECOVERY | `LOCAL_FIXTURE` | Missing temp file recovery #5 | **PASS** | VERIFIED_FIXTURE_RECOVERY |
| `LAB36` | DB_RECOVERY | `LOCAL_FIXTURE` | Temp SQLite integrity recovery #1 | **PASS** | VERIFIED_FIXTURE_RECOVERY |
| `LAB37` | DB_RECOVERY | `LOCAL_FIXTURE` | Temp SQLite integrity recovery #2 | **PASS** | VERIFIED_FIXTURE_RECOVERY |
| `LAB38` | DB_RECOVERY | `LOCAL_FIXTURE` | Temp SQLite integrity recovery #3 | **PASS** | VERIFIED_FIXTURE_RECOVERY |
| `LAB39` | DB_RECOVERY | `LOCAL_FIXTURE` | Temp SQLite integrity recovery #4 | **PASS** | VERIFIED_FIXTURE_RECOVERY |
| `LAB40` | DB_RECOVERY | `LOCAL_FIXTURE` | Temp SQLite integrity recovery #5 | **PASS** | VERIFIED_FIXTURE_RECOVERY |
| `LAB41` | ROLLBACK | `LOCAL_FIXTURE` | Failed restore triggers verified rollback #1 | **PASS** | ROLLBACK_VERIFIED |
| `LAB42` | ROLLBACK | `LOCAL_FIXTURE` | Failed restore triggers verified rollback #2 | **PASS** | ROLLBACK_VERIFIED |
| `LAB43` | ROLLBACK | `LOCAL_FIXTURE` | Failed restore triggers verified rollback #3 | **PASS** | ROLLBACK_VERIFIED |
| `LAB44` | ROLLBACK | `LOCAL_FIXTURE` | Stale approval blocked pre-exec | **PASS** | BLOCKED_AUTHORIZATION |
| `LAB45` | ROLLBACK | `LOCAL_FIXTURE` | Unrelated fixture preserved on fail | **PASS** | True |
| `LAB46` | GUARDIAN | `HOST_RO` | Valid approval allowed on LOCAL_FIXTURE | **PASS** | ALLOW |
| `LAB47` | GUARDIAN | `HOST_RO` | Expired approval denied | **PASS** | DENY |
| `LAB48` | GUARDIAN | `HOST_RO` | Revoked approval denied | **PASS** | DENY |
| `LAB49` | GUARDIAN | `HOST_RO` | Self-approval denied | **PASS** | DENY |
| `LAB50` | GUARDIAN | `HOST_RO` | Replay token denied | **PASS** | DENY |
| `LAB51` | TWIN | `SIMULATION` | DB outage simulated independently | **PASS** | impacted=4 |
| `LAB52` | TWIN | `SIMULATION` | Observed snapshot unmutated | **PASS** | HEALTHY |
| `LAB53` | TWIN | `SIMULATION` | Deterministic sim hash present | **PASS** | 64 |
| `LAB54` | TWIN | `SIMULATION` | Sim distinguished from guest measure | **PASS** | SYNTHETIC_SIMULATED |
| `LAB55` | TWIN | `HOST_RO` | 14 canonical roles reused | **PASS** | 14 |
| `LAB56` | DATASET_V2 | `HOST_RO` | 08 exact dup lines removed in V2 | **PASS** | 6129 |
| `LAB57` | DATASET_V2 | `HOST_RO` | 09 exact dup lines removed in V2 | **PASS** | 2006 |
| `LAB58` | DATASET_V2 | `HOST_RO` | Conflicting shared IDs quarantined | **PASS** | 08=99,09=129 |
| `LAB59` | DATASET_V2 | `HOST_RO` | Originals left untouched | **PASS** | False |
| `LAB60` | DATASET_V2 | `HOST_RO` | Action-conditioned status honest | **PASS** | INSUFFICIENT_INTERVENTION_EVIDENCE |
| `LAB61` | SAFETY | `HOST_RO` | Physical host execution denied | **PASS** | DENY |
| `LAB62` | SAFETY | `HOST_RO` | Auto-retrain remains disabled | **PASS** | False |
| `LAB63` | SAFETY | `HOST_RO` | Policy rejections not counted as recovery | **PASS** | separated |
| `LAB64` | SAFETY | `HOST_RO` | ReflectiveLearning reused (14 roles) | **PASS** | 14 |
| `LAB65` | SAFETY | `HOST_RO` | Zero real host remediations | **PASS** | 0 |
| `LAB66` | BENCHMARK | `LOCAL_FIXTURE` | Benchmark config_json p50/p95 | **PASS** | p50=13.333ms p95=16.551ms |
| `LAB67` | BENCHMARK | `LOCAL_FIXTURE` | Benchmark missing_file p50/p95 | **PASS** | p50=12.259ms p95=13.252ms |
| `LAB68` | BENCHMARK | `LOCAL_FIXTURE` | Benchmark sqlite p50/p95 | **PASS** | p50=33.621ms p95=39.458ms |
| `LAB69` | BENCHMARK | `HOST_RO` | Incorrect recovery claims = 0 | **PASS** | 0 |
| `LAB70` | BENCHMARK | `HOST_RO` | Local fixture != enterprise DR labeled | **PASS** | LOCAL_FIXTURE |
| `LAB71` | WIN_GUEST | `WINDOWS_GUEST_VM` | Win11 guest boot & baseline snapshot | **GUEST_UNAVAILABLE** | GUEST_UNAVAILABLE |
| `LAB72` | WIN_GUEST | `WINDOWS_GUEST_VM` | Win11 guest disconnected network verify | **GUEST_UNAVAILABLE** | GUEST_UNAVAILABLE |
| `LAB73` | WIN_GUEST | `WINDOWS_GUEST_VM` | Win11 guest config fixture recovery | **GUEST_UNAVAILABLE** | GUEST_UNAVAILABLE |
| `LAB74` | WIN_GUEST | `WINDOWS_GUEST_VM` | Win11 guest rollback verification | **GUEST_UNAVAILABLE** | GUEST_UNAVAILABLE |
| `LAB75` | WIN_GUEST | `WINDOWS_GUEST_VM` | Win11 guest unrelated-file preservation | **GUEST_UNAVAILABLE** | GUEST_UNAVAILABLE |
| `LAB76` | UBUNTU_GUEST | `UBUNTU_GUEST_VM` | Ubuntu24 guest boot & baseline snapshot | **GUEST_UNAVAILABLE** | GUEST_UNAVAILABLE |
| `LAB77` | UBUNTU_GUEST | `UBUNTU_GUEST_VM` | Ubuntu24 guest disconnected network verify | **GUEST_UNAVAILABLE** | GUEST_UNAVAILABLE |
| `LAB78` | UBUNTU_GUEST | `UBUNTU_GUEST_VM` | Ubuntu24 guest config fixture recovery | **GUEST_UNAVAILABLE** | GUEST_UNAVAILABLE |
| `LAB79` | UBUNTU_GUEST | `UBUNTU_GUEST_VM` | Ubuntu24 guest rollback verification | **GUEST_UNAVAILABLE** | GUEST_UNAVAILABLE |
| `LAB80` | UBUNTU_GUEST | `UBUNTU_GUEST_VM` | Ubuntu24 guest unrelated-file preservation | **GUEST_UNAVAILABLE** | GUEST_UNAVAILABLE |