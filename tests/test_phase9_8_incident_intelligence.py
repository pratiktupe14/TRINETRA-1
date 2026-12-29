"""Focused automated test suite for TRINETRA v3.0 Phase 9.8 Incident Intelligence."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "configs"))

from shield_rca.v3.incident_intelligence.correlation_engine import compare_two_namespaces, correlate_events
from shield_rca.v3.incident_intelligence.deduplication import classify_ingestion, compute_idempotency_key
from shield_rca.v3.incident_intelligence.domain_bridges import build_advisory_response_plan, build_cyberheal_investigation_handoff
from shield_rca.v3.incident_intelligence.entity_resolution import resolve_entities
from shield_rca.v3.incident_intelligence.evidence_contracts import normalize_event, parse_event_time
from shield_rca.v3.incident_intelligence.incident_engine import (
    assess_severity_and_priority,
    build_incident_envelope,
    merge_incidents,
    split_incident,
    validate_lifecycle_transition,
)
from shield_rca.v3.incident_intelligence.privacy import is_safe_id, pseudonymize, redact_mapping
from shield_rca.v3.incident_intelligence.root_cause_graph import (
    build_incident_timeline,
    build_incident_twin_state,
    build_private_incident_graph,
    generate_root_cause_hypotheses,
)
from shield_rca.v3.incident_intelligence.service import IncidentIntelligenceV3Service


def test_evidence_normalization_and_relative_time():
    ts_num, ts_iso, prec = parse_event_time(123.5)
    assert ts_num == 123.5 and ts_iso is None and prec == "RELATIVE_OFFSET"
    ev = normalize_event({
        "source_domain": "AI_ANOMALY", "source_namespace": "lab",
        "observed_at": 1766900000, "evidence_class": "PREDICTED",
        "entities": [{"type": "host", "value": "srv-01"}],
        "severity": "high", "confidence": 0.72, "summary": "Score from 10.0.0.5",
    })
    assert ev.evidence_class == "PREDICTED"
    assert "[IP_REDACTED]" in ev.summary
    assert ev.severity == "HIGH"


def test_dedup_preserves_distinct_same_second_events():
    seen_k, seen_s = set(), {}
    e1 = normalize_event({"source_domain": "IDENTITY", "source_event_id": "a1", "observed_at": 1766900100, "entities": ["u1"], "summary": "User A login"})
    e2 = normalize_event({"source_domain": "IDENTITY", "source_event_id": "a2", "observed_at": 1766900100, "entities": ["u2"], "summary": "User B login"})
    e1_dup = normalize_event({"source_domain": "IDENTITY", "source_event_id": "a1", "observed_at": 1766900100, "entities": ["u1"], "summary": "User A login"})
    assert classify_ingestion(e1, seen_k, seen_s)["persist"] is True
    assert classify_ingestion(e2, seen_k, seen_s)["persist"] is True
    assert classify_ingestion(e1_dup, seen_k, seen_s)["decision"] == "EXACT_DUPLICATE"
    assert compute_idempotency_key(e1) != compute_idempotency_key(e2)


def test_entity_resolution_namespace_and_shared_device():
    assert resolve_entities("h1", "ns_a", "h1", "ns_b").status == "INCOMPATIBLE_NAMESPACE"
    assert resolve_entities("d1", "lab", "d1", "lab", shared_devices={"d1"}).status == "AMBIGUOUS_SHARED_DEVICE"
    assert resolve_entities("h1", "lab", "h1", "lab").status == "EXACT_MATCH"
    assert resolve_entities("a", "lab", "b", "lab", approved_mappings={("lab", "a", "b"): {"expires_epoch": 100.0}}, now_epoch=200.0).status == "EXPIRED_MAPPING"


def test_correlation_causal_cutoff_and_anti_double_counting():
    t0 = 1766900000.0
    a = normalize_event({"source_domain": "ENDPOINT", "source_event_id": "1", "observed_at": t0, "entities": ["h1"], "evidence_class": "OBSERVED", "confidence": 0.9})
    b = normalize_event({"source_domain": "NETWORK", "source_event_id": "2", "observed_at": t0 + 30, "entities": ["h1"], "evidence_class": "DERIVED", "derived_from_id": a.evidence_id, "confidence": 0.8})
    c_fut = normalize_event({"source_domain": "APPLICATION", "source_event_id": "3", "observed_at": t0 + 200, "entities": ["h1"], "evidence_class": "OBSERVED", "confidence": 0.9})
    corrs_cut = correlate_events([a, b, c_fut], window_key="5m", causal_cutoff_ts=t0 + 60)
    assert all(x["evidence_a_id"] != c_fut.evidence_id and x["evidence_b_id"] != c_fut.evidence_id for x in corrs_cut)
    assert corrs_cut[0]["independent_corroboration"] is False  # derived from same root!
    assert compare_two_namespaces(a, normalize_event({"source_domain": "NETWORK", "source_namespace": "other", "observed_at": t0, "entities": ["h1"]})) == "INCOMPATIBLE_NAMESPACE"


def test_lifecycle_merge_split_rca_graph_twin_and_guardian():
    t0 = 1766900000.0
    e1 = normalize_event({"source_domain": "ENDPOINT", "source_event_id": "e1", "observed_at": t0, "entities": ["h1"], "evidence_class": "OBSERVED", "severity": "HIGH", "confidence": 0.9})
    e2 = normalize_event({"source_domain": "APPLICATION", "source_event_id": "e2", "observed_at": t0 + 20, "entities": ["h1"], "evidence_class": "OBSERVED", "severity": "HIGH", "confidence": 0.85})
    sev = assess_severity_and_priority([e1, e2], [])
    assert sev["is_calibrated_probability"] is False
    inc1 = build_incident_envelope("A", "CAT", [e1], [])
    inc2 = build_incident_envelope("B", "CAT", [e2], [])
    m = merge_incidents(inc1, inc2, operator_id="op1", rationale="Same fixture host")
    assert len(m["evidence_ids"]) == 2
    p, c = split_incident(m, [e2.evidence_id], new_title="Child", operator_id="op1", rationale="Split test")
    assert len(p["evidence_ids"]) == 1 and len(c["evidence_ids"]) == 1

    ok_bad, _ = validate_lifecycle_transition("NEW", "RESOLVED", operator_id="op1", rationale="skip")
    assert ok_bad is False
    ok_sim, _ = validate_lifecycle_transition("VERIFICATION_PENDING", "RESOLVED", operator_id="op1", rationale="valid rationale", evidence_classes=["SIMULATED"])
    assert ok_sim is False
    ok_good, _ = validate_lifecycle_transition("NEW", "TRIAGED", operator_id="op1", rationale="initial triage")
    assert ok_good is True

    hyps = generate_root_cause_hypotheses(m["incident_id"], [e1, e2])
    assert hyps and hyps[0]["causality_claimed"] is False
    assert build_incident_timeline([e2, e1])[0]["entry_id"] == e1.evidence_id
    gr = build_private_incident_graph(m, [e1, e2], hyps)
    assert gr["offensive_paths_constructed"] is False and gr["visibility"] == "PRIVATE_ISOLATED"
    twin = build_incident_twin_state(m, [e1, e2])
    assert twin["evidence_class_breakdown"]["OBSERVED"] == 2
    ch = build_cyberheal_investigation_handoff(m, hyps)
    assert ch["roles_engaged"] == 14 and ch["remediation_authorized"] is False
    plan = build_advisory_response_plan(m, hyps)
    assert plan["guardian_required"] is True and plan["host_execution_enabled"] is False


def test_privacy_redaction_and_safe_id():
    assert pseudonymize("alice", "ns1") != pseudonymize("alice", "ns2")
    assert redact_mapping({"password": "xyz", "ip": "192.168.1.5"}) == {"password": "[REDACTED]", "ip": "[IP_REDACTED]"}
    assert is_safe_id("inci_abc123") is True and is_safe_id("bad;DROP TABLE") is False


def test_incident_api_auth_replay_transition_and_exports(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    token = "test-inci-token-98"
    monkeypatch.setenv("TRINETRA_LOCAL_AUTH_TOKEN", token)
    monkeypatch.setenv("TRINETRA_INCIDENT_V3_DB_PATH", str(tmp_path / "inci_test.sqlite"))
    from api.main import app

    client = TestClient(app)
    r_ov = client.get("/api/v3/incident-intelligence/overview")
    assert r_ov.status_code == 200 and r_ov.json()["remediation_authorized"] is False

    # Sensitive reads & mutations MUST enforce HTTP 401
    assert client.get("/api/v3/incident-intelligence/evidence").status_code == 401
    assert client.get("/api/v3/incident-intelligence/audit").status_code == 401
    assert client.get("/api/v3/incident-intelligence/export/json").status_code == 401
    assert client.post("/api/v3/incident-intelligence/replay/ingest", json={"events": []}).status_code == 401

    hdr = {"X-TRINETRA-Token": token}
    ev_batch = [
        {"source_domain": "ENDPOINT", "source_event_id": "t1", "observed_at": 1766900000, "entities": ["h1"], "evidence_class": "OBSERVED", "severity": "HIGH", "confidence": 0.9},
        {"source_domain": "NETWORK", "source_event_id": "t2", "observed_at": 1766900030, "entities": ["h1"], "evidence_class": "OBSERVED", "severity": "MEDIUM", "confidence": 0.8},
    ]
    r1 = client.post("/api/v3/incident-intelligence/replay/ingest", headers=hdr, json={"namespace": "unit_test", "events": ev_batch})
    assert r1.status_code == 200 and r1.json()["accepted_new"] == 2
    r2 = client.post("/api/v3/incident-intelligence/replay/ingest", headers=hdr, json={"namespace": "unit_test", "events": ev_batch})
    assert r2.status_code == 200 and r2.json()["accepted_new"] == 0 and r2.json()["duplicates_suppressed"] == 2

    incs = client.get("/api/v3/incident-intelligence/incidents").json()["items"]
    assert len(incs) == 1
    inc_id = incs[0]["incident_id"]
    assert client.get(f"/api/v3/incident-intelligence/incidents/{inc_id}").status_code == 401
    assert client.get(f"/api/v3/incident-intelligence/incidents/{inc_id}", headers=hdr).status_code == 200
    assert client.post(f"/api/v3/incident-intelligence/incidents/{inc_id}/transition", headers=hdr, json={"target_state": "TRIAGED", "rationale": "unit test"}).status_code == 200

    for fmt in ("json", "jsonl", "csv", "tsv", "txt", "html", "pdf"):
        rx = client.get(f"/api/v3/incident-intelligence/export/{fmt}", headers=hdr)
        assert rx.status_code == 200 and len(rx.content) > 20
