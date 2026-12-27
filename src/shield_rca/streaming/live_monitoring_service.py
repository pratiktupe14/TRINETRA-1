"""Unified Live Network Monitoring & Streaming Service for TRINETRA.

Connects:
    Packet Capture (Scapy / PCAP Replay)
            ↓
    Real-Time Flow Aggregation (Bidirectional, 5-tuple, Timeouts)
            ↓
    Canonical Feature Extraction (F=78)
            ↓
    Temporal Window Engine (T=20, sliding stride)
            ↓
    Network State Representation (S_t in R^280)
            ↓
    PredictiveService (World Model Forecast, Risk, Stage, Attribution, Trigger Gate)
            ↓
    Real-Time Event Bus & WebSocket Broadcast

Resource and Safety Controls:
- Bounded packet queues and bounded active flow tables prevent memory growth.
- Thread-safe background worker loop decouples packet ingestion from FastAPI's event loop.
- SAFE_MODE enforced: No OS modifications or automated firewall disruption.
- Zero simulated or mock predictions: all outputs derive from real math & PyTorch model weights.
"""

from __future__ import annotations

import asyncio
import collections
import logging
import queue
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import psutil

from ..world_model.service import PredictiveService, predictive_service
from .capture_adapter import (
    BaseCaptureAdapter,
    CaptureMode,
    CaptureStatus,
    FixturePacketInjectionAdapter,
    PcapReplayCaptureAdapter,
    ScapyLiveCaptureAdapter,
    get_available_interfaces,
)
from .events import MonitoringEvent, MonitoringEventType
from .live_capture_governance import (
    CaptureAuthorizationError,
    CaptureResourceError,
    evaluate_resource_gate,
    live_authorization_gate,
    probe_capture_readiness,
)
from .realtime_flow_aggregator import CompletedFlow, RealtimeFlowAggregator
from .temporal_window_engine import TemporalWindowEngine

logger = logging.getLogger(__name__)


@dataclass
class MonitoringConfig:
    """Configuration parameters for a live or replay monitoring session."""

    mode: CaptureMode = CaptureMode.LIVE_INTERFACE
    interface: str | None = None
    pcap_path: str | None = None
    bpf_filter: str = "ip"
    window_size: int = 20
    stride: int = 1
    idle_timeout_s: float = 30.0
    active_timeout_s: float = 120.0
    max_active_flows: int = 10_000
    horizons: list[int] = field(default_factory=lambda: [1, 3, 5])
    asset_criticality: str = "MEDIUM"
    action_safety: str = "SAFE"
    target_ip: str | None = None
    top_k: int = 5
    replay_speed: float = 0.0
    max_packets: int | None = None
    skip_startup_resource_gate: bool = False

    def __post_init__(self) -> None:
        if isinstance(self.mode, str):
            norm = self.mode.strip().upper()
            if norm in ("PCAP_REPLAY", "REPLAY"):
                self.mode = CaptureMode.PCAP_REPLAY
            elif norm in ("LIVE_INTERFACE", "LIVE"):
                self.mode = CaptureMode.LIVE_INTERFACE
            else:
                try:
                    self.mode = CaptureMode(norm)
                except ValueError:
                    pass


class LiveMonitoringService:
    """Master orchestrator for continuous network monitoring and streaming inference."""

    def __init__(
        self,
        service: PredictiveService | None = None,
        max_prediction_history: int = 100,
        packet_queue_capacity: int = 10_000,
    ) -> None:
        self.predictive_service = service or predictive_service
        self.max_prediction_history = max_prediction_history
        self.packet_queue_capacity = packet_queue_capacity

        # Subsystems
        self.adapter: BaseCaptureAdapter | None = None
        self.flow_aggregator: RealtimeFlowAggregator | None = None
        self.window_engine: TemporalWindowEngine | None = None
        self.config: MonitoringConfig | None = None

        # Shadow World Model observer (strictly DISABLED by default)
        self.shadow_wrapper: Any = None

        # Threading & Queue Management
        self._packet_queue: queue.Queue = queue.Queue(maxsize=packet_queue_capacity)
        self._stop_event = threading.Event()
        self._worker_thread: threading.Thread | None = None
        self._timer_thread: threading.Thread | None = None
        self._state_lock = threading.Lock()
        self._pipeline_lock = threading.Lock()
        self._listeners_lock = threading.Lock()
        self._proc = psutil.Process()
        try:
            self._proc.cpu_percent(interval=None)
        except Exception:
            pass

        # Telemetry & State Metrics
        self.status = CaptureStatus.IDLE
        self.session_id: str | None = None
        self.start_time: float | None = None
        self.stop_time: float | None = None
        self.packet_drops: int = 0
        self.total_packets_received: int = 0
        self.total_windows_processed: int = 0
        self.total_predictions_generated: int = 0
        self.capture_errors: int = 0
        self._event_seq: int = 0
        self._authorized_deadline_ts: float | None = None
        self._live_shadow_authorized: bool = False
        self._degraded_reason: str | None = None
        self._last_resource_check_ts: float = 0.0
        self._flow_latencies_ms: collections.deque[float] = collections.deque(maxlen=300)
        self._direction_counts: dict[str, int] = {
            "LOCAL_OUTBOUND": 0,
            "LOCAL_INBOUND": 0,
            "LOCAL_INTERNAL": 0,
            "OBSERVED_EXTERNAL_PAIR": 0,
        }

        # Ring buffers for API queries
        self._prediction_history: collections.deque[dict[str, Any]] = collections.deque(
            maxlen=max_prediction_history
        )
        self._recent_flows: collections.deque[dict[str, Any]] = collections.deque(maxlen=500)
        self._recent_states: collections.deque[dict[str, Any]] = collections.deque(maxlen=60)
        self._event_history: collections.deque[dict[str, Any]] = collections.deque(maxlen=500)
        self._last_risk_score: float = 0.0
        self._last_attack_stage: str = "NORMAL"

        # WebSocket Event Broadcast Listeners
        self._ws_listeners: set[asyncio.Queue[MonitoringEvent]] = set()
        self._loop: asyncio.AbstractEventLoop | None = None

    # -----------------------------------------------------------------------
    # Lifecycle Controls
    # -----------------------------------------------------------------------

    def start_monitoring(
        self,
        config: MonitoringConfig,
        *,
        adapter_override: BaseCaptureAdapter | None = None,
    ) -> dict[str, Any]:
        """Start a new continuous monitoring session (enforcing auth + resource gates on LIVE_INTERFACE)."""
        with self._state_lock:
            if self.status in (CaptureStatus.RUNNING, CaptureStatus.PAUSED, CaptureStatus.STARTING):
                raise RuntimeError(
                    "A monitoring session is already active. Stop the current session before starting a new one."
                )

            auth_deadline: float | None = None
            live_shadow_ok = False
            if config.mode == CaptureMode.LIVE_INTERFACE:
                grant = live_authorization_gate.validate_for_start(interface=config.interface)
                if not config.skip_startup_resource_gate:
                    res_gate = evaluate_resource_gate(phase="startup")
                    if not res_gate["passed"]:
                        raise CaptureResourceError("; ".join(res_gate["reasons"]))
                auth_deadline = float(grant.expires_at_ts)
                live_shadow_ok = bool(grant.live_shadow_allowed)
                max_ret = max(50, min(1000, int(grant.max_retention_rows)))
                self._recent_flows = collections.deque(maxlen=max_ret)

            self.status = CaptureStatus.STARTING
            self.config = config
            self.session_id = f"MON-{uuid.uuid4().hex[:10].upper()}"
            self._stop_event.clear()
            self._packet_queue = queue.Queue(maxsize=self.packet_queue_capacity)
            self.packet_drops = 0
            self.total_packets_received = 0
            self.total_windows_processed = 0
            self.total_predictions_generated = 0
            self.capture_errors = 0
            self._event_seq = 0
            self._authorized_deadline_ts = auth_deadline
            self._live_shadow_authorized = live_shadow_ok
            self._degraded_reason = None
            self._flow_latencies_ms.clear()
            for k in self._direction_counts:
                self._direction_counts[k] = 0
            self._last_risk_score = 0.0
            self._last_attack_stage = "NORMAL"

            # 1. Initialize Flow Aggregator
            self.flow_aggregator = RealtimeFlowAggregator(
                idle_timeout_s=config.idle_timeout_s,
                active_timeout_s=config.active_timeout_s,
                max_active_flows=config.max_active_flows,
            )

            # 2. Initialize Temporal Window Engine
            self.window_engine = TemporalWindowEngine(
                window_size=config.window_size,
                stride=config.stride,
                min_points_per_window=1,
                deduplicate=True,
            )

            # 3. Initialize Adapter (Live, Replay, or Fixture Override)
            if adapter_override is not None:
                self.adapter = adapter_override
            elif config.mode == CaptureMode.PCAP_REPLAY:
                if not config.pcap_path:
                    self.status = CaptureStatus.FAILED
                    raise ValueError("pcap_path must be provided for PCAP_REPLAY mode")
                self.adapter = PcapReplayCaptureAdapter(
                    pcap_path=config.pcap_path,
                    replay_speed=config.replay_speed,
                    max_packets=config.max_packets,
                )
            else:
                if not config.interface:
                    self.status = CaptureStatus.FAILED
                    raise ValueError("network interface must be specified for LIVE_INTERFACE mode")
                self.adapter = ScapyLiveCaptureAdapter(
                    interface=config.interface,
                    bpf_filter=config.bpf_filter if config.bpf_filter != "ip" else "ip or ip6",
                    max_packets=config.max_packets,
                )

            # Wire adapter callback to packet queue
            self.adapter.set_packet_callback(self._on_packet_received)

            # 4. Start background processing thread
            self._worker_thread = threading.Thread(
                target=self._processing_loop,
                name="MonitoringWorkerThread",
                daemon=True,
            )
            self._worker_thread.start()

            # 5. Start periodic flow expiration & duration watchdog thread
            self._timer_thread = threading.Thread(
                target=self._expiration_timer_loop,
                name="FlowExpirationTimer",
                daemon=True,
            )
            self._timer_thread.start()

            # 6. Start capture adapter
            try:
                self.adapter.start()
            except Exception:
                self.status = getattr(self.adapter, "status", CaptureStatus.FAILED)
                if self.status not in (CaptureStatus.UNSUPPORTED, CaptureStatus.FAILED):
                    self.status = CaptureStatus.FAILED
                self._stop_event.set()
                raise
            self.status = CaptureStatus.RUNNING
            self.start_time = time.time()
            self.stop_time = None

            logger.info("TRINETRA Monitoring (%s) started in mode: %s", self.session_id, config.mode.value)

        self._broadcast_event(
            MonitoringEventType.MONITORING_STARTED,
            {
                "session_id": self.session_id,
                "mode": config.mode.value,
                "interface": config.interface,
                "pcap_path": config.pcap_path,
                "window_size": config.window_size,
                "stride": config.stride,
                "live_shadow_authorized": self._live_shadow_authorized,
                "safe_mode": True,
            },
            severity="INFO",
        )

        return self.get_status()

    def stop_monitoring(self) -> dict[str, Any]:
        """Stop current monitoring session and flush remaining flows."""
        with self._state_lock:
            if self.status in (CaptureStatus.STOPPED, CaptureStatus.IDLE):
                return self.get_status()

            logger.info("Stopping TRINETRA Live Monitoring session...")
            self._stop_event.set()
            self.status = CaptureStatus.STOPPED
            self.stop_time = time.time()
            adapter = self.adapter
            worker = self._worker_thread
            timer = self._timer_thread

        # Outside state lock: stop adapter and join worker threads safely
        if adapter:
            adapter.stop()
        if worker and worker.is_alive():
            worker.join(timeout=2.0)
        if timer and timer.is_alive():
            timer.join(timeout=2.0)

        # Flush remaining active flows upon shutdown
        with self._pipeline_lock:
            if self.flow_aggregator and self.window_engine:
                flushed_flows = self.flow_aggregator.flush_all()
                for flow in flushed_flows:
                    self._record_completed_flow(flow)
                    net_state = self.window_engine.add_flow(flow)
                    if net_state:
                        self._process_network_state(net_state)

                tail_state = self.window_engine.flush_partial_window()
                if tail_state:
                    self._process_network_state(tail_state)

        if self.shadow_wrapper is not None:
            try:
                self.shadow_wrapper.flush_and_wait(timeout=1.5)
            except Exception as exc:
                logger.debug("Shadow wrapper flush on stop ignored: %s", exc)

        self._broadcast_event(
            MonitoringEventType.MONITORING_STOPPED,
            {
                "packets_received": self.total_packets_received,
                "windows_processed": self.total_windows_processed,
                "predictions_generated": self.total_predictions_generated,
            },
            severity="INFO",
        )

        return self.get_status()

    def pause_monitoring(self) -> dict[str, Any]:
        """Pause capture without clearing buffers or flow tables."""
        with self._state_lock:
            if self.status == CaptureStatus.RUNNING:
                if self.adapter:
                    self.adapter.pause()
                self.status = CaptureStatus.PAUSED
                logger.info("Monitoring session paused")

        self._broadcast_event(
            MonitoringEventType.MONITORING_PAUSED,
            {"status": "PAUSED"},
            severity="INFO",
        )
        return self.get_status()

    def resume_monitoring(self) -> dict[str, Any]:
        """Resume paused capture."""
        with self._state_lock:
            if self.status == CaptureStatus.PAUSED:
                if self.adapter:
                    self.adapter.resume()
                self.status = CaptureStatus.RUNNING
                logger.info("Monitoring session resumed")

        self._broadcast_event(
            MonitoringEventType.MONITORING_RESUMED,
            {"status": "RUNNING"},
            severity="INFO",
        )
        return self.get_status()

    # -----------------------------------------------------------------------
    # Ingestion & Worker Loops
    # -----------------------------------------------------------------------

    def _on_packet_received(self, pkt: Any) -> None:
        """Called by the capture adapter on every decoded RawPacketRecord."""
        self.total_packets_received += 1
        try:
            self._packet_queue.put_nowait(pkt)
        except queue.Full:
            self.packet_drops += 1
            # Drop oldest to preserve bounded memory (backpressure)
            try:
                self._packet_queue.get_nowait()
                self._packet_queue.put_nowait(pkt)
            except Exception:
                pass

    def _processing_loop(self) -> None:
        """Worker thread loop consuming packet queue and advancing pipeline."""
        flushed_adapter_tail = False
        while not self._stop_event.is_set():
            try:
                pkt = self._packet_queue.get(timeout=0.1)
                flushed_adapter_tail = False
            except queue.Empty:
                # If a finite PCAP replay adapter completed and queue drained, flush active flows & partial tail cleanly
                if (
                    not flushed_adapter_tail
                    and self.adapter is not None
                    and getattr(self.adapter, "status", None) == CaptureStatus.STOPPED
                ):
                    flushed_adapter_tail = True
                    with self._pipeline_lock:
                        if self.flow_aggregator and self.window_engine:
                            for flow in self.flow_aggregator.flush_all():
                                self._record_completed_flow(flow)
                                ns = self.window_engine.add_flow(flow)
                                if ns is not None:
                                    self._process_network_state(ns)
                            tail_ns = self.window_engine.flush_partial_window()
                            if tail_ns is not None:
                                self._process_network_state(tail_ns)
                continue

            if self.flow_aggregator is None or self.window_engine is None:
                continue

            with self._pipeline_lock:
                t_flow_start = time.perf_counter()
                # Step 1: Real-time flow aggregation
                completed_flows = self.flow_aggregator.process_packet(pkt)
                self._flow_latencies_ms.append((time.perf_counter() - t_flow_start) * 1000.0)

                # Step 2: Feed completed flows into temporal window engine
                for flow in completed_flows:
                    self._record_completed_flow(flow)
                    net_state = self.window_engine.add_flow(flow)
                    if net_state is not None:
                        self._process_network_state(net_state)

    def _expiration_timer_loop(self) -> None:
        """Periodically checks idle timeouts, adapter disconnects, and authorized capture deadline."""
        while not self._stop_event.wait(timeout=1.5):
            if (
                self._authorized_deadline_ts is not None
                and time.time() >= self._authorized_deadline_ts
                and self.status in (CaptureStatus.RUNNING, CaptureStatus.PAUSED, CaptureStatus.DEGRADED)
            ):
                logger.info("Authorized live capture duration expired for %s; stopping cleanly.", self.session_id)
                threading.Thread(target=self.stop_monitoring, daemon=True).start()
                break

            if self.adapter is not None and getattr(self.adapter, "status", None) in (CaptureStatus.FAILED, CaptureStatus.ERROR):
                self.capture_errors += 1
                self._degraded_reason = getattr(self.adapter, "_error_message", None) or "Capture adapter failed"
                self.status = CaptureStatus.FAILED
                self._broadcast_event(
                    MonitoringEventType.ERROR_ALERT,
                    {"session_id": self.session_id, "error": self._degraded_reason, "stage": "CaptureAdapter"},
                    severity="HIGH",
                )
                break

            now = time.time()
            if (now - self._last_resource_check_ts) >= 5.0:
                self._last_resource_check_ts = now
                rg = evaluate_resource_gate(phase="runtime")
                if not rg["passed"] and self.status == CaptureStatus.RUNNING:
                    self._degraded_reason = "; ".join(rg["reasons"])
                    self.status = CaptureStatus.DEGRADED
                elif rg["passed"] and self.status == CaptureStatus.DEGRADED:
                    self._degraded_reason = None
                    self.status = CaptureStatus.RUNNING

            if self.flow_aggregator and self.window_engine and self.status in (CaptureStatus.RUNNING, CaptureStatus.DEGRADED):
                with self._pipeline_lock:
                    expired = self.flow_aggregator.evict_expired()
                    for flow in expired:
                        self._record_completed_flow(flow)
                        net_state = self.window_engine.add_flow(flow)
                        if net_state is not None:
                            self._process_network_state(net_state)

    def _record_completed_flow(self, flow: CompletedFlow) -> None:
        """Store bounded metadata-only flow record summary for real-time Traffic & Topology views."""
        proto_map = {6: "TCP", 17: "UDP", 1: "ICMP"}
        d = flow.to_dict()
        d["protocol_name"] = proto_map.get(int(flow.key.protocol), f"PROTO_{flow.key.protocol}")
        fd = flow.features_dict or {}
        d["flow_bytes_per_s"] = round(float(fd.get("flow_bytes_per_s", 0.0)), 2)
        d["flow_packets_per_s"] = round(float(fd.get("flow_packets_per_s", 0.0)), 2)
        d["syn_flag_cnt"] = int(fd.get("syn_flag_cnt", 0))
        d["ack_flag_cnt"] = int(fd.get("ack_flag_cnt", 0))
        d["rst_flag_cnt"] = int(fd.get("rst_flag_cnt", 0))
        direction = d.get("flow_direction", "OBSERVED_EXTERNAL_PAIR")
        self._direction_counts[direction] = self._direction_counts.get(direction, 0) + 1
        self._recent_flows.append(d)

    def _process_network_state(self, net_state: Any) -> None:
        """Invoke PredictiveService on a completed 280-D Network State vector."""
        if self.config is None:
            return

        self.total_windows_processed += 1
        source_summary = {
            "source_type": "STREAMING_LIVE",
            "effective_timestamp": float(net_state.timestamp),
            "window_size": self.config.window_size,
            "stride": self.config.stride,
        }

        try:
            pred_result = self.predictive_service.execute_from_state(
                current_state=net_state.state_vector,
                horizons=self.config.horizons,
                asset_criticality=self.config.asset_criticality,
                action_safety=self.config.action_safety,
                target_ip=self.config.target_ip,
                top_k=self.config.top_k,
                source_summary=source_summary,
            )

            self.total_predictions_generated += 1
            self._prediction_history.append(pred_result)
            try:
                self._recent_states.append({
                    "timestamp": float(net_state.timestamp),
                    "state_vector": [round(float(v), 6) for v in net_state.state_vector],
                    "source_summary": source_summary,
                })
            except Exception:
                pass

            # Non-intrusive Shadow Intelligence hook: detached PCAP_REPLAY OR authorized LIVE_INTERFACE copy,
            # default-disabled and strictly isolated from production PredictiveTriggerGate & remediation.
            mode_val = getattr(self.config, "mode", None)
            shadow_domain = (
                "pcap_280d"
                if mode_val == CaptureMode.PCAP_REPLAY
                else ("live_280d" if (mode_val == CaptureMode.LIVE_INTERFACE and self._live_shadow_authorized) else None)
            )
            if shadow_domain is not None:
                try:
                    from ..world_model.shadow_intelligence_service import shadow_intelligence_service
                    if shadow_intelligence_service.enabled:
                        sess_id = self.session_id or f"{shadow_domain}_{int(self.start_time or 0)}"
                        src_name = (
                            Path(self.config.pcap_path).name
                            if self.config.pcap_path
                            else f"live:{self.config.interface or 'authorized'}"
                        )
                        shadow_state = (
                            net_state.experimental_state_vector
                            if getattr(net_state, "experimental_state_vector", None) is not None
                            else net_state.state_vector
                        )
                        shadow_intelligence_service.observe_replay_window_nonblocking(
                            state_vector=shadow_state,
                            replay_session_id=sess_id,
                            source_dataset=src_name,
                            domain=shadow_domain,
                            observation_ts=float(net_state.timestamp),
                            live_metadata=getattr(net_state, "flow_metadata", None),
                        )
                except Exception:
                    pass

            # Broadcast prediction event
            self._broadcast_event(
                MonitoringEventType.PREDICTION_GENERATED,
                {
                    "forecast_horizons": pred_result["forecast_horizons"],
                    "trajectory_summary": pred_result.get("trajectory_summary"),
                    "trigger_decision": pred_result["trigger_decision"],
                    "incident_handoff": pred_result["incident_handoff"],
                },
                severity="INFO",
            )

            # Check for significant risk level escalation
            current_risk = pred_result["trajectory_summary"]["aggregate_risk"] if pred_result.get("trajectory_summary") else pred_result["forecast_horizons"][0]["risk_estimate"]["risk_score"]
            if abs(current_risk - self._last_risk_score) >= 0.15:
                self._broadcast_event(
                    MonitoringEventType.RISK_LEVEL_CHANGED,
                    {
                        "previous_risk": round(self._last_risk_score, 4),
                        "new_risk": round(current_risk, 4),
                        "delta": round(current_risk - self._last_risk_score, 4),
                    },
                    severity="WARNING" if current_risk > 0.50 else "INFO",
                )
                self._last_risk_score = current_risk

            # Check for attack stage progression change
            current_stage = pred_result["forecast_horizons"][0]["attack_stage"]["stage"]
            if current_stage != self._last_attack_stage:
                self._broadcast_event(
                    MonitoringEventType.ATTACK_STAGE_CHANGED,
                    {
                        "previous_stage": self._last_attack_stage,
                        "new_stage": current_stage,
                        "supporting_features": pred_result["forecast_horizons"][0]["attack_stage"]["supporting_features"],
                    },
                    severity="HIGH" if current_stage in ["INFILTRATION", "IMPACT"] else "INFO",
                )
                self._last_attack_stage = current_stage

            # Broadcast trigger decision if escalated beyond NO_TRIGGER
            decision = pred_result["trigger_decision"]["decision"]
            if decision in ("HUMAN_REVIEW", "AUTO_TRIGGER"):
                self._broadcast_event(
                    MonitoringEventType.TRIGGER_DECISION,
                    {
                        "decision": decision,
                        "reasons": pred_result["trigger_decision"]["reasons"],
                        "incident_handoff": pred_result["incident_handoff"],
                    },
                    severity="HIGH" if decision == "AUTO_TRIGGER" else "WARNING",
                )

                # Connect to MultiSignalCorrelationEngine + incident & approval store + CyberHeal Commander
                try:
                    from ..incident_approval_store import (
                        IncidentStatus,
                        incident_approval_store,
                    )
                    from ..threat_intel.asset_store import asset_context_store
                    from ..threat_intel.engine import correlation_engine

                    inc_id = pred_result["incident_handoff"].get("incident_id") or f"INC-PRED-{uuid.uuid4().hex[:8].upper()}"
                    flow_meta = dict(getattr(net_state, "flow_metadata", None) or {})
                    recent_f = list(self._recent_flows)[-20:]
                    peer_src_ip = str(recent_f[-1].get("src_ip")) if recent_f and recent_f[-1].get("src_ip") else None
                    peer_dst_ip = str(recent_f[-1].get("dst_ip")) if recent_f and recent_f[-1].get("dst_ip") else None
                    proto_name = str(recent_f[-1].get("protocol_name", "TCP")) if recent_f else "TCP"
                    t_ip = self.config.target_ip or peer_dst_ip or "127.0.0.1"
                    distinct_dsts = len({str(rf.get("dst_ip")) for rf in recent_f if rf.get("dst_ip")})
                    mean_fps = (
                        float(np.mean([float(rf.get("flow_packets_per_s", 0.0) or 0.0) for rf in recent_f]))
                        if recent_f else None
                    )
                    total_ack = sum(int(rf.get("ack_flag_cnt", 0) or 0) for rf in recent_f)
                    total_syn = sum(int(rf.get("syn_flag_cnt", 0) or 0) for rf in recent_f)
                    syn_ack_r = float(total_syn / max(1, total_ack)) if recent_f else None
                    h_res_map = {
                        int(fh["horizon"]): float((fh.get("risk_estimate") or {}).get("risk_score", current_risk))
                        for fh in (pred_result.get("forecast_horizons") or [])
                    }
                    assessment = correlation_engine.correlate_event(
                        target_ip=t_ip,
                        timestamp=float(net_state.timestamp),
                        protocol=proto_name,
                        horizon_residuals=h_res_map or None,
                        aggregate_residual=float(current_risk or 0.0),
                        sentinel_detected=bool(current_risk >= 0.65),
                        sentinel_rule_id=f"WM_STAGE_{current_stage}",
                        sentinel_signature=f"WorldModel {current_stage}",
                        sentinel_confidence=min(0.95, float(current_risk or 0.5)),
                        syn_ack_ratio=syn_ack_r,
                        flows_per_sec=mean_fps,
                        distinct_dst_ips=distinct_dsts if distinct_dsts > 0 else None,
                        observable=peer_src_ip or t_ip,
                        metadata={
                            "source": source_summary["source_type"],
                            "source_ip": peer_src_ip,
                            "ipv6_fraction": flow_meta.get("ipv6_fraction", 0.0),
                            "udp_fraction": flow_meta.get("udp_fraction", 0.0),
                            "replay_session_id": self.session_id,
                        },
                    )
                    enriched_meta = {
                        "source": source_summary["source_type"],
                        "flow_metadata": flow_meta,
                        "correlation_case_id": assessment.case_id,
                        "correlation_category": assessment.category.value,
                        "observation_ts": float(net_state.timestamp),
                        "protocol": proto_name,
                        "historical_replay_mode": bool(mode_val == CaptureMode.PCAP_REPLAY),
                    }

                    if decision == "HUMAN_REVIEW":
                        from ..cyberheal.guardian_engine import GuardianSafetyEngine, compute_proposal_hash

                        if current_stage in ("NORMAL", "UNKNOWN"):
                            act_lower, act_upper, rb_act = "monitor_telemetry", "MONITOR_TELEMETRY", "clear_monitor_watch"
                        elif current_stage in ("IMPACT", "DOS", "DDOS") or float(current_risk or 0.0) < 0.80:
                            act_lower, act_upper, rb_act = "rate_limit_ip", "RATE_LIMIT_IP", "remove_rate_limit"
                        else:
                            act_lower, act_upper, rb_act = "block_ip", "BLOCK_IP", "unblock_ip"

                        plan = [{"action": act_lower, "target": t_ip, "status": "PENDING"}]
                        rollback = [{"action": rb_act, "target": t_ip}]
                        asset = asset_context_store.get_asset(t_ip)
                        crit = asset.criticality.value if asset else (self.config.asset_criticality if self.config else "MEDIUM")
                        conf_proxy = max(0.75, float(current_risk or 0.75))
                        gdec = GuardianSafetyEngine().evaluate_proposal(
                            proposal_id=f"PROP-{inc_id}",
                            incident_id=inc_id,
                            action_type=act_upper,
                            target_asset=t_ip,
                            proposal_hash=compute_proposal_hash(plan),
                            confidence_score=conf_proxy,
                            evidence_count=max(1, len(recent_f)),
                            asset_criticality=crit,
                            action_safety=self.config.action_safety if self.config else "GUARDED",
                            trigger_decision_type="HUMAN_REVIEW",
                        )
                        incident_approval_store.create_incident(
                            incident_id=inc_id,
                            title=f"Predictive Threat: {current_stage} (Risk: {current_risk:.2f})",
                            severity="HIGH" if current_risk >= 0.70 else "MEDIUM",
                            incident_type="PREDICTIVE",
                            source_ip=peer_src_ip,
                            target_ip=t_ip,
                            trace_id=pred_result["incident_handoff"].get("trace_id"),
                            risk_score=current_risk,
                            predicted_stage=current_stage,
                            status=IncidentStatus.PENDING_APPROVAL if gdec.approved_for_pipeline else IncidentStatus.BLOCKED_BY_GUARDIAN,
                            metadata=enriched_meta,
                            source_replay_session=self.session_id,
                        )
                        if gdec.approved_for_pipeline:
                            incident_approval_store.create_approval_request(
                                incident_id=inc_id,
                                remediation_plan=plan,
                                rollback_plan=rollback,
                                risk_score=current_risk,
                                predicted_stage=current_stage,
                                target_ip=t_ip,
                                guardian_assessment={
                                    "approved": True,
                                    "approved_for_pipeline": True,
                                    "final_decision": gdec.final_decision.value,
                                    "risk_score": "LOW",
                                    "confidence": round(conf_proxy, 4),
                                    "policy_version": gdec.policy_version,
                                    "blast_radius": gdec.blast_radius,
                                    "asset_criticality": crit,
                                },
                                reasons=pred_result["trigger_decision"].get("reasons", []),
                                blocking_reasons=pred_result["trigger_decision"].get("blocking_reasons", []),
                            )
                    elif decision == "AUTO_TRIGGER":
                        incident_approval_store.create_incident(
                            incident_id=inc_id,
                            title=f"Auto Predictive Threat: {current_stage} (Risk: {current_risk:.2f})",
                            severity="HIGH",
                            incident_type="PREDICTIVE",
                            source_ip=peer_src_ip,
                            target_ip=t_ip,
                            trace_id=pred_result["incident_handoff"].get("trace_id"),
                            risk_score=current_risk,
                            predicted_stage=current_stage,
                            status=IncidentStatus.INVESTIGATING,
                            metadata=enriched_meta,
                            source_replay_session=self.session_id,
                        )
                        try:
                            from ..agent_orchestrator import commander_agent
                            from ..langgraph_core import AgentState

                            ag_state = AgentState(
                                incident_id=inc_id,
                                alert_payload={
                                    "id": inc_id,
                                    "ip": t_ip,
                                    "source_ip": peer_src_ip,
                                    "title": f"Auto Predictive Threat: {current_stage} (Risk: {current_risk:.2f})",
                                    "severity": "HIGH",
                                    "source": source_summary["source_type"],
                                    "observation_ts": float(net_state.timestamp),
                                    "replay_session_id": self.session_id,
                                    "metadata": enriched_meta,
                                },
                                incident_type="PREDICTIVE",
                                attack_stage=current_stage,
                                trajectory_risk_score=float(current_risk or 0.0),
                                confidence_score=max(0.75, float(current_risk or 0.75)),
                                asset_criticality=self.config.asset_criticality if self.config else "MEDIUM",
                                action_safety=self.config.action_safety if self.config else "SAFE",
                                trigger_decision=dict(pred_result["trigger_decision"]),
                                historical_replay_mode=bool(mode_val == CaptureMode.PCAP_REPLAY),
                            )

                            def _run_ch(st: AgentState = ag_state) -> None:
                                try:
                                    asyncio.run(commander_agent.initiate_response(st))
                                except Exception as _exc:
                                    logger.warning("Async CyberHeal dispatch failed for %s: %s", st.incident_id, _exc)

                            threading.Thread(target=_run_ch, name=f"cyberheal-{inc_id[:8]}", daemon=True).start()
                        except Exception as ch_exc:
                            logger.warning("Could not dispatch AUTO_TRIGGER to CommanderAgent: %s", ch_exc)
                except Exception as exc:
                    logger.warning("Failed to record predictive incident in store: %s", exc)

            # Isolated optional Shadow World Model observer (strictly post-primary, disabled by default)
            if self.shadow_wrapper is not None and getattr(self.shadow_wrapper.config, "enabled", False):
                try:
                    self.shadow_wrapper.observe_primary_result(
                        current_state=net_state.state_vector,
                        horizons=self.config.horizons,
                        delta_t=1.0,
                        primary_result=pred_result,
                        source_label=self.config.mode.value if self.config else "STREAMING",
                    )
                except Exception as shadow_exc:
                    logger.debug("Isolated shadow observer failure ignored: %s", shadow_exc)

        except Exception as exc:
            logger.error("Predictive inference error during live stream: %s", exc)
            self._broadcast_event(
                MonitoringEventType.ERROR_ALERT,
                {"error": str(exc), "stage": "WorldModelInference"},
                severity="HIGH",
            )

    # -----------------------------------------------------------------------
    # Status, Health, & Telemetry Queries
    # -----------------------------------------------------------------------

    def get_status(self) -> dict[str, Any]:
        """Return operational status of the monitoring engine."""
        adapter_stats = self.adapter.get_stats() if self.adapter else {}
        flow_stats = self.flow_aggregator.get_stats() if self.flow_aggregator else {}
        lats = list(self._flow_latencies_ms)
        lat_p50 = round(float(np.percentile(lats, 50)), 4) if lats else None
        lat_p95 = round(float(np.percentile(lats, 95)), 4) if lats else None

        return {
            "status": self.status.value,
            "session_id": self.session_id,
            "mode": self.config.mode.value if self.config else None,
            "interface": self.config.interface if self.config else None,
            "pcap_path": self.config.pcap_path if self.config else None,
            "replay_speed": self.config.replay_speed if self.config else 0.0,
            "bpf_filter": self.config.bpf_filter if self.config else None,
            "window_size": self.config.window_size if self.config else 20,
            "stride": self.config.stride if self.config else 1,
            "horizons": self.config.horizons if self.config else [1, 3, 5],
            "start_time": self.start_time,
            "stop_time": self.stop_time,
            "authorized_expires_at": self._authorized_deadline_ts,
            "live_shadow_authorized": self._live_shadow_authorized,
            "total_packets_received": self.total_packets_received,
            "packet_drops": self.packet_drops,
            "capture_errors": self.capture_errors + int(adapter_stats.get("decode_errors", 0)),
            "degraded_reason": self._degraded_reason,
            "active_flows": flow_stats.get("active_flows", 0),
            "completed_flows": flow_stats.get("total_flows_completed", 0),
            "bytes_observed": flow_stats.get("bytes_observed", adapter_stats.get("bytes_captured", 0)),
            "direction_counts": dict(self._direction_counts),
            "flow_latency_p50_ms": lat_p50,
            "flow_latency_p95_ms": lat_p95,
            "windows_processed": self.total_windows_processed,
            "predictions_generated": self.total_predictions_generated,
            "adapter_stats": adapter_stats,
            "adapter_completed": bool(adapter_stats.get("status") in ("STOPPED", "ERROR", "FAILED", "UNSUPPORTED")),
            "safe_mode": True,
        }

    def get_health(self) -> dict[str, Any]:
        """Return resource utilization and pipeline health metrics."""
        mem_info = self._proc.memory_info()
        cpu_pct = self._proc.cpu_percent(interval=None)

        queue_occupancy = self._packet_queue.qsize()
        queue_pct = (queue_occupancy / self.packet_queue_capacity) * 100.0
        rg = evaluate_resource_gate(phase="runtime")

        is_healthy = bool(
            self.packet_drops == 0
            and queue_pct < 85.0
            and rg["passed"]
            and self.status not in (CaptureStatus.ERROR, CaptureStatus.FAILED, CaptureStatus.DEGRADED)
        )

        return {
            "status": "HEALTHY" if is_healthy else ("DEGRADED" if self.status == CaptureStatus.DEGRADED else "DEGRADED"),
            "is_healthy": is_healthy,
            "memory_rss_bytes": mem_info.rss,
            "memory_rss_mb": round(mem_info.rss / (1024 * 1024), 2),
            "cpu_percent": round(cpu_pct, 1),
            "ram_available_gb": rg["free_ram_gb"],
            "disk_free_gb": rg["free_disk_gb"],
            "packet_queue_size": queue_occupancy,
            "packet_queue_capacity": self.packet_queue_capacity,
            "packet_queue_usage_pct": round(queue_pct, 2),
            "packet_drops": self.packet_drops,
            "capture_errors": self.capture_errors,
            "active_ws_clients": len(self._ws_listeners),
        }

    def get_recent_predictions(self, limit: int = 50) -> list[dict[str, Any]]:
        """Return the most recent prediction results from the ring buffer."""
        lim = max(1, min(limit, len(self._prediction_history)))
        return list(self._prediction_history)[-lim:]

    def get_flow_stats(self) -> dict[str, Any]:
        """Return flow statistics from the active aggregator."""
        if not self.flow_aggregator:
            return {"active_flows": 0, "total_flows_completed": 0}
        return self.flow_aggregator.get_stats()

    def get_recent_flows(self, limit: int = 200) -> list[dict[str, Any]]:
        """Return most recent completed flows observed during live or replay sessions."""
        if not self._recent_flows:
            return []
        lim = max(1, min(limit, len(self._recent_flows)))
        return list(self._recent_flows)[-lim:]

    def get_recent_states(self, limit: int = 50) -> list[dict[str, Any]]:
        """Return most recent 280-D Network State vectors observed."""
        if not self._recent_states:
            return []
        lim = max(1, min(limit, len(self._recent_states)))
        return list(self._recent_states)[-lim:]

    def get_event_history(self, limit: int = 200) -> list[dict[str, Any]]:
        """Return recorded MonitoringEvent dictionaries chronologically descending."""
        if not self._event_history:
            return []
        lim = max(1, min(limit, len(self._event_history)))
        return list(reversed(list(self._event_history)[-lim:]))

    def get_shadow_status(self) -> dict[str, Any]:
        """Return isolated shadow evaluation telemetry without mutating production flows."""
        if self.shadow_wrapper is None:
            return {
                "initialized": False,
                "enabled": False,
                "promotion_status": "EXPERIMENTAL / NOT PROMOTED",
                "active_production_checkpoint": "artifacts/world_model/best_model.pt",
                "stats": {
                    "total_primary_executions": self.total_predictions_generated,
                    "total_shadow_executions": 0,
                    "total_shadow_errors": 0,
                    "dropped_evaluations": 0,
                    "delayed_evaluations": 0,
                    "queue_depth": 0,
                    "aligned_comparisons": 0,
                },
                "recent_comparisons": [],
                "recent_alignments": [],
            }
        telemetry = self.shadow_wrapper.get_shadow_telemetry()
        telemetry["initialized"] = True
        return telemetry

    def enable_shadow_evaluation(
        self,
        async_mode: bool = True,
        max_queue_size: int = 256,
    ) -> dict[str, Any]:
        """Enable optional non-blocking Candidate C shadow evaluation for authorized replay/monitoring."""
        from ..world_model.shadow_wrapper import OptimizedShadowWorldModelWrapper, ShadowConfig

        if self.shadow_wrapper is None:
            self.shadow_wrapper = OptimizedShadowWorldModelWrapper(
                primary_service=self.predictive_service,
                config=ShadowConfig(
                    enabled=True,
                    async_mode=async_mode,
                    max_queue_size=max_queue_size,
                    log_shadow_predictions=True,
                ),
            )
        else:
            self.shadow_wrapper.config.async_mode = async_mode
            self.shadow_wrapper.enable()
        return self.get_shadow_status()

    def disable_shadow_evaluation(self) -> dict[str, Any]:
        """Disable Candidate C shadow evaluation cleanly."""
        if self.shadow_wrapper is not None:
            self.shadow_wrapper.disable()
            self.shadow_wrapper.flush_and_wait(timeout=1.0)
        return self.get_shadow_status()

    # -----------------------------------------------------------------------
    # WebSocket Event Pub-Sub
    # -----------------------------------------------------------------------

    def register_ws_listener(self, q: asyncio.Queue[MonitoringEvent]) -> None:
        """Register a connected WebSocket client event queue."""
        with self._listeners_lock:
            self._ws_listeners.add(q)
            logger.info("Registered WebSocket listener (active: %d)", len(self._ws_listeners))

    def unregister_ws_listener(self, q: asyncio.Queue[MonitoringEvent]) -> None:
        """Unregister a disconnected WebSocket client."""
        with self._listeners_lock:
            self._ws_listeners.discard(q)
            logger.info("Unregistered WebSocket listener (remaining: %d)", len(self._ws_listeners))

    def _broadcast_event(
        self,
        event_type: MonitoringEventType,
        data: dict[str, Any],
        severity: str = "INFO",
    ) -> None:
        """Non-blocking distribution of events with session_id & monotonic seq to WS queues."""
        with self._listeners_lock:
            self._event_seq += 1
            seq_num = self._event_seq
            event = MonitoringEvent(
                event_type=event_type,
                data=data,
                timestamp=time.time(),
                severity=severity,
                session_id=self.session_id,
                seq=seq_num,
            )
            self._event_history.append(event.to_dict())
            listeners = list(self._ws_listeners)

        for q in listeners:
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                # Drop oldest event to protect slow clients from memory buildup
                try:
                    q.get_nowait()
                    q.put_nowait(event)
                except Exception:
                    pass


# Global singleton instance for easy import into FastAPI routers
live_monitoring_service = LiveMonitoringService()
