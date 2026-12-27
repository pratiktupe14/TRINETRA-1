# TRINETRA — Live Fault Injection Report

**Test Suite:** `tests/test_phase6_6_live_monitoring.py` (`5 passed` in `tests/test_phase6_6_live_monitoring.py` alongside `35/35` streaming/auth tests).  
**Safety Property:** All tests run with bounded timeouts, isolated temp DBs (`tmp_path`), zero kernel driver modification, and zero live remediation.

---

## 1. Phase 6.6 Fault Injection Matrix

| # | Fault Scenario | Injection Mechanism | Verified Safe System Behavior | Outcome |
|---|---|---|---|---|
| 1 | Missing Npcap / capture dependency | `probe_capture_readiness()` & `ScapyLiveCaptureAdapter.start()` on non-admin Windows without `wpcap.dll` | Readiness classifies `BLOCKED_NO_NPCAP_AND_NON_ADMIN`; adapter sets `CaptureStatus.UNSUPPORTED` with clear remediation message, zero crash | **PASS** |
| 2 | Invalid interface identifier | `ScapyLiveCaptureAdapter(interface="__non_existent_iface_9999__").start()` | Raises `RuntimeError`, transitions cleanly to `CaptureStatus.ERROR` | **PASS** |
| 3 | Missing `LIVE_INTERFACE` name | `POST /api/v1/monitor/start {"mode":"LIVE_INTERFACE","interface":null}` | Returns `HTTP 400` enumerating valid interface names | **PASS** |
| 4 | Unauthenticated / missing operator token | Calls to `/live/authorize`, `/live/revoke`, `/live/export`, `/live/shadow/predictions`, `LIVE_INTERFACE /start` without token | All return `HTTP 401 Unauthorized` | **PASS** |
| 5 | Unauthorized RBAC role (`viewer`) | `X-TRINETRA-Role: viewer` on `/live/authorize` | Returns `HTTP 403 Forbidden` | **PASS** |
| 6 | Unconfirmed authorization grant | `passive_only_confirmed=false` or missing grant before `LIVE_INTERFACE` | Rejects with `CaptureAuthorizationError` / `HTTP 403 Forbidden` | **PASS** |
| 7 | Simulated interface disconnect mid-capture | `FixturePacketInjectionAdapter(..., simulate_disconnect_after=3)` | `_expiration_timer_loop()` detects adapter failure, transitions cleanly to `CaptureStatus.FAILED` & emits `ERROR_ALERT` | **PASS** |
| 8 | Bounded packet queue saturation | Push 5 packets into `LiveMonitoringService(packet_queue_capacity=2)` | Drops oldest cleanly (`packet_drops == 3`), queue size remains capped at `2` | **PASS** |
| 9 | Out-of-order / disordered packet timestamps | Inject packet with `ts=100.1` after `ts=100.5` | Clamps `flow_start_time`, preserves `flow_end_time >= flow_start_time`, increments `disordered_packets` | **PASS** |
| 10 | Duplicate packet detection | Inject identical L3/L4 + seq packet within flow | Deduplication fingerprint table tracks `duplicate_packets >= 1` safely | **PASS** |
| 11 | Timestamp-equipped live stream on non-hazard model | Supply genuine `observation_ts=1734400000.0` to `domain="live_280d"` | Hard-disables hazards (`hazard_30s..300s=None`, `UNSUPPORTED_LIVE_DOMAIN_NO_WALLCLOCK_TRAINING`) | **PASS** |
| 12 | Low startup RAM gate | `evaluate_resource_gate("startup", min_startup_ram_gb=999.0)` | Rejects session startup before capture begins | **PASS** |
| 13 | Low runtime RAM & LRU cache trim | `_simulated_resource_override={"ram_free_gb": 0.50}` then `0.15` | `_trim_cache_if_low_ram()` trims cached PyTorch models (`<=1`); `<0.40 GB` pauses cleanly (`PAUSED_RESOURCE_GUARD`) | **PASS** |
| 14 | Low disk / storage isolation | Operational `cyberheal.db` target & startup disk check | `ShadowTelemetryStore` raises `PermissionError("ISOLATION VIOLATION")`; disk gate enforces `>=2.0 GB` | **PASS** |
| 15 | WebSocket unauthorized connection & drop recovery | Connect without ticket when `TRINETRA_LOCAL_AUTH_TOKEN` set | Closes socket with code `1008`; valid ticket receives `CLIENT_CONNECTED` with `seq` & `session_id` | **PASS** |
| 16 | Emergency shutdown during monitoring | Trigger `POST /api/v1/shadow/emergency-shutdown` | Immediately locks shadow path & unloads models without breaking live/replay monitoring | **PASS** |
| 17 | Rapid repeated Start/Pause/Resume/Stop cycles | Consecutive `start -> pause -> resume -> stop` loops | Clean worker joins, zero lingering threads, ends in `CaptureStatus.STOPPED` | **PASS** |
