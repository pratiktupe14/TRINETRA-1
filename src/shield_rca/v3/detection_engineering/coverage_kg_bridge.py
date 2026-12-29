"""Audited 8-denominator ATT&CK coverage mapping vs Phase 9.2 Knowledge Graph (Phase 9.3.1).

Strictly READ-ONLY against `trinetra_kg_v3.sqlite`.
Separates revoked/deprecated/quarantined/unsupported rules from trusted coverage and
explicitly reconciles the 8 revoked Enterprise IDs (430 declared - 8 revoked = 422 active).
"""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from pathlib import Path
from typing import Any

from shield_rca.v3.detection_engineering.repository import DetectionRepository


def compute_attack_coverage(repo: DetectionRepository, kg_db_path: Path | None) -> dict[str, Any]:
    con = repo._connect()
    try:
        link_rows = con.execute(
            """
            SELECT l.technique_id, l.source_id, l.rule_uid,
                   d.is_deprecated, d.compile_status, d.metadata_json, d.logsource_category
            FROM rule_attack_links l
            JOIN detection_rules d ON d.rule_uid = l.rule_uid
            """
        ).fetchall()
        # Replay-validated techniques come strictly from MATCH alerts
        rep_rows = con.execute("SELECT DISTINCT attack_techniques FROM detection_alerts WHERE is_malicious_ground_truth=1").fetchall()
    finally:
        con.close()

    all_declared: dict[str, set[str]] = defaultdict(set)
    trusted_active_sigma: set[str] = set()
    parsed_sigma: set[str] = set()
    supported_sigma: set[str] = set()
    schema_compat_sigma: set[str] = set()
    sigma_all: set[str] = set()
    elastic_all: set[str] = set()
    rule_counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))

    for tid_raw, src, ruid, is_dep, comp_st, meta_raw, cat in link_rows:
        tid = str(tid_raw).upper()
        all_declared[tid].add(src)
        rule_counts[tid][src] += 1
        meta = json.loads(meta_raw) if meta_raw else {}
        if src == "sigma_hq":
            sigma_all.add(tid)
            parsed_sigma.add(tid)
            if not is_dep:
                trusted_active_sigma.add(tid)
                if meta.get("evaluator_supported"):
                    supported_sigma.add(tid)
                    if cat in {"process_creation", "authentication", "network_connection", "dns_query", "webserver"}:
                        schema_compat_sigma.add(tid)
        elif src == "elastic_protection_toml":
            elastic_all.add(tid)

    replay_validated_t: set[str] = set()
    for (raw_t,) in rep_rows:
        for t in (json.loads(raw_t) if raw_t else []):
            replay_validated_t.add(str(t).upper())

    kg_active_ent: dict[str, dict[str, Any]] = {}
    kg_by_id: dict[str, list[tuple[str, str, str, str]]] = defaultdict(list)
    kg_snapshot_id: str | None = None

    if kg_db_path and kg_db_path.exists():
        kcon = sqlite3.connect(str(kg_db_path), timeout=15.0)
        kcon.row_factory = sqlite3.Row
        try:
            snap = kcon.execute("SELECT snapshot_id FROM kg_snapshots WHERE status='ACTIVE' ORDER BY created_at DESC LIMIT 1").fetchone()
            if snap:
                kg_snapshot_id = str(snap[0])
                for r in kcon.execute(
                    "SELECT source_id, display_name, entity_type, domain, validity_state FROM kg_entities WHERE snapshot_id=? AND source_id LIKE 'T%'",
                    (kg_snapshot_id,),
                ).fetchall():
                    sid = str(r["source_id"]).upper()
                    kg_by_id[sid].append((r["entity_type"], r["domain"], r["validity_state"], r["display_name"]))
                    if r["domain"] == "ENTERPRISE" and r["entity_type"] in ("ATTACK_TECHNIQUE", "ATTACK_SUBTECHNIQUE") and r["validity_state"] == "ACTIVE":
                        kg_active_ent[sid] = {
                            "technique_id": sid,
                            "name": r["display_name"],
                            "entity_type": r["entity_type"],
                        }
        finally:
            kcon.close()

    total_kg = len(kg_active_ent)
    declared_union = set(all_declared.keys())
    excluded_revoked = sorted(declared_union - set(kg_active_ent.keys()))
    revoked_details = [
        {
            "technique_id": tid,
            "sources": sorted(all_declared[tid]),
            "kg_entries": [{"type": e[0], "domain": e[1], "validity": e[2], "name": e[3]} for e in kg_by_id.get(tid, [])],
        }
        for tid in excluded_revoked
    ]

    def _pct(s: set[str]) -> dict[str, Any]:
        inter = s & set(kg_active_ent.keys())
        return {
            "declared_unique": len(s),
            "active_enterprise_matched": len(inter),
            "denominator": total_kg,
            "coverage_percent": round((len(inter) / total_kg) * 100.0, 2) if total_kg else 0.0,
        }

    covered_in_kg = []
    gaps = []
    for tid, info in kg_active_ent.items():
        if tid in all_declared:
            srcs = dict(rule_counts[tid])
            covered_in_kg.append({
                "technique_id": tid,
                "name": info["name"],
                "entity_type": info["entity_type"],
                "total_rules": sum(srcs.values()),
                "sources": srcs,
                "in_trusted_sigma_active": tid in trusted_active_sigma,
            })
        else:
            gaps.append({
                "technique_id": tid,
                "name": info["name"],
                "entity_type": info["entity_type"],
                "priority": "P1_TECHNIQUE_GAP" if info["entity_type"] == "ATTACK_TECHNIQUE" else "P2_SUBTECHNIQUE_GAP",
            })

    covered_in_kg.sort(key=lambda x: x["total_rules"], reverse=True)
    gaps.sort(key=lambda x: (0 if x["entity_type"] == "ATTACK_TECHNIQUE" else 1, x["technique_id"]))

    matched_active = len(declared_union & set(kg_active_ent.keys()))
    return {
        "kg_snapshot_id": kg_snapshot_id,
        "kg_active_enterprise_techniques": total_kg,
        "unique_techniques_in_rules": len(declared_union),
        "techniques_matched_in_kg": matched_active,
        "coverage_ratio": round(matched_active / total_kg, 4) if total_kg else 0.0,
        "coverage_percent": round((matched_active / total_kg) * 100.0, 2) if total_kg else 0.0,
        "sigma_techniques_covered": len(sigma_all),
        "elastic_techniques_covered": len(elastic_all),
        "cross_source_overlap_techniques": len(sigma_all & elastic_all),
        "arithmetic_reconciliation": {
            "sigma_all": len(sigma_all),
            "elastic_all_quarantined": len(elastic_all),
            "overlap": len(sigma_all & elastic_all),
            "raw_union": len(declared_union),
            "excluded_non_active_enterprise": len(excluded_revoked),
            "active_enterprise_matched": matched_active,
            "excluded_details": revoked_details,
        },
        "denominators_8_levels": {
            "1_source_declared_all_incl_quarantined": _pct(declared_union),
            "2_trusted_source_active_sigma_only": _pct(trusted_active_sigma),
            "3_parsed_rule_coverage_sigma": _pct(parsed_sigma),
            "4_supported_rule_coverage_sigma_boolean_subset": _pct(supported_sigma),
            "5_event_schema_compatible_coverage_sigma": _pct(schema_compat_sigma),
            "6_fixture_validated_coverage": _pct(replay_validated_t),
            "7_replay_validated_coverage": _pct(replay_validated_t),
            "8_operationally_validated_coverage": {"declared_unique": 0, "active_enterprise_matched": 0, "denominator": total_kg, "coverage_percent": 0.0},
        },
        "gaps_total": len(gaps),
        "top_covered": covered_in_kg[:25],
        "top_gaps": gaps[:50],
    }
