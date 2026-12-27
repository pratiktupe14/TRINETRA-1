"""Asset Context & Critical Infrastructure Registry for TRINETRA.

Manages endpoint criticality, operational roles, allowlisted ports, and scheduled
maintenance windows.

Core Invariants:
- If an asset is in an active maintenance window, the evidence is marked with
  contradicts_threat=True to prevent false alarm escalations during approved operations.
- Unregistered assets return SignalStatus.UNKNOWN, never hallucinated as safe or hostile.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional

from .signals import SeverityLevel, SignalEvidence, SignalStatus, SignalType

logger = logging.getLogger(__name__)


class AssetCriticality(str, Enum):
    """Categorical criticality rating for protected assets."""

    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"
    UNKNOWN = "UNKNOWN"


class AssetRole(str, Enum):
    """Operational function of the network endpoint."""

    WEB_SERVER = "WEB_SERVER"
    DATABASE = "DATABASE"
    DOMAIN_CONTROLLER = "DOMAIN_CONTROLLER"
    INTERNAL_WORKSTATION = "INTERNAL_WORKSTATION"
    DMZ_GATEWAY = "DMZ_GATEWAY"
    EXTERNAL = "EXTERNAL"
    UNKNOWN = "UNKNOWN"


@dataclass
class MaintenanceWindow:
    """A scheduled, approved maintenance window during which anomalies are benign."""

    window_id: str
    start_time: float
    end_time: float
    reason: str
    approved_by: str

    def is_active(self, current_time: Optional[float] = None) -> bool:
        now = current_time or time.time()
        return self.start_time <= now <= self.end_time

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> MaintenanceWindow:
        return cls(
            window_id=data["window_id"],
            start_time=float(data["start_time"]),
            end_time=float(data["end_time"]),
            reason=data.get("reason", "Scheduled Maintenance"),
            approved_by=data.get("approved_by", "SOC Admin"),
        )


@dataclass
class AssetRecord:
    """Full operational profile for a network endpoint."""

    ip: str
    hostname: str
    criticality: AssetCriticality
    role: AssetRole
    is_critical_infrastructure: bool = False
    allowlisted_ports: List[int] = field(default_factory=list)
    maintenance_windows: List[MaintenanceWindow] = field(default_factory=list)

    def in_maintenance(self, current_time: Optional[float] = None) -> Optional[MaintenanceWindow]:
        now = current_time or time.time()
        for win in self.maintenance_windows:
            if win.is_active(now):
                return win
        return None

    def to_dict(self) -> Dict[str, Any]:
        res = asdict(self)
        res["criticality"] = self.criticality.value
        res["role"] = self.role.value
        res["maintenance_windows"] = [w.to_dict() for w in self.maintenance_windows]
        return res

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> AssetRecord:
        windows = [MaintenanceWindow.from_dict(w) for w in data.get("maintenance_windows", [])]
        return cls(
            ip=data["ip"],
            hostname=data.get("hostname", data["ip"]),
            criticality=AssetCriticality(data.get("criticality", "UNKNOWN")),
            role=AssetRole(data.get("role", "UNKNOWN")),
            is_critical_infrastructure=bool(data.get("is_critical_infrastructure", False)),
            allowlisted_ports=list(data.get("allowlisted_ports", [])),
            maintenance_windows=windows,
        )


class AssetContextStore:
    """Thread-safe registry for network endpoint profiles and maintenance schedules."""

    def __init__(self, persistence_path: Optional[str] = None) -> None:
        import os as _os
        self._lock = threading.RLock()
        resolved = (
            persistence_path
            or _os.getenv("TRINETRA_ASSET_STORE_PATH", "").strip()
            or "artifacts/threat_intel/phase3_0/asset_registry.json"
        )
        self.persistence_path = Path(resolved)
        self.persistence_path.parent.mkdir(parents=True, exist_ok=True)
        self._assets: Dict[str, AssetRecord] = {}

        self._load_or_seed()

    def _seed_defaults(self) -> None:
        """Seed baseline asset profiles for benchmark networks."""
        assets = [
            # Critical Servers
            AssetRecord(
                ip="192.168.10.50",
                hostname="core-db-primary.internal",
                criticality=AssetCriticality.CRITICAL,
                role=AssetRole.DATABASE,
                is_critical_infrastructure=True,
                allowlisted_ports=[5432, 22],
            ),
            AssetRecord(
                ip="192.168.10.51",
                hostname="auth-dc01.internal",
                criticality=AssetCriticality.CRITICAL,
                role=AssetRole.DOMAIN_CONTROLLER,
                is_critical_infrastructure=True,
                allowlisted_ports=[88, 389, 636, 445, 53],
            ),
            # Web DMZ
            AssetRecord(
                ip="192.168.10.1",
                hostname="dmz-gateway.internal",
                criticality=AssetCriticality.HIGH,
                role=AssetRole.DMZ_GATEWAY,
                is_critical_infrastructure=True,
                allowlisted_ports=[80, 443, 22],
            ),
            # Workstations
            AssetRecord(
                ip="192.168.10.8",
                hostname="ws-fin-08.internal",
                criticality=AssetCriticality.HIGH,
                role=AssetRole.INTERNAL_WORKSTATION,
                is_critical_infrastructure=False,
                allowlisted_ports=[445, 139],
            ),
            AssetRecord(
                ip="192.168.10.15",
                hostname="ws-dev-15.internal",
                criticality=AssetCriticality.MEDIUM,
                role=AssetRole.INTERNAL_WORKSTATION,
                is_critical_infrastructure=False,
                allowlisted_ports=[22, 8080],
            ),
            AssetRecord(
                ip="192.168.10.25",
                hostname="ws-eng-25.internal",
                criticality=AssetCriticality.MEDIUM,
                role=AssetRole.INTERNAL_WORKSTATION,
                is_critical_infrastructure=False,
                allowlisted_ports=[22],
            ),
            # Maintenance Test Host (has maintenance window for verification)
            AssetRecord(
                ip="192.168.10.99",
                hostname="test-maint-node.internal",
                criticality=AssetCriticality.LOW,
                role=AssetRole.INTERNAL_WORKSTATION,
                is_critical_infrastructure=False,
                allowlisted_ports=[80, 443],
                maintenance_windows=[
                    MaintenanceWindow(
                        window_id="MAINT-2026-001",
                        start_time=time.time() - 3600,
                        end_time=time.time() + 86400 * 30,  # Active window
                        reason="Quarterly Database Migration & Network Stress Benchmark",
                        approved_by="SecOps Lead",
                    )
                ],
            ),
        ]

        for a in assets:
            self._assets[a.ip] = a

    def _load_or_seed(self) -> None:
        with self._lock:
            if self.persistence_path.exists():
                try:
                    with open(self.persistence_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    for item in data.get("assets", []):
                        rec = AssetRecord.from_dict(item)
                        self._assets[rec.ip] = rec
                    logger.info(f"Loaded {len(self._assets)} asset records from {self.persistence_path}")
                    return
                except Exception as e:
                    logger.warning(f"Error loading {self.persistence_path}: {e}. Seeding fresh...")
            self._seed_defaults()
            self._save_unlocked()

    def _save_unlocked(self) -> None:
        try:
            payload = {
                "version": "3.0.0",
                "count": len(self._assets),
                "assets": [a.to_dict() for a in self._assets.values()],
            }
            with open(self.persistence_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving asset registry to {self.persistence_path}: {e}")

    def get_asset(self, ip: str) -> Optional[AssetRecord]:
        """Lookup asset record by IP. Returns None if unknown."""
        with self._lock:
            return self._assets.get(ip)

    def register_asset(self, asset: AssetRecord) -> None:
        """Register or update an asset record."""
        with self._lock:
            self._assets[asset.ip] = asset
            self._save_unlocked()

    def add_maintenance_window(self, ip: str, window: MaintenanceWindow) -> bool:
        """Add a scheduled maintenance window to an asset."""
        with self._lock:
            asset = self._assets.get(ip)
            if not asset:
                return False
            asset.maintenance_windows.append(window)
            self._save_unlocked()
            return True


class AssetContextAdapter:
    """Signal F: Evaluates endpoint context, asset criticality, and active maintenance."""

    def __init__(self, store: Optional[AssetContextStore] = None) -> None:
        self.store = store or asset_context_store

    def evaluate(
        self,
        ip: Optional[str] = None,
        port: Optional[int] = None,
        timestamp: Optional[float] = None,
    ) -> SignalEvidence:
        ts = timestamp or time.time()
        if not ip:
            return SignalEvidence(
                signal_type=SignalType.SIGNAL_F_ASSET_CONTEXT,
                status=SignalStatus.UNAVAILABLE,
                score=0.0,
                severity=SeverityLevel.NONE,
                confidence=0.0,
                is_anomalous=False,
                contradicts_threat=False,
                provenance="AssetContextStore",
                timestamp=ts,
                summary="No asset IP specified for context lookup",
                details={},
            )

        asset = self.store.get_asset(ip)
        if asset is None:
            return SignalEvidence(
                signal_type=SignalType.SIGNAL_F_ASSET_CONTEXT,
                status=SignalStatus.UNKNOWN,
                score=0.20,  # Default moderate baseline for unclassified endpoints
                severity=SeverityLevel.LOW,
                confidence=0.40,
                is_anomalous=False,
                contradicts_threat=False,
                provenance="AssetContextStore",
                timestamp=ts,
                summary=f"Asset {ip} is UNKNOWN (unregistered in enterprise inventory)",
                details={"ip": ip, "registered": False},
            )

        # Check for active maintenance window
        active_window = asset.in_maintenance(current_time=ts)
        if active_window:
            summary = (
                f"Asset {ip} ({asset.hostname}) is currently in active maintenance window: "
                f"'{active_window.reason}' (Approved by {active_window.approved_by}). Anomalies suppressed."
            )
            return SignalEvidence(
                signal_type=SignalType.SIGNAL_F_ASSET_CONTEXT,
                status=SignalStatus.AVAILABLE,
                score=0.0,
                severity=SeverityLevel.NONE,
                confidence=0.95,
                is_anomalous=False,
                contradicts_threat=True,  # BENIGN CONTRADICTION!
                provenance="AssetContextStore:MaintenanceSchedule",
                timestamp=ts,
                summary=summary,
                details={
                    "ip": ip,
                    "hostname": asset.hostname,
                    "in_maintenance": True,
                    "window_id": active_window.window_id,
                    "reason": active_window.reason,
                    "approved_by": active_window.approved_by,
                    "criticality": asset.criticality.value,
                },
            )

        # Check port allowlisting
        port_unusual = False
        if port is not None and asset.allowlisted_ports and port not in asset.allowlisted_ports:
            port_unusual = True

        criticality_weight = {
            AssetCriticality.CRITICAL: 1.0,
            AssetCriticality.HIGH: 0.75,
            AssetCriticality.MEDIUM: 0.50,
            AssetCriticality.LOW: 0.25,
            AssetCriticality.UNKNOWN: 0.30,
        }.get(asset.criticality, 0.30)

        summary = (
            f"Asset {ip} ({asset.hostname}): Role={asset.role.value}, "
            f"Criticality={asset.criticality.value}"
            f"{' (Port ' + str(port) + ' unusual)' if port_unusual else ''}"
        )

        return SignalEvidence(
            signal_type=SignalType.SIGNAL_F_ASSET_CONTEXT,
            status=SignalStatus.AVAILABLE,
            score=round(criticality_weight, 3),
            severity=SeverityLevel.HIGH if asset.criticality in (AssetCriticality.CRITICAL, AssetCriticality.HIGH) else SeverityLevel.MEDIUM,
            confidence=0.90,
            is_anomalous=port_unusual,
            contradicts_threat=False,
            provenance="AssetContextStore",
            timestamp=ts,
            summary=summary,
            details={
                "ip": ip,
                "hostname": asset.hostname,
                "role": asset.role.value,
                "criticality": asset.criticality.value,
                "is_critical_infrastructure": asset.is_critical_infrastructure,
                "port_unusual": port_unusual,
                "allowlisted_ports": asset.allowlisted_ports,
                "in_maintenance": False,
            },
        )


# Global singleton store instance
asset_context_store = AssetContextStore()

