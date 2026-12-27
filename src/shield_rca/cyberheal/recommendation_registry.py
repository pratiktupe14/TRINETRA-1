"""Versioned Governed Learning Recommendation Engine & Review Registry (Phase 6.8.1).

Generates evidence-backed, reviewable advisory recommendations across 8 categories.
Supports strict lifecycle transitions:
    DRAFT -> PENDING_REVIEW -> APPROVED | REJECTED | EXPIRED | SUPERSEDED | WITHDRAWN

Approved recommendations provide advisory context ONLY and NEVER mutate model weights,
active detection thresholds, Guardian safety rules, or response execution permissions.
"""

from __future__ import annotations

import json
import os
import threading
import time
import uuid
from dataclasses import asdict, dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

from .experience_intelligence import (
    ExperienceEnvironment,
    IncidentExperience,
    compute_effectiveness_analytics,
)


class RecommendationStatus(str, Enum):
    DRAFT = "DRAFT"
    PENDING_REVIEW = "PENDING_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    SUPERSEDED = "SUPERSEDED"
    WITHDRAWN = "WITHDRAWN"


class RecommendationCategory(str, Enum):
    PRIORITIZATION = "PRIORITIZATION"
    EVIDENCE_COLLECTION = "EVIDENCE_COLLECTION"
    DIAGNOSTIC_ACCURACY = "DIAGNOSTIC_ACCURACY"
    PLAYBOOK_SELECTION = "PLAYBOOK_SELECTION"
    AVOID_UNSUCCESSFUL_ACTION = "AVOID_UNSUCCESSFUL_ACTION"
    VERIFICATION_CRITERIA = "VERIFICATION_CRITERIA"
    ROLLBACK_PLANNING = "ROLLBACK_PLANNING"
    ANALYST_WORKLOAD = "ANALYST_WORKLOAD"


@dataclass
class AdvisoryRecommendation:
    """Versioned advisory recommendation governed by human review."""

    recommendation_id: str
    version: int
    category: str
    title: str
    proposed_improvement: str
    expected_benefit: str
    supporting_experience_refs: list[str]
    confidence: float
    uncertainty: str
    safety_implications: str
    applicable_environment: str
    policy_compatibility: str
    required_reviewer_role: str
    rollback_strategy: str
    status: str = RecommendationStatus.PENDING_REVIEW.value
    created_at: float = field(default_factory=time.time)
    expires_at: float = field(default_factory=lambda: time.time() + 7 * 86400.0)
    reviewer_id: str | None = None
    decision_reason: str | None = None
    decided_at: float | None = None
    change_history: list[dict[str, Any]] = field(default_factory=list)
    advisory_only: bool = True
    can_auto_execute: bool = False

    def is_expired(self, now: float | None = None) -> bool:
        return (now if now is not None else time.time()) > float(self.expires_at)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class RecommendationRegistry:
    """Persistent, operator-governed registry of versioned advisory recommendations."""

    @staticmethod
    def resolve_default_path() -> Path:
        env_p = os.getenv("TRINETRA_RECOMMENDATION_REGISTRY_PATH", "").strip()
        if env_p:
            return Path(env_p)
        env_db = os.getenv("TRINETRA_DB_PATH", "").strip()
        if env_db:
            return Path(env_db).with_name("learning_recommendations.json")
        return Path("artifacts/rlm/learning_recommendations.json")

    def __init__(self, storage_path: Path | str | None = None) -> None:
        self.storage_path = Path(storage_path) if storage_path else self.resolve_default_path()
        self._lock = threading.RLock()
        self._items: dict[str, AdvisoryRecommendation] = {}
        self._load()

    def _load(self) -> None:
        if not self.storage_path.is_file():
            return
        try:
            raw = json.loads(self.storage_path.read_text(encoding="utf-8"))
            for row in raw.get("recommendations", []):
                rec = AdvisoryRecommendation(**row)
                self._items[rec.recommendation_id] = rec
        except Exception:
            pass

    def _save(self) -> None:
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "advisory_only": True,
            "autonomous_policy_mutation_forbidden": True,
            "recommendations": [r.to_dict() for r in self._items.values()],
        }
        tmp = self.storage_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
        os.replace(tmp, self.storage_path)

    def register_or_supersede(self, rec: AdvisoryRecommendation) -> AdvisoryRecommendation:
        """Persist a new advisory recommendation or supersede an earlier open version in same slot."""
        with self._lock:
            now = time.time()
            for existing in list(self._items.values()):
                if (
                    existing.category == rec.category
                    and existing.applicable_environment == rec.applicable_environment
                    and existing.title == rec.title
                    and existing.status in (RecommendationStatus.DRAFT.value, RecommendationStatus.PENDING_REVIEW.value)
                ):
                    existing.status = RecommendationStatus.SUPERSEDED.value
                    existing.change_history.append({"ts": now, "action": "SUPERSEDED", "by": rec.recommendation_id})
                    rec.version = max(rec.version, existing.version + 1)
            rec.advisory_only = True
            rec.can_auto_execute = False
            if not rec.change_history:
                rec.change_history.append({"ts": now, "action": "CREATED", "status": rec.status})
            self._items[rec.recommendation_id] = rec
            self._save()
            return rec

    def transition(
        self,
        recommendation_id: str,
        *,
        decision: str,
        reviewer_id: str,
        reason: str = "",
        reviewer_role: str = "operator",
    ) -> AdvisoryRecommendation:
        """Enforce governed review transitions with expiry, role & advisory-only locks."""
        norm = str(decision or "").upper().strip()
        allowed = {
            RecommendationStatus.PENDING_REVIEW.value,
            RecommendationStatus.APPROVED.value,
            RecommendationStatus.REJECTED.value,
            RecommendationStatus.WITHDRAWN.value,
            RecommendationStatus.SUPERSEDED.value,
        }
        if norm not in allowed:
            raise ValueError(f"Unsupported transition decision '{norm}'. Allowed: {sorted(allowed)}")
        if str(reviewer_role).lower().strip() not in ("operator", "auditor", "soc_lead"):
            raise PermissionError(f"Role '{reviewer_role}' not authorized to decide advisory recommendations")

        with self._lock:
            rec = self._items.get(recommendation_id)
            if rec is None:
                raise KeyError(f"Recommendation '{recommendation_id}' not found")
            if rec.is_expired() and norm == RecommendationStatus.APPROVED.value:
                rec.status = RecommendationStatus.EXPIRED.value
                rec.change_history.append({"ts": time.time(), "action": "EXPIRED_ON_APPROVE_ATTEMPT", "by": reviewer_id})
                self._save()
                raise ValueError(f"Recommendation '{recommendation_id}' expired and cannot be approved")
            if rec.status in (RecommendationStatus.EXPIRED.value, RecommendationStatus.SUPERSEDED.value) and norm == RecommendationStatus.APPROVED.value:
                raise ValueError(f"Recommendation '{recommendation_id}' is {rec.status} and cannot be approved")

            rec.status = norm
            rec.reviewer_id = reviewer_id
            rec.decision_reason = reason
            rec.decided_at = time.time()
            rec.advisory_only = True
            rec.can_auto_execute = False
            rec.change_history.append({"ts": rec.decided_at, "action": norm, "by": reviewer_id, "reason": reason})
            self._save()
            return rec

    def list_all(self, *, status: str | None = None, environment: str | None = None) -> list[AdvisoryRecommendation]:
        with self._lock:
            now = time.time()
            changed = False
            for r in self._items.values():
                if r.status == RecommendationStatus.PENDING_REVIEW.value and r.is_expired(now):
                    r.status = RecommendationStatus.EXPIRED.value
                    r.change_history.append({"ts": now, "action": "AUTO_EXPIRED"})
                    changed = True
            if changed:
                self._save()
            rows = sorted(self._items.values(), key=lambda x: x.created_at, reverse=True)
            if status:
                rows = [r for r in rows if r.status == status.upper().strip()]
            if environment:
                rows = [r for r in rows if r.applicable_environment == environment.upper().strip()]
            return rows

    def get(self, recommendation_id: str) -> AdvisoryRecommendation | None:
        with self._lock:
            return self._items.get(recommendation_id)


class AdaptiveRecommendationEngine:
    """Synthesizes evidence-backed, sample-size-honest advisory recommendations."""

    @staticmethod
    def generate_from_experiences(
        experiences: list[IncidentExperience],
        registry: RecommendationRegistry,
        *,
        min_samples: int = 3,
    ) -> list[AdvisoryRecommendation]:
        analytics = compute_effectiveness_analytics(experiences, min_reliable_samples=min_samples)
        created: list[AdvisoryRecommendation] = []
        eligible = [e for e in experiences if e.learning_eligible]
        if not eligible:
            return created

        # 1. Avoid unsuccessful / high-rollback action recommendation
        for row in analytics:
            n = int(row["sample_count"])
            rb_rate = row["rollback_count"] / max(1, n)
            fail_rate = row["failed_verification_count"] / max(1, n)
            if n >= min_samples and (rb_rate >= 0.40 or fail_rate >= 0.50):
                refs = [
                    e.incident_id
                    for e in eligible
                    if e.execution_environment == row["execution_environment"]
                    and e.proposed_response == row["proposed_response"]
                    and (e.rolled_back or e.verification_status in ("NOT_VERIFIED", "FAILED", "LAB_VERIFICATION_FAILED"))
                ][:8]
                rec = AdvisoryRecommendation(
                    recommendation_id=f"REC-{uuid.uuid4().hex[:8].upper()}",
                    version=1,
                    category=RecommendationCategory.AVOID_UNSUCCESSFUL_ACTION.value,
                    title=f"Review failure/rollback rate for {row['proposed_response']} ({row['execution_environment']})",
                    proposed_improvement=(
                        f"Prefer reversible RATE_LIMIT_IP or stronger evidence checks before {row['proposed_response']} on {row['incident_type']} incidents."
                    ),
                    expected_benefit=f"Reduce rollback rate ({rb_rate:.0%}) and failed verification rate ({fail_rate:.0%}) across n={n} episodes.",
                    supporting_experience_refs=refs,
                    confidence=round(min(0.90, 0.55 + 0.03 * n), 3),
                    uncertainty=f"Wilson 95% effectiveness CI=[{row['wilson_ci_low']:.2f}, {row['wilson_ci_high']:.2f}] (n={n}).",
                    safety_implications="Advisory only: Guardian safety engine continues independent gating; zero automatic rule relaxation.",
                    applicable_environment=row["execution_environment"],
                    policy_compatibility="Guardian v4.2.0 / SAFE_MODE=True",
                    required_reviewer_role="operator",
                    rollback_strategy="Withdraw recommendation in registry; advisory context ceases immediately.",
                    status=RecommendationStatus.PENDING_REVIEW.value,
                )
                created.append(registry.register_or_supersede(rec))

        # 2. Playbook effectiveness reinforcement (STRICTLY same environment)
        for row in analytics:
            n = int(row["sample_count"])
            if n >= min_samples and row["effectiveness_rate"] >= 0.70 and row["rollback_count"] == 0:
                refs = [
                    e.incident_id
                    for e in eligible
                    if e.execution_environment == row["execution_environment"] and e.proposed_response == row["proposed_response"]
                ][:8]
                rec = AdvisoryRecommendation(
                    recommendation_id=f"REC-{uuid.uuid4().hex[:8].upper()}",
                    version=1,
                    category=RecommendationCategory.PLAYBOOK_SELECTION.value,
                    title=f"Advisory playbook pattern: {row['proposed_response']} in {row['execution_environment']}",
                    proposed_improvement=f"Surface {row['proposed_response']} as top advisory option for verified {row['incident_type']} cases.",
                    expected_benefit=f"Observed {row['effectiveness_rate']:.0%} verified resolution with mean TRR={row['mean_trr']:.2f} (n={n}).",
                    supporting_experience_refs=refs,
                    confidence=round(min(0.92, 0.60 + 0.03 * n), 3),
                    uncertainty=f"CI=[{row['wilson_ci_low']:.2f}, {row['wilson_ci_high']:.2f}]; strictly scoped to {row['execution_environment']}.",
                    safety_implications="Does not bypass human approval or authorize host/production execution.",
                    applicable_environment=row["execution_environment"],
                    policy_compatibility="Guardian v4.2.0 / SAFE_MODE=True",
                    required_reviewer_role="operator",
                    rollback_strategy="Reject or withdraw advisory record cleanly without modifying any code.",
                    status=RecommendationStatus.PENDING_REVIEW.value,
                )
                created.append(registry.register_or_supersede(rec))

        # 3. Evidence collection & insufficient-diagnosis recommendation
        weak_exps = [e for e in eligible if e.diagnosis_status in ("INSUFFICIENT_EVIDENCE", "UNDETERMINED")]
        if len(weak_exps) >= 2:
            rec = AdvisoryRecommendation(
                recommendation_id=f"REC-{uuid.uuid4().hex[:8].upper()}",
                version=1,
                category=RecommendationCategory.EVIDENCE_COLLECTION.value,
                title="Enrich telemetry corroboration prior to containment proposals",
                proposed_improvement="Collect multi-source flow + IOC context before escalating marginal-confidence alerts.",
                expected_benefit=f"Address {len(weak_exps)} prior weak-evidence blocks and reduce false-positive triage burden.",
                supporting_experience_refs=[e.incident_id for e in weak_exps[:8]],
                confidence=0.72,
                uncertainty=f"Derived from n={len(weak_exps)} Guardian-blocked / undetermined diagnoses.",
                safety_implications="Conservative safeguard only; preserves or strengthens evidence gates.",
                applicable_environment=ExperienceEnvironment.SIMULATED.value,
                policy_compatibility="Guardian v4.2.0 / SAFE_MODE=True",
                required_reviewer_role="operator",
                rollback_strategy="Withdraw advisory checklist recommendation.",
                status=RecommendationStatus.PENDING_REVIEW.value,
            )
            created.append(registry.register_or_supersede(rec))

        return created


recommendation_registry = RecommendationRegistry()
