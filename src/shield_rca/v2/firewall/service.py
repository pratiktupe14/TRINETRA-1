"""Governed Firewall Management & Network Healing Service (Phase 7.3)."""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from typing import Any

from .guardian_firewall import GuardianFirewallPolicy
from .models import (
    ConnectionRiskLevel,
    FirewallRecommendation,
    FirewallVerificationOutcome,
    ManagedRuleRecord,
    ManagedRuleState,
    RuleOwnership,
)
from .providers import SimulatedFirewallProvider, WindowsFirewallReadOnlyProvider
from .store import FirewallTelemetryStore


class FirewallManagementService:
    """Cached read-only discovery, drift detection, recommendation & simulated enforcement."""

    def __init__(
        self,
        store: FirewallTelemetryStore | None = None,
        win_provider: WindowsFirewallReadOnlyProvider | None = None,
        sim_provider: SimulatedFirewallProvider | None = None,
        guardian: GuardianFirewallPolicy | None = None,
        cache_ttl_s: float = 60.0,
    ) -> None:
        self.store = store or FirewallTelemetryStore()
        self.win_provider = win_provider or WindowsFirewallReadOnlyProvider()
        self.sim_provider = sim_provider or SimulatedFirewallProvider()
        self.guardian = guardian or GuardianFirewallPolicy()
        self.cache_ttl_s = cache_ttl_s
        self._cached_rules: list[dict[str, Any]] = []
        self._cached_rules_ts = 0.0
        self._cached_caps: list[dict[str, Any]] = []
        self._cached_caps_ts = 0.0

    def discover(self, force: bool = False) -> list[dict[str, Any]]:
        now = time.time()
        if not force and self._cached_caps and (now - self._cached_caps_ts) < self.cache_ttl_s:
            return self._cached_caps
        caps = [self.win_provider.discover_capabilities(), self.sim_provider.discover_capabilities()]
        for c in caps:
            self.store.save_capability(c)
        self._cached_caps = caps
        self._cached_caps_ts = now
        self.store.audit("FIREWALL_DISCOVERY", None, f"Discovered {len(caps)} firewall providers (read-only).")
        return caps

    def list_rules(self, *, search: str = "", direction: str = "", limit: int = 100, force: bool = False) -> dict[str, Any]:
        now = time.time()
        if force or not self._cached_rules or (now - self._cached_rules_ts) >= self.cache_ttl_s:
            rules, _ = self.win_provider.list_rules(max_rules=120)
            self._cached_rules = rules
            self._cached_rules_ts = now
        items = list(self._cached_rules)
        if search.strip():
            q = search.strip().lower()
            items = [r for r in items if q in r["display_name"].lower() or q in r["rule_id"].lower()]
        if direction.strip():
            items = [r for r in items if r["direction"].upper() == direction.strip().upper()]
        # Duplicate display_name detection
        seen: dict[str, int] = {}
        for r in self._cached_rules:
            k = r["display_name"].lower()
            seen[k] = seen.get(k, 0) + 1
        dups = sum(1 for v in seen.values() if v > 1)
        return {"total": len(items), "duplicate_name_groups": dups, "items": items[:limit], "read_only": True}

    def capture_baseline(self) -> dict[str, Any]:
        rules = self.list_rules(limit=200)["items"]
        canon = json.dumps(sorted([{"id": r["rule_id"], "en": r["enabled"], "act": r["action"], "dir": r["direction"]} for r in rules], key=lambda x: x["id"]), sort_keys=True)
        cfg_hash = hashlib.sha256(canon.encode("utf-8")).hexdigest()
        prev = self.store.latest_baseline()
        base = {
            "baseline_id": f"FWBASE-{uuid.uuid4().hex[:8].upper()}",
            "config_hash": cfg_hash,
            "rule_count": len(rules),
            "rules_index": {r["rule_id"]: {"enabled": r["enabled"], "action": r["action"]} for r in rules},
            "created_ts": time.time(),
        }
        self.store.save_baseline(base)
        drift_found = []
        if prev and prev["config_hash"] != cfg_hash:
            drift_found.append(self.store.record_drift("CONFIG_HASH_CHANGED", f"Baseline hash changed from {prev['config_hash'][:10]} to {cfg_hash[:10]}", {"prev": prev["baseline_id"], "curr": base["baseline_id"]}))
        self.store.audit("BASELINE_CAPTURED", base["baseline_id"], f"rules={len(rules)} drift={len(drift_found)}")
        return {"baseline": base, "drift_events": drift_found}

    def assess_connection_risk(self, *, remote_ip: str, remote_port: int, has_threat_intel: bool = False, has_av_detection: bool = False) -> ConnectionRiskLevel:
        if has_av_detection:
            return ConnectionRiskLevel.CONFIRMED_PROVIDER_FINDING
        if has_threat_intel:
            return ConnectionRiskLevel.SUPPORTED_THREAT_EVIDENCE
        if remote_port in (0,) or not remote_ip:
            return ConnectionRiskLevel.INSUFFICIENT_EVIDENCE
        return ConnectionRiskLevel.NORMAL_OBSERVATION

    def propose_recommendation(self, rec: FirewallRecommendation) -> dict[str, Any]:
        payload = rec.model_dump()
        self.store.save_recommendation(payload)
        self.store.audit("RECOMMENDATION_PROPOSED", rec.recommendation_id, f"inc={rec.incident_id} env={rec.execution_environment}")
        return payload

    def simulate_managed_rule(
        self,
        *,
        rec: FirewallRecommendation,
        idempotency_key: str,
        approval_ref: str | None,
        simulate_verification_fail: bool = False,
        simulate_connectivity_degraded: bool = False,
    ) -> dict[str, Any]:
        dec = self.guardian.evaluate(
            rec=rec,
            idempotency_key=idempotency_key,
            approval_present=bool(approval_ref),
        )
        if not dec.allowed:
            self.store.audit("RULE_BLOCKED", rec.recommendation_id, dec.reason)
            return {"allowed": False, "guardian": dec.to_dict()}

        outcome = (
            FirewallVerificationOutcome.CONNECTIVITY_DEGRADED if simulate_connectivity_degraded
            else (FirewallVerificationOutcome.VERIFICATION_FAILED if simulate_verification_fail else FirewallVerificationOutcome.VERIFIED)
        )
        state = ManagedRuleState.VERIFIED if outcome == FirewallVerificationOutcome.VERIFIED else ManagedRuleState.ESCALATED
        mrule = ManagedRuleRecord(
            incident_id=rec.incident_id,
            endpoint_id=rec.endpoint_id,
            target_scope=rec.target_scope,
            direction=rec.direction,
            protocol=rec.protocol,
            port_scope=rec.port_scope,
            state=state,
            execution_environment="SIMULATION",
            approval_ref=approval_ref,
            verification_outcome=outcome,
            expires_ts=rec.expires_ts,
        )
        self.store.save_managed_rule(mrule.model_dump())
        ver = {
            "verification_id": f"FWVER-{uuid.uuid4().hex[:8].upper()}",
            "managed_rule_id": mrule.managed_rule_id,
            "outcome": outcome.value,
            "detail": f"SIMULATED verification -> {outcome.value} (zero physical-host firewall changes).",
        }
        self.store.save_verification(ver)
        self.store.audit("RULE_SIMULATED", mrule.managed_rule_id, f"state={state.value} outcome={outcome.value}")
        return {"allowed": True, "managed_rule": mrule.model_dump(), "verification": ver, "guardian": dec.to_dict()}

    def expire_rule(self, managed_rule_id: str) -> dict[str, Any]:
        r = self.store.get_managed_rule(managed_rule_id)
        if not r:
            return {"ok": False, "error": "Rule not found or not TRINETRA-managed."}
        if r.get("owner_tag") != RuleOwnership.TRINETRA_MANAGED.value:
            return {"ok": False, "error": "Refusing to expire foreign rule."}
        r["state"] = ManagedRuleState.EXPIRED.value
        self.store.save_managed_rule(r)
        self.store.audit("RULE_EXPIRED", managed_rule_id, "Temporary TRINETRA simulated rule expired.")
        return {"ok": True, "managed_rule": r}

    def rollback_rule(self, managed_rule_id: str, reason: str = "Operator rollback") -> dict[str, Any]:
        r = self.store.get_managed_rule(managed_rule_id)
        if not r:
            return {"ok": False, "error": "Foreign or unknown rule rejected — only TRINETRA_MANAGED rules can be rolled back."}
        if r.get("owner_tag") != RuleOwnership.TRINETRA_MANAGED.value:
            return {"ok": False, "error": "Ownership mismatch; rollback refused."}
        r["state"] = ManagedRuleState.ROLLED_BACK.value
        r["rollback_note"] = reason
        self.store.save_managed_rule(r)
        rb = {"rollback_id": f"FWRB-{uuid.uuid4().hex[:8].upper()}", "managed_rule_id": managed_rule_id, "status": "ROLLED_BACK_SIMULATED", "reason": reason}
        self.store.save_rollback(rb)
        self.store.audit("RULE_ROLLED_BACK", managed_rule_id, reason)
        return {"ok": True, "managed_rule": r, "rollback": rb}

    def get_overview(self) -> dict[str, Any]:
        caps = self.discover()
        mrules = self.store.list_managed_rules(limit=100)
        return {
            "safe_mode": True,
            "physical_host_write_enabled": False,
            "lab_status": "REAL_FIREWALL_VALIDATION_PENDING",
            "providers": caps,
            "rule_cache_count": len(self._cached_rules),
            "baseline_count": len(self.store.list_baselines(limit=50)),
            "drift_count": len(self.store.list_drift(limit=50)),
            "recommendations_count": len(self.store.list_recommendations(limit=50)),
            "managed_rules_count": len(mrules),
            "active_managed_rules": sum(1 for r in mrules if r.get("state") in ("ACTIVE", "VERIFIED")),
        }


_singleton_fw_service: FirewallManagementService | None = None


def get_firewall_service() -> FirewallManagementService:
    global _singleton_fw_service
    if _singleton_fw_service is None:
        _singleton_fw_service = FirewallManagementService()
    return _singleton_fw_service
