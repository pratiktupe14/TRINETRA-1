"""Modular Packet Capture Engine for TRINETRA Continuous Monitoring.

Provides:
- BaseCaptureAdapter: Abstract adapter interface for live/replay capture backends.
- ScapyLiveCaptureAdapter: Live network interface capture using Scapy AsyncSniffer.
- PcapReplayCaptureAdapter: Deterministic local PCAP file replay into the streaming engine.
- Interface discovery and permission/authorization checks.
"""

from __future__ import annotations

import logging
import threading
import time
from abc import ABC, abstractmethod
from collections.abc import Callable
from enum import Enum
from pathlib import Path
from typing import Any

from ..telemetry.pcap_parser import (
    RawPacketRecord,
    _decode_packet,
    iter_packets,
)

logger = logging.getLogger(__name__)


class CaptureStatus(str, Enum):
    """Lifecycle status of a capture session."""

    IDLE = "IDLE"
    STARTING = "STARTING"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    STOPPED = "STOPPED"
    UNSUPPORTED = "UNSUPPORTED"
    DEGRADED = "DEGRADED"
    FAILED = "FAILED"
    ERROR = "ERROR"


class CaptureMode(str, Enum):
    """Operational mode of the capture adapter."""

    LIVE_INTERFACE = "LIVE_INTERFACE"
    PCAP_REPLAY = "PCAP_REPLAY"


def get_available_interfaces() -> list[dict[str, Any]]:
    """Enumerate network interfaces detected by the operating system."""
    interfaces: list[dict[str, Any]] = []
    try:
        from scapy.all import conf

        for iface_key, iface_obj in conf.ifaces.items():
            name = getattr(iface_obj, "name", str(iface_key))
            description = getattr(iface_obj, "description", "")
            ip = getattr(iface_obj, "ip", "")
            mac = getattr(iface_obj, "mac", "")
            interfaces.append({
                "id": str(iface_key),
                "name": str(name),
                "description": str(description),
                "ip": str(ip),
                "mac": str(mac),
            })
    except Exception as exc:
        logger.warning("Failed to list interfaces with Scapy: %s", exc)

    return interfaces


class BaseCaptureAdapter(ABC):
    """Abstract base class for packet capture adapters."""

    def __init__(self) -> None:
        self.status = CaptureStatus.IDLE
        self._callback: Callable[[RawPacketRecord], None] | None = None
        self._error_message: str | None = None
        self.packets_captured: int = 0
        self.bytes_captured: int = 0
        self.decode_errors: int = 0
        self.start_time: float | None = None
        self.stop_time: float | None = None
        self._lock = threading.Lock()

    def set_packet_callback(self, callback: Callable[[RawPacketRecord], None]) -> None:
        """Register consumer callback invoked for each decoded RawPacketRecord."""
        self._callback = callback

    @abstractmethod
    def start(self) -> None:
        """Start packet capture in background."""

    @abstractmethod
    def stop(self) -> None:
        """Stop packet capture cleanly."""

    def pause(self) -> None:
        """Pause capture: packets will be dropped or ignored while paused."""
        with self._lock:
            if self.status == CaptureStatus.RUNNING:
                self.status = CaptureStatus.PAUSED
                logger.info("Capture adapter paused")

    def resume(self) -> None:
        """Resume capture."""
        with self._lock:
            if self.status == CaptureStatus.PAUSED:
                self.status = CaptureStatus.RUNNING
                logger.info("Capture adapter resumed")

    @property
    def is_running(self) -> bool:
        return self.status == CaptureStatus.RUNNING

    @property
    def is_paused(self) -> bool:
        return self.status == CaptureStatus.PAUSED

    def get_stats(self) -> dict[str, Any]:
        """Return runtime statistics for telemetry monitoring."""
        now = time.time()
        elapsed = 0.0
        if self.start_time:
            end = self.stop_time or now
            elapsed = max(0.0, end - self.start_time)

        pkt_rate = (self.packets_captured / elapsed) if elapsed > 0 else 0.0
        byte_rate = (self.bytes_captured / elapsed) if elapsed > 0 else 0.0

        return {
            "status": self.status.value,
            "packets_captured": self.packets_captured,
            "bytes_captured": self.bytes_captured,
            "decode_errors": self.decode_errors,
            "elapsed_seconds": round(elapsed, 2),
            "packet_rate_pps": round(pkt_rate, 2),
            "byte_rate_bps": round(byte_rate, 2),
            "error_message": self._error_message,
        }


class ScapyLiveCaptureAdapter(BaseCaptureAdapter):
    """Live network packet sniffer using Scapy's AsyncSniffer (IPv4 + IPv6 metadata-only)."""

    def __init__(
        self,
        interface: str,
        bpf_filter: str = "ip or ip6",
        max_packets: int | None = None,
        allowed_protocols: tuple[int, ...] = (1, 6, 17),
        allowed_versions: tuple[int, ...] = (4, 6),
    ) -> None:
        super().__init__()
        self.interface = interface
        self.bpf_filter = bpf_filter
        self.max_packets = max_packets
        self.allowed_protocols = frozenset(allowed_protocols)
        self.allowed_versions = frozenset(allowed_versions)
        self._sniffer: Any = None

    def start(self) -> None:
        with self._lock:
            if self.status in (CaptureStatus.RUNNING, CaptureStatus.PAUSED):
                logger.warning("Capture session already active")
                return

            try:
                from scapy.all import AsyncSniffer, conf
                from .live_capture_governance import get_available_interfaces_detailed, probe_capture_readiness

                # Validate interface exists across Scapy & OS psutil adapters
                detailed = get_available_interfaces_detailed()
                valid_ifaces = (
                    list(conf.ifaces.keys())
                    + [getattr(iface, "name", "") for iface in conf.ifaces.values()]
                    + [a["name"] for a in detailed]
                    + [a["id"] for a in detailed]
                )
                if self.interface not in valid_ifaces:
                    raise ValueError(
                        f"Selected network interface '{self.interface}' is not recognized. "
                        f"Available interfaces: {[a['name'] for a in detailed[:5]]}"
                    )

                readiness = probe_capture_readiness()
                if not readiness.get("live_capture_ready"):
                    self.status = CaptureStatus.UNSUPPORTED
                    self._error_message = "; ".join(readiness.get("blockers") or ["Live capture prerequisites not met"])
                    raise RuntimeError(self._error_message)

                logger.info(
                    "Starting passive metadata-only capture on '%s' (BPF: '%s')",
                    self.interface,
                    self.bpf_filter,
                )

                self._sniffer = AsyncSniffer(
                    iface=self.interface,
                    filter=self.bpf_filter,
                    prn=self._on_packet,
                    store=False,  # Zero-memory overhead: never accumulate raw packet objects
                )
                self._sniffer.start()
                self.status = CaptureStatus.RUNNING
                self.start_time = time.time()
                self.stop_time = None
                self._error_message = None
            except Exception as exc:
                if self.status != CaptureStatus.UNSUPPORTED:
                    self.status = CaptureStatus.ERROR
                self._error_message = str(exc)
                logger.error("Failed to start Scapy live capture: %s", exc)
                raise RuntimeError(
                    f"Live packet capture failed to start on interface '{self.interface}': {exc}."
                ) from exc

    def _on_packet(self, pkt: Any) -> None:
        if self.status != CaptureStatus.RUNNING:
            return

        try:
            from .live_capture_governance import strip_to_safe_metadata

            raw_record = _decode_packet(pkt, self.allowed_protocols, self.allowed_versions)
            if raw_record is None:
                self.decode_errors += 1
                return
            record = strip_to_safe_metadata(raw_record)

            self.packets_captured += 1
            self.bytes_captured += record.ip_length

            if self._callback:
                self._callback(record)

            if self.max_packets and self.packets_captured >= self.max_packets:
                logger.info("Reached packet limit (%d); stopping capture", self.max_packets)
                threading.Thread(target=self.stop, daemon=True).start()
        except Exception as exc:
            self.decode_errors += 1
            logger.debug("Packet decoding error: %s", exc)

    def stop(self) -> None:
        with self._lock:
            if self.status == CaptureStatus.STOPPED or self._sniffer is None:
                return

            try:
                if self._sniffer and getattr(self._sniffer, "running", False):
                    self._sniffer.stop()
                self.status = CaptureStatus.STOPPED
                self.stop_time = time.time()
                logger.info(
                    "Stopped live packet capture (captured %d packets, %d bytes)",
                    self.packets_captured,
                    self.bytes_captured,
                )
            except Exception as exc:
                logger.error("Error stopping live capture: %s", exc)
                self.status = CaptureStatus.ERROR
                self._error_message = str(exc)


class PcapReplayCaptureAdapter(BaseCaptureAdapter):
    """Deterministic PCAP file replayer into the streaming engine."""

    def __init__(
        self,
        pcap_path: Path | str,
        replay_speed: float = 0.0,  # 0.0 = instant/fastest; 1.0 = real-time delta; >0 = delay factor
        loop: bool = False,
        max_packets: int | None = None,
        max_delay_per_packet_s: float = 0.02,
    ) -> None:
        super().__init__()
        self.pcap_path = Path(pcap_path)
        if not self.pcap_path.exists():
            raise FileNotFoundError(f"PCAP file not found: {self.pcap_path}")

        self.replay_speed = max(0.0, float(replay_speed))
        self.loop = loop
        self.max_packets = max_packets
        self.max_delay_per_packet_s = max_delay_per_packet_s

        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        with self._lock:
            if self.status in (CaptureStatus.RUNNING, CaptureStatus.PAUSED):
                logger.warning("Replay session already active")
                return

            self._stop_event.clear()
            self.status = CaptureStatus.RUNNING
            self.start_time = time.time()
            self.stop_time = None
            self._error_message = None

            self._thread = threading.Thread(
                target=self._worker,
                name="PcapReplayWorker",
                daemon=True,
            )
            self._thread.start()
            logger.info("Started PCAP replay from %s", self.pcap_path)

    def _worker(self) -> None:
        last_pkt_ts: float | None = None

        try:
            while not self._stop_event.is_set():
                for record in iter_packets(self.pcap_path):
                    if self._stop_event.is_set():
                        break

                    # Handle pause state
                    while self.status == CaptureStatus.PAUSED and not self._stop_event.is_set():
                        time.sleep(0.05)

                    if self._stop_event.is_set():
                        break

                    # Timing delay simulation if replay_speed > 0
                    if self.replay_speed > 0 and last_pkt_ts is not None:
                        delta = max(0.0, record.timestamp - last_pkt_ts) * self.replay_speed
                        delay = min(delta, self.max_delay_per_packet_s)
                        if delay > 0.001:
                            time.sleep(delay)

                    last_pkt_ts = record.timestamp
                    self.packets_captured += 1
                    self.bytes_captured += record.ip_length

                    if self._callback:
                        self._callback(record)

                    if self.max_packets and self.packets_captured >= self.max_packets:
                        self._stop_event.set()
                        break

                if not self.loop or self._stop_event.is_set():
                    break
        except Exception as exc:
            logger.error("PCAP replay error: %s", exc)
            self.status = CaptureStatus.ERROR
            self._error_message = str(exc)
            return

        with self._lock:
            if self.status != CaptureStatus.ERROR:
                self.status = CaptureStatus.STOPPED
                self.stop_time = time.time()
        logger.info("PCAP replay finished (emitted %d packets)", self.packets_captured)

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)

        with self._lock:
            self.status = CaptureStatus.STOPPED
            self.stop_time = time.time()


class FixturePacketInjectionAdapter(BaseCaptureAdapter):
    """Offline deterministic packet-record injector for Stage-A live pipeline validation."""

    def __init__(
        self,
        records: list[RawPacketRecord],
        *,
        pace_seconds: float = 0.0,
        simulate_disconnect_after: int | None = None,
    ) -> None:
        super().__init__()
        self.records = list(records)
        self.pace_seconds = max(0.0, float(pace_seconds))
        self.simulate_disconnect_after = simulate_disconnect_after
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        with self._lock:
            self._stop_event.clear()
            self.status = CaptureStatus.RUNNING
            self.start_time = time.time()
            self.stop_time = None
            self._error_message = None
            self._thread = threading.Thread(target=self._run, name="FixtureLiveInjector", daemon=True)
            self._thread.start()

    def _run(self) -> None:
        from .live_capture_governance import strip_to_safe_metadata

        try:
            for idx, rec in enumerate(self.records):
                if self._stop_event.is_set():
                    break
                while self.status == CaptureStatus.PAUSED and not self._stop_event.is_set():
                    time.sleep(0.02)
                if self.simulate_disconnect_after is not None and idx >= self.simulate_disconnect_after:
                    raise OSError("Simulated interface disconnect")
                safe_rec = strip_to_safe_metadata(rec)
                self.packets_captured += 1
                self.bytes_captured += safe_rec.ip_length
                if self._callback:
                    self._callback(safe_rec)
                if self.pace_seconds > 0:
                    time.sleep(self.pace_seconds)
            with self._lock:
                if self.status not in (CaptureStatus.FAILED, CaptureStatus.ERROR):
                    self.status = CaptureStatus.STOPPED
                    self.stop_time = time.time()
        except Exception as exc:
            with self._lock:
                self.status = CaptureStatus.FAILED
                self._error_message = str(exc)
                self.stop_time = time.time()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        with self._lock:
            if self.status not in (CaptureStatus.FAILED, CaptureStatus.ERROR):
                self.status = CaptureStatus.STOPPED
            self.stop_time = time.time()

