"""Streaming Disposable FIM, Reputation Lookup, Process Evidence & Explainable Risk."""

from __future__ import annotations

import hashlib
import time
from pathlib import Path
from typing import Any

from .config import MAX_FIM_FILE_BYTES, MAX_FIM_FILES, ReputationClass, STREAM_CHUNK
from .models import ReputationLookupResult, RiskAssessmentResult
from .privacy import is_safe_fixture_path, redact_sensitive


def _sha256_stream(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for ch in iter(lambda: f.read(STREAM_CHUNK), b""):
            h.update(ch)
    return h.hexdigest()


class DisposableFixtureFIM:
    """Streaming SHA-256 FIM strictly scoped to authorized disposable fixture roots."""

    def __init__(self, allowed_root: Path) -> None:
        self.allowed_root = Path(allowed_root)

    def snapshot(self, target_dir: Path, *, version: int = 1) -> dict[str, Any]:
        ok, reason = is_safe_fixture_path(target_dir, self.allowed_root)
        if not ok:
            raise PermissionError(reason)
        manifest: dict[str, dict[str, Any]] = {}
        skipped: list[dict[str, str]] = []
        for p in sorted(target_dir.rglob("*")):
            if len(manifest) >= MAX_FIM_FILES:
                break
            if p.is_dir():
                continue
            p_ok, p_reason = is_safe_fixture_path(p, self.allowed_root)
            if not p_ok:
                skipped.append({"name": p.name, "reason": p_reason})
                continue
            sz = p.stat().st_size
            if sz > MAX_FIM_FILE_BYTES:
                skipped.append({"name": p.name, "reason": "OVERSIZED_FILE_SKIPPED"})
                continue
            rel = p.relative_to(target_dir).as_posix()
            manifest[rel] = {"sha256": _sha256_stream(p), "size_bytes": int(sz)}
        # Detect duplicates by exact SHA-256
        by_sha: dict[str, list[str]] = {}
        for rel, meta in manifest.items():
            by_sha.setdefault(meta["sha256"], []).append(rel)
        duplicates = [rels for rels in by_sha.values() if len(rels) > 1]
        return {
            "version": version,
            "file_count": len(manifest),
            "manifest": manifest,
            "duplicates": duplicates,
            "skipped": skipped,
            "observed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }

    def compare(self, baseline: dict[str, Any], target_dir: Path) -> dict[str, Any]:
        now_snap = self.snapshot(target_dir, version=baseline.get("version", 1) + 1)
        old_m = baseline["manifest"]
        new_m = now_snap["manifest"]
        created = sorted(set(new_m) - set(old_m))
        deleted = sorted(set(old_m) - set(new_m))
        modified = sorted(k for k in (set(old_m) & set(new_m)) if old_m[k]["sha256"] != new_m[k]["sha256"])
        # Rename heuristic by matching exact SHA-256 between deleted and created
        del_by_sha = {old_m[d]["sha256"]: d for d in deleted}
        renamed = {del_by_sha[new_m[c]["sha256"]]: c for c in created if new_m[c]["sha256"] in del_by_sha}
        return {
            "created": created,
            "deleted": deleted,
            "modified": modified,
            "renamed": renamed,
            "duplicates": now_snap["duplicates"],
            "changes_total": len(created) + len(deleted) + len(modified),
        }


def lookup_hash_reputation(
    sha256: str,
    local_intel: dict[str, list[dict[str, Any]]],
    *,
    now_ts: float | None = None,
) -> ReputationLookupResult:
    """Lookup hash against approved metadata intel ONLY (never uploads private files)."""
    now = now_ts if now_ts is not None else time.time()
    records = local_intel.get(sha256.lower(), [])
    if not records:
        return ReputationLookupResult(
            sha256=sha256,
            classification=ReputationClass.UNKNOWN_REPUTATION,
            source="local_metadata_only",
            confidence=0.0,
            fresh=True,
            notes="Unknown reputation remains UNKNOWN; no external upload performed.",
        )
    fresh_recs = [r for r in records if float(r.get("expires_at", now + 1)) >= now]
    if not fresh_recs:
        return ReputationLookupResult(
            sha256=sha256,
            classification=ReputationClass.EXPIRED_EVIDENCE,
            source=str(records[0].get("source", "local_metadata")),
            confidence=0.1,
            fresh=False,
            notes="All matching indicators are expired.",
        )
    verdicts = {str(r.get("verdict", "UNKNOWN")) for r in fresh_recs}
    if len(verdicts) > 1:
        return ReputationLookupResult(
            sha256=sha256,
            classification=ReputationClass.CONFLICTING_EVIDENCE,
            source="multiple_local_sources",
            confidence=0.25,
            fresh=True,
            notes=f"Conflicting verdicts: {sorted(verdicts)}",
        )
    top = fresh_recs[0]
    cls = ReputationClass.MATCHED_FIXTURE if top.get("fixture_marker") else ReputationClass.KNOWN_REPUTATION
    return ReputationLookupResult(
        sha256=sha256,
        classification=cls,
        source=str(top.get("source", "local_metadata")),
        confidence=float(top.get("confidence", 0.7)),
        fresh=True,
        provenance=str(top.get("provenance", "metadata_only")),
        notes=str(top.get("notes", "")),
    )


def sanitize_process_evidence(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Redact sensitive arguments, credentials & never store process memory."""
    cleaned = []
    for r in rows:
        item = redact_sensitive(r)
        item["memory_inspected"] = False
        item["terminated_by_trinetra"] = False
        cleaned.append(item)
    return cleaned


def compute_explainable_endpoint_risk(
    *,
    endpoint_ref: str,
    observed_signals: dict[str, float | None],
    evidence_refs: list[str],
    dedup_keys: list[str] | None = None,
) -> RiskAssessmentResult:
    """Deduplicated heuristic endpoint risk (NOT a calibrated probability!)."""
    seen: set[str] = set()
    factors: list[dict[str, Any]] = []
    missing: list[str] = []
    total = 0.0
    max_w = 0.0

    weights = {
        "integrity_changes": 25.0,
        "provider_unavailable": 15.0,
        "vuln_exposure": 20.0,
        "identity_risk": 15.0,
        "backup_gap": 15.0,
        "detection_matches": 10.0,
    }
    for k, w in weights.items():
        if dedup_keys and k in seen:
            continue
        seen.add(k)
        v = observed_signals.get(k)
        if v is None:
            missing.append(k)
            continue
        clamped = max(0.0, min(1.0, float(v)))
        contrib = round(clamped * w, 2)
        total += contrib
        max_w += w
        factors.append({"factor": k, "normalized_value": clamped, "weight": w, "contribution": contrib})

    if max_w == 0.0:
        cat = "INSUFFICIENT_EVIDENCE"
        score = 0.0
    else:
        score = round(min(100.0, total), 2)
        cat = "HIGH" if score >= 70 else ("ELEVATED" if score >= 45 else ("MODERATE" if score >= 20 else "LOW"))

    return RiskAssessmentResult(
        endpoint_ref=endpoint_ref,
        risk_category=cat,
        heuristic_score=score,
        is_calibrated_probability=False,
        contributing_factors=factors,
        missing_evidence=missing,
        evidence_refs=sorted(set(evidence_refs)),
        evidence_separation={"observed": "local_metadata", "derived": "heuristic_composite", "predicted": "none", "simulated": "none"},
        recommended_review="Human operator review recommended; heuristic score is NOT a calibrated probability.",
    )
