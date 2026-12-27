"""Enterprise Endpoint Management Provider Discovery (Phase 7.6).

Zero credentials exposed, zero automatic enrollments, honest capability states.
"""

from __future__ import annotations

import time
from typing import Any

from .models import ProviderCapabilityState

CAPABILITIES = (
    "READ_DEVICE_STATUS",
    "READ_SECURITY_POSTURE",
    "REQUEST_CONTAINMENT",
    "VERIFY_CONTAINMENT",
    "REQUEST_REINTEGRATION",
    "VERIFY_REINTEGRATION",
)


def discover_management_providers() -> list[dict[str, Any]]:
    now = time.time()
    return [
        {
            "provider_id": "trinetra_simulation_adapter",
            "provider_name": "TRINETRA Simulation Containment Adapter",
            "overall_state": ProviderCapabilityState.AVAILABLE.value,
            "host_isolation_enabled": False,
            "capabilities": {c: ProviderCapabilityState.AVAILABLE.value for c in CAPABILITIES},
            "notes": "Complete simulated isolation, verification, recovery and reintegration lifecycle.",
            "checked_ts": now,
        },
        {
            "provider_id": "trinetra_owned_fixture_adapter",
            "provider_name": "TRINETRA Owned Application Fixture Lab Adapter",
            "overall_state": ProviderCapabilityState.LAB_ONLY.value,
            "host_isolation_enabled": False,
            "capabilities": {c: ProviderCapabilityState.LAB_ONLY.value for c in CAPABILITIES},
            "notes": "ACTUAL_APPLICATION_FIXTURE_CONTAINMENT only — does not isolate OS or physical network.",
            "checked_ts": now,
        },
        {
            "provider_id": "windows_host_adapter",
            "provider_name": "Local Windows Host Management",
            "overall_state": ProviderCapabilityState.INSUFFICIENT_PERMISSIONS.value,
            "host_isolation_enabled": False,
            "capabilities": {
                "READ_DEVICE_STATUS": ProviderCapabilityState.AVAILABLE.value,
                "READ_SECURITY_POSTURE": ProviderCapabilityState.AVAILABLE.value,
                "REQUEST_CONTAINMENT": ProviderCapabilityState.UNSUPPORTED.value,
                "VERIFY_CONTAINMENT": ProviderCapabilityState.UNSUPPORTED.value,
                "REQUEST_REINTEGRATION": ProviderCapabilityState.UNSUPPORTED.value,
                "VERIFY_REINTEGRATION": ProviderCapabilityState.UNSUPPORTED.value,
            },
            "notes": "Physical-host isolation strictly disabled. Defender AV != enterprise EDR.",
            "checked_ts": now,
        },
        {
            "provider_id": "defender_for_endpoint",
            "provider_name": "Microsoft Defender for Endpoint (EDR)",
            "overall_state": ProviderCapabilityState.LICENSE_REQUIRED.value,
            "host_isolation_enabled": False,
            "capabilities": {c: ProviderCapabilityState.LICENSE_REQUIRED.value for c in CAPABILITIES},
            "notes": "Requires enterprise MDE license, tenant onboarding & explicit API credentials.",
            "checked_ts": now,
        },
        {
            "provider_id": "enterprise_nac_provider",
            "provider_name": "Enterprise NAC / Network Segmentation",
            "overall_state": ProviderCapabilityState.UNCONFIGURED.value,
            "host_isolation_enabled": False,
            "capabilities": {c: ProviderCapabilityState.UNCONFIGURED.value for c in CAPABILITIES},
            "notes": "No external NAC controller configured; household routers never modified.",
            "checked_ts": now,
        },
    ]
