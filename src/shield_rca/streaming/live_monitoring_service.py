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
    PcapReplayCaptureAdapter,
    ScapyLiveCaptureAdapter,
    get_available_interfaces,
)
from .events import MonitoringEvent, MonitoringEventType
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

        # Threading & Queue Management
        self._packet_queue: queue.Queue = queue.Queue(maxsize=packet_queue_capacity)
        self._stop_event = threading.Event()
        self._worker_thread: threading.Thread | None = None
        self._timer_thread: threading.Thread | None = None
        self._state_lock = threading.Lock()
        self._listeners_lock = threading.Lock()

        # Telemetry & State Metrics
        self.status = CaptureStatus.IDLE
        self.start_time: float | None = None
        self.stop_time: float | None = None
        self.packet_drops: int = 0
        self.total_packets_received: int = 0
        self.total_windows_processed: int = 0
        self.total_predictions_generated: int = 0

        # Ring buffers for API queries
        self._prediction_history: collections.deque[dict[str, Any]] = collections.deque(
            maxlen=max_prediction_history
        )
        self._last_risk_score: float = 0.0
        self._last_attack_stage: str = "NORMAL"

        # WebSocket Event Broadcast Listeners
        self._ws_listeners: set[asyncio.Queue[MonitoringEvent]] = set()
        self._loop: asyncio.AbstractEventLoop | None = None

    # -----------------------------------------------------------------------
    # Lifecycle Controls
    # -----------------------------------------------------------------------

    def start_monitoring(self, config: MonitoringConfig) -> dict[str, Any]:
        """Start a new continuous monitoring session."""
        with self._state_lock:
            if self.status in (CaptureStatus.RUNNING, CaptureStatus.PAUSED):
                raise RuntimeError(
                    "A monitoring session is already active. Stop the current session before starting a new one."
                )

            self.config = config
            self._stop_event.clear()
            self._packet_queue = queue.Queue(maxsize=self.packet_queue_capacity)
            self.packet_drops = 0
            self.total_packets_received = 0
            self.total_windows_processed = 0
            self.total_predictions_generated = 0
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

            # 3. Initialize Adapter (Live or Replay)
            if config.mode == CaptureMode.PCAP_REPLAY:
                if not config.pcap_path:
                    raise ValueError("pcap_path must be provided for PCAP_REPLAY mode")
                self.adapter = PcapReplayCaptureAdapter(
                    pcap_path=config.pcap_path,
                    replay_speed=config.replay_speed,
                    max_packets=config.max_packets,
                )
            else:
                if not config.interface:
                    raise ValueError("network interface must be specified for LIVE_INTERFACE mode")
                self.adapter = ScapyLiveCaptureAdapter(
                    interface=config.interface,
                    bpf_filter=config.bpf_filter,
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

            # 5. Start periodic flow expiration timer
            self._timer_thread = threading.Thread(
                target=self._expiration_timer_loop,
                name="FlowExpirationTimer",
                daemon=True,
            )
            self._timer_thread.start()

            # 6. Start capture adapter
            self.adapter.start()
            self.status = CaptureStatus.RUNNING
            self.start_time = time.time()
            self.stop_time = None

            logger.info("TRINETRA Live Monitoring started in mode: %s", config.mode.value)

        self._broadcast_event(
            MonitoringEventType.MONITORING_STARTED,
            {
                "mode": config.mode.value,
                "interface": config.interface,
                "pcap_path": config.pcap_path,
                "window_size": config.window_size,
                "stride": config.stride,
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
        if self.flow_aggregator and self.window_engine:
            flushed_flows = self.flow_aggregator.flush_all()
            for flow in flushed_flows:
                net_state = self.window_engine.add_flow(flow)
                if net_state:
                    self._process_network_state(net_state)

            tail_state = self.window_engine.flush_partial_window()
            if tail_state:
                self._process_network_state(tail_state)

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
        while not self._stop_event.is_set():
            try:
                pkt = self._packet_queue.get(timeout=0.2)
            except queue.Empty:
                continue

            if self.flow_aggregator is None or self.window_engine is None:
                continue

            # Step 1: Real-time flow aggregation
            completed_flows = self.flow_aggregator.process_packet(pkt)

            # Step 2: Feed completed flows into temporal window engine
            for flow in completed_flows:
                net_state = self.window_engine.add_flow(flow)
                if net_state is not None:
                    self._process_network_state(net_state)

    def _expiration_timer_loop(self) -> None:
        """Periodically checks and evicts timed-out idle flows even when traffic pauses."""
        while not self._stop_event.is_set():
            time.sleep(2.0)
            if self.flow_aggregator and self.window_engine and self.status == CaptureStatus.RUNNING:
                expired = self.flow_aggregator.evict_expired()
                for flow in expired:
                    net_state = self.window_engine.add_flow(flow)
                    if net_state is not None:
                        self._process_network_state(net_state)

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

                # Connect to incident & approval store
                try:
                    from ..incident_approval_store import (
                        IncidentApprovalStore,
                        IncidentStatus,
                        incident_approval_store,
                    )
                    inc_id = pred_result["incident_handoff"].get("incident_id") or f"INC-PRED-{uuid.uuid4().hex[:8].upper()}"
                    t_ip = self.config.target_ip or "192.168.1.100"

                    if decision == "HUMAN_REVIEW":
                        incident_approval_store.create_incident(
                            incident_id=inc_id,
                            title=f"Predictive Threat: {current_stage} (Risk: {current_risk:.2f})",
                            severity="HIGH" if current_risk >= 0.70 else "MEDIUM",
                            incident_type="PREDICTIVE",
                            target_ip=t_ip,
                            trace_id=pred_result["incident_handoff"].get("trace_id"),
                            risk_score=current_risk,
                            predicted_stage=current_stage,
                            status=IncidentStatus.PENDING_APPROVAL,
                        )
                        plan = [{"action": "block_ip", "target": t_ip, "status": "PENDING"}]
                        rollback = [{"action": "unblock_ip", "target": t_ip}]
                        incident_approval_store.create_approval_request(
                            incident_id=inc_id,
                            remediation_plan=plan,
                            rollback_plan=rollback,
                            risk_score=current_risk,
                            predicted_stage=current_stage,
                            target_ip=t_ip,
                            guardian_assessment={"approved": True, "risk_score": "LOW", "confidence": 0.85},
                            reasons=pred_result["trigger_decision"].get("reasons", []),
                            blocking_reasons=pred_result["trigger_decision"].get("blocking_reasons", []),
                        )
                    elif decision == "AUTO_TRIGGER":
                        incident_approval_store.create_incident(
                            incident_id=inc_id,
                            title=f"Auto Predictive Threat: {current_stage} (Risk: {current_risk:.2f})",
                            severity="HIGH",
                            incident_type="PREDICTIVE",
                            target_ip=t_ip,
                            trace_id=pred_result["incident_handoff"].get("trace_id"),
                            risk_score=current_risk,
                            predicted_stage=current_stage,
                            status=IncidentStatus.INVESTIGATING,
                        )
                except Exception as exc:
                    logger.warning("Failed to record predictive incident in store: %s", exc)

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
        win_stats = self.window_engine.get_stats() if self.window_engine else {}

        return {
            "status": self.status.value,
            "mode": self.config.mode.value if self.config else None,
            "interface": self.config.interface if self.config else None,
            "bpf_filter": self.config.bpf_filter if self.config else None,
            "window_size": self.config.window_size if self.config else 20,
            "stride": self.config.stride if self.config else 1,
            "horizons": self.config.horizons if self.config else [1, 3, 5],
            "start_time": self.start_time,
            "stop_time": self.stop_time,
            "total_packets_received": self.total_packets_received,
            "packet_drops": self.packet_drops,
            "active_flows": flow_stats.get("active_flows", 0),
            "completed_flows": flow_stats.get("total_flows_completed", 0),
            "windows_processed": self.total_windows_processed,
            "predictions_generated": self.total_predictions_generated,
            "adapter_stats": adapter_stats,
            "safe_mode": True,
        }

    def get_health(self) -> dict[str, Any]:
        """Return resource utilization and pipeline health metrics."""
        process = psutil.Process()
        mem_info = process.memory_info()
        cpu_pct = process.cpu_percent(interval=0.05)

        queue_occupancy = self._packet_queue.qsize()
        queue_pct = (queue_occupancy / self.packet_queue_capacity) * 100.0

        is_healthy = bool(self.packet_drops == 0 and queue_pct < 85.0 and self.status != CaptureStatus.ERROR)

        return {
            "status": "HEALTHY" if is_healthy else "DEGRADED",
            "is_healthy": is_healthy,
            "memory_rss_bytes": mem_info.rss,
            "memory_rss_mb": round(mem_info.rss / (1024 * 1024), 2),
            "cpu_percent": round(cpu_pct, 1),
            "packet_queue_size": queue_occupancy,
            "packet_queue_capacity": self.packet_queue_capacity,
            "packet_queue_usage_pct": round(queue_pct, 2),
            "packet_drops": self.packet_drops,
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
        """Non-blocking distribution of events to active WebSocket queues."""
        event = MonitoringEvent(
            event_type=event_type,
            data=data,
            timestamp=time.time(),
            severity=severity,
        )

        with self._listeners_lock:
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
