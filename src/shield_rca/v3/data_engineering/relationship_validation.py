"""Entity, relationship, duplicate & data quality validation (Phase 9.0E)."""

from __future__ import annotations

from collections import Counter
from typing import Any


def validate_entity_relationship_graph(
    entities: list[dict[str, Any]],
    relationships: list[dict[str, Any]],
    *,
    entity_id_key: str = "entity_id",
    label_key: str = "entity_label",
    src_key: str = "source_entity_id",
    tgt_key: str = "target_entity_id",
    external_prefixes: tuple[str, ...] = ("http://", "https://", "d3f:", "attack:", "CWE-", "CAPEC-", "CVE-"),
) -> dict[str, Any]:
    """Validate referential integrity, exact duplicates, and same-label distinct entities."""
    ent_ids = [str(e.get(entity_id_key, "")).strip() for e in entities]
    id_set = {i for i in ent_ids if i}
    ent_dups = sum(c - 1 for c in Counter(ent_ids).values() if c > 1)

    labels_to_ids: dict[str, set[str]] = {}
    for e in entities:
        eid = str(e.get(entity_id_key, "")).strip()
        lbl = str(e.get(label_key, "")).strip()
        if eid and lbl:
            labels_to_ids.setdefault(lbl, set()).add(eid)
    distinct_entities_sharing_label = sum(1 for ids in labels_to_ids.values() if len(ids) > 1)

    rel_keys = [
        (
            str(r.get(src_key, "")),
            str(r.get("predicate") or r.get("relationship_type") or r.get("nature") or ""),
            str(r.get(tgt_key, "")),
        )
        for r in relationships
    ]
    exact_rel_dups = sum(c - 1 for c in Counter(rel_keys).values() if c > 1)

    dangling_internal = 0
    external_refs = 0
    for r in relationships:
        for field_val in (str(r.get(src_key, "")).strip(), str(r.get(tgt_key, "")).strip()):
            if not field_val or field_val in id_set:
                continue
            if field_val.startswith(external_prefixes):
                external_refs += 1
            else:
                dangling_internal += 1

    return {
        "entity_rows": len(entities),
        "distinct_entity_ids": len(id_set),
        "exact_entity_duplicates": ent_dups,
        "distinct_entities_sharing_label": distinct_entities_sharing_label,
        "relationship_rows": len(relationships),
        "distinct_relationships": len(set(rel_keys)),
        "exact_relationship_duplicates": exact_rel_dups,
        "dangling_internal_references": dangling_internal,
        "legitimate_external_references": external_refs,
        "referential_integrity_ok": dangling_internal == 0,
    }


def validate_record_quality(
    rows: list[dict[str, Any]],
    *,
    required_fields: list[str],
    id_field: str | None = None,
    probability_fields: list[str] | None = None,
    score_ranges: dict[str, tuple[float, float]] | None = None,
) -> dict[str, Any]:
    """Measure completeness, missing vs false, invalid probabilities/scores, and exact duplicates."""
    missing_counts = {f: 0 for f in required_fields}
    invalid_probs = 0
    invalid_scores = 0
    invalid_ids = 0
    accepted = 0
    rejected = 0
    blocking_errors: list[str] = []
    warnings: list[str] = []

    seen_hashes: set[tuple[Any, ...]] = set()
    exact_dups = 0

    for row in rows:
        row_ok = True
        for f in required_fields:
            val = row.get(f)
            # Explicitly distinguish False / 0 from missing (None or empty string)
            if val is None or (isinstance(val, str) and not val.strip()):
                missing_counts[f] += 1
                row_ok = False
        if id_field:
            iv = row.get(id_field)
            if not iv or not isinstance(iv, str) or not iv.strip():
                invalid_ids += 1
                row_ok = False
        for pf in probability_fields or []:
            pv = row.get(pf)
            if pv is not None:
                try:
                    fv = float(pv)
                    if not (0.0 <= fv <= 1.0):
                        invalid_probs += 1
                        row_ok = False
                except (TypeError, ValueError):
                    invalid_probs += 1
                    row_ok = False
        for sf, (lo, hi) in (score_ranges or {}).items():
            sv = row.get(sf)
            if sv is not None:
                try:
                    fv = float(sv)
                    if not (lo <= fv <= hi):
                        invalid_scores += 1
                        row_ok = False
                except (TypeError, ValueError):
                    invalid_scores += 1
                    row_ok = False

        key = tuple(sorted((k, repr(v)) for k, v in row.items()))
        if key in seen_hashes:
            exact_dups += 1
        else:
            seen_hashes.add(key)

        if row_ok:
            accepted += 1
        else:
            rejected += 1

    if invalid_probs > 0:
        blocking_errors.append(f"INVALID_PROBABILITIES: {invalid_probs}")
    if invalid_scores > 0:
        blocking_errors.append(f"INVALID_SCORES: {invalid_scores}")
    if invalid_ids > 0:
        blocking_errors.append(f"INVALID_IDS: {invalid_ids}")
    if exact_dups > 0:
        warnings.append(f"EXACT_DUPLICATES: {exact_dups}")
    for f, cnt in missing_counts.items():
        if cnt > 0:
            warnings.append(f"MISSING_REQUIRED_{f}: {cnt}")

    return {
        "input_rows": len(rows),
        "accepted_rows": accepted,
        "rejected_rows": rejected,
        "missing_required_counts": missing_counts,
        "invalid_ids": invalid_ids,
        "invalid_probabilities": invalid_probs,
        "invalid_scores": invalid_scores,
        "exact_duplicates": exact_dups,
        "completeness_ratio": round(accepted / max(1, len(rows)), 4) if rows else 1.0,
        "blocking_errors": blocking_errors,
        "warnings": warnings,
        "passed": len(blocking_errors) == 0,
    }
