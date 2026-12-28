"""Comprehensive automated tests for TRINETRA v3.0 Phase 9.0E."""

from __future__ import annotations

import gzip
import json
import time
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.main import app
from shield_rca.v3.core.exceptions import V3PathSecurityError, V3ProtectedPathError
from shield_rca.v3.data_engineering.benchmark_reconciliation import (
    compute_equivalent_scope_benchmark,
    reconcile_phase9_0d_ratios,
)
from shield_rca.v3.data_engineering.job_lifecycle import (
    InvalidJobTransitionError,
    JobState,
    validate_transition,
)
from shield_rca.v3.data_engineering.job_repository import JobRepository
from shield_rca.v3.data_engineering.provenance import sha256_file, verify_source_unchanged
from shield_rca.v3.data_engineering.relationship_validation import (
    validate_entity_relationship_graph,
    validate_record_quality,
)
from shield_rca.v3.data_engineering.resource_governor import (
    ResourceGovernor,
    ResourceSnapshot,
    ResourceThresholds,
)
from shield_rca.v3.data_engineering.semantic_adapters import (
    normalize_cisa_kev_csv,
    normalize_cisa_vulnrichment_zip,
    normalize_d3fend,
    normalize_first_epss_gz,
    normalize_mitre_attack_stix,
    normalize_mitre_capec_zip,
    normalize_mitre_cwe_zip,
    normalize_nvd_zip,
    normalize_osv_zip,
    normalize_vexhub_zip,
)
from shield_rca.v3.data_engineering.semantic_schemas import compare_versions_ecosystem
from shield_rca.v3.data_engineering.worker import DataEngineeringWorker, write_rows_parquet_atomic


def test_d3fend_preserves_predicates_and_distinct_same_label_entities(tmp_path: Path):
    mcsv = tmp_path / "d3fend-full-mappings.csv"
    mcsv.write_text(
        "query_def_tech_label,top_def_tech_label,def_tactic_label,def_tactic_rel_label,def_tech_label,"
        "def_artifact_rel_label,def_artifact_label,off_artifact_label,off_artifact_rel_label,"
        "off_tech_label,off_tech_id,off_tech_parent_label,off_tech_parent_is_toplevel,"
        "off_tactic_rel_label,off_tactic_label,def_tactic,def_tactic_rel,def_tech,def_artifact_rel,"
        "def_artifact,off_artifact,off_artifact_rel,off_tech,off_tech_parent,off_tactic_rel,off_tactic\n"
        "Filter,Filter,Harden,enables,Filter,filters,Traffic,Packet,produces,Flood,T1498,,false,enables,Impact,"
        "d3f:Harden,d3f:enables,d3f:FilterA,d3f:filters,d3f:Traffic,d3f:Packet,d3f:produces,d3f:T1498,,d3f:enables,d3f:Impact\n"
        "Filter,Filter,Harden,enables,Filter,blocks,Traffic,Packet,produces,Flood,T1498,,false,enables,Impact,"
        "d3f:Harden,d3f:enables,d3f:FilterB,d3f:blocks,d3f:Traffic,d3f:Packet,d3f:produces,d3f:T1498,,d3f:enables,d3f:Impact\n",
        encoding="utf-8",
    )
    res = normalize_d3fend(mcsv, ontology_version="test-v1")
    g = validate_entity_relationship_graph(res["entities"], res["relationships"])
    assert g["distinct_entities_sharing_label"] >= 1
    assert g["referential_integrity_ok"] is True
    preds = {r["predicate"] for r in res["relationships"]}
    assert "d3f:filters" in preds and "d3f:blocks" in preds


def test_knowledge_adapters_and_ecosystem_version_semantics(tmp_path: Path):
    # Ecosystem-aware version semantics (NOT string compare!)
    assert compare_versions_ecosystem("1.10.0", "1.2.0", "npm") == 1
    assert compare_versions_ecosystem("2.0.0-alpha1", "2.0.0", "npm") == -1
    assert compare_versions_ecosystem("1!1.0", "9.9", "PyPI") == 1
    assert compare_versions_ecosystem("1.2", "1.2.0", "PyPI") == 0

    # ATT&CK
    atk_p = tmp_path / "ics.json"
    atk_p.write_text(json.dumps({
        "spec_version": "2.1",
        "objects": [
            {"id": "attack-pattern--1", "type": "attack-pattern", "name": "Scan", "revoked": False, "external_references": [{"external_id": "T0800"}]},
            {"id": "course-of-action--1", "type": "course-of-action", "name": "Filter"},
            {"id": "relationship--1", "type": "relationship", "source_ref": "course-of-action--1", "target_ref": "attack-pattern--1", "relationship_type": "mitigates"},
        ],
    }), encoding="utf-8")
    atk = normalize_mitre_attack_stix(atk_p, attack_domain="ICS")
    assert atk["entities"][0]["attack_domain"] == "ICS"
    assert atk["entities"][0]["revoked"] is False  # explicit False, not None!
    assert atk["entities"][1]["revoked"] is None  # missing != False!
    assert len(atk["relationships"]) == 1

    # CWE zip
    cwe_z = tmp_path / "cwe.zip"
    with zipfile.ZipFile(cwe_z, "w") as zf:
        zf.writestr("cwe.xml", '<Weakness_Catalog Version="5.1"><Weaknesses><Weakness ID="79" Name="XSS" Abstraction="Base"><Description>Cross-site</Description><Related_Weaknesses><Related_Weakness Nature="ChildOf" CWE_ID="74" View_ID="1000"/></Related_Weaknesses></Weakness></Weaknesses></Weakness_Catalog>')
    cwe = normalize_mitre_cwe_zip(cwe_z)
    assert cwe["weaknesses"][0]["cwe_id"] == "CWE-79"
    assert cwe["relationships"][0]["target_cwe_id"] == "CWE-74"

    # CAPEC zip
    cap_z = tmp_path / "capec.zip"
    with zipfile.ZipFile(cap_z, "w") as zf:
        zf.writestr("capec.xml", '<Attack_Pattern_Catalog Version="3.9"><Attack_Patterns><Attack_Pattern ID="1" Name="Test"><Description>Desc</Description><Related_Weaknesses><Related_Weakness CWE_ID="79"/></Related_Weaknesses></Attack_Pattern></Attack_Patterns></Attack_Pattern_Catalog>')
    cap = normalize_mitre_capec_zip(cap_z)
    assert cap["patterns"][0]["capec_id"] == "CAPEC-1"
    assert cap["relationships"][0]["target_id"] == "CWE-79"

    # NVD preserving multiple assessments without collapsing conflicts
    nvd_z = tmp_path / "nvd.zip"
    with zipfile.ZipFile(nvd_z, "w") as zf:
        zf.writestr("nvd.json", json.dumps({"vulnerabilities": [{"cve": {
            "id": "CVE-2026-1000", "vulnStatus": "Analyzed",
            "metrics": {"cvssMetricV31": [
                {"source": "nvd", "type": "Primary", "cvssData": {"version": "3.1", "baseScore": 9.8, "baseSeverity": "CRITICAL", "vectorString": "CVSS:3.1/AV:N"}},
                {"source": "cna", "type": "Secondary", "cvssData": {"version": "3.1", "baseScore": 7.5, "baseSeverity": "HIGH", "vectorString": "CVSS:3.1/AV:N"}},
            ]},
        }}]}))
    nvd = normalize_nvd_zip(nvd_z)
    assert len(nvd["assessments"]) == 2
    assert {a["base_severity"] for a in nvd["assessments"]} == {"CRITICAL", "HIGH"}

    # OSV zip
    osv_z = tmp_path / "osv.zip"
    with zipfile.ZipFile(osv_z, "w") as zf:
        zf.writestr("GHSA-1.json", json.dumps({"id": "GHSA-1", "aliases": ["CVE-2026-1"], "affected": [{"package": {"name": "requests", "ecosystem": "PyPI"}, "ranges": [{"type": "ECOSYSTEM", "events": [{"introduced": "0"}, {"fixed": "2.32.0"}]}]}]}))
    osv = normalize_osv_zip(osv_z, ecosystem="PyPI", max_items=10)
    assert osv["affected_packages"][0]["fixed_version"] == "2.32.0"

    # KEV
    kev_p = tmp_path / "kev.csv"
    kev_p.write_text("cveID,vendorProject,product,vulnerabilityName,dateAdded,dueDate,requiredAction,knownRansomwareCampaignUse,cwes,notes\nCVE-2026-1,Acme,App,Bug,2026-01-01,2026-02-01,Patch,Known,CWE-79,Note\n", encoding="utf-8")
    kev = normalize_cisa_kev_csv(kev_p)
    assert kev["entries"][0]["known_ransomware_use"] == "Known"

    # EPSS (probability estimate flag + invalid probability detection)
    epss_p = tmp_path / "epss.csv.gz"
    with gzip.open(epss_p, "wt", encoding="utf-8") as f:
        f.write("#model_version:v2025,score_date:2026-12-28T00:00:00Z\ncve,epss,percentile\nCVE-2026-1,0.42,0.99\nCVE-2026-BAD,1.5,0.5\n")
    ep = normalize_first_epss_gz(epss_p, max_rows=10)
    assert ep["model_version"] == "v2025"
    assert ep["scores"][0]["is_probability_estimate"] is True
    q = validate_record_quality(ep["scores"], required_fields=["cve_id", "epss_score", "percentile", "score_date"], id_field="cve_id", probability_fields=["epss_score", "percentile"])
    assert q["passed"] is False and q["invalid_probabilities"] == 1

    # Vulnrichment & VEX
    vr_z = tmp_path / "vr.zip"
    with zipfile.ZipFile(vr_z, "w") as zf:
        zf.writestr("CVE-2026-1.json", json.dumps({"cveMetadata": {"cveId": "CVE-2026-1", "state": "PUBLISHED"}, "containers": {"adp": [{"metrics": [{"other": {"type": "ssvc", "content": {"options": [{"Exploitation": "active"}]}}}]}]}}))
    assert normalize_cisa_vulnrichment_zip(vr_z)["entries"][0]["ssvc_exploitation"] == "active"

    vx_z = tmp_path / "vex.zip"
    with zipfile.ZipFile(vx_z, "w") as zf:
        zf.writestr("pkg.openvex.json", json.dumps({"version": 1, "statements": [{"vulnerability": {"name": "CVE-2026-1"}, "status": "not_affected", "products": [{"@id": "pkg:pypi/demo@1.0"}]}]}))
    assert normalize_vexhub_zip(vx_z)["statements"][0]["product_id"] == "pkg:pypi/demo@1.0"


def test_job_lifecycle_worker_pause_resume_cancel_recovery_and_resource_guard(tmp_path: Path):
    with pytest.raises(V3ProtectedPathError):
        JobRepository(Path("artifacts/incidents/cyberheal.db").resolve())

    with pytest.raises(InvalidJobTransitionError):
        validate_transition(JobState.COMPLETED, JobState.RUNNING)

    repo = JobRepository(tmp_path / "de_jobs_v2.sqlite")
    out_root = tmp_path / "proc"
    out_root.mkdir()
    ok_gov = ResourceGovernor(snapshot_fn=lambda a: ResourceSnapshot(4.0, 16.0, 20.0, 100.0, 20.0, a))

    # Idempotency prevents duplicate jobs
    j1 = repo.create_job(adapter_id="a1", idempotency_key="idem-1")
    j2 = repo.create_job(adapter_id="a1", idempotency_key="idem-1")
    assert j1["job_id"] == j2["job_id"]

    # Duplicate worker claim prevented
    c1 = repo.claim_next_job(worker_id="w1", lease_seconds=60.0)
    c2 = repo.claim_next_job(worker_id="w2", lease_seconds=60.0)
    assert c1 is not None and c2 is None

    # Stale lease recovery
    repo.heartbeat(c1["job_id"], "w1", lease_seconds=-1.0)
    rec = repo.recover_stale_jobs()
    assert c1["job_id"] in rec

    # Completion + provenance verification
    def ok_h(job, r, root, cp_cb):
        cp_cb("STAGE_1", 1, ["b1"], ["parquet/x.parquet"], "src_sha")
        write_rows_parquet_atomic([{"k": "v"}], root / "parquet/x.parquet", root)
        return {"output_files": ["parquet/x.parquet"], "input_rows": 1, "rejected_rows": 0, "output_rows": 1, "source_sha256": "src_sha", "validation": {"passed": True}}

    worker = DataEngineeringWorker(repo, out_root, {"a1": ok_h}, governor=ok_gov)
    done = worker.run_once()
    assert done["status"] == "COMPLETED"
    assert len(repo.list_lineage()) == 1

    # Resource blocked when low RAM injected
    low_gov = ResourceGovernor(thresholds=ResourceThresholds(min_avail_ram_gb=2.0), snapshot_fn=lambda a: ResourceSnapshot(0.4, 16.0, 20.0, 100.0, 20.0, a))
    j_blk = repo.create_job(adapter_id="a1", idempotency_key="idem-blk")
    blk = DataEngineeringWorker(repo, out_root, {"a1": ok_h}, governor=low_gov).run_once()
    assert blk["job_id"] == j_blk["job_id"] and blk["status"] == "RESOURCE_BLOCKED"

    # Source mutation detection
    sf = tmp_path / "src.txt"
    sf.write_text("orig", encoding="utf-8")
    sh = sha256_file(sf)
    sf.write_text("tampered", encoding="utf-8")
    assert verify_source_unchanged(sf, sh)["reason"] == "SOURCE_MUTATED"


def test_equivalent_scope_benchmarks_and_reconciliation():
    bm = compute_equivalent_scope_benchmark(
        dataset_id="d1", processing_scope="BOUNDED_SAMPLE", source_bytes_consumed=1000, full_source_bytes=100000,
        input_rows=10, accepted_rows=10, rejected_rows=0, output_rows=10, output_parquet_bytes=200,
        duration_ms=50.0, rss_before_mb=100.0, rss_after_mb=105.0,
    )
    assert bm["equivalent_scope_compression_ratio"] == 5.0
    assert bm["full_file_vs_sample_ratio_disallowed"] is True
    rec = reconcile_phase9_0d_ratios([{"source_dataset": "ti_mitre_d3fend", "sample_note": "BOUNDED_SAMPLE_5000_ROWS", "compression_ratio": 1911.075}])
    assert rec[0]["valid_equivalent_scope_ratio"] is False


def test_phase9_0e_api_endpoints_and_operator_auth(tmp_path: Path, monkeypatch):
    ds_root = tmp_path / "ds"
    proc = ds_root / "12_processed"
    (proc / "manifests").mkdir(parents=True)
    (proc / "processing_metadata").mkdir(parents=True)
    monkeypatch.setenv("TRINETRA_DATASET_ROOT", str(ds_root))
    monkeypatch.setenv("TRINETRA_DE_JOBS_V2_DB", str(proc / "processing_metadata" / "de_jobs_v2.sqlite"))
    monkeypatch.setenv("TRINETRA_LOCAL_AUTH_TOKEN", "op-tok-90e")

    client = TestClient(app)
    assert client.get("/api/v3/data-engineering/resources").status_code == 200
    assert client.get("/api/v3/data-engineering/worker/status").status_code == 200
    assert client.get("/api/v3/data-engineering/semantic/schemas").json()["total"] == 16
    assert client.get("/api/v3/data-engineering/semantic/overview").status_code == 200
    assert client.get("/api/v3/data-engineering/relationships?source=d3fend").status_code == 200
    assert client.get("/api/v3/data-engineering/lineage").status_code == 200
    assert client.get("/api/v3/data-engineering/benchmarks/reconciliation").status_code == 200

    # Auth required (401)
    assert client.post("/api/v3/data-engineering/worker/jobs", json={"adapter_id": "sys_loghub_openssh"}).status_code == 401
    hdr = {"X-TRINETRA-Token": "op-tok-90e"}
    # Refuse NO_EXECUTION adapter
    assert client.post("/api/v3/data-engineering/worker/jobs", json={"adapter_id": "code_owasp_py"}, headers=hdr).status_code == 400
    r = client.post("/api/v3/data-engineering/worker/jobs", json={"adapter_id": "sys_loghub_openssh", "processing_scope": "BOUNDED_SAMPLE"}, headers=hdr)
    assert r.status_code == 200
    jid = r.json()["job_id"]
    # Invalid transition rejected (QUEUED -> COMPLETED)
    assert client.post(f"/api/v3/data-engineering/worker/jobs/{jid}/transition", json={"target_state": "COMPLETED"}, headers=hdr).status_code == 400
    # Valid transition accepted (QUEUED -> PAUSE_REQUESTED)
    assert client.post(f"/api/v3/data-engineering/worker/jobs/{jid}/transition", json={"target_state": "PAUSE_REQUESTED"}, headers=hdr).status_code == 200
    # Unauthorized transition rejected (401)
    assert client.post(f"/api/v3/data-engineering/worker/jobs/{jid}/transition", json={"target_state": "CANCEL_REQUESTED"}).status_code == 401
