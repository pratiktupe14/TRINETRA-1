"""Automated unit & API tests for TRINETRA v3.0 Phase 9.2 Threat Intel & Knowledge Graph."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.main import app
from shield_rca.v3.core.exceptions import V3ProtectedPathError
from shield_rca.v3.knowledge_graph.models import DerivationMethod, EntityType, RelationshipType
from shield_rca.v3.knowledge_graph.repository import KnowledgeGraphRepository
from shield_rca.v3.threat_intelligence.confidence import assess_evidence_confidence
from shield_rca.v3.threat_intelligence.cyberheal_bridge import (
    build_threat_intel_bridge_packet,
    build_world_model_context_metadata,
)
from shield_rca.v3.threat_intelligence.defensive_coverage import summarize_defensive_coverage
from shield_rca.v3.threat_intelligence.indicator_catalog import (
    defang_indicator,
    evaluate_indicator_validity,
    validate_and_normalize_indicator,
)
from shield_rca.v3.threat_intelligence.models import IndicatorType


def test_indicator_validation_defanging_and_expiration():
    u, tu = validate_and_normalize_indicator("https://example.invalid/bad")
    assert u == "https://example.invalid/bad" and tu == IndicatorType.URL
    assert defang_indicator(u, tu) == "hxxps://example[.]invalid/bad"

    ip, tip = validate_and_normalize_indicator("192.0.2.1")
    assert tip == IndicatorType.IPV4 and defang_indicator(ip, tip) == "192[.]0[.]2[.]1"

    h256, th = validate_and_normalize_indicator("A" * 64)
    assert th == IndicatorType.SHA256 and h256 == "a" * 64

    assert validate_and_normalize_indicator("not valid at all") == (None, None)
    assert evaluate_indicator_validity({"expires_at": "2020-01-01"}, now_iso="2026-12-29") == "EXPIRED"
    assert evaluate_indicator_validity({"validity_state": "REVOKED"}, now_iso="2026-12-29") == "REVOKED"


def test_confidence_corroboration_conflict_and_defensive_coverage():
    assert assess_evidence_confidence([])["category"] == "UNKNOWN"
    same_src = assess_evidence_confidence([
        {"source": "s1", "verdict": "MALICIOUS", "freshness": "CURRENT"},
        {"source": "s1", "verdict": "MALICIOUS", "freshness": "CURRENT"},
    ])
    assert same_src["independent_sources_count"] == 1 and same_src["category"] == "MEDIUM"

    two_src = assess_evidence_confidence([
        {"source": "s1", "verdict": "MALICIOUS", "freshness": "CURRENT"},
        {"source": "s2", "verdict": "MALICIOUS", "freshness": "CURRENT"},
    ])
    assert two_src["independent_sources_count"] == 2 and two_src["category"] == "HIGH" and not two_src["is_calibrated_probability"]

    conf = assess_evidence_confidence([
        {"source": "s1", "verdict": "MALICIOUS", "freshness": "CURRENT"},
        {"source": "s2", "verdict": "BENIGN", "freshness": "CURRENT"},
    ])
    assert conf["category"] == "CONFLICTING" and conf["review_required"] is True

    cov = summarize_defensive_coverage(824)
    assert cov["overall_protection_score_computed"] is False
    assert cov["trinetra_controls_total"] == 7


def test_bridge_guardian_and_world_model_invariants():
    pkt = build_threat_intel_bridge_packet(subject_id="CWE-79", knowledge_refs=["CWE-79"], confidence_category="MEDIUM", freshness_state="CURRENT")
    assert pkt["target_agent_context"] == "ThreatIntelAgent"
    assert pkt["remediation_authorized"] is False
    assert pkt["host_execution_enabled"] is False
    assert pkt["automatic_blocking_enabled"] is False
    assert pkt["automatic_quarantine_enabled"] is False
    assert pkt["automatic_patching_enabled"] is False

    wmc = build_world_model_context_metadata(snapshot_id="kgs_1", classification="ADVISORY", freshness_state="CURRENT", completeness_ratio=0.75)
    assert wmc["domain_a_280d_altered"] is False
    assert wmc["domain_b_ctu13_altered"] is False
    assert wmc["causal_intervention_claim"] is False


def test_knowledge_graph_repository_bounded_traversal_and_rollback(tmp_path: Path):
    with pytest.raises(V3ProtectedPathError):
        KnowledgeGraphRepository(Path("artifacts/incidents/cyberheal.db").resolve())

    repo = KnowledgeGraphRepository(tmp_path / "kg.sqlite")
    s1 = repo.begin_snapshot(notes="good")
    repo.bulk_insert_entities(s1, [
        {"entity_id": "CWE-79", "entity_type": EntityType.WEAKNESS.value, "source_namespace": "mitre_cwe", "source_id": "CWE-79", "display_name": "XSS"},
        {"entity_id": "CAPEC-63", "entity_type": EntityType.ATTACK_PATTERN.value, "source_namespace": "mitre_capec", "source_id": "CAPEC-63", "display_name": "Cross-Site Scripting"},
    ])
    repo.bulk_insert_relationships(s1, [
        {"relationship_id": "r1", "source_entity_id": "CAPEC-63", "target_entity_id": "CWE-79", "relationship_type": RelationshipType.HAS_WEAKNESS.value, "source_identifier": "capec", "derivation_method": DerivationMethod.SOURCE_DECLARED_MAPPING.value},
    ])
    pub = repo.publish_snapshot(s1, {"passed": True, "dangling_internal_references": 0})
    assert pub["entity_count"] == 2 and pub["relationship_count"] == 1

    # Failed staging snapshot keeps s1 active
    s2 = repo.begin_snapshot(notes="failed")
    repo.fail_snapshot(s2, reason="boom")
    assert repo.get_active_snapshot()["snapshot_id"] == s1

    nbr = repo.get_neighborhood("CWE-79", max_depth=1, max_nodes=10, max_edges=10)
    assert len(nbr["nodes"]) == 2 and len(nbr["edges"]) == 1
    assert len(repo.search_entities(search="XSS")) == 1


def test_phase9_2_api_routes_and_operator_auth(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("TRINETRA_DATASET_ROOT", str(tmp_path))
    monkeypatch.setenv("TRINETRA_KG_DB_PATH", str(tmp_path / "kg_api.sqlite"))
    monkeypatch.setenv("TRINETRA_LOCAL_AUTH_TOKEN", "tok-92")

    client = TestClient(app)
    assert client.get("/api/v3/threat-intelligence/overview").status_code == 200
    assert client.get("/api/v3/threat-intelligence/sources").status_code == 200
    assert client.get("/api/v3/threat-intelligence/attack").status_code == 200
    assert client.get("/api/v3/threat-intelligence/d3fend").status_code == 200
    assert client.get("/api/v3/threat-intelligence/capec").status_code == 200
    assert client.get("/api/v3/threat-intelligence/malware-metadata").status_code == 200
    lk = client.get("/api/v3/threat-intelligence/indicators/lookup?value=https://example.invalid/x")
    assert lk.status_code == 200 and lk.json()["defanged"] == "hxxps://example[.]invalid/x"
    assert client.get("/api/v3/threat-intelligence/defensive-coverage").status_code == 200
    assert client.get("/api/v3/threat-intelligence/timeline").status_code == 200
    assert client.get("/api/v3/knowledge-graph/overview").status_code == 200
    assert client.get("/api/v3/knowledge-graph/entities").status_code == 200
    assert client.get("/api/v3/knowledge-graph/snapshots").status_code == 200
    assert client.get("/api/v3/knowledge-graph/validation").status_code == 200

    # Auth required (401)
    assert client.post("/api/v3/threat-intelligence/confidence/assess", json={"evidence_items": []}).status_code == 401
    assert client.post("/api/v3/threat-intelligence/bridge/preview", json={"subject_id": "CWE-79"}).status_code == 401
    assert client.post("/api/v3/knowledge-graph/rebuild").status_code == 401
    hdr = {"X-TRINETRA-Token": "tok-92"}
    assert client.post("/api/v3/threat-intelligence/confidence/assess", json={"evidence_items": []}, headers=hdr).json()["category"] == "UNKNOWN"
    bp = client.post("/api/v3/threat-intelligence/bridge/preview", json={"subject_id": "CWE-79", "knowledge_refs": ["CWE-79"]}, headers=hdr)
    assert bp.status_code == 200 and bp.json()["remediation_authorized"] is False
