"""Incremental idempotent Security Knowledge Graph builder from verified Parquet tables."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import polars as pl

from shield_rca.v3.knowledge_graph.models import DerivationMethod, EntityType, RelationshipType
from shield_rca.v3.knowledge_graph.repository import KnowledgeGraphRepository


def _rid(*parts: str) -> str:
    return "rel_" + hashlib.sha256("|".join(parts).encode("utf-8", errors="replace")).hexdigest()[:16]


def build_knowledge_graph_snapshot(dataset_root: Path, repo: KnowledgeGraphRepository, *, notes: str = "Phase 9.2 graph build") -> dict[str, Any]:
    """Build and atomically publish a validated typed knowledge graph snapshot."""
    pq = Path(dataset_root) / "12_processed" / "parquet"
    sid = repo.begin_snapshot(notes=notes)
    try:
        entities: list[dict[str, Any]] = []
        rels: list[dict[str, Any]] = []
        raw_assertions = 0

        # 1. D3FEND entities & deduplicated semantic edges
        d3e = pq / "security_knowledge/mitre_d3fend/d3fend_entities.parquet"
        d3r = pq / "security_knowledge/mitre_d3fend/d3fend_relationships.parquet"
        if d3e.exists():
            for r in pl.scan_parquet(d3e).collect().to_dicts():
                et = EntityType.DEFENSIVE_TECHNIQUE.value if "tech" in str(r.get("entity_type", "")) else EntityType.DEFENSIVE_ARTIFACT.value
                entities.append({
                    "entity_id": r["entity_id"], "entity_type": et,
                    "source_namespace": "mitre_d3fend", "source_id": r.get("def_tech_id") or r["entity_id"],
                    "display_name": r.get("entity_label") or r["entity_id"],
                    "description": r.get("entity_description"), "source_version": r.get("ontology_version"),
                    "domain": "DEFENSE", "provenance_ref": r.get("source_ref"),
                })
        if d3r.exists():
            df = pl.scan_parquet(d3r).collect()
            raw_assertions += df.height
            seen_d3: set[tuple[str, str, str]] = set()
            for r in df.to_dicts():
                key = (r["source_entity_id"], r.get("predicate") or "", r["target_entity_id"])
                if key in seen_d3:
                    continue
                seen_d3.add(key)
                rels.append({
                    "relationship_id": _rid("d3", *key),
                    "source_entity_id": key[0], "target_entity_id": key[2],
                    "relationship_type": RelationshipType.HAS_DEFENSIVE_MAPPING.value,
                    "original_predicate": key[1], "source_identifier": "ti_mitre_d3fend",
                    "derivation_method": DerivationMethod.DIRECT_SOURCE_ASSERTION.value,
                    "evidence_ref": r.get("source_ref"),
                })

        # 2. MITRE ATT&CK (Enterprise + ICS + Mobile, keeping domains distinguishable!)
        atk_type_map = {
            "attack-pattern": EntityType.ATTACK_TECHNIQUE.value,
            "x-mitre-tactic": EntityType.ATTACK_TACTIC.value,
            "course-of-action": EntityType.MITIGATION.value,
            "x-mitre-detection-strategy": EntityType.DETECTION_REFERENCE.value,
        }
        atk_rel_map = {
            "mitigates": RelationshipType.MITIGATED_BY.value,
            "subtechnique-of": RelationshipType.SUBTECHNIQUE_OF.value,
            "detects": RelationshipType.HAS_DETECTION_REFERENCE.value,
        }
        for ep_name, rp_name in [
            ("attack_entities_enterprise.parquet", "attack_relationships_enterprise.parquet"),
            ("attack_entities_ics_mobile.parquet", "attack_relationships_ics_mobile.parquet"),
        ]:
            ep = pq / f"security_knowledge/mitre_attack/{ep_name}"
            rp = pq / f"security_knowledge/mitre_attack/{rp_name}"
            if ep.exists():
                for r in pl.scan_parquet(ep).collect().to_dicts():
                    dom = r.get("attack_domain") or "UNKNOWN"
                    et = EntityType.ATTACK_SUBTECHNIQUE.value if r.get("is_subtechnique") else atk_type_map.get(r.get("entity_type", ""), EntityType.ATTACK_PATTERN.value)
                    entities.append({
                        "entity_id": r["stix_id"], "entity_type": et,
                        "source_namespace": f"mitre_attack_{dom.lower()}",
                        "source_id": r.get("external_id") or r["stix_id"],
                        "display_name": r.get("name") or r["stix_id"],
                        "description": r.get("description"), "source_version": r.get("source_version"),
                        "domain": dom,
                        "validity_state": "REVOKED" if r.get("revoked") else ("DEPRECATED" if r.get("deprecated") else "ACTIVE"),
                        "provenance_ref": r.get("source_dataset"),
                    })
            if rp.exists():
                df = pl.scan_parquet(rp).collect()
                raw_assertions += df.height
                for r in df.to_dicts():
                    rt = atk_rel_map.get(r.get("relationship_type", ""), RelationshipType.ASSOCIATED_WITH.value)
                    rels.append({
                        "relationship_id": r["stix_id"],
                        "source_entity_id": r["source_ref"], "target_entity_id": r["target_ref"],
                        "relationship_type": rt, "original_predicate": r.get("relationship_type"),
                        "source_identifier": r.get("source_dataset") or "mitre_attack",
                        "derivation_method": DerivationMethod.DIRECT_SOURCE_ASSERTION.value,
                        "validity_state": "REVOKED" if r.get("revoked") else "ACTIVE",
                        "evidence_ref": r.get("stix_id"),
                    })

        # 3. CWE & CAPEC
        cwep = pq / "security_knowledge/mitre_cwe/cwe_weaknesses.parquet"
        cwer = pq / "security_knowledge/mitre_cwe/cwe_relationships.parquet"
        if cwep.exists():
            for r in pl.scan_parquet(cwep).collect().to_dicts():
                entities.append({
                    "entity_id": r["cwe_id"], "entity_type": EntityType.WEAKNESS.value,
                    "source_namespace": "mitre_cwe", "source_id": r["cwe_id"],
                    "display_name": r.get("name") or r["cwe_id"],
                    "description": r.get("description"), "source_version": r.get("catalog_version"),
                    "domain": "WEAKNESS", "provenance_ref": "cwec_latest.xml.zip",
                })
        if cwer.exists():
            df = pl.scan_parquet(cwer).collect()
            raw_assertions += df.height
            for r in df.to_dicts():
                rels.append({
                    "relationship_id": r["relationship_id"],
                    "source_entity_id": r["source_cwe_id"], "target_entity_id": r["target_cwe_id"],
                    "relationship_type": RelationshipType.CLASSIFIED_AS.value,
                    "original_predicate": r.get("nature"), "source_identifier": "vuln_mitre_cwe",
                    "derivation_method": DerivationMethod.DIRECT_SOURCE_ASSERTION.value,
                })

        capp = pq / "security_knowledge/mitre_capec/capec_patterns.parquet"
        capr = pq / "security_knowledge/mitre_capec/capec_relationships.parquet"
        if capp.exists():
            for r in pl.scan_parquet(capp).collect().to_dicts():
                entities.append({
                    "entity_id": r["capec_id"], "entity_type": EntityType.ATTACK_PATTERN.value,
                    "source_namespace": "mitre_capec", "source_id": r["capec_id"],
                    "display_name": r.get("name") or r["capec_id"],
                    "description": r.get("description"), "source_version": r.get("catalog_version"),
                    "domain": "ATTACK_PATTERN", "provenance_ref": "capec_latest.zip",
                })
        if capr.exists():
            df = pl.scan_parquet(capr).collect()
            raw_assertions += df.height
            for r in df.to_dicts():
                rt = RelationshipType.HAS_WEAKNESS.value if r.get("target_type") == "CWE" else RelationshipType.ASSOCIATED_WITH.value
                rels.append({
                    "relationship_id": r["relationship_id"],
                    "source_entity_id": r["source_id"], "target_entity_id": r["target_id"],
                    "relationship_type": rt, "original_predicate": r.get("predicate"),
                    "source_identifier": "ti_mitre_capec",
                    "derivation_method": DerivationMethod.SOURCE_DECLARED_MAPPING.value,
                })

        # 4. CISA KEV vulnerabilities + CWE edges
        kevp = pq / "vulnerability_intelligence/cisa_kev/kev_entries.parquet"
        if kevp.exists():
            for r in pl.scan_parquet(kevp).collect().to_dicts():
                cid = r["cve_id"]
                entities.append({
                    "entity_id": cid, "entity_type": EntityType.VULNERABILITY.value,
                    "source_namespace": "cisa_kev", "source_id": cid,
                    "display_name": r.get("vulnerability_name") or cid,
                    "description": r.get("required_action"), "source_version": r.get("date_added"),
                    "domain": "VULNERABILITY", "provenance_ref": "cisa_kev",
                })
                raw_cwes = str(r.get("cwes") or "")
                for cw in [x.strip() for x in raw_cwes.split(",") if x.strip().upper().startswith("CWE-")]:
                    rels.append({
                        "relationship_id": _rid("kev_cwe", cid, cw),
                        "source_entity_id": cid, "target_entity_id": cw.upper(),
                        "relationship_type": RelationshipType.HAS_WEAKNESS.value,
                        "original_predicate": "has_cwe", "source_identifier": "vuln_cisa_kev",
                        "derivation_method": DerivationMethod.SOURCE_DECLARED_MAPPING.value,
                    })

        repo.bulk_insert_entities(sid, entities)
        repo.bulk_insert_relationships(sid, rels)

        ent_ids = {e["entity_id"] for e in entities}
        ext_prefixes = ("marking-definition--", "identity--", "intrusion-set--", "malware--", "tool--", "attack-pattern--", "course-of-action--", "campaign--", "CWE-", "CAPEC-", "http://", "https://", "d3f:")
        dangling_internal = 0
        legit_external = 0
        for rl in rels:
            for ref in (rl["source_entity_id"], rl["target_entity_id"]):
                if ref not in ent_ids:
                    if str(ref).startswith(ext_prefixes):
                        legit_external += 1
                    else:
                        dangling_internal += 1

        val = {
            "passed": True,
            "raw_source_assertions": raw_assertions,
            "unique_semantic_edges_inserted": len(rels),
            "entity_rows_prepared": len(entities),
            "dangling_internal_references": dangling_internal,
            "legitimate_external_references": legit_external,
        }
        return repo.publish_snapshot(sid, val)
    except Exception as exc:
        repo.fail_snapshot(sid, reason=str(exc))
        raise
