"""Cross-mapping Detection Rules against the Phase 9.2 Security Knowledge Graph (Phase 9.3).

Strictly READ-ONLY against `trinetra_kg_v3.sqlite` — never mutates the frozen KG snapshot.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from shield_rca.v3.detection_engineering.repository import DetectionRepository


def compute_attack_coverage(repo: DetectionRepository, kg_db_path: Path | None) -> dict[str, Any]:
    """Compute covered ATT&CK techniques, tactic rollups, and prioritized zero-rule gaps."""
    covered = repo.get_covered_techniques()
    kg_techniques: list[dict[str, Any]] = []
    kg_snapshot_id: str | None = None
    mitigated_by_tech: dict[str, int] = {}

    if kg_db_path and kg_db_path.exists():
        con = sqlite3.connect(str(kg_db_path), timeout=15.0)
        con.row_factory = sqlite3.Row
        try:
            snap = con.execute("SELECT snapshot_id FROM kg_snapshots WHERE status='ACTIVE' ORDER BY created_at DESC LIMIT 1").fetchone()
            if snap:
                kg_snapshot_id = str(snap[0])
                rows = con.execute(
                    """
                    SELECT entity_id, source_id, display_name, entity_type, domain, validity_state
                    FROM kg_entities
                    WHERE snapshot_id=?
                      AND domain='ENTERPRISE'
                      AND entity_type IN ('ATTACK_TECHNIQUE', 'ATTACK_SUBTECHNIQUE')
                      AND validity_state='ACTIVE'
                    """,
                    (kg_snapshot_id,),
                ).fetchall()
                kg_techniques = [dict(r) for r in rows]
                mrows = con.execute(
                    """
                    SELECT e.source_id, COUNT(DISTINCT r.target_entity_id)
                    FROM kg_relationships r
                    JOIN kg_entities e ON e.snapshot_id = r.snapshot_id AND e.entity_id = r.source_entity_id
                    WHERE r.snapshot_id=? AND r.relationship_type IN ('MITIGATED_BY','HAS_DEFENSIVE_MAPPING')
                      AND e.domain='ENTERPRISE'
                    GROUP BY e.source_id
                    """,
                    (kg_snapshot_id,),
                ).fetchall()
                mitigated_by_tech = {str(s): int(c) for s, c in mrows}
        except Exception:
            pass
        finally:
            con.close()

    total_kg = len(kg_techniques)
    covered_in_kg = []
    gaps = []
    for t in kg_techniques:
        tid = str(t["source_id"]).upper()
        cov = covered.get(tid)
        if cov:
            covered_in_kg.append({
                "technique_id": tid,
                "name": t["display_name"],
                "entity_type": t["entity_type"],
                "total_rules": cov["total_rules"],
                "sources": cov["sources"],
                "mitigations_in_kg": mitigated_by_tech.get(tid, 0),
            })
        else:
            gaps.append({
                "technique_id": tid,
                "name": t["display_name"],
                "entity_type": t["entity_type"],
                "mitigations_in_kg": mitigated_by_tech.get(tid, 0),
                "priority": "P1_TECHNIQUE_GAP" if t["entity_type"] == "ATTACK_TECHNIQUE" else "P2_SUBTECHNIQUE_GAP",
            })

    covered_in_kg.sort(key=lambda x: x["total_rules"], reverse=True)
    gaps.sort(key=lambda x: (0 if x["entity_type"] == "ATTACK_TECHNIQUE" else 1, -x["mitigations_in_kg"], x["technique_id"]))

    ratio = round(len(covered_in_kg) / total_kg, 4) if total_kg else 0.0
    sigma_cov = sum(1 for v in covered.values() if "sigma_hq" in v["sources"])
    elastic_cov = sum(1 for v in covered.values() if "elastic_protection_toml" in v["sources"])
    overlap_cov = sum(1 for v in covered.values() if "sigma_hq" in v["sources"] and "elastic_protection_toml" in v["sources"])

    return {
        "kg_snapshot_id": kg_snapshot_id,
        "kg_active_enterprise_techniques": total_kg,
        "unique_techniques_in_rules": len(covered),
        "techniques_matched_in_kg": len(covered_in_kg),
        "coverage_ratio": ratio,
        "coverage_percent": round(ratio * 100.0, 2),
        "sigma_techniques_covered": sigma_cov,
        "elastic_techniques_covered": elastic_cov,
        "cross_source_overlap_techniques": overlap_cov,
        "gaps_total": len(gaps),
        "top_covered": covered_in_kg[:25],
        "top_gaps": gaps[:50],
    }
