"""TRINETRA v3.0 — Phase 9.15 Advanced Endpoint Protection & Governed Containment."""

from .config import DEFAULT_EPR_DB_PATH, EPR_RESEARCH_ROOT, SCHEMA_VERSION
from .containment_and_quarantine import (
    DigitalTwinIsolationSimulator,
    FalsePositiveManager,
    GuardianProtectionBridge,
    ReversibleFixtureQuarantine,
)
from .providers_and_posture import discover_protection_providers, evaluate_firewall_policy_sim
from .storage_and_service import EndpointProtectionService, EprRepository

__all__ = [
    "DEFAULT_EPR_DB_PATH",
    "DigitalTwinIsolationSimulator",
    "EPR_RESEARCH_ROOT",
    "EndpointProtectionService",
    "EprRepository",
    "FalsePositiveManager",
    "GuardianProtectionBridge",
    "ReversibleFixtureQuarantine",
    "SCHEMA_VERSION",
    "discover_protection_providers",
    "evaluate_firewall_policy_sim",
]
