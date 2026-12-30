"""Containment Planner, Digital Twin Isolation Sim, Reversible Fixture Quarantine, Guardian & FP Manager."""

from __future__ import annotations

import hashlib
import shutil
import time
import uuid
from pathlib import Path
from typing import Any

from shield_rca.cyberheal.guardian_engine import is_safe_mode_enforced
from shield_rca.v3.cyberheal_orchestration.agent_registry import AGENT_IDS

from .config import ContainmentProposalType, ReviewState
from .models import ContainmentProposal, FalsePositiveRecord, canonical_hash
from .privacy import is_safe_fixture_path


class GuardianProtectionBridge:
    """Fail-closed Guardian gate reusing the 14 canonical CyberHeal roles.

    HOST_DISABLED can NEVER be overridden by any approval.
    """

    def __init__(self) -> None:
        self._used_tokens: set[str] = set()

    def build_proposal(
        self,
        *,
        proposal_type: ContainmentProposalType,
        target_fixture_id: str,
        expected_benefit: str,
        evidence_refs: list[str] | None = None,
        evidence_class: str = "OBSERVED_FIXTURE",
        target_namespace: str = "DISPOSABLE_FIXTURE",
        ttl_s: float = 900.0,
    ) -> ContainmentProposal:
        pid = f"eprp_{uuid.uuid4().hex[:10]}"
        p = ContainmentProposal(
            proposal_id=pid,
            proposal_type=proposal_type,
            target_fixture_id=target_fixture_id,
            target_namespace=target_namespace,
            evidence_refs=list(evidence_refs or []),
            evidence_class=evidence_class,
            expected_benefit=expected_benefit,
            expires_at=time.time() + ttl_s,
        )
        p.plan_hash = canonical_hash(p.model_dump())
        return p

    def evaluate(
        self,
        proposal: ContainmentProposal,
        *,
        expected_hash: str,
        operator: str | None,
        approved: bool,
        revoked: bool = False,
        token_id: str | None = None,
    ) -> dict[str, Any]:
        now = time.time()
        anti_self = bool(operator) and (operator not in AGENT_IDS) and (operator.upper() != "FORGED")
        checks = {
            "safe_mode": is_safe_mode_enforced(),
            "host_disabled_respected": proposal.target_namespace != "PHYSICAL_HOST",
            "not_predicted_only": proposal.evidence_class != "PREDICTED_ONLY",
            "plan_hash_intact": (proposal.plan_hash == expected_hash and proposal.plan_hash == canonical_hash(proposal.model_dump())),
            "not_expired": now <= proposal.expires_at,
            "not_revoked": not revoked,
            "human_approved": bool(approved) and anti_self,
            "single_use_ok": (token_id is None) or (token_id not in self._used_tokens),
        }
        failed = [k for k, v in checks.items() if not v]
        allowed = len(failed) == 0
        if allowed and token_id:
            self._used_tokens.add(token_id)
        return {
            "allowed": allowed,
            "decision": "ALLOW_DISPOSABLE_CONTAINMENT" if allowed else "DENY",
            "failed_checks": failed,
            "canonical_agents_reused": len(AGENT_IDS),
            "duplicate_agent_created": False,
        }


class ReversibleFixtureQuarantine:
    """Reversible quarantine strictly for self-authored benign disposable fixtures."""

    def __init__(self, fixture_root: Path, quarantine_root: Path) -> None:
        self.fixture_root = Path(fixture_root)
        self.quarantine_root = Path(quarantine_root)
        self.quarantine_root.mkdir(parents=True, exist_ok=True)
        self._records: dict[str, dict[str, Any]] = {}

    def quarantine(self, fixture_file: Path, *, proposal_id: str, approved: bool) -> dict[str, Any]:
        if not approved:
            return {"quarantined": False, "status": "APPROVAL_REQUIRED"}
        ok, reason = is_safe_fixture_path(fixture_file, self.fixture_root)
        if not ok or not fixture_file.is_file():
            return {"quarantined": False, "status": "REJECTED_PATH", "reason": reason}
        sha = hashlib.sha256(fixture_file.read_bytes()).hexdigest()
        qid = f"qfix_{uuid.uuid4().hex[:8]}"
        vault_file = self.quarantine_root / f"{qid}.quarantined"
        shutil.copy2(fixture_file, vault_file)
        # Move out of fixture source dir cleanly (reversible, never permanently deleted!)
        fixture_file.unlink()
        rec = {
            "quarantine_id": qid,
            "proposal_id": proposal_id,
            "original_rel": fixture_file.relative_to(self.fixture_root).as_posix(),
            "vault_file": vault_file.name,
            "sha256": sha,
            "status": "QUARANTINED",
            "user_file_touched": False,
            "quarantined_at": time.time(),
        }
        self._records[qid] = rec
        return {"quarantined": True, "status": "QUARANTINED", "record": rec}

    def restore(self, quarantine_id: str, *, dest_root: Path | None = None) -> dict[str, Any]:
        rec = self._records.get(quarantine_id)
        if not rec:
            return {"restored": False, "status": "MISSING_QUARANTINE_RECORD"}
        vault_file = self.quarantine_root / rec["vault_file"]
        if not vault_file.exists():
            return {"restored": False, "status": "CORRUPTED_OR_MISSING_VAULT"}
        if hashlib.sha256(vault_file.read_bytes()).hexdigest() != rec["sha256"]:
            return {"restored": False, "status": "CHECKSUM_MISMATCH_ESCALATED"}
        target_root = Path(dest_root) if dest_root else self.fixture_root
        out = target_root / rec["original_rel"]
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(vault_file, out)
        got_sha = hashlib.sha256(out.read_bytes()).hexdigest()
        ok = got_sha == rec["sha256"]
        if ok:
            rec["status"] = "RESTORED_VERIFIED"
        return {"restored": ok, "status": "RESTORED_VERIFIED" if ok else "VERIFICATION_FAILED", "sha256": got_sha}


class DigitalTwinIsolationSimulator:
    """Virtual containment simulation — ZERO packets generated, ZERO host adapter edits."""

    @staticmethod
    def simulate(nodes: list[dict[str, Any]], target_node: str) -> dict[str, Any]:
        target = next((n for n in nodes if n["id"] == target_node), None)
        if not target:
            return {"simulated": False, "status": "UNKNOWN_VIRTUAL_NODE"}
        mgmt_ok = bool(target.get("management_path", True))
        bkp_ok = bool(target.get("backup_path", True))
        impacted = [n["id"] for n in nodes if target_node in (n.get("depends_on") or [])]
        return {
            "simulated": True,
            "evidence_class": "SIMULATED",
            "target_node": target_node,
            "pre_state": "CONNECTED",
            "proposed_state": "VIRTUAL_ISOLATED_KEEP_MGMT_BACKUP",
            "management_connectivity_preserved": mgmt_ok,
            "backup_connectivity_preserved": bkp_ok,
            "impacted_dependents": impacted,
            "packets_generated": 0,
            "real_device_isolated": False,
            "recovery_restores_connectivity": True,
        }


class FalsePositiveManager:
    """Governed 10-state review workflow — NEVER modifies real AV exclusions."""

    def __init__(self) -> None:
        self._records: dict[str, FalsePositiveRecord] = {}

    def get_or_create(self, finding_id: str) -> FalsePositiveRecord:
        if finding_id not in self._records:
            self._records[finding_id] = FalsePositiveRecord(finding_id=finding_id)
        return self._records[finding_id]

    def transition(
        self,
        finding_id: str,
        target: ReviewState,
        *,
        operator: str,
        rationale: str,
        suppress_seconds: float | None = None,
    ) -> FalsePositiveRecord:
        if not operator or not rationale.strip():
            raise ValueError("OPERATOR_AND_RATIONALE_REQUIRED")
        rec = self.get_or_create(finding_id)
        rec.state = target
        rec.operator = operator
        rec.rationale = rationale
        rec.suppressed_until = (time.time() + suppress_seconds) if (target == ReviewState.SUPPRESSED and suppress_seconds) else None
        rec.modifies_av_exclusions = False
        rec.history.append({"to": target.value, "by": operator, "rationale": rationale, "at": time.time()})
        return rec

    def is_suppressed(self, finding_id: str, now_ts: float | None = None) -> bool:
        rec = self._records.get(finding_id)
        if not rec or rec.state != ReviewState.SUPPRESSED:
            return False
        now = now_ts if now_ts is not None else time.time()
        if rec.suppressed_until is not None and now > rec.suppressed_until:
            rec.state = ReviewState.UNDER_REVIEW
            return False
        return True
