# TRINETRA — Live Feature Compatibility Report

**Reference Code:** `src/shield_rca/telemetry/feature_schema.py`, `src/shield_rca/network_state/state_encoder.py`, `src/shield_rca/world_model/shadow_intelligence_service.py` (`_route_models_for_domain`, `compare_replay_vs_live_state_vectors`).  
**Measured Evidence:** `TRINETRA_LIVE_MONITORING_EVALUATION.json`.

---

## 1. Replay vs Live 280-D Encoding Parity (Stage A & D Verification)

Identical decoded packet sequences (`synthetic_trace.pcap`, `18` packets -> `4` bidirectional flows -> `5` `NetworkState` windows) were routed through `PcapReplayCaptureAdapter` and authorized `FixturePacketInjectionAdapter` (`LIVE_INTERFACE`):

| Canonical Group | Dimension | Mean Abs Diff (`Replay vs Live`) | Max Abs Diff |
|---|---:|---:|---:|
| `GROUP_CONTINUOUS` (5 stats × 30) | 150 | `0.000000` | `0.000000` |
| `GROUP_TCP_FLAGS` (4 stats × 12) | 48 | `0.000000` | `0.000000` |
| `GROUP_SHAPE` (2 stats × 33) | 66 | `0.000000` | `0.000000` |
| `GROUP_ENDPOINT_DERIVED` | 6 | `0.000000` | `0.000000` |
| `GROUP_MACRO_INDICATORS` | 10 | `0.000000` | `0.000000` |
| **Total `S_t` (`R^280`)** | **280** | **`0.000000`** (Cosine Sim `1.000000`) | **`0.000000`** |

All generated canonical `78-D` flow vectors and `280-D` state vectors passed finiteness (`np.all(np.isfinite(...))`), physical-unit ordering (`microseconds` duration, `bytes/s`, `pkts/s`), out-of-order timestamp protection, and session isolation.

---

## 2. Live Model Domain & Temporal Cadence Constraints

| Domain Key | Input Representation | Temporal Cadence | Compatible Models | Wall-Clock Pre-Onset Hazard Status |
|---|---|---|---|---|
| `live_280d` | `280-D` continuous flow window (`T=20`, stride) | Event-window progression | `E1_cic17_fusion` + `D1_cicids2017` (experimental only) | **`UNSUPPORTED_LIVE_DOMAIN_NO_WALLCLOCK_TRAINING` (`None` / UI `N/A`)** |
| `cse18` | `280-D` (`v2_280d_symlog`) | Fixed `30s` time bins | `E2`, `D2`, `E3_cse18`, `F3_MoE` | Blocked on live continuous packet streams (`cadence mismatch`) |
| `ctu13` | `65-D` Native NetFlow (`ctu13_native_65d`) | `300s` NetFlow bins | `E3_wbce_ctu13`, `D4_ctu13_domain_b` | Strictly isolated from `280-D` packet capture (`EVALUATION_REJECTED` on 280-D) |

**Scientific Non-Fabrication Guarantee:** Even when live packets include authentic OS wall-clock POSIX timestamps, `ShadowIntelligenceService` keeps `hazard_30s..300s = None` and `future_attack_prob = None` on `live_280d`, preventing misinterpretation of index-trained models as wall-clock attack forecasters.
