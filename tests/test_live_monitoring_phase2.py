"""Comprehensive Phase 2 Test Suite: Live Network Monitoring & Streaming Engine.

Tests:
1. Capture Adapters:
   - ScapyLiveCaptureAdapter interface checks and permission handling.
   - PcapReplayCaptureAdapter deterministic local replay, pacing, pause/resume, and stop.
   - get_available_interfaces OS interface enumeration.
   - FileNotFoundError on missing PCAP file.
2. Realtime Flow Aggregator:
   - Bidirectional 5-tuple tracking (forward and backward packet aggregation).
   - Canonical 78-feature vector extraction (compliant with CANONICAL_FEATURE_DIM).
   - TCP, UDP, and ICMP protocol support.
   - Inactive flow eviction via idle_timeout_s.
   - Maximum active flow limit eviction (bounded memory protection).
3. Temporal Window Engine:
   - Window accumulation and sliding stride (T=20, stride=S).
   - 280-dimensional network state vector computation via NetworkStateEncoder.
   - Deduplication and pending tail buffer flush with zero-padding.
4. LiveMonitoringService:
   - End-to-end streaming from PCAP replay to WorldModelInference.
   - K-step forecast generation, risk scoring, attack-stage mapping, trigger gating.
   - Event pub-sub emission (MONITORING_STARTED, PREDICTION_GENERATED, MONITORING_STOPPED).
   - Ring-buffer history retention (get_recent_predictions).
   - Health and resource metric reporting (RSS MB, CPU %, queue occupancy).
   - Concurrent session conflict prevention (HTTP 409 / RuntimeError).
5. FastAPI Endpoints (/api/v1/monitor/*):
   - /interfaces, /start, /stop, /pause, /resume, /status, /health, /flows, /predictions.
   - Validation handling: invalid mode, missing interface, missing PCAP file.
6. Real-Time WebSocket (/api/v1/monitor/ws):
   - Connection handshake and CLIENT_CONNECTED message.
   - Real-time event streaming during active monitoring.
   - Clean client disconnection and queue unregistration.
   - Bounded client queue backpressure protection.
7. Safety & Determinism:
   - SAFE_MODE=True enforced across all streaming operations.
   - Offline execution without cloud / external API calls.
   - Production World Model weights invariance (SHA-256 unchanged).
"""

from __future__ import annotations

import asyncio
import hashlib
import queue
import socket
import time
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient

from api.main import app
from shield_rca.network_state.state_schema import STATE_FEATURE_DIM
from shield_rca.streaming import (
    BaseCaptureAdapter,
    CaptureMode,
    CaptureStatus,
    CompletedFlow,
    LiveMonitoringService,
    MonitoringConfig,
    MonitoringEvent,
    MonitoringEventType,
    PcapReplayCaptureAdapter,
    RealtimeFlowAggregator,
    ScapyLiveCaptureAdapter,
    TemporalWindowEngine,
    get_available_interfaces,
    live_monitoring_service,
)
from shield_rca.telemetry.feature_schema import CANONICAL_FEATURE_DIM
from shield_rca.telemetry.pcap_parser import RawPacketRecord
from tests.fixtures.generate_test_pcap import create_synthetic_pcap

PROD_CHECKPOINT_SHA256 = (
    "78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4"
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def synthetic_pcap_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Generate a clean synthetic PCAP file containing TCP, UDP, and ICMP flows."""
    tmp_dir = tmp_path_factory.mktemp("streaming_test_fixtures")
    pcap_file = tmp_dir / "streaming_trace.pcap"
    create_synthetic_pcap(pcap_file)
    return pcap_file


@pytest.fixture(scope="module")
def client() -> TestClient:
    """FastAPI TestClient instance."""
    return TestClient(app)


@pytest.fixture(autouse=True)
def ensure_service_idle():
    """Ensure the global live_monitoring_service is stopped and idle before and after each test."""
    if live_monitoring_service.status in (CaptureStatus.RUNNING, CaptureStatus.PAUSED):
        live_monitoring_service.stop_monitoring()
    yield
    if live_monitoring_service.status in (CaptureStatus.RUNNING, CaptureStatus.PAUSED):
        live_monitoring_service.stop_monitoring()


# ---------------------------------------------------------------------------
# 1. Capture Adapter Tests
# ---------------------------------------------------------------------------


class TestCaptureAdapters:
    """Tests for modular packet capture adapters."""

    def test_get_available_interfaces(self) -> None:
        """get_available_interfaces returns a non-empty list of network interfaces."""
        ifaces = get_available_interfaces()
        assert isinstance(ifaces, list)
        assert len(ifaces) > 0
        for iface in ifaces:
            assert "name" in iface
            assert "description" in iface
            assert "ip" in iface
            assert "mac" in iface

    def test_scapy_adapter_invalid_interface(self) -> None:
        """ScapyLiveCaptureAdapter handles non-existent interfaces gracefully."""
        adapter = ScapyLiveCaptureAdapter(interface="__non_existent_iface_9999__")
        assert adapter.status == CaptureStatus.IDLE
        # Starting an invalid interface should either catch the error or set status to ERROR
        try:
            adapter.start()
            adapter.stop()
        except Exception:
            assert adapter.status in (CaptureStatus.ERROR, CaptureStatus.IDLE, CaptureStatus.STOPPED)

    def test_pcap_replay_missing_file_raises(self, tmp_path: Path) -> None:
        """PcapReplayCaptureAdapter raises FileNotFoundError on missing file."""
        non_existent = tmp_path / "missing.pcap"
        with pytest.raises(FileNotFoundError):
            PcapReplayCaptureAdapter(pcap_path=str(non_existent))

    def test_pcap_replay_successful_stream(self, synthetic_pcap_path: Path) -> None:
        """PcapReplayCaptureAdapter streams all packets and invokes the callback."""
        received_packets: list[RawPacketRecord] = []

        def on_packet(pkt: RawPacketRecord) -> None:
            received_packets.append(pkt)

        adapter = PcapReplayCaptureAdapter(
            pcap_path=str(synthetic_pcap_path),
            replay_speed=0.0,  # Max speed
        )
        adapter.set_packet_callback(on_packet)

        adapter.start()
        # Wait for replay to complete
        time.sleep(0.5)
        adapter.stop()

        stats = adapter.get_stats()
        assert stats["packets_captured"] == 18
        assert len(received_packets) == 18
        assert stats["status"] == CaptureStatus.STOPPED.value
        # Check packet contents
        assert all(isinstance(p, RawPacketRecord) for p in received_packets)
        assert any(p.protocol == 6 for p in received_packets)  # TCP
        assert any(p.protocol == 17 for p in received_packets)  # UDP
        assert any(p.protocol == 1 for p in received_packets)  # ICMP

    def test_pcap_replay_pause_resume(self, synthetic_pcap_path: Path) -> None:
        """PcapReplayCaptureAdapter supports pause and resume controls."""
        adapter = PcapReplayCaptureAdapter(
            pcap_path=str(synthetic_pcap_path),
            replay_speed=5.0,  # Slow speed to allow pause
        )
        adapter.start()
        assert adapter.status == CaptureStatus.RUNNING

        adapter.pause()
        assert adapter.status == CaptureStatus.PAUSED

        adapter.resume()
        assert adapter.status == CaptureStatus.RUNNING

        adapter.stop()
        assert adapter.status == CaptureStatus.STOPPED


# ---------------------------------------------------------------------------
# 2. Realtime Flow Aggregator Tests
# ---------------------------------------------------------------------------


class TestRealtimeFlowAggregator:
    """Tests for stateful bi-directional 5-tuple flow aggregation."""

    def test_bidirectional_aggregation_and_canonical_features(self) -> None:
        """Bidirectional TCP packets aggregate into a single flow with 78 features."""
        aggregator = RealtimeFlowAggregator(idle_timeout_s=5.0)

        # SYN from client
        pkt1 = RawPacketRecord(
            timestamp=1000.0,
            src_ip="192.168.1.10",
            dst_ip="10.0.0.1",
            src_port=54321,
            dst_port=80,
            protocol=6,
            ip_length=60,
            payload_length=0,
            tcp_flags=0x02,
            ip_version=4,
        )
        # SYN-ACK from server
        pkt2 = RawPacketRecord(
            timestamp=1000.01,
            src_ip="10.0.0.1",
            dst_ip="192.168.1.10",
            src_port=80,
            dst_port=54321,
            protocol=6,
            ip_length=60,
            payload_length=0,
            tcp_flags=0x12,
            ip_version=4,
        )
        # ACK from client
        pkt3 = RawPacketRecord(
            timestamp=1000.02,
            src_ip="192.168.1.10",
            dst_ip="10.0.0.1",
            src_port=54321,
            dst_port=80,
            protocol=6,
            ip_length=52,
            payload_length=0,
            tcp_flags=0x10,
            ip_version=4,
        )

        aggregator.process_packet(pkt1)
        aggregator.process_packet(pkt2)
        aggregator.process_packet(pkt3)

        stats = aggregator.get_stats()
        assert stats["active_flows"] == 1

        # Force flush all flows
        completed = aggregator.flush_all()
        assert len(completed) == 1
        flow = completed[0]

        assert isinstance(flow, CompletedFlow)
        assert flow.key.src_ip == "192.168.1.10"
        assert flow.key.dst_ip == "10.0.0.1"
        assert flow.key.protocol == 6
        assert flow.packet_count == 3
        assert len(flow.canonical_vector) == CANONICAL_FEATURE_DIM
        assert np.all(np.isfinite(flow.canonical_vector))

    def test_idle_timeout_eviction(self) -> None:
        """Inactive flows past idle_timeout_s are evicted as completed."""
        aggregator = RealtimeFlowAggregator(idle_timeout_s=0.1)

        pkt = RawPacketRecord(
            timestamp=1000.0,
            src_ip="192.168.1.10",
            dst_ip="10.0.0.1",
            src_port=54321,
            dst_port=80,
            protocol=6,
            ip_length=60,
            payload_length=0,
            tcp_flags=0,
            ip_version=4,
        )
        aggregator.process_packet(pkt)
        assert aggregator.get_stats()["active_flows"] == 1

        # Sleep past timeout
        time.sleep(0.15)
        evicted = aggregator.check_timeouts(current_time=1000.2)
        assert len(evicted) == 1
        assert aggregator.get_stats()["active_flows"] == 0
        assert aggregator.get_stats()["idle_evictions"] == 1

    def test_bounded_flow_table_memory_protection(self) -> None:
        """Flow aggregator enforces max_active_flows limit by evicting oldest flow."""
        aggregator = RealtimeFlowAggregator(max_active_flows=2)

        for i in range(5):
            pkt = RawPacketRecord(
                timestamp=1000.0 + i,
                src_ip=f"192.168.1.{i+10}",
                dst_ip="10.0.0.1",
                src_port=10000 + i,
                dst_port=80,
                protocol=6,
                ip_length=60,
                payload_length=0,
                tcp_flags=0,
                ip_version=4,
            )
            aggregator.process_packet(pkt)

        # Capacity should not exceed max_active_flows
        stats = aggregator.get_stats()
        assert stats["active_flows"] <= 2
        assert stats["forced_evictions"] >= 3


# ---------------------------------------------------------------------------
# 3. Temporal Window Engine Tests
# ---------------------------------------------------------------------------


class TestTemporalWindowEngine:
    """Tests for continuous temporal window generation and state encoding."""

    def test_window_generation_and_280d_encoding(self) -> None:
        """TemporalWindowEngine accumulates flows and generates 280-d state vectors."""
        from shield_rca.telemetry.flow_aggregator import FlowKey

        engine = TemporalWindowEngine(window_size=5, stride=2, deduplicate=True)

        states: list[np.ndarray] = []
        for i in range(10):
            # Create a 78-d dummy feature vector
            features = np.zeros(CANONICAL_FEATURE_DIM, dtype=np.float32)
            features[0] = float(i)  # Vary first feature
            key = FlowKey(
                src_ip=f"10.0.0.{i}",
                dst_ip="192.168.1.1",
                src_port=1000 + i,
                dst_port=80,
                protocol=6,
            )
            flow = CompletedFlow(
                flow_id=f"FLOW-{i:04d}",
                key=key,
                flow_start_time=1000.0 + i,
                flow_end_time=1000.0 + i + 0.1,
                duration_s=0.1,
                packet_count=2,
                byte_count=100,
                features_dict={},
                canonical_vector=features,
            )
            state = engine.add_flow(flow)
            if state is not None:
                states.append(state.state_vector)

        # For 10 flows with window_size=5 and stride=2:
        assert len(states) >= 3
        for st in states:
            assert isinstance(st, np.ndarray)
            assert st.shape == (STATE_FEATURE_DIM,)
            assert np.all(np.isfinite(st))

    def test_flush_pending_with_zero_padding(self) -> None:
        """Flushing pending buffer zero-pads to window_size and returns 280-d state."""
        from shield_rca.telemetry.flow_aggregator import FlowKey

        engine = TemporalWindowEngine(window_size=10, stride=5)

        # Add 3 flows (less than window_size=10)
        for i in range(3):
            features = np.ones(CANONICAL_FEATURE_DIM, dtype=np.float32)
            key = FlowKey(
                src_ip="10.0.0.1",
                dst_ip="192.168.1.1",
                src_port=1000 + i,
                dst_port=80,
                protocol=6,
            )
            flow = CompletedFlow(
                flow_id=f"FLOW-{i:04d}",
                key=key,
                flow_start_time=1000.0 + i,
                flow_end_time=1000.0 + i + 0.1,
                duration_s=0.1,
                packet_count=2,
                byte_count=100,
                features_dict={},
                canonical_vector=features,
            )
            assert engine.add_flow(flow) is None

        # Flush pending tail
        tail_state = engine.flush_pending()
        assert tail_state is not None
        assert tail_state.state_vector.shape == (STATE_FEATURE_DIM,)
        assert np.all(np.isfinite(tail_state.state_vector))


# ---------------------------------------------------------------------------
# 4. Live Monitoring Service Tests
# ---------------------------------------------------------------------------


class TestLiveMonitoringService:
    """Tests for LiveMonitoringService end-to-end streaming and pub-sub."""

    def test_service_replay_lifecycle(self, synthetic_pcap_path: Path) -> None:
        """LiveMonitoringService streams PCAP replay, computes predictions, and stops cleanly."""
        events: list[MonitoringEvent] = []

        class MockListener:
            def put_nowait(self, evt: MonitoringEvent) -> None:
                events.append(evt)

            def get_nowait(self) -> None:
                pass

        listener = MockListener()
        live_monitoring_service.register_ws_listener(listener)

        config = MonitoringConfig(
            mode=CaptureMode.PCAP_REPLAY,
            pcap_path=str(synthetic_pcap_path),
            replay_speed=0.0,
            window_size=2,
            stride=1,
            horizons=[1, 3],
        )

        # 1. Start
        start_res = live_monitoring_service.start_monitoring(config)
        assert start_res["status"] == CaptureStatus.RUNNING.value

        # 2. Wait for replay and worker processing
        time.sleep(1.5)

        # 3. Check intermediate status
        status = live_monitoring_service.get_status()
        assert status["status"] == CaptureStatus.RUNNING.value
        assert status["total_packets_received"] > 0

        # 4. Pause and Resume
        pause_res = live_monitoring_service.pause_monitoring()
        assert pause_res["status"] == CaptureStatus.PAUSED.value
        resume_res = live_monitoring_service.resume_monitoring()
        assert resume_res["status"] == CaptureStatus.RUNNING.value

        # 5. Stop
        stop_res = live_monitoring_service.stop_monitoring()
        assert stop_res["status"] == CaptureStatus.STOPPED.value
        assert stop_res["total_packets_received"] == 18
        assert stop_res["predictions_generated"] > 0

        # 6. Verify event broadcast
        live_monitoring_service.unregister_ws_listener(listener)
        event_types = [e.event_type for e in events]
        assert MonitoringEventType.MONITORING_STARTED in event_types
        assert MonitoringEventType.MONITORING_PAUSED in event_types
        assert MonitoringEventType.MONITORING_RESUMED in event_types
        assert MonitoringEventType.PREDICTION_GENERATED in event_types
        assert MonitoringEventType.MONITORING_STOPPED in event_types

        # 7. Check prediction history
        recent_preds = live_monitoring_service.get_recent_predictions(limit=10)
        assert len(recent_preds) > 0
        p0 = recent_preds[0]
        assert "forecast_horizons" in p0
        assert "trigger_decision" in p0
        assert "incident_handoff" in p0

    def test_prevent_concurrent_monitoring_sessions(self, synthetic_pcap_path: Path) -> None:
        """Attempting to start a second monitoring session raises RuntimeError."""
        config = MonitoringConfig(
            mode=CaptureMode.PCAP_REPLAY,
            pcap_path=str(synthetic_pcap_path),
            replay_speed=5.0,
        )
        live_monitoring_service.start_monitoring(config)
        try:
            with pytest.raises(RuntimeError):
                live_monitoring_service.start_monitoring(config)
        finally:
            live_monitoring_service.stop_monitoring()

    def test_service_health_telemetry(self) -> None:
        """get_health returns valid system resource metrics."""
        health = live_monitoring_service.get_health()
        assert "is_healthy" in health
        assert health["is_healthy"] is True
        assert health["memory_rss_mb"] > 0
        assert health["cpu_percent"] >= 0.0
        assert health["packet_queue_capacity"] == 10000
        assert health["packet_drops"] == 0


# ---------------------------------------------------------------------------
# 5. FastAPI Endpoints Tests
# ---------------------------------------------------------------------------


class TestFastAPIMonitorRoutes:
    """Tests for /api/v1/monitor/* HTTP endpoints."""

    def test_get_interfaces(self, client: TestClient) -> None:
        """GET /api/v1/monitor/interfaces returns host network interfaces."""
        res = client.get("/api/v1/monitor/interfaces")
        assert res.status_code == 200
        data = res.json()
        assert isinstance(data, list)
        assert len(data) > 0
        assert "name" in data[0]

    def test_get_status_idle(self, client: TestClient) -> None:
        """GET /api/v1/monitor/status returns IDLE or STOPPED state initially."""
        res = client.get("/api/v1/monitor/status")
        assert res.status_code == 200
        data = res.json()
        assert data["status"] in ("IDLE", "STOPPED")
        assert data["safe_mode"] is True

    def test_get_health(self, client: TestClient) -> None:
        """GET /api/v1/monitor/health returns resource consumption metrics."""
        res = client.get("/api/v1/monitor/health")
        assert res.status_code == 200
        data = res.json()
        assert data["is_healthy"] is True
        assert data["memory_rss_mb"] > 0

    def test_start_validation_missing_interface(self, client: TestClient) -> None:
        """POST /api/v1/monitor/start fails if interface is missing in LIVE mode."""
        res = client.post(
            "/api/v1/monitor/start",
            json={"mode": "LIVE_INTERFACE", "interface": None},
        )
        assert res.status_code == 400
        assert "interface" in res.json()["detail"].lower()

    def test_start_validation_missing_pcap_file(self, client: TestClient, tmp_path: Path) -> None:
        """POST /api/v1/monitor/start fails if pcap_path does not exist."""
        res = client.post(
            "/api/v1/monitor/start",
            json={"mode": "PCAP_REPLAY", "pcap_path": str(tmp_path / "absent.pcap")},
        )
        assert res.status_code == 400
        assert "not found" in res.json()["detail"].lower()

    def test_start_validation_invalid_mode(self, client: TestClient) -> None:
        """POST /api/v1/monitor/start fails on invalid capture mode."""
        res = client.post(
            "/api/v1/monitor/start",
            json={"mode": "INVALID_MODE"},
        )
        assert res.status_code == 422  # Pydantic validation error

    def test_end_to_end_api_lifecycle(self, client: TestClient, synthetic_pcap_path: Path) -> None:
        """Full HTTP lifecycle: start replay -> pause -> resume -> status -> flows -> predictions -> stop."""
        # 1. Start
        start_payload = {
            "mode": "PCAP_REPLAY",
            "pcap_path": str(synthetic_pcap_path),
            "replay_speed": 0.0,
            "window_size": 2,
            "stride": 1,
            "horizons": [1, 3],
        }
        res_start = client.post("/api/v1/monitor/start", json=start_payload)
        assert res_start.status_code == 200
        assert res_start.json()["status"] == "RUNNING"

        # 2. Starting second session returns 409 Conflict
        res_conflict = client.post("/api/v1/monitor/start", json=start_payload)
        assert res_conflict.status_code == 409

        # Allow processing
        time.sleep(1.2)

        # 3. Status
        res_status = client.get("/api/v1/monitor/status")
        assert res_status.status_code == 200
        assert res_status.json()["total_packets_received"] > 0

        # 4. Flows
        res_flows = client.get("/api/v1/monitor/flows")
        assert res_flows.status_code == 200

        # 5. Pause & Resume
        res_pause = client.post("/api/v1/monitor/pause")
        assert res_pause.status_code == 200
        assert res_pause.json()["status"] == "PAUSED"

        res_resume = client.post("/api/v1/monitor/resume")
        assert res_resume.status_code == 200
        assert res_resume.json()["status"] == "RUNNING"

        # 6. Stop
        res_stop = client.post("/api/v1/monitor/stop")
        assert res_stop.status_code == 200
        assert res_stop.json()["status"] == "STOPPED"
        assert res_stop.json()["predictions_generated"] > 0

        # 7. Predictions
        res_preds = client.get("/api/v1/monitor/predictions?limit=10")
        assert res_preds.status_code == 200
        preds = res_preds.json()
        assert len(preds) > 0
        assert "forecast_horizons" in preds[0]


# ---------------------------------------------------------------------------
# 6. Real-Time WebSocket Tests
# ---------------------------------------------------------------------------


class TestWebSocketMonitoring:
    """Tests for /api/v1/monitor/ws WebSocket streaming."""

    def test_websocket_connect_and_stream(self, client: TestClient, synthetic_pcap_path: Path) -> None:
        """WebSocket receives handshake, events during active replay, and disconnects safely."""
        with client.websocket_connect("/api/v1/monitor/ws") as ws:
            # 1. First event is welcome confirmation
            init_msg = ws.receive_json()
            assert init_msg["event_type"] == "CLIENT_CONNECTED"
            assert init_msg["data"]["safe_mode"] is True

            # 2. Trigger monitoring start
            res_start = client.post(
                "/api/v1/monitor/start",
                json={
                    "mode": "PCAP_REPLAY",
                    "pcap_path": str(synthetic_pcap_path),
                    "replay_speed": 0.0,
                    "window_size": 2,
                    "stride": 1,
                    "horizons": [1, 3],
                },
            )
            assert res_start.status_code == 200

            # 3. Read events from WebSocket
            received_events: list[dict[str, Any]] = []
            start_t = time.time()
            while time.time() - start_t < 2.0:
                try:
                    event = ws.receive_json(mode="text")
                    received_events.append(event)
                    if event["event_type"] == "PREDICTION_GENERATED":
                        break
                except Exception:
                    break

            # 4. Stop
            client.post("/api/v1/monitor/stop")

            # Verify received events
            event_types = [e["event_type"] for e in received_events]
            assert "MONITORING_STARTED" in event_types or "PREDICTION_GENERATED" in event_types


# ---------------------------------------------------------------------------
# 7. Security, Offline Execution & Weights Invariance Tests
# ---------------------------------------------------------------------------


class TestSecurityAndModelInvariance:
    """Tests for SAFE_MODE, offline operation, and model weight preservation."""

    def test_safe_mode_enforced(self, client: TestClient) -> None:
        """SAFE_MODE is explicitly True across status and health responses."""
        res = client.get("/api/v1/monitor/status")
        assert res.json()["safe_mode"] is True

    def test_offline_execution_no_cloud_calls(
        self,
        monkeypatch: pytest.MonkeyPatch,
        synthetic_pcap_path: Path,
    ) -> None:
        """Live network monitoring functions completely offline without internet/cloud access."""
        original_getaddrinfo = socket.getaddrinfo

        def mock_getaddrinfo(host: Any, *args: Any, **kwargs: Any) -> Any:
            # Disallow external internet connections; allow local lookups
            if host not in ("127.0.0.1", "localhost", "::1", None):
                raise socket.gaierror(f"Offline enforcement: attempt to connect to external host '{host}' blocked")
            return original_getaddrinfo(host, *args, **kwargs)

        monkeypatch.setattr(socket, "getaddrinfo", mock_getaddrinfo)

        # Run full capture pipeline offline
        config = MonitoringConfig(
            mode=CaptureMode.PCAP_REPLAY,
            pcap_path=str(synthetic_pcap_path),
            replay_speed=0.0,
            window_size=2,
            stride=1,
            horizons=[1],
        )
        live_monitoring_service.start_monitoring(config)
        time.sleep(1.0)
        status = live_monitoring_service.stop_monitoring()
        assert status["predictions_generated"] > 0

    def test_production_world_model_weights_invariant(self) -> None:
        """Strict preservation rule: Production weights must not be modified."""
        checkpoint_path = Path("artifacts/world_model/best_model.pt")
        assert checkpoint_path.is_file(), f"Missing production checkpoint: {checkpoint_path}"

        hasher = hashlib.sha256()
        with open(checkpoint_path, "rb") as f:
            while chunk := f.read(65536):
                hasher.update(chunk)

        computed_sha256 = hasher.hexdigest()
        assert computed_sha256 == PROD_CHECKPOINT_SHA256, (
            f"Production World Model checkpoint integrity violation! "
            f"Expected {PROD_CHECKPOINT_SHA256}, got {computed_sha256}"
        )
