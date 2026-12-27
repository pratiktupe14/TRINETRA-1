# TRINETRA — Live Capture Architecture

**Primary Modules:**
- `src/shield_rca/streaming/live_capture_governance.py`
- `src/shield_rca/streaming/capture_adapter.py`
- `src/shield_rca/telemetry/flow_aggregator.py`
- `src/shield_rca/streaming/realtime_flow_aggregator.py`
- `src/shield_rca/streaming/temporal_window_engine.py`
- `src/shield_rca/streaming/live_monitoring_service.py`

---

## 1. End-to-End Passive Pipeline

```
Authorized Network Interface (or FixturePacketInjectionAdapter / PCAP Replay)
   │  [Explicit Operator Auth + LiveCaptureAuthorization + Startup Resource Gate]
   ▼
strip_to_safe_metadata()  ──► Drops application payloads; preserves L3/L4 headers & counts ONLY
   ▼
Bounded Packet Queue (maxsize=10,000, drop-oldest backpressure tracking)
   ▼
RealtimeFlowAggregator (bidir 5-tuple, idle/active timeouts, out-of-order safety, duplicate LRU)
   ▼
78-D Canonical Feature Vector -> TemporalWindowEngine (T=20, sliding stride) -> 280-D S_t
   │
   ├──► [Production Path — INVARIANT, SAFE_MODE=True]
   │      PredictiveService -> best_model.pt + state_scaler.joblib -> PredictiveTriggerGate
   │      -> Bounded WebSocket Event Bus (session_id, seq, WS_HEARTBEAT)
   │
   └──► [Authorized Live Shadow Path — DEFAULT DISABLED]
          Detached state_vector copy -> ShadowIntelligenceService (domain="live_280d",
          CPU-first lazy LRU cache max 2, memory-aware trim, wall-clock hazards DISABLED)
          -> Isolated ShadowTelemetryStore (shadow_telemetry.db)
```

---

## 2. Lifecycle & Watchdog Controls

- Explicit status states: `IDLE`, `STARTING`, `RUNNING`, `PAUSED`, `STOPPED`, `UNSUPPORTED`, `DEGRADED`, `FAILED`, and legacy `ERROR`.
- `_expiration_timer_loop()` enforces:
  1. Authorized capture duration expiration (`authorized_expires_at` auto-stop watchdog).
  2. Idle/active flow expiry flush even during silent intervals.
  3. Adapter disconnect/error detection (`FAILED` state + `ERROR_ALERT`).
  4. Periodic runtime resource checks (`DEGRADED` state transition cleanly if RAM dips `< 0.40 GB`).
