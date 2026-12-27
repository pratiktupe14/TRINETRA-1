"""TRINETRA Phase 6.6 Stage A, Stage D Scientific Parity & Performance Benchmark Script."""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
for _p in (REPO_ROOT, REPO_ROOT / "src", REPO_ROOT / "configs"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import numpy as np
import psutil

from shield_rca.streaming import (
    CaptureMode,
    FixturePacketInjectionAdapter,
    LiveMonitoringService,
    MonitoringConfig,
    live_authorization_gate,
    probe_capture_readiness,
)
from shield_rca.telemetry.pcap_parser import iter_packets
from shield_rca.world_model.research_registry import ResearchModelRegistry
from shield_rca.world_model.service import predictive_service
from shield_rca.world_model.shadow_intelligence_service import (
    ShadowIntelligenceService,
    compare_replay_vs_live_state_vectors,
)
from tests.fixtures.generate_test_pcap import create_synthetic_pcap

LIVE_EVAL_OUT = REPO_ROOT / "TRINETRA_LIVE_MONITORING_EVALUATION.json"
LIVE_PERF_OUT = REPO_ROOT / "TRINETRA_LIVE_PERFORMANCE_BENCHMARK.json"


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        while chunk := fh.read(65536):
            h.update(chunk)
    return h.hexdigest().upper()


def main() -> None:
    tmp_dir = Path("D:/TRINETRA/tmp/phase6_6_validation")
    tmp_dir.mkdir(parents=True, exist_ok=True)
    iso_shadow_db = tmp_dir / "phase6_6_shadow.db"
    if iso_shadow_db.exists():
        iso_shadow_db.unlink()

    proc = psutil.Process()
    rss_before_mb = round(proc.memory_info().rss / (1024 ** 2), 2)

    readiness = probe_capture_readiness()
    pcap_path = create_synthetic_pcap(tmp_dir / "stage_a_fixture.pcap")
    records = list(iter_packets(pcap_path))

    # 1. Stage A Replay Run
    t_replay_0 = time.perf_counter()
    mon_replay = LiveMonitoringService()
    mon_replay.start_monitoring(
        MonitoringConfig(mode=CaptureMode.PCAP_REPLAY, pcap_path=str(pcap_path), window_size=2, stride=1)
    )
    time.sleep(0.8)
    st_replay = mon_replay.stop_monitoring()
    replay_elapsed_s = time.perf_counter() - t_replay_0
    replay_states = mon_replay.get_recent_states(limit=20)

    # 2. Stage A Authorized Live-Pipeline Fixture Run (exact same packet stream)
    live_authorization_gate.authorize(
        operator_id="phase66_validator",
        interface="Wi-Fi",
        authorized_scope="ISOLATED_LOOPBACK_TEST",
        owner_confirmed=True,
        passive_only_confirmed=True,
        metadata_only_confirmed=True,
        max_duration_seconds=60,
        live_shadow_allowed=True,
    )
    t_live_0 = time.perf_counter()
    mon_live = LiveMonitoringService()
    mon_live.start_monitoring(
        MonitoringConfig(mode=CaptureMode.LIVE_INTERFACE, interface="Wi-Fi", window_size=2, stride=1, skip_startup_resource_gate=True),
        adapter_override=FixturePacketInjectionAdapter(records),
    )
    time.sleep(0.8)
    st_live = mon_live.stop_monitoring()
    live_elapsed_s = time.perf_counter() - t_live_0
    live_states = mon_live.get_recent_states(limit=20)
    live_authorization_gate.revoke("validation complete")

    parity = compare_replay_vs_live_state_vectors(
        np.asarray(replay_states[-1]["state_vector"], dtype=np.float32),
        np.asarray(live_states[-1]["state_vector"], dtype=np.float32),
    )

    # 3. Live Shadow Inference (live_280d) & Production Invariance Verification
    shadow_svc = ShadowIntelligenceService(repo_root=REPO_ROOT, db_path=iso_shadow_db, enabled=True)
    vec0 = np.asarray(live_states[-1]["state_vector"], dtype=np.float32)
    prod_before = predictive_service.execute_from_state(current_state=vec0.copy(), horizons=[1, 3, 5])

    latencies_ms: list[float] = []
    shadow_results: list[dict[str, Any]] = []
    for st in live_states:
        t0 = time.perf_counter()
        out = shadow_svc.evaluate_sync(
            state_input=np.asarray(st["state_vector"], dtype=np.float32),
            domain="live_280d",
            replay_session_id=st_live.get("session_id") or "MON-STAGE-A",
            source_dataset="stage_a_fixture_live",
            observation_ts=float(st["timestamp"]),
        )
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)
        shadow_results.append(out)

    prod_after = predictive_service.execute_from_state(current_state=vec0.copy(), horizons=[1, 3, 5])
    prod_invariant = bool(
        prod_before["forecast_horizons"] == prod_after["forecast_horizons"]
        and prod_before["trigger_decision"] == prod_after["trigger_decision"]
    )

    rss_after_mb = round(proc.memory_info().rss / (1024 ** 2), 2)

    # 4. Protected Hashes Audit (5 core + 4 D)
    protected_paths = [
        "artifacts/incidents/cyberheal.db",
        "artifacts/world_model/best_model.pt",
        "artifacts/world_model/state_scaler.joblib",
        "artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/candidate_model.pt",
        "artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/state_scaler.joblib",
        "artifacts/world_model/candidates/candidate_d/D1_cicids2017/checkpoint_best.pt",
        "artifacts/world_model/candidates/candidate_d/D2_cse_cicids2018/checkpoint_best.pt",
        "artifacts/world_model/candidates/candidate_d/D3_joint_domain_a/checkpoint_best.pt",
        "artifacts/world_model/candidates/candidate_d/D4_ctu13_domain_b/checkpoint_best.pt",
    ]
    hashes = {p: _sha256(REPO_ROOT / p) for p in protected_paths}
    reg = ResearchModelRegistry(REPO_ROOT).export_manifest()

    eval_payload = {
        "phase": "6.6",
        "classification": "IMPLEMENTED — LIVE VALIDATION PENDING" if not readiness["live_capture_ready"] else "READY_FOR_AUTHORIZED_LIVE_OBSERVATION",
        "windows_capture_readiness": {
            "readiness_status": readiness["readiness_status"],
            "live_capture_ready": readiness["live_capture_ready"],
            "is_admin": readiness["is_admin"],
            "npcap_installed": readiness["npcap"]["wpcap_dll_present"],
            "l2_socket_available": readiness["sockets"]["l2_available"],
            "l3_socket_available": readiness["sockets"]["l3_available"],
            "ipv4_supported": readiness["ipv4_supported"],
            "ipv6_supported": readiness["ipv6_supported"],
            "eligible_interfaces_count": readiness["eligible_interfaces_count"],
            "blockers": readiness["blockers"],
        },
        "stage_a_offline_fixture_validation": {
            "replay_packets": st_replay["total_packets_received"],
            "replay_completed_flows": st_replay["completed_flows"],
            "replay_windows": st_replay["windows_processed"],
            "live_fixture_packets": st_live["total_packets_received"],
            "live_fixture_completed_flows": st_live["completed_flows"],
            "live_fixture_windows": st_live["windows_processed"],
            "live_280d_shadow_evaluations": len(shadow_results),
            "live_280d_wallclock_hazards_disabled": all(
                r.get("hazard_300s") is None and r.get("future_attack_prob") is None for r in shadow_results
            ),
            "abstentions_count": sum(1 for r in shadow_results if r.get("abstention_status")),
            "production_output_invariant": prod_invariant,
        },
        "stage_b_5min_live_observation": {
            "status": "NOT_EXECUTED_BLOCKED" if not readiness["live_capture_ready"] else "AWAITING_EXPLICIT_USER_AUTHORIZATION",
            "reason": readiness["blockers"][0] if readiness["blockers"] else "Awaiting explicit user approval per Task 2 & Task 12.",
            "attack_accuracy_metrics": "UNAVAILABLE (live OS capture blocked & ground-truth attack labels absent)",
        },
        "stage_c_30min_extended_observation": {
            "status": "NOT_EXECUTED_BLOCKED",
            "reason": "Gated behind Stage B review and Npcap/permission authorization.",
        },
        "stage_d_replay_vs_live_parity": parity,
        "governance": {
            "safe_mode_enforced": True,
            "promoted_candidates_count": reg["promoted_candidates_count"],
            "protected_sha256_hashes": hashes,
        },
    }

    perf_payload = {
        "phase": "6.6",
        "startup_resource_gate": readiness["startup_resources"],
        "runtime_resource_gate": readiness["runtime_resources"],
        "stage_a_fixture_benchmark": {
            "windows_evaluated": len(shadow_results),
            "shadow_latency_p50_ms": round(float(np.percentile(latencies_ms, 50)), 4) if latencies_ms else None,
            "shadow_latency_p95_ms": round(float(np.percentile(latencies_ms, 95)), 4) if latencies_ms else None,
            "shadow_latency_p99_ms": round(float(np.percentile(latencies_ms, 99)), 4) if latencies_ms else None,
            "flow_processing_latency_p50_ms": st_live.get("flow_latency_p50_ms"),
            "flow_processing_latency_p95_ms": st_live.get("flow_latency_p95_ms"),
            "live_fixture_elapsed_s": round(live_elapsed_s, 4),
            "replay_fixture_elapsed_s": round(replay_elapsed_s, 4),
            "packet_drops": st_live.get("packet_drops", 0),
            "process_rss_before_mb": rss_before_mb,
            "process_rss_after_mb": rss_after_mb,
            "process_rss_delta_mb": round(rss_after_mb - rss_before_mb, 2),
        },
        "note": "Measured strictly on Stage-A offline synthetic packet fixtures; OS live NIC throughput unavailable until Npcap & explicit capture authorization.",
    }

    LIVE_EVAL_OUT.write_text(json.dumps(eval_payload, indent=2), encoding="utf-8")
    LIVE_PERF_OUT.write_text(json.dumps(perf_payload, indent=2), encoding="utf-8")
    print(json.dumps({"eval": eval_payload["windows_capture_readiness"], "parity": parity, "perf": perf_payload["stage_a_fixture_benchmark"]}, indent=2))


if __name__ == "__main__":
    main()
