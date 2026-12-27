# TRINETRA — Real-Time API and WebSocket Reference

**Routers:** `configs/api/monitor_routes.py` (`/api/v1/monitor/*`), `configs/api/dashboard_routes.py` (`/api/v1/dashboard/*`), `configs/api/shadow_routes.py` (`/api/v1/shadow/*`)  
**Security Enforcement:** `configs/api/security.py` (`SecurityBoundaryMiddleware`, `verify_sensitive_operator_token`, `verify_role`, `issue_ws_ticket`, `consume_ws_ticket`).

---

## 1. Phase 6.6 Live Monitoring & Authorization Endpoints

| Method | Path | Auth & RBAC | Behavior |
|---|---|---|---|
| `GET` | `/api/v1/monitor/readiness` | Read-only (no secrets) | Non-destructive Windows/OS Npcap, L2/L3 socket, IPv4/IPv6, interface, and startup/runtime resource diagnostics. |
| `GET` | `/api/v1/monitor/interfaces` | Read-only | Deduplicated OS interfaces with `UP`/`DOWN`, IPv4/IPv6, speed Mbps, MTU, loopback & eligibility flags. |
| `POST` | `/api/v1/monitor/live/authorize` | **`401` Auth + `403` `operator` Role** | Issues time-bounded (`10..1800s`) `LiveCaptureAuthorization` requiring `owner_confirmed`, `passive_only_confirmed`, and `metadata_only_confirmed`. |
| `POST` | `/api/v1/monitor/live/revoke` | **`401` Auth + `403` `operator` Role** | Revokes live capture grant and stops active `LIVE_INTERFACE` monitoring. |
| `GET` | `/api/v1/monitor/live/status` | Read-only | Consolidated readiness, active grant, monitoring status/latency/directions, resource health, and latest `live_280d` summary. |
| `GET` | `/api/v1/monitor/live/export` | **`401` Auth + `403` `operator`/`auditor`** | Exports bounded (`<=500`), payload-stripped metadata-only flow stats (`fmt=json\|csv`). Zero arbitrary path inputs. |
| `GET` | `/api/v1/monitor/live/shadow/predictions` | **`401` Auth + `403` Role Check** | Queries `live_280d` research telemetry isolated in `shadow_telemetry.db`. |
| `POST` | `/api/v1/monitor/start` (`LIVE_INTERFACE`) | **`401` Auth + `403` Role + Grant** | Requires interface name (`400`), operator auth (`401`/`403`), valid grant (`403`), startup resource gate (`503`), and readiness check. |

---

## 2. Hardened WebSocket Streaming (`WS /api/v1/monitor/ws`)

- **Authentication:** Origin allowlist (`is_origin_allowed`), `X-TRINETRA-Token` / `Authorization: Bearer`, or single-use 30s CSPRNG `?ticket=` (`consume_ws_ticket`). Rejects unauthorized sockets with close code `1008` when token enforcement is enabled; enforces `MAX_WS_CLIENTS` (`1013`).
- **Delivery Guarantees:** Bounded per-client queue (`maxsize=200`, drop-oldest backpressure), monotonic `seq` number per session `session_id`, `15s` idle `WS_HEARTBEAT` keepalive, `60 msg/sec` per-client push rate limit, clean `finally` listener unregistration, and frontend `event_id` duplicate suppression (`src/App.jsx`).
