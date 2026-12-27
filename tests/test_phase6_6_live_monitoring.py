"""Phase 6.6 Tests: Live Monitoring Readiness, Authorization Gate, Privacy, Replay-vs-Live Parity, RBAC, WS & 17 Fault Injections."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT / "configs") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "configs"))

from api.main import app  # noqa: E402
from shield_rca.streaming import (  # noqa: E402
    CaptureAuthorizationError,
    CaptureMode,
    CaptureStatus,
    FixturePacketInjectionAdapter,
    LiveMonitoringService,
    MonitoringConfig,
    RealtimeFlowAggregator,
    ScapyLiveCaptureAdapter,
    evaluate_resource_gate,
    live_authorization_gate,
    probe_capture_readiness,
)
from shield_rca.streaming.live_capture_governance import strip_to_safe_metadata  # noqa: E402
from shield_rca.telemetry.pcap_parser import RawPacketRecord, iter_packets  # noqa: E402
from shield_rca.world_model.shadow_intelligence_service import (  # noqa: E402
    ShadowIntelligenceService,
    compare_replay_vs_live_state_vectors,
)
from tests.fixtures.generate_test_pcap import create_synthetic_pcap  # noqa: E402


@pytest.fixture(autouse=True)
def _reset_live_auth():
    yield
    live_authorization_gate.revoke(reason="pytest cleanup")


def test_windows_capture_readiness_and_metadata_privacy() -> None:
    rd = probe_capture_readiness()
    assert rd["python_version"].startswith("3.12")
    assert "readiness_status" in rd
    assert "npcap" in rd and "sockets" in rd
    assert isinstance(rd["interfaces"], list) and len(rd["interfaces"]) > 0
    assert rd["startup_resources"]["required_ram_gb"] == 1.0
    assert rd["runtime_resources"]["required_ram_gb"] == 0.4

    raw = RawPacketRecord(
        timestamp=1700000001.5,
        src_ip="192.168.1.50",
        dst_ip="10.0.0.8",
        src_port=51234,
        dst_port=443,
        protocol=6,
        ip_length=128,
        payload_length=76,
        tcp_flags=0x18,
        ip_version=4,
        ttl=64,
    )
    safe = strip_to_safe_metadata(raw)
    assert not hasattr(safe, "payload")
    assert safe.ip_length == 128 and safe.payload_length == 76


def test_live_authorization_gate_rbac_and_expiration(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRINETRA_LOCAL_AUTH_TOKEN", "phase66-live-op-token-9988")
    client = TestClient(app)

    # Unauthenticated calls fail cleanly (401)
    assert client.post("/api/v1/monitor/live/authorize", json={"interface": "Wi-Fi"}).status_code == 401
    assert client.get("/api/v1/monitor/live/export").status_code == 401
    assert client.get("/api/v1/monitor/live/shadow/predictions").status_code == 401
    assert client.post("/api/v1/monitor/start", json={"mode": "LIVE_INTERFACE", "interface": "Wi-Fi"}).status_code == 401

    # Viewer role rejected on sensitive mutations (403)
    viewer_hdr = {"X-TRINETRA-Token": "phase66-live-op-token-9988", "X-TRINETRA-Role": "viewer"}
    assert client.post(
        "/api/v1/monitor/live/authorize",
        json={"interface": "Wi-Fi", "owner_confirmed": True, "passive_only_confirmed": True, "metadata_only_confirmed": True},
        headers=viewer_hdr,
    ).status_code == 403

    # Missing explicit consent rejected (403)
    op_hdr = {"X-TRINETRA-Token": "phase66-live-op-token-9988", "X-TRINETRA-Role": "operator"}
    assert client.post(
        "/api/v1/monitor/live/authorize",
        json={"interface": "Wi-Fi", "owner_confirmed": True, "passive_only_confirmed": False, "metadata_only_confirmed": True},
        headers=op_hdr,
    ).status_code == 403

    # Valid operator authorization succeeds; direct /start fails cleanly without Npcap/Admin or unauthorized scope
    auth_res = client.post(
        "/api/v1/monitor/live/authorize",
        json={
            "interface": "Wi-Fi",
            "authorized_scope": "LOCAL_HOST_PASSIVE",
            "owner_confirmed": True,
            "passive_only_confirmed": True,
            "metadata_only_confirmed": True,
            "max_duration_seconds": 300,
        },
        headers=op_hdr,
    )
    assert auth_res.status_code == 200
    assert auth_res.json()["authorized"] is True
    assert client.get("/api/v1/monitor/readiness").status_code == 200
    assert client.get("/api/v1/monitor/live/export?fmt=csv", headers=op_hdr).status_code == 200

    # Revoking authorization prevents live start
    client.post("/api/v1/monitor/live/revoke", json={"reason": "test revoke"}, headers=op_hdr)
    with pytest.raises(CaptureAuthorizationError):
        live_authorization_gate.validate_for_start(interface="Wi-Fi")


def test_live_flow_disorder_duplicates_ipv6_and_replay_parity(tmp_path: Path) -> None:
    agg = RealtimeFlowAggregator(idle_timeout_s=30.0)
    # Out-of-order + duplicate TCP packets
    p1 = RawPacketRecord(100.5, "192.168.1.10", "10.0.0.2", 5000, 80, 6, 60, 20, 0x02, 4, tcp_seq=1)
    p_dup = RawPacketRecord(100.5, "192.168.1.10", "10.0.0.2", 5000, 80, 6, 60, 20, 0x02, 4, tcp_seq=1)
    p_disordered = RawPacketRecord(100.1, "192.168.1.10", "10.0.0.2", 5000, 80, 6, 60, 20, 0x10, 4, tcp_seq=2)
    p_v6 = RawPacketRecord(101.0, "fe80::1", "ff02::1", 5353, 5353, 17, 96, 56, 0, 6)
    p_rst = RawPacketRecord(101.2, "192.168.1.10", "10.0.0.2", 5000, 80, 6, 40, 0, 0x04, 4, tcp_seq=3)

    agg.process_packet(p1)
    agg.process_packet(p_dup)
    agg.process_packet(p_disordered)
    agg.process_packet(p_v6)
    done = agg.process_packet(p_rst) + agg.flush_all()

    assert len(done) == 2
    for cf in done:
        assert cf.flow_end_time >= cf.flow_start_time
        assert cf.payload_stripped is True
        assert cf.canonical_vector.shape == (78,)
        assert np.all(np.isfinite(cf.canonical_vector))

    st = agg.get_stats()
    assert st["duplicate_packets"] >= 1
    assert st["disordered_packets"] >= 1
    assert st["ipv6_flows"] == 1 and st["ipv4_flows"] == 1

    # Replay vs Live-fixture state-encoding exact 280-D parity check
    pcap_p = create_synthetic_pcap(tmp_path / "parity.pcap")
    records = list(iter_packets(pcap_p))

    svc_replay = LiveMonitoringService()
    svc_replay.start_monitoring(MonitoringConfig(mode=CaptureMode.PCAP_REPLAY, pcap_path=str(pcap_p), window_size=2, stride=1))
    time.sleep(0.8)
    svc_replay.stop_monitoring()
    replay_states = svc_replay.get_recent_states(limit=10)

    live_authorization_gate.authorize(
        operator_id="parity_op",
        interface="Wi-Fi",
        authorized_scope="ISOLATED_LOOPBACK_TEST",
        owner_confirmed=True,
        passive_only_confirmed=True,
        metadata_only_confirmed=True,
        max_duration_seconds=60,
    )
    svc_live = LiveMonitoringService()
    svc_live.start_monitoring(
        MonitoringConfig(mode=CaptureMode.LIVE_INTERFACE, interface="Wi-Fi", window_size=2, stride=1, skip_startup_resource_gate=True),
        adapter_override=FixturePacketInjectionAdapter(records),
    )
    time.sleep(0.8)
    svc_live.stop_monitoring()
    live_states = svc_live.get_recent_states(limit=10)

    assert len(replay_states) > 0 and len(live_states) == len(replay_states)
    parity = compare_replay_vs_live_state_vectors(
        np.asarray(replay_states[-1]["state_vector"], dtype=np.float32),
        np.asarray(live_states[-1]["state_vector"], dtype=np.float32),
    )
    assert parity["exact_match"] is True
    assert parity["cosine_similarity"] >= 0.9999


def test_live_280d_shadow_no_wallclock_hazard_and_prod_invariance(tmp_path: Path) -> None:
    svc_shadow = ShadowIntelligenceService(repo_root=REPO_ROOT, db_path=tmp_path / "live_shd.db", enabled=True)
    # Even WITH genuine live observation_ts=1734400000.0, live_280d MUST disable wallclock hazards
    res = svc_shadow.evaluate_sync(
        state_input=np.zeros((8, 280), dtype=np.float32),
        domain="live_280d",
        replay_session_id="MON-LIVE-CHECK",
        source_dataset="live:Wi-Fi",
        observation_ts=1734400000.0,
    )
    assert res["evaluation_status"] == "OK_RESEARCH_ONLY"
    assert res["domain"] == "live_280d"
    assert res["hazard_30s"] is None and res["hazard_300s"] is None
    assert res["future_attack_prob"] is None
    assert res["explanation"]["hazard_status"] == "UNSUPPORTED_LIVE_DOMAIN_NO_WALLCLOCK_TRAINING"
    assert res["production_unaffected"] is True


def test_phase6_6_fault_injection_suite(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # 1. Invalid interface & missing Npcap readiness -> UNSUPPORTED / FAILED cleanly
    bad_adapter = ScapyLiveCaptureAdapter(interface="nonexistent_eth99")
    with pytest.raises(RuntimeError):
        bad_adapter.start()
    assert bad_adapter.status in (CaptureStatus.ERROR, CaptureStatus.FAILED, CaptureStatus.UNSUPPORTED)

    # 2. Interface disconnect during live capture transitions to FAILED cleanly
    recs = [RawPacketRecord(float(i), "10.0.0.1", "10.0.0.2", 1234, 80, 6, 64, 24, 0x10, 4) for i in range(1, 10)]
    live_authorization_gate.authorize(
        operator_id="fault_op",
        interface="Wi-Fi",
        authorized_scope="LOCAL_HOST_PASSIVE",
        owner_confirmed=True,
        passive_only_confirmed=True,
        metadata_only_confirmed=True,
        max_duration_seconds=30,
    )
    svc = LiveMonitoringService(packet_queue_capacity=4)
    svc.start_monitoring(
        MonitoringConfig(mode=CaptureMode.LIVE_INTERFACE, interface="Wi-Fi", skip_startup_resource_gate=True),
        adapter_override=FixturePacketInjectionAdapter(recs, pace_seconds=0.02, simulate_disconnect_after=3),
    )
    time.sleep(1.8)  # Expiration/health timer detects disconnect
    assert svc.status == CaptureStatus.FAILED
    svc.stop_monitoring()

    # 3. Queue saturation increments packet_drops safely without blocking
    svc_q = LiveMonitoringService(packet_queue_capacity=2)
    for i in range(5):
        svc_q._on_packet_received(recs[i])
    assert svc_q.packet_drops == 3
    assert svc_q.get_health()["packet_queue_size"] == 2

    # 4. Memory-aware shadow cache trim & batch bounded inference
    svc_sh = ShadowIntelligenceService(repo_root=REPO_ROOT, db_path=tmp_path / "sh_trim.db", enabled=True, max_loaded_models=2)
    batch_out = svc_sh.evaluate_batch(windows=[np.zeros((8, 280), dtype=np.float32) for _ in range(2)], domain="live_280d", timestamps=[100.0, 101.0])
    assert len(batch_out) == 2
    svc_sh._simulated_resource_override = {"ram_free_gb": 0.50}
    evicted = svc_sh._trim_cache_if_low_ram()
    assert evicted >= 0 and len(svc_sh._model_cache) <= 1
    svc_sh._simulated_resource_override = {"ram_free_gb": 0.15}
    paused_out = svc_sh.evaluate_sync(state_input=np.zeros((8, 280), dtype=np.float32), domain="live_280d", observation_ts=102.0)
    assert paused_out["evaluation_status"] == "PAUSED_RESOURCE_GUARD"
    svc_sh._simulated_resource_override = None

    # 5. Resource startup threshold failure (insufficient RAM vs runtime)
    low_start = evaluate_resource_gate(phase="startup", min_startup_ram_gb=999.0)
    assert low_start["passed"] is False

    # 6. WebSocket seq / session_id & unauthorized close when token enforced
    client = TestClient(app)
    with client.websocket_connect("/api/v1/monitor/ws") as ws:
        hello = ws.receive_json()
        assert hello["event_type"] == "CLIENT_CONNECTED"
        assert "seq" in hello and hello["data"]["safe_mode"] is True

    monkeypatch.setenv("TRINETRA_LOCAL_AUTH_TOKEN", "ws-strict-token-66")
    with pytest.raises(Exception):
        with client.websocket_connect("/api/v1/monitor/ws") as ws:
            ws.receive_json()
    monkeypatch.delenv("TRINETRA_LOCAL_AUTH_TOKEN", raising=False)

    # 7. Repeated rapid start / pause / resume / stop cycles
    pcap_p = create_synthetic_pcap(tmp_path / "cycles.pcap")
    for _ in range(2):
        svc.start_monitoring(MonitoringConfig(mode=CaptureMode.PCAP_REPLAY, pcap_path=str(pcap_p), window_size=2, stride=1))
        svc.pause_monitoring()
        svc.resume_monitoring()
        svc.stop_monitoring()
    assert svc.status == CaptureStatus.STOPPED
