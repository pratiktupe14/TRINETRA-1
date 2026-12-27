"""Real-Time Online Flow Aggregator for Streaming Telemetry.

Consumes decoded RawPacketRecord streams in real-time, aggregates bidirectional
conversations into FlowRecord objects, enforces active/idle timeouts, bounds memory
growth, and extracts canonical 78-feature vectors ready for temporal windowing.
"""

from __future__ import annotations

import collections
import logging
import socket
import threading
import time
from dataclasses import dataclass
from typing import Any

import numpy as np
import psutil

from ..telemetry.feature_schema import CANONICAL_FEATURE_DIM, CANONICAL_FEATURES
from ..telemetry.flow_aggregator import (
    FlowKey,
    FlowRecord,
    _FLAG_FIN,
    _FLAG_RST,
)
from ..telemetry.flow_features import (
    MIN_STABLE_FLOW_DURATION_US,
    extract_flow_features,
    stabilize_flow_feature_dict,
)
from ..telemetry.pcap_parser import RawPacketRecord

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class CompletedFlow:
    """Production container for a finalized network flow with 78 canonical features."""

    flow_id: str
    key: FlowKey
    flow_start_time: float
    flow_end_time: float
    duration_s: float
    packet_count: int
    byte_count: int
    features_dict: dict[str, Any]
    canonical_vector: np.ndarray  # Shape: (78,) float32
    flow_direction: str = "OBSERVED_BIDIR"
    termination_status: str = "IDLE_TIMEOUT"
    ip_version: int = 4
    disordered_packets: int = 0
    payload_stripped: bool = True
    experimental_vector: np.ndarray | None = None
    rate_stabilized: bool = False

    def to_dict(self) -> dict[str, Any]:
        """Convert flow summary to JSON-serializable metadata-only dictionary."""
        return {
            "flow_id": self.flow_id,
            "src_ip": self.key.src_ip,
            "dst_ip": self.key.dst_ip,
            "src_port": self.key.src_port,
            "dst_port": self.key.dst_port,
            "protocol": self.key.protocol,
            "flow_start_time": float(self.flow_start_time),
            "flow_end_time": float(self.flow_end_time),
            "duration_s": float(self.duration_s),
            "packet_count": self.packet_count,
            "byte_count": self.byte_count,
            "flow_direction": self.flow_direction,
            "termination_status": self.termination_status,
            "ip_version": self.ip_version,
            "disordered_packets": self.disordered_packets,
            "payload_stripped": self.payload_stripped,
        }


class RealtimeFlowAggregator:
    """Stateful, thread-safe real-time flow aggregator with bounded memory."""

    def __init__(
        self,
        idle_timeout_s: float = 30.0,
        active_timeout_s: float = 120.0,
        max_active_flows: int = 10_000,
        tcp_close_policy: str = "rst_or_timeout",
        min_duration_us: float | None = None,
    ) -> None:
        self.idle_timeout_s = max(0.01, float(idle_timeout_s))
        self.active_timeout_s = max(0.01, float(active_timeout_s))
        self.max_active_flows = max(1, int(max_active_flows))
        self.tcp_close_policy = tcp_close_policy
        self.min_duration_us = min_duration_us

        self._active_flows: dict[FlowKey, FlowRecord] = {}
        self._flow_counter: int = 0
        self._total_packets_processed: int = 0
        self._total_flows_completed: int = 0
        self._evictions_forced: int = 0
        self._evictions_idle: int = 0
        self._tcp_flows: int = 0
        self._udp_flows: int = 0
        self._icmp_flows: int = 0
        self._other_flows: int = 0
        self._ipv4_flows: int = 0
        self._ipv6_flows: int = 0
        self._bytes_observed: int = 0
        self._duplicate_packets: int = 0
        self._disordered_packets: int = 0
        self._recent_pkt_fps: collections.deque[tuple[Any, ...]] = collections.deque(maxlen=4096)
        self._recent_pkt_fp_set: set[tuple[Any, ...]] = set()
        self._local_ips: frozenset[str] = self._detect_local_ips()
        self._lock = threading.Lock()

    @staticmethod
    def _detect_local_ips() -> frozenset[str]:
        ips: set[str] = {"127.0.0.1", "::1"}
        try:
            for addrs in psutil.net_if_addrs().values():
                for a in addrs:
                    if a.family in (socket.AF_INET, socket.AF_INET6):
                        ips.add(str(a.address).split("%")[0])
        except Exception:
            pass
        return frozenset(ips)

    def _infer_direction(self, src_ip: str, dst_ip: str) -> str:
        s_loc = src_ip in self._local_ips
        d_loc = dst_ip in self._local_ips
        if s_loc and d_loc:
            return "LOCAL_INTERNAL"
        if s_loc:
            return "LOCAL_OUTBOUND"
        if d_loc:
            return "LOCAL_INBOUND"
        return "OBSERVED_EXTERNAL_PAIR"

    def process_packet(self, pkt: RawPacketRecord) -> list[CompletedFlow]:
        """Process a single packet and return any flows completed by this packet."""
        completed: list[CompletedFlow] = []

        with self._lock:
            self._total_packets_processed += 1
            self._bytes_observed += int(pkt.ip_length)
            fp = (
                pkt.src_ip, pkt.dst_ip, pkt.src_port, pkt.dst_port,
                pkt.protocol, round(float(pkt.timestamp), 6), int(pkt.ip_length), int(pkt.tcp_seq),
            )
            if fp in self._recent_pkt_fp_set:
                self._duplicate_packets += 1
            else:
                if len(self._recent_pkt_fps) == self._recent_pkt_fps.maxlen:
                    ev_fp = self._recent_pkt_fps.popleft()
                    self._recent_pkt_fp_set.discard(ev_fp)
                self._recent_pkt_fps.append(fp)
                self._recent_pkt_fp_set.add(fp)

            fwd_key = FlowKey(
                src_ip=pkt.src_ip,
                dst_ip=pkt.dst_ip,
                src_port=pkt.src_port,
                dst_port=pkt.dst_port,
                protocol=pkt.protocol,
            )
            bwd_key = FlowKey(
                src_ip=pkt.dst_ip,
                dst_ip=pkt.src_ip,
                src_port=pkt.dst_port,
                dst_port=pkt.src_port,
                protocol=pkt.protocol,
            )

            # Match bidirectional flow key
            if fwd_key in self._active_flows:
                fkey = fwd_key
                is_fwd = True
            elif bwd_key in self._active_flows:
                fkey = bwd_key
                is_fwd = False
            else:
                fkey = fwd_key
                is_fwd = True

            # Check if active flow timed out before this packet arrived
            if fkey in self._active_flows:
                existing_flow = self._active_flows[fkey]
                idle_expired = (pkt.timestamp - existing_flow.last_packet_time) > self.idle_timeout_s
                active_expired = (pkt.timestamp - existing_flow.flow_start_time) > self.active_timeout_s

                if idle_expired or active_expired:
                    term = "IDLE_TIMEOUT" if idle_expired else "ACTIVE_TIMEOUT"
                    flow_rec = self._finalize_flow(fkey, termination_status=term)
                    if flow_rec is not None:
                        completed.append(flow_rec)

            # If flow does not exist, check capacity and allocate
            if fkey not in self._active_flows:
                if len(self._active_flows) >= self.max_active_flows:
                    # Evict oldest idle flow to enforce bounded memory
                    oldest_key = min(
                        self._active_flows.keys(),
                        key=lambda k: self._active_flows[k].last_packet_time,
                    )
                    evicted = self._finalize_flow(oldest_key, termination_status="CAPACITY_EVICTED")
                    self._evictions_forced += 1
                    if evicted is not None:
                        completed.append(evicted)

                self._flow_counter += 1
                flow_id = (
                    f"{pkt.src_ip}:{pkt.src_port}-{pkt.dst_ip}:{pkt.dst_port}"
                    f"-{pkt.protocol}-{self._flow_counter}"
                )
                self._active_flows[fkey] = FlowRecord(
                    flow_id=flow_id,
                    key=fkey,
                    flow_start_time=pkt.timestamp,
                    flow_end_time=pkt.timestamp,
                    last_packet_time=pkt.timestamp,
                    active_start=pkt.timestamp,
                    last_active_time=pkt.timestamp,
                )
                is_fwd = True

            # Append packet to flow
            flow = self._active_flows[fkey]
            prev_dis = flow.disordered_packets
            flow.add_packet(pkt, is_forward=is_fwd)
            if flow.disordered_packets > prev_dis:
                self._disordered_packets += 1

            # Check immediate TCP termination flags
            if pkt.protocol == 6:
                should_close = False
                term_reason = "TCP_CLOSE"
                if self.tcp_close_policy == "rst_or_timeout":
                    if pkt.tcp_flags & _FLAG_RST:
                        should_close = True
                        term_reason = "TCP_RST"
                elif self.tcp_close_policy == "fin_and_ack":
                    if flow.fin_seen_fwd and flow.fin_seen_bwd:
                        should_close = True
                        term_reason = "TCP_FIN"

                if should_close:
                    flow_rec = self._finalize_flow(fkey, termination_status=term_reason)
                    if flow_rec is not None:
                        completed.append(flow_rec)

        return completed

    def evict_expired(self, current_time: float | None = None) -> list[CompletedFlow]:
        """Check all active flows against idle/active timeouts and evict completed ones."""
        now = time.time() if current_time is None else current_time
        completed: list[CompletedFlow] = []

        with self._lock:
            for fkey in list(self._active_flows.keys()):
                flow = self._active_flows[fkey]
                idle_expired = (now - flow.last_packet_time) > self.idle_timeout_s
                active_expired = (now - flow.flow_start_time) > self.active_timeout_s

                if idle_expired or active_expired:
                    if idle_expired:
                        self._evictions_idle += 1
                    term = "IDLE_TIMEOUT" if idle_expired else "ACTIVE_TIMEOUT"
                    flow_rec = self._finalize_flow(fkey, termination_status=term)
                    if flow_rec is not None:
                        completed.append(flow_rec)

        return completed

    # Alias for timeout checking
    check_timeouts = evict_expired

    def flush_all(self) -> list[CompletedFlow]:
        """Flush all active flows unconditionally (used on shutdown)."""
        completed: list[CompletedFlow] = []
        with self._lock:
            for fkey in list(self._active_flows.keys()):
                flow_rec = self._finalize_flow(fkey, termination_status="SESSION_FLUSHED")
                if flow_rec is not None:
                    completed.append(flow_rec)
        return completed

    def _finalize_flow(self, fkey: FlowKey, termination_status: str = "IDLE_TIMEOUT") -> CompletedFlow | None:
        """Internal helper to remove FlowRecord, extract features, and build CompletedFlow."""
        if fkey not in self._active_flows:
            return None

        flow = self._active_flows.pop(fkey)
        flow.termination_status = termination_status
        flow.finalise_active_idle()

        # Feature extraction (preserve exact legacy canonical_vector for production unless opted in)
        try:
            feat_dict = extract_flow_features(flow, min_duration_us=self.min_duration_us)
        except Exception as exc:
            logger.error("Feature extraction failed for flow %s: %s", flow.flow_id, exc)
            return None

        # Align to canonical 78 features in exact canonical order
        raw_vec = [float(feat_dict.get(name, 0.0)) for name in CANONICAL_FEATURES]
        canonical_vector = np.array(raw_vec, dtype=np.float32)
        canonical_vector = np.nan_to_num(canonical_vector, nan=0.0, posinf=0.0, neginf=0.0)

        # Physics-grounded 1 us rate-stabilized 78-D vector strictly for isolated experimental models
        stable_dict = stabilize_flow_feature_dict(feat_dict, min_duration_us=MIN_STABLE_FLOW_DURATION_US)
        stable_vec = np.nan_to_num(
            np.array([float(stable_dict.get(name, 0.0)) for name in CANONICAL_FEATURES], dtype=np.float32),
            nan=0.0,
            posinf=0.0,
            neginf=0.0,
        )
        feat_dict["flow_bytes_per_s_stabilized"] = float(stable_dict.get("flow_bytes_per_s", 0.0))
        feat_dict["flow_duration_us_stabilized"] = float(stable_dict.get("flow_duration_us", MIN_STABLE_FLOW_DURATION_US))
        raw_dur_us = float(feat_dict.get("flow_duration_us", 0.0) or 0.0)
        was_stabilized = raw_dur_us < MIN_STABLE_FLOW_DURATION_US

        duration = max(0.0, flow.flow_end_time - flow.flow_start_time)
        all_p = flow.fwd_packets + flow.bwd_packets
        pkt_cnt = len(all_p)
        byte_cnt = sum(p.ip_length for p in all_p)
        ip_ver = int(all_p[0].ip_version) if all_p else 4

        self._total_flows_completed += 1
        if ip_ver == 6:
            self._ipv6_flows += 1
        else:
            self._ipv4_flows += 1
        if flow.key.protocol == 6:
            self._tcp_flows += 1
        elif flow.key.protocol == 17:
            self._udp_flows += 1
        elif flow.key.protocol == 1:
            self._icmp_flows += 1
        else:
            self._other_flows += 1

        return CompletedFlow(
            flow_id=flow.flow_id,
            key=flow.key,
            flow_start_time=flow.flow_start_time,
            flow_end_time=flow.flow_end_time,
            duration_s=duration,
            packet_count=pkt_cnt,
            byte_count=byte_cnt,
            features_dict=feat_dict,
            canonical_vector=canonical_vector,
            flow_direction=self._infer_direction(flow.key.src_ip, flow.key.dst_ip),
            termination_status=termination_status,
            ip_version=ip_ver,
            disordered_packets=flow.disordered_packets,
            payload_stripped=True,
            experimental_vector=stable_vec,
            rate_stabilized=was_stabilized,
        )

    def get_stats(self) -> dict[str, Any]:
        """Return aggregator state and performance metrics."""
        with self._lock:
            return {
                "active_flows": len(self._active_flows),
                "total_packets_processed": self._total_packets_processed,
                "total_flows_completed": self._total_flows_completed,
                "bytes_observed": self._bytes_observed,
                "duplicate_packets": self._duplicate_packets,
                "disordered_packets": self._disordered_packets,
                "max_active_flows": self.max_active_flows,
                "evictions_forced": self._evictions_forced,
                "forced_evictions": self._evictions_forced,
                "evictions_idle": self._evictions_idle,
                "idle_evictions": self._evictions_idle,
                "tcp_flows": self._tcp_flows,
                "udp_flows": self._udp_flows,
                "icmp_flows": self._icmp_flows,
                "other_flows": self._other_flows,
                "ipv4_flows": self._ipv4_flows,
                "ipv6_flows": self._ipv6_flows,
                "idle_timeout_s": self.idle_timeout_s,
                "active_timeout_s": self.active_timeout_s,
            }

