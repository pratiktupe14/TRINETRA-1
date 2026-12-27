# TRINETRA — Capture Authorization and Privacy Report

**Implementation:** `src/shield_rca/streaming/live_capture_governance.py` (`LiveCaptureAuthorization`, `LiveAuthorizationGate`, `strip_to_safe_metadata`) and `configs/api/monitor_routes.py`.

---

## 1. Mandatory Live Authorization Gate

`LIVE_INTERFACE` monitoring is **default-disabled** and unconditionally blocked until ALL of the following are satisfied:
1. **Authenticated Operator Token & Role:** `verify_sensitive_operator_token()` (`HTTP 401`) and `verify_role(..., ("operator",))` (`HTTP 403` for `viewer`/`readonly` callers).
2. **Explicit Written Consent Fields (`LiveAuthorizeRequest`):**
   - `owner_confirmed: true` — confirms user-owned or explicitly authorized network.
   - `passive_only_confirmed: true` — confirms passive observation only (zero active scanning, attack injection, or packet transmission).
   - `metadata_only_confirmed: true` — confirms strict metadata-only telemetry.
3. **Scoped Parameters:**
   - `authorized_scope` in `{"LOCAL_HOST_PASSIVE", "AUTHORIZED_LAB_SEGMENT", "ISOLATED_LOOPBACK_TEST"}`.
   - `interface` matches the bound grant (`HTTP 403` if mismatched).
   - `max_duration_seconds` bounded `10..1800`s with automatic server-side watchdog termination when expired.
   - `max_retention_rows` bounded `50..5000` rows.

---

## 2. Metadata-Only Privacy Enforcement

- `ScapyLiveCaptureAdapter` uses `store=False` (never buffers raw Scapy `Packet` objects in RAM).
- `strip_to_safe_metadata()` constructs `RawPacketRecord` strictly from L3/L4 header metadata (`timestamp`, `src_ip`, `dst_ip`, `src_port`, `dst_port`, `protocol`, `ip_length`, `payload_length` integer count, `tcp_flags`, `ip_version`, `ttl`, `tcp_seq`, `tcp_ack`, `tcp_window`).
- **Zero application payloads, HTTP bodies, credentials, cookies, tokens, or TLS plaintext** are extracted, stored in `_recent_flows`, persisted to SQLite, broadcast via WebSocket, or exported via `/api/v1/monitor/live/export`. Every completed flow explicitly records `payload_stripped: true`.
- `LiveAuthorizationGate.revoke()` revokes active grants and immediately stops any active `LIVE_INTERFACE` session.
