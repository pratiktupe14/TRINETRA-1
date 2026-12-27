"""Read-Only Windows Firewall Discovery & Simulation Providers (Phase 7.3).

Never creates, deletes, disables, or modifies physical-host firewall rules.
"""

from __future__ import annotations

import json
import platform
import subprocess
import time
from typing import Any

import psutil

from .models import FirewallCapabilityState, FirewallProfileRecord, FirewallRuleRecord, RuleOwnership


def _classify_ownership(name: str, group: str) -> RuleOwnership:
    n_low = name.lower()
    g_low = group.lower()
    if n_low.startswith("trn-fw-") or "trinetra" in g_low:
        return RuleOwnership.TRINETRA_MANAGED
    if any(k in g_low for k in ("core networking", "windows", "remote desktop", "microsoft", "@{")):
        return RuleOwnership.SYSTEM_MANAGED
    if any(k in n_low for k in ("gpo", "org-", "corp-")):
        return RuleOwnership.ORGANIZATION_MANAGED
    if name:
        return RuleOwnership.THIRD_PARTY_MANAGED
    return RuleOwnership.UNKNOWN


class WindowsFirewallReadOnlyProvider:
    provider_id = "windows_defender_firewall"
    provider_name = "Windows Defender Firewall (Read-Only)"

    def discover_capabilities(self) -> dict[str, Any]:
        if platform.system().lower() != "windows":
            return {
                "provider_id": self.provider_id,
                "provider_name": self.provider_name,
                "availability": FirewallCapabilityState.UNSUPPORTED.value,
                "service_running": False,
                "read_only": True,
                "write_enabled": False,
                "profiles": [],
                "notes": "Non-Windows platform.",
            }
        svc_running = False
        try:
            svc_running = str(psutil.win_service_get("mpssvc").status()).lower() == "running"
        except Exception:
            pass
        profiles: list[dict[str, Any]] = []
        status = FirewallCapabilityState.AVAILABLE if svc_running else FirewallCapabilityState.UNAVAILABLE
        cmd = [
            "powershell", "-NoProfile", "-Command",
            "Get-NetFirewallProfile | Select-Object Name,Enabled,DefaultInboundAction,DefaultOutboundAction | ConvertTo-Json -Compress",
        ]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=6, check=False)
            if r.returncode == 0 and r.stdout.strip():
                raw = json.loads(r.stdout.strip())
                rows = raw if isinstance(raw, list) else [raw]
                for row in rows:
                    in_map = {0: "NotConfigured", 2: "Allow", 4: "Block"}
                    profiles.append(FirewallProfileRecord(
                        name=str(row.get("Name", "Unknown")),
                        enabled=bool(row.get("Enabled")),
                        default_inbound_action=str(in_map.get(row.get("DefaultInboundAction"), row.get("DefaultInboundAction", "UNKNOWN"))),
                        default_outbound_action=str(in_map.get(row.get("DefaultOutboundAction"), row.get("DefaultOutboundAction", "UNKNOWN"))),
                    ).model_dump())
            else:
                status = FirewallCapabilityState.INSUFFICIENT_PERMISSIONS
        except Exception:
            status = FirewallCapabilityState.INSUFFICIENT_PERMISSIONS if svc_running else FirewallCapabilityState.UNKNOWN

        return {
            "provider_id": self.provider_id,
            "provider_name": self.provider_name,
            "availability": status.value,
            "service_running": svc_running,
            "read_only": True,
            "write_enabled": False,
            "profiles": profiles,
            "discovered_ts": time.time(),
            "notes": "Read-only profile/rule discovery. Physical-host firewall writes strictly disabled under SAFE_MODE=True.",
        }

    def list_rules(self, max_rules: int = 120) -> tuple[list[dict[str, Any]], FirewallCapabilityState]:
        if platform.system().lower() != "windows":
            return [], FirewallCapabilityState.UNSUPPORTED
        cmd = [
            "powershell", "-NoProfile", "-Command",
            f"Get-NetFirewallRule -ErrorAction Stop | Select-Object -First {int(min(max_rules, 200))} Name,DisplayName,DisplayGroup,Enabled,Direction,Action,Profile | ConvertTo-Json -Compress",
        ]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=8, check=False)
            if r.returncode != 0 or not r.stdout.strip():
                return [], FirewallCapabilityState.INSUFFICIENT_PERMISSIONS
            raw = json.loads(r.stdout.strip())
            rows = raw if isinstance(raw, list) else [raw]
            dir_map = {1: "INBOUND", 2: "OUTBOUND"}
            act_map = {2: "ALLOW", 4: "BLOCK"}
            rules: list[dict[str, Any]] = []
            for row in rows:
                name = str(row.get("Name") or "")
                disp = str(row.get("DisplayName") or name)
                grp = str(row.get("DisplayGroup") or "")
                own = _classify_ownership(disp, grp)
                rules.append(FirewallRuleRecord(
                    rule_id=name[:128],
                    display_name=disp[:256],
                    rule_group=grp[:128],
                    enabled=bool(row.get("Enabled")),
                    direction=str(dir_map.get(row.get("Direction"), row.get("Direction", "UNKNOWN"))),
                    action=str(act_map.get(row.get("Action"), row.get("Action", "UNKNOWN"))),
                    profiles=str(row.get("Profile") or "Any"),
                    ownership=own,
                ).model_dump())
            return rules, FirewallCapabilityState.AVAILABLE
        except Exception:
            return [], FirewallCapabilityState.INSUFFICIENT_PERMISSIONS


class SimulatedFirewallProvider:
    provider_id = "simulated_lab_firewall"
    provider_name = "TRINETRA Simulated Lab Firewall"

    def discover_capabilities(self) -> dict[str, Any]:
        return {
            "provider_id": self.provider_id,
            "provider_name": self.provider_name,
            "availability": FirewallCapabilityState.AVAILABLE.value,
            "service_running": True,
            "read_only": False,
            "write_enabled": True,
            "environment": "SIMULATION",
            "profiles": [
                {"name": "SimulatedLab", "enabled": True, "default_inbound_action": "Block", "default_outbound_action": "Allow"}
            ],
            "notes": "SIMULATION ONLY — zero physical-host firewall modifications.",
        }
