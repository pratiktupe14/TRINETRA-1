"""Indexed bounded event-time temporal & cross-domain correlation engine (Phase 9.8).

Avoids quadratic O(N^2) pairwise scanning by bucketing/sorting observations per (namespace, entity)
and walking only within the configured event-time window.
Enforces causal replay (future events never affect earlier correlation states) and prevents
double-counting multiple derived representations of the same original observation.
"""

from __future__ import annotations

import hashlib
from collections import defaultdict
from typing import Any

from shield_rca.v3.incident_intelligence.config import (
    CorrelationOutcome,
    TEMPORAL_WINDOWS_SEC,
)
from shield_rca.v3.incident_intelligence.evidence_contracts import EvidenceRecord


def _effective_root_id(ev: EvidenceRecord) -> str:
    return ev.derived_from_id or ev.evidence_id


def _is_compatible_cross_domain(a: EvidenceRecord, b: EvidenceRecord) -> bool:
    """Prevent unrelated DERIVED/PREDICTED evidence from generating false CORRELATED edges."""
    pair = frozenset({a.source_domain, b.source_domain})
    # DERIVED detection alerts should corroborate their source telemetry (NETWORK/ENDPOINT),
    # not unrelated IDENTITY auth bursts unless they share an explicit root observation.
    if (a.evidence_class == "DERIVED" or b.evidence_class == "DERIVED") and "DETECTION" in pair and "IDENTITY" in pair:
        return False
    # PREDICTED AI scores only corroborate disruptive/telemetry domains, not passive HEALTHY checks
    if (a.evidence_class == "PREDICTED" or b.evidence_class == "PREDICTED") and "SYSTEM_HEALTH" in pair:
        return False
    return True


def correlate_events(
    events: list[EvidenceRecord],
    *,
    window_key: str = "5m",
    max_pairs_per_entity: int = 200,
    shared_devices: set[str] | None = None,
    causal_cutoff_ts: float | None = None,
) -> list[dict[str, Any]]:
    """Bounded cross-domain event-time correlation over normalized EvidenceRecords."""
    window_sec = float(TEMPORAL_WINDOWS_SEC.get(window_key, 300))
    # Causal replay guard: never let future events past cutoff affect earlier decisions
    eligible = [
        e for e in events
        if (causal_cutoff_ts is None or (e.observed_at_num is not None and e.observed_at_num <= causal_cutoff_ts))
    ]

    # Group by (source_namespace, entity_ref) -> prevents cross-namespace false joins and O(N^2)!
    buckets: dict[tuple[str, str], list[EvidenceRecord]] = defaultdict(list)
    for ev in eligible:
        for ent in ev.entity_refs:
            buckets[(ev.source_namespace, ent)].append(ev)

    correlations: list[dict[str, Any]] = []
    seen_pairs: set[tuple[str, str]] = set()

    for (ns, ent), items in buckets.items():
        if len(items) < 2:
            continue
        # Separate dated vs missing-timestamp items explicitly
        dated = sorted([x for x in items if x.observed_at_num is not None], key=lambda x: x.observed_at_num or 0.0)
        # Check sliding event-time window strictly forward from each observation
        emitted_here = 0
        for i, a in enumerate(dated):
            if emitted_here >= max_pairs_per_entity:
                break
            ta = a.observed_at_num
            assert ta is not None
            for j in range(i + 1, len(dated)):
                b = dated[j]
                tb = b.observed_at_num
                assert tb is not None
                dt = tb - ta
                if dt > window_sec:
                    break  # Sorted! No later item can be within window
                # Refuse mixing relative and absolute epoch timestamps silently
                if (a.timestamp_precision == "RELATIVE_OFFSET") != (b.timestamp_precision == "RELATIVE_OFFSET"):
                    continue
                pair_key = (min(a.evidence_id, b.evidence_id), max(a.evidence_id, b.evidence_id))
                if pair_key in seen_pairs:
                    continue
                seen_pairs.add(pair_key)

                # Anti-double-counting: derived from same root observation -> independent=False
                same_root = (_effective_root_id(a) == _effective_root_id(b))
                cross_domain = (a.source_domain != b.source_domain)
                ambiguous = bool(shared_devices and ent in shared_devices)
                conflicting = (a.raw_attributes.get("status") == "HEALTHY" and b.severity in {"MEDIUM", "HIGH", "CRITICAL"}) or (
                    b.raw_attributes.get("status") == "HEALTHY" and a.severity in {"MEDIUM", "HIGH", "CRITICAL"}
                )
                compat = _is_compatible_cross_domain(a, b)

                if conflicting:
                    outcome = CorrelationOutcome.CONFLICTING_EVIDENCE.value
                    conf = 0.25
                    alt = ["Stale health check or partial failure across redundant replicas; predicted/alert severity conflicts with HEALTHY report"]
                elif same_root:
                    outcome = CorrelationOutcome.POSSIBLY_RELATED.value
                    conf = 0.35
                    alt = ["Derived representation of identical source observation (not independent corroboration)"]
                elif cross_domain and not compat:
                    outcome = CorrelationOutcome.POSSIBLY_RELATED.value
                    conf = 0.40
                    alt = ["Derived/predicted evidence shares entity & window but lacks direct semantic compatibility with peer domain"]
                elif cross_domain and not ambiguous:
                    outcome = CorrelationOutcome.CORRELATED.value
                    conf = round(max(0.4, min(0.92, 0.5 * (a.confidence + b.confidence) + (0.15 if dt <= 60 else 0.05))), 3)
                    alt = ["Coincidental concurrent activity or routine scheduled maintenance"]
                elif cross_domain and ambiguous:
                    outcome = CorrelationOutcome.POSSIBLY_RELATED.value
                    conf = 0.45
                    alt = ["Shared device ambiguity prevents confirming identical actor/process"]
                else:
                    outcome = CorrelationOutcome.POSSIBLY_RELATED.value
                    conf = round(max(0.3, min(0.8, 0.5 * (a.confidence + b.confidence))), 3)
                    alt = ["Same-domain repeated activity or burst"]

                cid = "corr_" + hashlib.sha256(f"{pair_key[0]}|{pair_key[1]}|{window_key}".encode()).hexdigest()[:14]
                correlations.append({
                    "correlation_id": cid,
                    "source_namespace": ns,
                    "entity_ref": ent,
                    "evidence_a_id": a.evidence_id,
                    "evidence_b_id": b.evidence_id,
                    "domains": sorted({a.source_domain, b.source_domain}),
                    "window_key": window_key,
                    "window_sec": int(window_sec),
                    "delta_sec": round(dt, 3),
                    "method": "INDEXED_EVENT_TIME_WINDOW",
                    "outcome": outcome,
                    "independent_corroboration": bool(cross_domain and compat and not same_root and not conflicting and a.evidence_class != "DERIVED" and b.evidence_class != "DERIVED"),
                    "confidence": conf,
                    "alternative_explanations": alt,
                    "conflicting_evidence": conflicting,
                    "missing_info": sorted(set(a.missing_fields + b.missing_fields)),
                    "causality_claimed": False,
                    "privacy_class": "PSEUDONYMOUS_INTERNAL",
                })
                emitted_here += 1
                if emitted_here >= max_pairs_per_entity:
                    break
    return correlations


def compare_two_namespaces(ev_a: EvidenceRecord, ev_b: EvidenceRecord) -> str:
    """Explicitly guard against merging events from unrelated dataset namespaces."""
    if ev_a.source_namespace != ev_b.source_namespace:
        return CorrelationOutcome.INCOMPATIBLE_NAMESPACE.value
    if ev_a.observed_at_num is None or ev_b.observed_at_num is None:
        return CorrelationOutcome.INSUFFICIENT_EVIDENCE.value
    return CorrelationOutcome.INDEPENDENT.value
