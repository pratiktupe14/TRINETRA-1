"""Focused hardening & scientific validation tests for TRINETRA v3.0 Phase 9.5.1."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "configs"))

from shield_rca.v3.network_intelligence.pdf_exporter import REPORTLAB_OK, export_pdf_report
from shield_rca.v3.network_intelligence.privacy import (
    generate_opaque_export_id,
    is_macro_or_executable,
    is_valid_opaque_id,
    pseudonymize,
    validate_safe_export_path,
    validate_upload_size,
)
from shield_rca.v3.network_intelligence.scientific_validation import (
    build_feature_compatibility_matrix,
    check_legacy_inference_allowed,
    compute_binary_metrics,
    evaluate_baseline_method,
    generate_benign_change_scenarios,
)
from shield_rca.v3.network_intelligence.universal_viewer import (
    build_conversion_matrix,
    compare_datasets,
    export_rows,
    paginate_and_filter,
    parse_uploaded_bytes,
    read_back_for_fidelity,
)


def test_reportlab_pdf_export_unicode_and_landscape(tmp_path: Path):
    assert REPORTLAB_OK is True
    rows = [
        {f"col_{i}": f"val_{r}_{i}" for i in range(8)} | {"lang": "English हिंदी मराठी", "secret": "password=abc123"}
        for r in range(25)
    ]
    out = tmp_path / "report.pdf"
    res = export_pdf_report(rows, out_path=out, title="TRINETRA Phase 9.5.1", source_id="unit_test", redact=True)
    assert res["status"] == "OK"
    assert res["signature_ok"] is True
    assert res["landscape"] is True
    assert res["conversion_class"] == "REPORT_ONLY"
    assert out.read_bytes().startswith(b"%PDF-")
    assert res["page_count"] >= 1


def test_conversion_matrix_and_report_only_honesty():
    mat = build_conversion_matrix()
    assert len(mat) == 7 * 11
    by_pair = {(r["input_format"], r["output_format"]): r["classification"] for r in mat}
    assert by_pair[("csv", "pdf")] == "REPORT_ONLY"
    assert by_pair[("csv", "md")] == "REPORT_ONLY"
    assert by_pair[("json", "html")] == "REPORT_ONLY"
    assert by_pair[("parquet", "parquet")] == "LOSSLESS_CONVERSION"
    assert by_pair[("csv", "tsv")] == "SCHEMA_PRESERVING"
    assert ("csv", "yaml") in by_pair


def test_privacy_macro_opaque_id_and_namespace_isolation(tmp_path: Path):
    assert pseudonymize("hostA", "h", namespace="lanl_flows") != pseudonymize("hostA", "h", namespace="ctu13_scenario1")
    assert is_macro_or_executable(Path("evil.xlsm")) is True
    assert is_macro_or_executable(Path("safe.xlsx")) is False
    ok_sz, _ = validate_upload_size(100 * 1024 * 1024)
    assert ok_sz is False
    eid = generate_opaque_export_id()
    assert is_valid_opaque_id(eid) is True
    assert is_valid_opaque_id("../secret") is False
    ok_m, _ = validate_safe_export_path(tmp_path / "bad.xlsm", [tmp_path])
    assert ok_m is False


def test_upload_parser_rejects_macros_and_viewer_filters():
    with pytest.raises(ValueError):
        parse_uploaded_bytes(b"abc", fmt="xlsx", filename="macro.xlsm")
    parsed = parse_uploaded_bytes(b"a,b\n1,hello\n2,world\n2,world\n", fmt="csv", filename="ok.csv")
    assert parsed["row_count"] == 3
    res = paginate_and_filter(parsed["rows"], filter_col="b", filter_op="eq", filter_val="world")
    assert res["total"] == 2
    assert res["duplicate_count"] == 1
    cmp_res = compare_datasets([{"a": 1, "b": 2}], [{"b": 2, "c": 3}])
    assert cmp_res["shared_columns"] == ["b"]
    assert cmp_res["only_in_a"] == ["a"] and cmp_res["only_in_b"] == ["c"]


def test_baseline_zero_mad_warmup_freeze_and_metrics():
    scenarios = generate_benign_change_scenarios()
    assert len(scenarios) == 10
    s10 = scenarios[9]
    res = evaluate_baseline_method(s10["series"], method="mad", warmup_min=8, threshold=3.5)
    assert sum(res["predictions"]) >= 1
    assert res["abstained"] == 8

    s09 = scenarios[8]  # includes 3 None observations
    res_miss = evaluate_baseline_method(s09["series"], method="mad", warmup_min=8)
    assert res_miss["abstained"] == 8 + 3

    m = compute_binary_metrics([0, 0, 1, 1], [0, 1, 1, 0])
    assert m["TP"] == 1 and m["FP"] == 1 and m["TN"] == 1 and m["FN"] == 1
    assert len(m["recall_ci95"]) == 2


def test_feature_compatibility_matrix_blocks_zero_padding():
    fmat = build_feature_compatibility_matrix()
    schemas = {r["schema"] for r in fmat}
    assert {"CICFlowMeter_78D", "Packet_18D", "Native_CTU13_31D", "NetworkState_280D"}.issubset(schemas)
    gate = check_legacy_inference_allowed("NetworkState_280D")
    assert gate["inference_allowed"] is False
    assert gate["zero_padding_applied"] is False


def test_phase9_5_1_api_opaque_export_and_download_auth(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    token = "test-951-token-abc"
    monkeypatch.setenv("TRINETRA_LOCAL_AUTH_TOKEN", token)
    monkeypatch.setenv("TRINETRA_NETWORK_V3_DB_PATH", str(tmp_path / "net951.sqlite"))

    from api.main import app

    client = TestClient(app)
    assert client.get("/api/v3/network-intelligence/viewer/matrix").status_code == 200
    assert len(client.get("/api/v3/network-intelligence/viewer/matrix").json()["items"]) == 77
    assert client.get("/api/v3/network-intelligence/compatibility/features").status_code == 200
    assert client.get("/api/v3/network-intelligence/viewer/compare?dataset_a=devices&dataset_b=edges").status_code == 200
    assert client.get("/api/v3/network-intelligence/viewer/download/exp_0123456789abcdef").status_code == 401

    headers = {"X-TRINETRA-Token": token}
    r_exp = client.post(
        "/api/v3/network-intelligence/viewer/export",
        headers=headers,
        json={"dataset": "sources", "fmt": "pdf", "redact": True},
    )
    assert r_exp.status_code == 200
    body = r_exp.json()
    assert body["status"] == "OK"
    assert "path" not in body  # never leak local filesystem paths!
    assert is_valid_opaque_id(body["export_id"])
    r_dl = client.get(body["download_url"], headers=headers)
    assert r_dl.status_code == 200
    assert r_dl.content.startswith(b"%PDF-")
