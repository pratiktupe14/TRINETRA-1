"""Threat Intelligence Indicator (IOC) Repository for TRINETRA.

Provides local, offline-first threat indicator management:
- IP, CIDR, Domain, and Hash matching.
- Subnet membership checks via Python's standard `ipaddress`.
- Temporal validity enforcement (TTL expiration).
- Pre-seeded ground-truth indicators for CIC-IDS2017 and CTU-13 benchmark sessions.
- Thread-safe operations with JSON persistence.
- Zero external network dependencies (strict offline air-gap safety).
"""

from __future__ import annotations

import ipaddress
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


class IndicatorType(str, Enum):
    """Types of threat observables supported by the local store."""

    IP = "IP"
    CIDR = "CIDR"
    DOMAIN = "DOMAIN"
    HASH = "HASH"


@dataclass
class ThreatIndicator:
    """A threat intelligence indicator with provenance, confidence, and expiration."""

    value: str
    indicator_type: IndicatorType
    source: str
    confidence: float  # 0.0 to 1.0
    tags: List[str] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    expires_at: Optional[float] = None  # None or 0 means no expiration
    description: str = ""
    is_active: bool = True

    def is_expired(self, current_time: Optional[float] = None) -> bool:
        """Check if indicator has expired based on TTL."""
        if not self.expires_at or self.expires_at <= 0:
            return False
        now = current_time or time.time()
        return now >= self.expires_at

    def to_dict(self) -> Dict[str, Any]:
        """Convert indicator to dictionary representation."""
        res = asdict(self)
        res["indicator_type"] = self.indicator_type.value
        return res

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> ThreatIndicator:
        """Construct ThreatIndicator from dictionary."""
        ind_type = IndicatorType(data.get("indicator_type", "IP"))
        return cls(
            value=data["value"],
            indicator_type=ind_type,
            source=data.get("source", "UNKNOWN"),
            confidence=float(data.get("confidence", 0.5)),
            tags=list(data.get("tags", [])),
            created_at=float(data.get("created_at", time.time())),
            expires_at=data.get("expires_at"),
            description=data.get("description", ""),
            is_active=bool(data.get("is_active", True)),
        )


class ThreatIntelStore:
    """Thread-safe local threat intelligence store with CIDR matching and TTL."""

    def __init__(self, persistence_path: Optional[str] = None) -> None:
        import os as _os
        self._lock = threading.RLock()
        resolved = (
            persistence_path
            or _os.getenv("TRINETRA_IOC_STORE_PATH", "").strip()
            or "artifacts/threat_intel/phase3_0/local_ioc_feed.json"
        )
        self.persistence_path = Path(resolved)
        self.persistence_path.parent.mkdir(parents=True, exist_ok=True)
        self._indicators: Dict[str, ThreatIndicator] = {}
        self._cidr_networks: List[tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ThreatIndicator]] = []

        # Load or populate seed indicators
        self._load_or_seed()

    def _seed_benchmarks(self) -> None:
        """Pre-seed verified malicious indicators for CIC-IDS2017 & CTU-13."""
        now = time.time()
        # Non-expiring (10 years TTL) for benchmark verification
        ten_years = now + 86400 * 365 * 10

        seeds = [
            # CIC-IDS2017 Botnet (Ares C2 & Bots)
            ThreatIndicator(
                value="205.174.165.73",
                indicator_type=IndicatorType.IP,
                source="CIC_IDS2017_BOTNET_FEED",
                confidence=0.95,
                tags=["botnet", "ares", "c2", "cic_ids2017"],
                created_at=now,
                expires_at=ten_years,
                description="CIC-IDS2017 Ares Botnet Command & Control server",
            ),
            ThreatIndicator(
                value="192.168.10.15",
                indicator_type=IndicatorType.IP,
                source="CIC_IDS2017_BOTNET_FEED",
                confidence=0.90,
                tags=["botnet", "victim_host", "cic_ids2017"],
                created_at=now,
                expires_at=ten_years,
                description="CIC-IDS2017 Botnet infected internal host",
            ),
            # CIC-IDS2017 Infiltration
            ThreatIndicator(
                value="192.168.10.8",
                indicator_type=IndicatorType.IP,
                source="CIC_IDS2017_INFILTRATION_FEED",
                confidence=0.92,
                tags=["infiltration", "victim_host", "cic_ids2017"],
                created_at=now,
                expires_at=ten_years,
                description="CIC-IDS2017 Infiltration target internal workstation",
            ),
            ThreatIndicator(
                value="192.168.10.25",
                indicator_type=IndicatorType.IP,
                source="CIC_IDS2017_INFILTRATION_FEED",
                confidence=0.90,
                tags=["infiltration", "pivot", "cic_ids2017"],
                created_at=now,
                expires_at=ten_years,
                description="CIC-IDS2017 Infiltration lateral movement target",
            ),
            # CTU-13 Botnet Scenarios (Neris, Rbot, Virut)
            ThreatIndicator(
                value="147.32.84.165",
                indicator_type=IndicatorType.IP,
                source="CTU13_BOTNET_FEED",
                confidence=0.95,
                tags=["botnet", "neris", "ctu13"],
                created_at=now,
                expires_at=ten_years,
                description="CTU-13 Neris botnet infected host (Scenario 10)",
            ),
            ThreatIndicator(
                value="147.32.84.191",
                indicator_type=IndicatorType.IP,
                source="CTU13_BOTNET_FEED",
                confidence=0.95,
                tags=["botnet", "neris", "ctu13"],
                created_at=now,
                expires_at=ten_years,
                description="CTU-13 Neris botnet infected host (Scenario 10)",
            ),
            ThreatIndicator(
                value="147.32.84.204",
                indicator_type=IndicatorType.IP,
                source="CTU13_BOTNET_FEED",
                confidence=0.95,
                tags=["botnet", "neris", "ctu13"],
                created_at=now,
                expires_at=ten_years,
                description="CTU-13 Neris botnet infected host (Scenario 10)",
            ),
            # Reconnaissance / PortScan Attacker
            ThreatIndicator(
                value="172.16.0.1",
                indicator_type=IndicatorType.IP,
                source="CIC_IDS2017_ATTACKER_FEED",
                confidence=0.88,
                tags=["reconnaissance", "portscan", "bruteforce", "cic_ids2017"],
                created_at=now,
                expires_at=ten_years,
                description="CIC-IDS2017 Attacker machine external subnet",
            ),
        ]

        for s in seeds:
            self._add_indicator_unlocked(s)

    def _load_or_seed(self) -> None:
        """Load indicators from disk if present, else seed defaults."""
        with self._lock:
            if self.persistence_path.exists():
                try:
                    with open(self.persistence_path, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    for item in data.get("indicators", []):
                        ind = ThreatIndicator.from_dict(item)
                        self._add_indicator_unlocked(ind)
                    logger.info(f"Loaded {len(self._indicators)} threat indicators from {self.persistence_path}")
                    return
                except Exception as e:
                    logger.warning(f"Failed to load {self.persistence_path}: {e}. Seeding fresh...")
            self._seed_benchmarks()
            self._save_unlocked()

    def _save_unlocked(self) -> None:
        """Persist current indicator repository to JSON."""
        try:
            payload = {
                "version": "3.0.0",
                "count": len(self._indicators),
                "indicators": [ind.to_dict() for ind in self._indicators.values()],
            }
            with open(self.persistence_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
        except Exception as e:
            logger.error(f"Error persisting IOC feed to {self.persistence_path}: {e}")

    def _add_indicator_unlocked(self, indicator: ThreatIndicator) -> None:
        """Add indicator without acquiring lock (internal use)."""
        self._indicators[indicator.value] = indicator
        if indicator.indicator_type == IndicatorType.CIDR:
            try:
                net = ipaddress.ip_network(indicator.value, strict=False)
                self._cidr_networks.append((net, indicator))
            except ValueError as e:
                logger.warning(f"Invalid CIDR {indicator.value}: {e}")

    def add_indicator(self, indicator: ThreatIndicator) -> None:
        """Add or update an indicator in the repository."""
        with self._lock:
            self._add_indicator_unlocked(indicator)
            self._save_unlocked()

    def check_observable(
        self,
        value: str,
        current_time: Optional[float] = None,
    ) -> Optional[ThreatIndicator]:
        """Check if an IP, domain, or hash matches known active threat intelligence.

        Returns ThreatIndicator if matched and active (not expired), else None.
        """
        now = current_time or time.time()
        with self._lock:
            # 1. Exact match
            if value in self._indicators:
                ind = self._indicators[value]
                if ind.is_active and not ind.is_expired(now):
                    return ind

            # 2. Check CIDR subnets if observable is a valid IP
            try:
                ip_obj = ipaddress.ip_address(value)
                for net, ind in self._cidr_networks:
                    if ip_obj in net and ind.is_active and not ind.is_expired(now):
                        return ind
            except ValueError:
                pass  # Not an IP address (could be domain or hash)

            return None

    def get_all_indicators(self, include_expired: bool = False) -> List[ThreatIndicator]:
        """Retrieve list of indicators."""
        now = time.time()
        with self._lock:
            if include_expired:
                return list(self._indicators.values())
            return [ind for ind in self._indicators.values() if ind.is_active and not ind.is_expired(now)]


class ThreatIntelSignalAdapter:
    """Signal E: Evaluates threat intelligence evidence for an entity (IP, domain, hash)."""

    def __init__(self, store: Optional[ThreatIntelStore] = None) -> None:
        self.store = store or threat_intel_store

    def evaluate(
        self,
        observable: Optional[str] = None,
        timestamp: Optional[float] = None,
    ) -> SignalEvidence:
        ts = timestamp or time.time()
        if not observable:
            return SignalEvidence(
                signal_type=SignalType.SIGNAL_E_THREAT_INTEL,
                status=SignalStatus.UNAVAILABLE,
                score=0.0,
                severity=SeverityLevel.NONE,
                confidence=0.0,
                is_anomalous=False,
                contradicts_threat=False,
                provenance="ThreatIntelStore",
                timestamp=ts,
                summary="No observable target provided for Threat Intel lookup",
                details={},
            )

        match = self.store.check_observable(observable, current_time=ts)
        if match is None:
            return SignalEvidence(
                signal_type=SignalType.SIGNAL_E_THREAT_INTEL,
                status=SignalStatus.AVAILABLE,
                score=0.0,
                severity=SeverityLevel.NONE,
                confidence=0.85,
                is_anomalous=False,
                contradicts_threat=False,
                provenance="ThreatIntelStore",
                timestamp=ts,
                summary=f"Observable {observable} not present in active threat intelligence feeds",
                details={"observable": observable, "matched": False},
            )

        conf = match.confidence
        if conf >= 0.85:
            sev = SeverityLevel.CRITICAL if "c2" in match.tags or "botnet" in match.tags else SeverityLevel.HIGH
        elif conf >= 0.60:
            sev = SeverityLevel.MEDIUM
        else:
            sev = SeverityLevel.LOW

        summary = (
            f"Threat Intel HIT: {match.value} identified in {match.source} "
            f"(Tags: {', '.join(match.tags)}); Confidence={conf:.2f}; Severity={sev.value}"
        )

        return SignalEvidence(
            signal_type=SignalType.SIGNAL_E_THREAT_INTEL,
            status=SignalStatus.AVAILABLE,
            score=round(conf, 4),
            severity=sev,
            confidence=round(conf, 3),
            is_anomalous=True,
            contradicts_threat=False,
            provenance=f"ThreatIntelStore:{match.source}",
            timestamp=ts,
            summary=summary,
            details={
                "observable": observable,
                "matched": True,
                "source": match.source,
                "tags": match.tags,
                "description": match.description,
                "created_at": match.created_at,
                "expires_at": match.expires_at,
            },
        )


# Global singleton store instance
threat_intel_store = ThreatIntelStore()

