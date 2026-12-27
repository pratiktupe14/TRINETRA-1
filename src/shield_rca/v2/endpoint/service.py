"""Unified Read-Only Endpoint Intelligence Service (Phase 7.1).

Coordinates authorized local collectors, bounded SQLite persistence, causal
anomaly detection, correlation, CyberHeal evidence formatting, and graceful
background polling without mutating host OS state or protected v1.0 artifacts.
"""

from __future__ import annotations

import threading
import time
from typing import Any

from .collectors import (
    FileIntegrityMonitor,
    collect_antivirus_posture,
    collect_device_info,
    collect_firewall_posture,
    collect_installed_software,
    collect_network_connections,
    collect_os_info,
    collect_processes,
    collect_resources,
    collect_security_events,
    collect_services,
    evaluate_system_health,
)
from .correlator import NetworkEndpointCorrelator
from .encoder_anomaly import EndpointAnomalyDetector, EndpointStateEncoder
from .store import EndpointTelemetryStore


class EndpointIntelligenceService:
    """Thread-safe read-only local endpoint intelligence coordinator."""

    def __init__(self, store: EndpointTelemetryStore | None = None) -> None:
        self.store = store or EndpointTelemetryStore()
        self.fim = FileIntegrityMonitor()
        self.encoder = EndpointStateEncoder()
        self.anomaly_detector = EndpointAnomalyDetector()
        self.correlator = NetworkEndpointCorrelator()

        self._lock = threading.RLock()
        self._running = False
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._poll_interval_s = 10.0
        self._last_snapshot_ts: float = 0.0
        self._last_device: dict[str, Any] = {}
        self._last_os: dict[str, Any] = {}
        self._last_resources: dict[str, Any] = {}
        self._last_processes: list[dict[str, Any]] = []
        self._last_services: list[dict[str, Any]] = []
        self._last_connections: list[dict[str, Any]] = []
        self._last_software: list[dict[str, Any]] = []
        self._last_av: dict[str, Any] = {"posture": "UNKNOWN"}
        self._last_fw: dict[str, Any] = {"posture": "UNKNOWN"}
        self._last_health: dict[str, Any] = {"status": "UNKNOWN", "findings": []}
        self._collector_status: dict[str, dict[str, Any]] = {}
        self._prev_pids: set[int] = set()
        self._process_delta: dict[str, list[int]] = {"new": [], "exited": []}

    def collect_once(self) -> dict[str, Any]:
        """Execute one bounded, error-isolated read-only telemetry pass."""
        env_dev = collect_device_info()
        env_os = collect_os_info()
        env_res = collect_resources()
        env_proc = collect_processes()
        env_svc = collect_services()
        env_conn = collect_network_connections()
        env_sw = collect_installed_software()
        env_av = collect_antivirus_posture()
        env_fw = collect_firewall_posture()
        env_ev = collect_security_events()

        all_envs = [env_dev, env_os, env_res, env_proc, env_svc, env_conn, env_sw, env_av, env_fw, env_ev]
        missing: list[str] = []
        col_stat: dict[str, dict[str, Any]] = {}
        for e in all_envs:
            col_stat[e.collector_name] = {
                "status": e.status,
                "permission_status": e.permission_status.value,
                "duration_ms": e.duration_ms,
                "error": e.error,
                "collected_at_ts": e.collected_at_ts,
            }
            missing.extend(e.missing_features)

        dev_data = env_dev.data or {"device_id": "LOCAL-UNKNOWN", "hostname_hash": "00000000"}
        res_data = env_res.data or {}
        health = evaluate_system_health(res_data)
        dev_data["health_status"] = health["status"]
        reg_dev = self.store.register_device(dev_data, capabilities=col_stat)
        device_id = reg_dev["device_id"]

        if res_data:
            self.store.record_resources(device_id, res_data)
            for m in ("cpu_percent", "ram_used_percent"):
                anom = self.anomaly_detector.observe(m, res_data.get(m))
                if anom:
                    self.store.record_anomaly(device_id, anom)

        if env_ev.data:
            self.store.record_security_events(device_id, env_ev.data)

        fim_events = self.fim.scan_all()
        if fim_events:
            self.store.record_fim_events(device_id, fim_events)

        procs = env_proc.data or []
        curr_pids = {int(p["pid"]) for p in procs if p.get("pid") is not None}
        delta = {
            "new": sorted(curr_pids - self._prev_pids)[:50] if self._prev_pids else [],
            "exited": sorted(self._prev_pids - curr_pids)[:50] if self._prev_pids else [],
        }

        encoded = self.encoder.encode(
            device_info=dev_data,
            os_info=env_os.data,
            resources=res_data,
            av_posture=env_av.data,
            fw_posture=env_fw.data,
            missing_features=sorted(set(missing)),
        )

        with self._lock:
            self._last_snapshot_ts = time.time()
            self._last_device = reg_dev
            self._last_os = env_os.data or {}
            self._last_resources = res_data
            self._last_processes = procs
            self._last_services = env_svc.data or []
            self._last_connections = env_conn.data or []
            self._last_software = env_sw.data or []
            self._last_av = env_av.data or {"posture": "UNKNOWN"}
            self._last_fw = env_fw.data or {"posture": "UNKNOWN"}
            self._last_health = health
            self._collector_status = col_stat
            self._prev_pids = curr_pids
            self._process_delta = delta

        return {"device_id": device_id, "health": health, "encoded_state": encoded, "collectors": col_stat}

    def start(self, interval_s: float = 10.0) -> dict[str, Any]:
        with self._lock:
            if self._running:
                return {"status": "ALREADY_RUNNING", "interval_s": self._poll_interval_s}
            self._poll_interval_s = max(5.0, float(interval_s))
            self._stop_event.clear()
            self._running = True

        def _loop():
            while not self._stop_event.is_set():
                try:
                    self.collect_once()
                except Exception:
                    pass
                self._stop_event.wait(self._poll_interval_s)

        self._thread = threading.Thread(target=_loop, daemon=True, name="trinetra-endpoint-poller")
        self._thread.start()
        return {"status": "STARTED", "interval_s": self._poll_interval_s, "read_only": True}

    def stop(self) -> dict[str, Any]:
        with self._lock:
            self._running = False
            self._stop_event.set()
            th = self._thread
        if th is not None and th.is_alive():
            th.join(timeout=3.0)
        return {"status": "STOPPED"}

    def ensure_snapshot(self) -> None:
        if self._last_snapshot_ts == 0.0:
            self.collect_once()

    def get_overview(self) -> dict[str, Any]:
        self.ensure_snapshot()
        with self._lock:
            age_s = round(max(0.0, time.time() - self._last_snapshot_ts), 2) if self._last_snapshot_ts else None
            return {
                "monitoring_active": self._running,
                "read_only": True,
                "safe_mode": True,
                "telemetry_age_s": age_s,
                "stale": bool(age_s is not None and age_s > 60.0),
                "registered_devices_count": len(self.store.list_devices()),
                "device": self._last_device,
                "health": self._last_health,
                "resources": self._last_resources,
                "antivirus_posture": self._last_av,
                "firewall_posture": self._last_fw,
                "process_count": len(self._last_processes),
                "service_count": len(self._last_services),
                "connection_count": len(self._last_connections),
                "anomaly_count": len(self.store.list_anomalies(limit=50)),
                "recent_security_events": self.store.list_security_events(limit=10),
                "collectors": self._collector_status,
            }

    def get_process_tree(self) -> dict[str, Any]:
        self.ensure_snapshot()
        with self._lock:
            procs = list(self._last_processes)
            delta = dict(self._process_delta)
        by_pid = {int(p["pid"]): {**p, "children": []} for p in procs}
        roots = []
        for pid, node in by_pid.items():
            ppid = node.get("ppid")
            if ppid is not None and int(ppid) in by_pid and int(ppid) != pid:
                by_pid[int(ppid)]["children"].append(node["pid"])
            else:
                roots.append(node["pid"])
        return {"total": len(procs), "root_pids": roots[:50], "delta": delta, "processes": procs}

    def get_correlation(self) -> dict[str, Any]:
        self.ensure_snapshot()
        with self._lock:
            dev_id = self._last_device.get("device_id", "LOCAL-UNKNOWN")
            return self.correlator.correlate(
                device_id=dev_id,
                processes=self._last_processes,
                connections=self._last_connections,
                fim_events=self.store.list_fim_events(limit=50),
                anomalies=self.store.list_anomalies(limit=50),
            )

    def build_cyberheal_endpoint_alert(self) -> dict[str, Any]:
        """Format read-only endpoint evidence payload for CyberHeal investigation."""
        self.ensure_snapshot()
        ov = self.get_overview()
        return {
            "source": "TRINETRA_ENDPOINT_INTELLIGENCE_V2",
            "host_ip": "127.0.0.1",
            "device_id": ov["device"].get("device_id"),
            "severity": "MEDIUM" if ov["health"]["status"] == "DEGRADED" else "LOW",
            "threat_category": "ENDPOINT_OBSERVATION",
            "evidence_summary": {
                "health": ov["health"],
                "antivirus_posture": ov["antivirus_posture"].get("posture"),
                "firewall_posture": ov["firewall_posture"].get("posture"),
                "anomalies_count": ov["anomaly_count"],
            },
            "execution_mode": "SIMULATION",
            "remediation_authorized": False,
        }


_singleton_service: EndpointIntelligenceService | None = None


def get_endpoint_service() -> EndpointIntelligenceService:
    global _singleton_service
    if _singleton_service is None:
        _singleton_service = EndpointIntelligenceService()
    return _singleton_service
