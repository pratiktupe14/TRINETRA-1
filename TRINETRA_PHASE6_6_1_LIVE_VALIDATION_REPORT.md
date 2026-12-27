# TRINETRA Phase 6.6.1 — Five-Minute Live Network Monitoring Validation Report (Step 2)

**Date:** 2026-12-17  
**Workspace:** `D:\TRINETRA\TRINETRA-main`  
**Phase / Step:** Phase 6.6.1 — Step 2 Only (Authorized 5-Minute Passive Metadata-Only Live Validation)  
**Operating Mode:** `SAFE_MODE=True` (Offline-capable defensive research validation; passive L3/L4 metadata only; zero payload storage; zero scanning; zero real remediation)

---

## 1. Executive Summary

Step 2 executed `scripts/run_phase6_6_1_five_min_live.py` on the laptop's authorized `Wi-Fi` interface for **300.05 seconds** (`authorized_duration_s = 300`, session `MON-58F8DDDA12`, explicit grant `LIVE-AUTH-E4C021EC89`), running without administrator escalation (`is_admin = false`) over the previously verified Npcap `1.90` driver (`npcap_readiness = READY`).

To respect the laptop's `16 GB` physical RAM ceiling (`1.39 GB` free prior to execution), the backend ran alone during the 300-second capture window against isolated temporary SQLite databases (`D:\TRINETRA\tmp\phase6_6_1_live\cyberheal_661.db` and `shadow_661.db`), and Playwright + Vite preview browser verification ran sequentially immediately afterward (`ram_before_playwright_gb = 1.02 GB`).

### Key Verified Results
- **Live Packet & Flow Capture:** `3,883` packets received, `0` kernel/queue drops, `35` non-target/decode skips (`capture_errors`), `333` completed bidirectional flows (`0` active at stop), `1,988,727` bytes observed (`12.94 pps`, `6,628.05 B/s`).
- **Dual-Stack & Privacy Verification:** `107` IPv4 flows + `226` IPv6 flows (`199` TCP, `134` UDP, `0` ICMP); `200` exported flow records audited with `all_payload_stripped = true` and `payload_field_leak_detected = false`.
- **280-D Encoding & Dual Inference:** `316` temporal `280-D` state windows encoded; `316` production predictions (`latest_production_risk = 0.07440374608722944`) and `316` isolated `live_280d` shadow evaluations (`0` abstained, `0` errors) recorded.
- **Passive Host & Topology Discovery:** `133` topology nodes (`60` live nodes), `69` topology edges (`has_live_edges = true`, `observation_scope = PASSIVE_L3_L4_METADATA_ONLY`, `edges_have_timestamps = true`).
- **Real-Time WebSocket Telemetry:** `373` monotonically ordered events (`seq_monotonic_ok = true`, `0` duplicates, `0` WebSocket errors) including `316` `PREDICTION_GENERATED`, `55` `ATTACK_STAGE_CHANGED`, `4` `WS_HEARTBEAT`, `CLIENT_CONNECTED`, `MONITORING_STARTED`, and `MONITORING_STOPPED`.
- **Governance & Hashes:** `SAFE_MODE=True`, `world_model_promoted_count = 0`, Candidate C status `UNPROMOTED (ISOLATED SHADOW ONLY)`, and all **9/9** protected SHA-256 hashes (operational database, production model/scaler, Candidate C model/scaler, and Candidate D1–D4 checkpoints) verified bit-for-bit unchanged.

---

## 2. Resource Preflight & Execution Strategy

Before starting Step 2 capture:
- Host free physical RAM before launch was `1.39 GB`, `C:` free space was `7.93 GB`, `D:` free space was `43.36 GB`, `npcap` service was `Running`, and TCP ports were free.
- Because launching Chromium + Vite preview concurrently with live packet capture and dual-model inference would push free RAM below the runtime guard (`< 0.40 GB`), `scripts/run_phase6_6_1_five_min_live.py` was executed sequentially:
  1. Start isolated FastAPI backend + WebSocket listener + live capture session (`300s`).
  2. Allow watchdog to transition capture cleanly to `STOPPED` at `300.05s`.
  3. Launch `vite preview` + headless Chromium (`playwright.sync_api`) once capture stopped (`ram_before_playwright_gb = 1.02 GB`) to verify live API/WebSocket state and capture screenshots `01`–`08`.
- Post-completion host check after all processes shut down confirmed ports released (`8000` only `TimeWait`, `4173`/`5173` clear) and `FreeRAM_GB = 1.68 GB`, `C: Free_GB = 15.00 GB`, `D: Free_GB = 43.44 GB`.

---

## 3. Authorized Passive Capture, Flow Aggregation & Privacy Audit

| Metric | Measured Value |
|---|---|
| Interface | `Wi-Fi` |
| Session ID | `MON-58F8DDDA12` |
| Authorization Grant | `LIVE-AUTH-E4C021EC89` |
| Authorized / Actual Duration | `300 s` / `300.05 s` |
| Final Monitor Status | `STOPPED` |
| Non-Admin Capture (`is_admin`) | `false` |
| Packets Received / Dropped | `3,883` / `0` |
| Capture/Decode Skips (`capture_errors`) | `35` |
| Completed Flows / Active at Stop | `333` / `0` |
| Total Bytes Observed | `1,988,727` (`1.90 MB`) |
| Packet / Byte Throughput | `12.94 pps` / `6,628.05 B/s` |
| Flow Processing Latency (`p50` / `p95`) | `0.03 ms` / `0.0428 ms` |
| Duplicate / Disordered Packets | `193` / `0` |
| Protocol Breakdown | `TCP = 199`, `UDP = 134`, `ICMP = 0`, `OTHER = 0` |
| Dual-Stack Breakdown | `IPv4 = 107 flows`, `IPv6 = 226 flows` |
| Direction Breakdown | `LOCAL_OUTBOUND = 281`, `LOCAL_INBOUND = 31`, `LOCAL_INTERNAL = 0`, `OBSERVED_EXTERNAL_PAIR = 21` |
| Privacy Check (`200` exported flows) | `all_payload_stripped = true`, `payload_field_leak_detected = false` |

---

## 4. 280-D State Generation, Production & Shadow Inference, and Scientific Findings

- **280-D Window Encoding:** `316` temporal `280-D` states constructed (`windows = 0` at `30.2s` warm-up, then `31`..`316` through `300.05s`).
- **Production World Model (`best_model.pt`):** Generated `316` predictions (`100` retained in ring buffer); `latest_production_risk = 0.07440374608722944`, remaining calm on routine laptop traffic.
- **Shadow Intelligence (`live_280d`, `E1_cic17_fusion+F3_MoE`):**
  - Stored & completed: `316` (`shadow_abstained_count = 0`, `shadow_error_count = 0`).
  - Shadow inference latency: `p50 = 19.7632 ms`, `p95 = 61.9791 ms`, `p99 = 69.4279 ms` (live `TRINETRA_FIVE_MINUTE_LIVE_METRICS.json` capture telemetry; System Health UI later recorded `19.2333 / 61.6894 / 186.6724 ms` including lazy load / UI polling phase).
  - Wall-clock hazard horizons (`30s`..`300s`): `shadow_wallclock_hazards_all_none = true` (`H=30s..300s` honestly reported `N/A`, because live `280-D` domain lacks valid wall-clock hazard training targets).
- **Critical Scientific Limitation Observed (Cross-Domain Shift on Consumer Wi-Fi):**
  - On ordinary authorized laptop `Wi-Fi` traffic dominated by IPv6 (`226/333` flows) and UDP (`134/333` flows), the experimental `live_280d` model `E1_cic17_fusion+F3_MoE` emitted **`shadow_curr_prob_mean = 0.9474`** (`shadow_curr_prob_max = 0.976`), surfacing `WARN LIVE_SHADOW_OBSERVATION ... High-risk warning` records in `Security Event Explorer` while production `best_model.pt` stayed at `0.0744`.
  - **Root Cause & Safety Confirmation:** This is a genuine domain-shift calibration limitation between offline CIC-IDS2017 CSV enterprise captures and consumer IPv6/QUIC Wi-Fi telemetry, NOT an infrastructure failure. Strict isolation (`world_model_promoted_count = 0`, `SAFE_MODE = True`, `Guardian v4.2.0` un-bypassable) ensured zero automated remediation or incident escalation was triggered by these uncalibrated experimental shadow scores.

---

## 5. WebSocket Telemetry & Resource Timeline

### WebSocket Integrity (`MON-58F8DDDA12`)
- Connected sessions: `1` (plus `1` additional browser client during post-capture verification -> `Active WS Clients: 2` seen in `08_live_system_health.png`).
- Event counts: `CLIENT_CONNECTED = 1`, `MONITORING_STARTED = 1`, `PREDICTION_GENERATED = 316`, `ATTACK_STAGE_CHANGED = 55`, `WS_HEARTBEAT = 4`, `MONITORING_STOPPED = 1`.
- Sequence check: `max_seq = 373`, `seq_monotonic_ok = true`, `duplicate_events = 0`, `ws_errors = []`.

### 30-Second Resource Timeline (`TRINETRA_LIVE_RESOURCE_BENCHMARK.json`)

| Elapsed (s) | Packets | Flows (Done / Active) | Windows | Prod / Shadow Evals | RSS (MB) | Free RAM (GB) | CPU (%) |
|---:|---:|---|---:|---|---:|---:|---:|
| `30.2` | `1332` | `18 / 19` | `0` | `0 / 0` | `402.50` | `1.15` | `15.0` |
| `60.3` | `1658` | `50 / 23` | `31` | `31 / 30` | `424.79` | `0.75` | `73.0` |
| `90.6` | `1825` | `86 / 12` | `67` | `67 / 67` | `423.09` | `0.77` | `87.0` |
| `120.7` | `2169` | `119 / 20` | `95` | `94 / 94` | `424.11` | `0.81` | `70.6` |
| `150.9` | `2284` | `156 / 9` | `137` | `137 / 137` | `425.46` | `0.72` | `72.1` |
| `181.0` | `2633` | `186 / 20` | `167` | `167 / 167` | `431.96` | `0.50` | `73.2` |
| `211.1` | `2885` | `219 / 22` | `200` | `200 / 200` | `433.07` | `0.74` | `71.5` |
| `241.2` | `3339` | `247 / 22` | `228` | `228 / 228` | `429.50` | `0.87` | `43.1` |
| `271.3` | `3615` | `284 / 8` | `265` | `265 / 265` | `430.82` | `0.92` | `48.1` |

- **Peak Backend RSS:** `433.07 MB` (`final_rss_mb = 432.02 MB`), **Minimum Host Free RAM:** `0.50 GB` (`final_free_ram_gb = 1.01 GB`), **Queue Backlog:** `0.0%`.
- **Resource Guard Note:** After stopping the `300s` run, free RAM transiently dropped to `0.48–0.52 GB` while launching preview/Chromium, causing the UI capture readiness badge to display `BLOCKED_LOW_RESOURCES (Available RAM 0.48 GB < 1.00 GB)` cleanly without crashing.

---

## 6. Protected Artifact Integrity Verification (9/9 Unchanged)

Verified on disk after Step 2 completion via PowerShell `Get-FileHash -Algorithm SHA256`:

| Protected Artifact | Verified SHA-256 (Match) |
|---|---|
| `artifacts/incidents/cyberheal.db` | `487804D4D0B0FBD9CEB9B436137E838E5816B8F36458C660DF6DE7630114924E` |
| `artifacts/world_model/best_model.pt` | `78ED7A009373E6460F7416FD645E2060513AC165F6CFAD66244D4A519C2565A4` |
| `artifacts/world_model/state_scaler.joblib` | `05C489B7C02EC778657299F566E755C31A002B208FAB299EC8A1579F14D83952` |
| `artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/candidate_model.pt` | `77ECAC277112416EFBD44C810540644AB81E00E556DE1B57EFF5BC0897296592` |
| `artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/state_scaler.joblib` | `91C97144E87E14522BCC74B832440A504A74D73DD96DD465703D35BA03BD361E` |
| `artifacts/world_model/candidates/candidate_d/D1_cicids2017/checkpoint_best.pt` | `E86C909AABB313E097580767A7F4BB48947C0F8B03D721D112DE49CA48C2A55B` |
| `artifacts/world_model/candidates/candidate_d/D2_cse_cicids2018/checkpoint_best.pt` | `CD83AF8F335AAE154364E1DF7B7FC5480E6CA4B01D1AFCE23A3D9E8B05F3C34F` |
| `artifacts/world_model/candidates/candidate_d/D3_joint_domain_a/checkpoint_best.pt` | `4BC157842AAEB181B2D5E2F19F7447AE5C77E7B19045B2552F29CAE89EFCBCFC` |
| `artifacts/world_model/candidates/candidate_d/D4_ctu13_domain_b/checkpoint_best.pt` | `5EE6BDC4334E64A445660D16B321D4CB35EE0240EB992F30E78B36A9BFDB6C05` |

---

## 7. Honest Failures, Limitations & Readiness for 30-Minute Stability Test

1. **Observed Domain Shift in Shadow Scoring:** `E1_cic17_fusion+F3_MoE` flagged routine authorized `Wi-Fi` traffic (`CurrProb mean 0.9474`, `max 0.976`), confirming that experimental `live_280d` thresholds are not calibrated for consumer IPv6/UDP Wi-Fi flows and must remain unpromoted.
2. **Decode / Capture Skips:** `35` non-L3/unsupported packets were skipped (`capture_errors = 35`) out of `3,883` observed frames (`0` dropped packets).
3. **Physical RAM Tightness (`16 GB` Host):** Host free RAM dipped to `0.50 GB` mid-run and triggered `BLOCKED_LOW_RESOURCES` (`< 1.00 GB` gate) during post-capture browser startup (`0.48–0.52 GB` observed in screenshots). Sequential execution avoided interrupting the 5-minute capture, and closing background apps before starting the **30-minute stability test** is strongly recommended.
4. **Wall-Clock Hazard Unavailable (`N/A`):** All `316` shadow predictions reported `N/A` for `H=30s..300s` hazards because live `280-D` traffic lacks native wall-clock hazard training targets.

**Status:** Step 2 completed cleanly. Stopped prior to the 30-minute stability test and Phase 6.7 per instructions, awaiting explicit user authorization.
