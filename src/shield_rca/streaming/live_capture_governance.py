"""TRINETRA Phase 6.6 Live Capture Authorization, Windows Readiness & Privacy Governance.

Enforces:
- Explicit operator authorization before passive LIVE_INTERFACE capture may begin.
- Bounded capture duration (10..1800s) and bounded retention limits.
- Read-only Windows capture backend diagnostics (Npcap / WinPcap, L2/L3 sockets,
  administrator status, adapter link state, IPv4/IPv6 addresses) with ZERO driver
  installation or privilege escalation attempts.
- Strict metadata-only privacy guarantee (zero payload bytes or credentials retained).
- Separate Startup (>=1.0 GB free RAM, >=2.0 GB free disk) and Runtime (>=0.40 GB free RAM)
  resource thresholds.
"""

from __future__ import annotations

import ctypes
import hashlib
import os
import platform
import secrets
import socket
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import psutil

from ..telemetry.pcap_parser import RawPacketRecord

MIN_STARTUP_FREE_RAM_GB: float = 1.00
MIN_STARTUP_FREE_DISK_GB: float = 2.00
MIN_RUNTIME_FREE_RAM_GB: float = 0.40

ALLOWED_CAPTURE_SCOPES: frozenset[str] = frozenset({
    "LOCAL_HOST_PASSIVE",
    "AUTHORIZED_LAB_SEGMENT",
    "ISOLATED_LOOPBACK_TEST",
})


class CaptureAuthorizationError(PermissionError):
    """Raised when live interface capture lacks explicit, unexpired authorization."""


class CaptureResourceError(RuntimeError):
    """Raised when startup or runtime hardware resource gates are not satisfied."""


@dataclass(slots=True)
class LiveCaptureAuthorization:
    """Bounded, explicit authorization grant for passive live interface observation."""

    grant_id: str
    operator_id: str
    interface: str
    authorized_scope: str
    owner_confirmed: bool
    passive_only_confirmed: bool
    metadata_only_confirmed: bool
    max_duration_seconds: int
    max_retention_rows: int
    granted_at_ts: float
    expires_at_ts: float
    live_shadow_allowed: bool = False
    revoked: bool = False
    revoked_reason: str | None = None
    grant_sha256: str = ""

    def is_valid_for(self, *, interface: str | None, now: float | None = None) -> tuple[bool, str]:
        t = time.time() if now is None else float(now)
        if self.revoked:
            return False, f"Authorization grant revoked ({self.revoked_reason or 'operator_revoked'})"
        if not (self.owner_confirmed and self.passive_only_confirmed and self.metadata_only_confirmed):
            return False, "Owner, passive-only, and metadata-only confirmations are all required"
        if self.authorized_scope not in ALLOWED_CAPTURE_SCOPES:
            return False, f"Unsupported capture scope '{self.authorized_scope}'"
        if interface and self.interface != interface:
            return False, f"Grant is bound to interface '{self.interface}', not '{interface}'"
        if t > self.expires_at_ts:
            return False, "Live capture authorization grant has expired"
        return True, "AUTHORIZED"

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["remaining_seconds"] = max(0.0, round(self.expires_at_ts - time.time(), 1))
        return d


def _check_windows_admin() -> bool:
    if platform.system().lower() != "windows":
        try:
            return os.geteuid() == 0  # type: ignore[attr-defined]
        except Exception:
            return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _probe_npcap_windows() -> dict[str, Any]:
    """Read-only probe for Npcap / WinPcap DLL and service state on Windows."""
    if platform.system().lower() != "windows":
        return {"applicable": False, "wpcap_dll_present": True, "npcap_service_present": True, "npcap_running": True}

    sys_root = Path(os.environ.get("SystemRoot", r"C:\Windows"))
    npcap_dll = sys_root / "System32" / "Npcap" / "wpcap.dll"
    sys32_dll = sys_root / "System32" / "wpcap.dll"
    wow_dll = sys_root / "SysWOW64" / "wpcap.dll"
    dll_found = npcap_dll.is_file() or sys32_dll.is_file() or wow_dll.is_file()

    svc_present = False
    svc_running = False
    try:
        # Windows native Service Manager query via psutil where supported
        for svc_name in ("npcap", "npf"):
            try:
                svc = psutil.win_service_get(svc_name)  # type: ignore[attr-defined]
                svc_present = True
                if svc.status().lower() == "running":
                    svc_running = True
                    break
            except Exception:
                continue
    except Exception:
        pass

    return {
        "applicable": True,
        "wpcap_dll_present": dll_found,
        "npcap_dll_path": str(npcap_dll if npcap_dll.is_file() else (sys32_dll if sys32_dll.is_file() else wow_dll)) if dll_found else None,
        "npcap_service_present": svc_present,
        "npcap_running": svc_running,
    }


def _probe_scapy_sockets() -> dict[str, Any]:
    """Non-destructive check of Scapy Layer-2 and Layer-3 socket backends."""
    res: dict[str, Any] = {
        "scapy_installed": False,
        "l2_available": False,
        "l3_available": False,
        "l2_error": None,
        "l3_error": None,
    }
    try:
        import scapy.all as scapy  # type: ignore[import-untyped]

        res["scapy_installed"] = True
        l2_cls = getattr(scapy.conf, "L2socket", None)
        l2_name = str(l2_cls) if l2_cls is not None else ""
        if l2_cls is not None and "NotAvailableSocket" not in l2_name:
            res["l2_available"] = True
        else:
            res["l2_error"] = "Layer-2 socket unavailable (wpcap.dll / Npcap missing)"

        l3_cls = getattr(scapy.conf, "L3socket", None)
        res["l3_available"] = bool(l3_cls is not None)
        if not res["l3_available"]:
            res["l3_error"] = "Layer-3 socket unavailable"
    except Exception as exc:
        res["l2_error"] = str(exc)
        res["l3_error"] = str(exc)
    return res


def get_available_interfaces_detailed() -> list[dict[str, Any]]:
    """Enumerate deduplicated OS adapters combining psutil link/IP state and Scapy IDs."""
    addrs = psutil.net_if_addrs()
    stats = psutil.net_if_stats()

    scapy_by_name: dict[str, Any] = {}
    try:
        from scapy.all import conf  # type: ignore[import-untyped]

        for iface_key, iface_obj in conf.ifaces.items():
            nm = str(getattr(iface_obj, "name", iface_key))
            scapy_by_name[nm] = (str(iface_key), str(getattr(iface_obj, "description", "")))
    except Exception:
        pass

    adapters: list[dict[str, Any]] = []
    for name, addr_list in addrs.items():
        st = stats.get(name)
        ipv4s: list[str] = []
        ipv6s: list[str] = []
        mac = ""
        for a in addr_list:
            fam_name = getattr(a.family, "name", str(a.family))
            if a.family == socket.AF_INET:
                ipv4s.append(str(a.address))
            elif a.family == socket.AF_INET6:
                ipv6s.append(str(a.address).split("%")[0])
            elif "LINK" in fam_name or "PACKET" in fam_name:
                mac = str(a.address)

        is_up = bool(st.isup) if st else False
        speed_mbps = int(st.speed) if st else 0
        mtu = int(st.mtu) if st else 0
        sc_id, sc_desc = scapy_by_name.get(name, (name, name))
        is_loopback = ("loopback" in name.lower()) or any(ip.startswith("127.") for ip in ipv4s)
        adapters.append({
            "id": sc_id,
            "name": name,
            "description": sc_desc or name,
            "ip": ipv4s[0] if ipv4s else (ipv6s[0] if ipv6s else ""),
            "ipv4_addresses": ipv4s,
            "ipv6_addresses": ipv6s,
            "mac": mac,
            "is_up": is_up,
            "status": "UP" if is_up else "DOWN",
            "speed_mbps": speed_mbps,
            "mtu": mtu,
            "is_loopback": is_loopback,
            "eligible_for_passive_capture": bool(is_up and (ipv4s or ipv6s)),
        })

    adapters.sort(key=lambda x: (not x["is_up"], x["is_loopback"], x["name"]))
    return adapters


def evaluate_resource_gate(
    *,
    phase: str = "startup",
    min_startup_ram_gb: float = MIN_STARTUP_FREE_RAM_GB,
    min_startup_disk_gb: float = MIN_STARTUP_FREE_DISK_GB,
    min_runtime_ram_gb: float = MIN_RUNTIME_FREE_RAM_GB,
    target_path: Path | str = ".",
) -> dict[str, Any]:
    """Evaluate distinct startup vs runtime RAM and disk safety thresholds."""
    vm = psutil.virtual_memory()
    free_ram_gb = vm.available / (1024 ** 3)
    try:
        du = psutil.disk_usage(str(target_path))
        free_disk_gb = du.free / (1024 ** 3)
    except Exception:
        free_disk_gb = 0.0

    is_startup = str(phase).strip().lower() == "startup"
    req_ram = min_startup_ram_gb if is_startup else min_runtime_ram_gb
    req_disk = min_startup_disk_gb if is_startup else 0.50

    reasons: list[str] = []
    if free_ram_gb < req_ram:
        reasons.append(f"Available RAM {free_ram_gb:.2f} GB < {phase} minimum {req_ram:.2f} GB")
    if free_disk_gb < req_disk:
        reasons.append(f"Available disk {free_disk_gb:.2f} GB < {phase} minimum {req_disk:.2f} GB")

    return {
        "phase": "startup" if is_startup else "runtime",
        "passed": len(reasons) == 0,
        "free_ram_gb": round(free_ram_gb, 2),
        "required_ram_gb": req_ram,
        "ram_percent_used": round(float(vm.percent), 1),
        "free_disk_gb": round(free_disk_gb, 2),
        "required_disk_gb": req_disk,
        "reasons": reasons,
    }


def probe_capture_readiness(
    *,
    simulated_override: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run complete non-destructive Windows/OS packet capture readiness diagnostics."""
    if simulated_override is not None:
        return dict(simulated_override)

    is_admin = _check_windows_admin()
    npcap = _probe_npcap_windows()
    socks = _probe_scapy_sockets()
    adapters = get_available_interfaces_detailed()
    startup_res = evaluate_resource_gate(phase="startup")
    runtime_res = evaluate_resource_gate(phase="runtime")

    ipv4_supported = any(bool(a["ipv4_addresses"]) for a in adapters if a["is_up"])
    ipv6_supported = any(bool(a["ipv6_addresses"]) for a in adapters if a["is_up"])
    eligible_adapters = [a for a in adapters if a["eligible_for_passive_capture"]]

    blockers: list[str] = []
    status_code = "READY"
    if not socks["scapy_installed"]:
        status_code = "BLOCKED_MISSING_DEPENDENCIES"
        blockers.append("Scapy packet library is not installed in Python environment.")
    elif npcap["applicable"] and not npcap["wpcap_dll_present"] and not socks["l2_available"]:
        if not is_admin:
            status_code = "BLOCKED_NO_NPCAP_AND_NON_ADMIN"
            blockers.append(
                "Npcap (wpcap.dll) is not installed and process is non-administrator; "
                "both Windows L2 AsyncSniffer and native L3 raw sockets are blocked."
            )
        else:
            status_code = "LIMITED_L3_ONLY_NO_NPCAP"
            blockers.append("Npcap (wpcap.dll) missing; L2 capture unavailable (L3 raw IPv4 only).")
    elif not eligible_adapters:
        status_code = "BLOCKED_NO_ELIGIBLE_ADAPTER"
        blockers.append("No active UP network interface with IPv4/IPv6 address found.")
    elif not startup_res["passed"]:
        status_code = "BLOCKED_LOW_RESOURCES"
        blockers.extend(startup_res["reasons"])

    return {
        "os": platform.system(),
        "os_release": platform.release(),
        "python_version": platform.python_version(),
        "is_admin": is_admin,
        "readiness_status": status_code,
        "live_capture_ready": status_code == "READY",
        "blockers": blockers,
        "remediation_note": (
            "If live capture is required on Windows, install Npcap (with WinPcap API-compatible or native Npcap mode) "
            "or authorize privilege configuration separately. TRINETRA never installs kernel drivers automatically."
        ),
        "npcap": npcap,
        "sockets": socks,
        "ipv4_supported": ipv4_supported,
        "ipv6_supported": ipv6_supported,
        "interfaces_total": len(adapters),
        "eligible_interfaces_count": len(eligible_adapters),
        "interfaces": adapters,
        "startup_resources": startup_res,
        "runtime_resources": runtime_res,
        "checked_at_ts": time.time(),
    }


def strip_to_safe_metadata(pkt: RawPacketRecord) -> RawPacketRecord:
    """Return a clean metadata-only RawPacketRecord (payload bytes are never stored)."""
    return RawPacketRecord(
        timestamp=float(pkt.timestamp),
        src_ip=str(pkt.src_ip),
        dst_ip=str(pkt.dst_ip),
        src_port=int(pkt.src_port),
        dst_port=int(pkt.dst_port),
        protocol=int(pkt.protocol),
        ip_length=int(pkt.ip_length),
        payload_length=int(pkt.payload_length),
        tcp_flags=int(pkt.tcp_flags),
        ip_version=int(pkt.ip_version),
        ttl=pkt.ttl,
        tcp_seq=int(pkt.tcp_seq),
        tcp_ack=int(pkt.tcp_ack),
        tcp_window=int(pkt.tcp_window),
    )


class LiveAuthorizationGate:
    """Manages explicit operator authorization for live interface monitoring."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._active_grant: LiveCaptureAuthorization | None = None
        self._history: list[dict[str, Any]] = []

    def authorize(
        self,
        *,
        operator_id: str,
        interface: str,
        authorized_scope: str = "LOCAL_HOST_PASSIVE",
        owner_confirmed: bool = False,
        passive_only_confirmed: bool = False,
        metadata_only_confirmed: bool = False,
        max_duration_seconds: int = 300,
        max_retention_rows: int = 2000,
        live_shadow_allowed: bool = False,
    ) -> LiveCaptureAuthorization:
        if not (owner_confirmed and passive_only_confirmed and metadata_only_confirmed):
            raise CaptureAuthorizationError(
                "Explicit confirmation of owner_confirmed, passive_only_confirmed, "
                "and metadata_only_confirmed is mandatory before live capture."
            )
        scope_norm = str(authorized_scope or "").strip().upper()
        if scope_norm not in ALLOWED_CAPTURE_SCOPES:
            raise CaptureAuthorizationError(
                f"Invalid authorized_scope '{authorized_scope}'. Allowed: {sorted(ALLOWED_CAPTURE_SCOPES)}"
            )
        dur = max(10, min(1800, int(max_duration_seconds)))
        ret = max(50, min(5000, int(max_retention_rows)))
        now = time.time()
        gid = f"LIVE-AUTH-{uuid.uuid4().hex[:10].upper()}"
        digest = hashlib.sha256(
            f"{gid}|{operator_id}|{interface}|{scope_norm}|{dur}|{ret}|{now:.6f}|{secrets.token_hex(8)}".encode("utf-8")
        ).hexdigest()

        grant = LiveCaptureAuthorization(
            grant_id=gid,
            operator_id=str(operator_id),
            interface=str(interface),
            authorized_scope=scope_norm,
            owner_confirmed=True,
            passive_only_confirmed=True,
            metadata_only_confirmed=True,
            max_duration_seconds=dur,
            max_retention_rows=ret,
            granted_at_ts=now,
            expires_at_ts=now + dur,
            live_shadow_allowed=bool(live_shadow_allowed),
            grant_sha256=digest,
        )
        with self._lock:
            self._active_grant = grant
            self._history.append({"event": "AUTHORIZED", **grant.to_dict()})
            self._history = self._history[-100:]
        return grant

    def get_active_grant(self) -> LiveCaptureAuthorization | None:
        with self._lock:
            return self._active_grant

    def validate_for_start(self, *, interface: str | None) -> LiveCaptureAuthorization:
        with self._lock:
            if self._active_grant is None:
                raise CaptureAuthorizationError(
                    "Live monitoring requires an explicit operator authorization grant via POST /api/v1/monitor/live/authorize."
                )
            ok, msg = self._active_grant.is_valid_for(interface=interface)
            if not ok:
                raise CaptureAuthorizationError(msg)
            return self._active_grant

    def revoke(self, reason: str = "Operator revoked live authorization") -> dict[str, Any]:
        with self._lock:
            if self._active_grant is not None:
                self._active_grant.revoked = True
                self._active_grant.revoked_reason = reason
                self._history.append({"event": "REVOKED", "reason": reason, **self._active_grant.to_dict()})
                self._history = self._history[-100:]
            return self.get_status()

    def get_status(self) -> dict[str, Any]:
        with self._lock:
            g = self._active_grant
            if g is None:
                return {"authorized": False, "grant": None, "history_count": len(self._history)}
            ok, msg = g.is_valid_for(interface=None)
            return {
                "authorized": ok,
                "validation_message": msg,
                "grant": g.to_dict(),
                "history_count": len(self._history),
            }


live_authorization_gate = LiveAuthorizationGate()
