"""Automated tests for TRINETRA v3.0 Phase 9.0D Data Engineering."""

from __future__ import annotations

import gzip
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.main import app
from shield_rca.v3.core.exceptions import V3PathSecurityError, V3ProtectedPathError
from shield_rca.v3.data_engineering.adapters import DATASET_ADAPTERS
from shield_rca.v3.data_engineering.ingestion import (
    stream_csv_batches,
    stream_log_lines_to_rows,
    write_parquet_atomic,
)
from shield_rca.v3.data_engineering.jobs import ProcessingJobStore
from shield_rca.v3.data_engineering.quality import assess_parquet_quality, prepare_lazy_summary
from shield_rca.v3.data_engineering.schemas import V3_SCHEMA_REGISTRY, list_schemas
from shield_rca.v3.data_engineering.security import (
    check_html_disguised_file,
    validate_archive_member_name,
    validate_output_parquet_path,
    validate_source_file,
)
from shield_rca.v3.data_engineering.service import query_parquet_summary_duckdb
from shield_rca.v3.data_engineering.splitting import (
    chronological_split,
    entity_grouped_split,
    fit_train_only_zscore,
)


def test_schemas_isolate_legacy_domains_and_adapters_catalog():
    schemas = {s["schema_id"]: s for s in list_schemas()}
    assert "v1_domain_a_280d" in schemas
    assert "v1_domain_b_ctu13" in schemas
    assert schemas["v1_domain_a_280d"]["compatible_with_v3_parquet"] is False
    assert schemas["v1_domain_b_ctu13"]["compatible_with_v3_parquet"] is False
    assert len(V3_SCHEMA_REGISTRY) == 7
    assert len(DATASET_ADAPTERS) == 30
    assert any(a["mode"] == "NO_EXECUTION" for a in DATASET_ADAPTERS)


def test_security_guards_block_traversal_executables_incomplete_and_html(tmp_path: Path):
    for bad in ["../secret.csv", "/etc/passwd", "C:\\windows\\system32\\cmd.exe", "drop/malware.exe", "lib/evil.dll", "run.ps1"]:
        with pytest.raises(V3PathSecurityError):
            validate_archive_member_name(bad)
    assert validate_archive_member_name("safe/sub/data.csv") == "safe/sub/data.csv"

    cr = tmp_path / "file.crdownload"
    cr.write_text("partial", encoding="utf-8")
    with pytest.raises(V3PathSecurityError):
        validate_source_file(cr)

    exe = tmp_path / "payload.exe"
    exe.write_bytes(b"MZ")
    with pytest.raises(V3PathSecurityError):
        validate_source_file(exe)

    html = tmp_path / "fake.csv"
    html.write_text("<!DOCTYPE html><html><body>404</body></html>", encoding="utf-8")
    assert check_html_disguised_file(html) is True
    with pytest.raises(V3PathSecurityError):
        list(stream_csv_batches(html))

    allowed = tmp_path / "processed"
    allowed.mkdir()
    with pytest.raises(V3PathSecurityError):
        validate_output_parquet_path(tmp_path / "escape.parquet", allowed)
    with pytest.raises(V3PathSecurityError):
        validate_output_parquet_path(allowed / "not_parquet.csv", allowed)


def test_protected_artifact_refusal_for_job_store_and_output():
    protected_db = Path("artifacts/incidents/cyberheal.db").resolve()
    with pytest.raises(V3ProtectedPathError):
        ProcessingJobStore(protected_db)


def test_streaming_csv_gz_log_parquet_roundtrip_quality_duckdb(tmp_path: Path):
    src_csv = tmp_path / "events.csv"
    src_csv.write_text("id,cat,val\n1,A,10\n2,B,20\n3,A,10\n3,A,10\n4,B,\n", encoding="utf-8")
    batches = list(stream_csv_batches(src_csv, batch_size=2))
    assert [len(b) for b in batches] == [2, 2, 1]

    src_gz = tmp_path / "epss.csv.gz"
    with gzip.open(src_gz, "wt", encoding="utf-8") as f:
        f.write("#comment=true\ncve,epss\nCVE-2026-0001,0.5\nCVE-2026-0002,0.1\n")
    gz_rows = [r for b in stream_csv_batches(src_gz, batch_size=10, comment_prefix="#") for r in b]
    assert len(gz_rows) == 2
    assert gz_rows[0]["cve"] == "CVE-2026-0001"

    src_log = tmp_path / "sample.log"
    src_log.write_text("2026-01-01 INFO boot ok\n2026-01-01 WARN high cpu\n2026-01-01 ERROR fail\n", encoding="utf-8")
    log_rows = stream_log_lines_to_rows(src_log, source_dataset="test_log", max_rows=10)
    assert [r["severity"] for r in log_rows] == ["INFO", "WARN", "ERROR"]

    proc_root = tmp_path / "12_processed"
    out_pq = proc_root / "parquet" / "sample.parquet"
    prov = write_parquet_atomic(
        log_rows,
        out_pq,
        allowed_root=proc_root,
        source_path=src_log,
        source_dataset="test_log",
        schema_id="v3_system_log",
        compression="zstd",
        row_group_size=2,
    )
    assert out_pq.exists()
    assert prov["row_count"] == 3
    assert prov["source_sha256"] and prov["output_sha256"]

    qual = assess_parquet_quality(out_pq)
    assert qual["row_count"] == 3
    assert qual["total_nulls"] == 0
    assert qual["duplicate_rows"] == 0

    groups = prepare_lazy_summary(out_pq, "severity")
    assert len(groups) == 3

    duck = query_parquet_summary_duckdb(out_pq, memory_limit="128MB", threads=1)
    assert duck["row_count"] == 3
    assert duck["column_count"] == 6

    # Cancellation leaves no committed file or temp file
    cancel_pq = proc_root / "parquet" / "cancelled.parquet"
    with pytest.raises(InterruptedError):
        write_parquet_atomic(
            log_rows,
            cancel_pq,
            allowed_root=proc_root,
            source_path=src_log,
            source_dataset="test_log",
            schema_id="v3_system_log",
            cancel_check=lambda: True,
        )
    assert not cancel_pq.exists()
    assert not cancel_pq.with_suffix(".parquet.tmp").exists()


def test_leakage_free_splitting_and_train_only_zscore():
    rows = [{"t": i, "host": f"h{i % 3}", "x": float(i)} for i in range(10, 0, -1)]
    sp = chronological_split(rows, time_key="t", train_ratio=0.6, val_ratio=0.2)
    assert max(r["t"] for r in sp["train"]) < min(r["t"] for r in sp["val"])
    assert max(r["t"] for r in sp["val"]) < min(r["t"] for r in sp["test"])

    eg = entity_grouped_split(rows, entity_key="host", test_entities={"h0"})
    assert {r["host"] for r in eg["train"]}.isdisjoint({r["host"] for r in eg["test"]})

    sc = fit_train_only_zscore([1.0, 3.0, 5.0])
    assert sc["mean"] == pytest.approx(3.0)
    assert sc["std"] == pytest.approx((8.0 / 3.0) ** 0.5)


def test_job_store_checkpoint_resume_and_lifecycle(tmp_path: Path):
    store = ProcessingJobStore(tmp_path / "de_jobs.sqlite")
    store.upsert_job(job_id="j1", adapter_id="sys_loghub_openssh", status="RUNNING", checkpoint_row=500, total_rows=2000)
    store.upsert_job(job_id="j1", adapter_id="sys_loghub_openssh", status="PAUSED", checkpoint_row=1000, total_rows=2000)
    jobs = store.list_jobs()
    assert len(jobs) == 1
    assert jobs[0]["status"] == "PAUSED"
    assert jobs[0]["checkpoint_row"] == 1000


def test_api_routes_read_and_operator_auth_enforced(tmp_path: Path, monkeypatch):
    ds_root = tmp_path / "ds"
    pq_root = ds_root / "12_processed" / "parquet" / "sys"
    mf_dir = ds_root / "12_processed" / "manifests"
    pq_root.mkdir(parents=True)
    mf_dir.mkdir(parents=True)
    src = tmp_path / "a.log"
    src.write_text("2026 INFO ok\n", encoding="utf-8")
    rows = stream_log_lines_to_rows(src, source_dataset="sys_loghub_openssh", max_rows=5)
    write_parquet_atomic(
        rows,
        pq_root / "a.parquet",
        allowed_root=ds_root / "12_processed",
        source_path=src,
        source_dataset="sys_loghub_openssh",
        schema_id="v3_system_log",
    )
    (mf_dir / "processed_manifest.json").write_text(json.dumps({"phase": "9.0D", "status": "OK", "total_rows": 1, "items": []}), encoding="utf-8")

    monkeypatch.setenv("TRINETRA_DATASET_ROOT", str(ds_root))
    monkeypatch.setenv("TRINETRA_DE_JOBS_DB", str(mf_dir / "de_jobs.sqlite"))
    monkeypatch.setenv("TRINETRA_LOCAL_AUTH_TOKEN", "test-op-token-90d")

    client = TestClient(app)
    assert client.get("/api/v3/data-engineering/overview").status_code == 200
    assert client.get("/api/v3/data-engineering/schemas").json()["total"] == 7
    assert client.get("/api/v3/data-engineering/adapters").json()["total"] == 30
    assert client.get("/api/v3/data-engineering/artifacts").json()["total_count"] == 1
    assert client.get("/api/v3/data-engineering/quality").json()["items"][0]["row_count"] == 1
    assert client.get("/api/v3/data-engineering/statistics").status_code == 200
    assert client.get("/api/v3/data-engineering/provenance").status_code == 200
    an = client.get("/api/v3/data-engineering/analytics/summary?relative_path=sys/a.parquet&group_col=severity")
    assert an.status_code == 200
    assert an.json()["summary"]["row_count"] == 1
    assert client.get("/api/v3/data-engineering/analytics/summary?relative_path=../../etc/passwd.parquet").status_code == 400

    # Mutating endpoints MUST reject missing/wrong operator token with HTTP 401
    assert client.post("/api/v3/data-engineering/jobs/start", json={"adapter_id": "sys_loghub_openssh", "max_rows": 100}).status_code == 401
    hdr = {"X-TRINETRA-Token": "test-op-token-90d"}
    # NO_EXECUTION adapter refused
    assert client.post("/api/v3/data-engineering/jobs/start", json={"adapter_id": "code_owasp_py", "max_rows": 100}, headers=hdr).status_code == 400
    r = client.post("/api/v3/data-engineering/jobs/start", json={"adapter_id": "sys_loghub_openssh", "max_rows": 100}, headers=hdr)
    assert r.status_code == 200
    jid = r.json()["job_id"]
    assert client.post(f"/api/v3/data-engineering/jobs/{jid}/pause", headers=hdr).json()["status"] == "PAUSED"
    assert client.post(f"/api/v3/data-engineering/jobs/{jid}/resume", headers=hdr).json()["status"] == "RESUMED"
    assert client.post(f"/api/v3/data-engineering/jobs/{jid}/cancel", headers=hdr).json()["status"] == "CANCELLED"
    assert client.post(f"/api/v3/data-engineering/jobs/{jid}/cancel").status_code == 401
