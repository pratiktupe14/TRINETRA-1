"""Independent regression tests for Phase 9.19.1 audit fixes (DEF-01, DEF-02, DEF-03)."""

from __future__ import annotations

from pathlib import Path

from shield_rca.v3.cyberheal_orchestration.agent_registry import get_canonical_agent_inventory
from shield_rca.v3.model_governance.learning_and_bridges import get_canonical_agents_count
from shield_rca.v3.network_intelligence.universal_viewer import export_rows
from shield_rca.v3.validation_lab.fixtures_and_recovery import get_canonical_roles_count


def test_def01_canonical_14_agent_imports_real() -> None:
    inv = get_canonical_agent_inventory()
    assert len(inv) == 14
    assert get_canonical_agents_count() == 14
    assert get_canonical_roles_count() == 14


def test_def02_and_def03_frontend_api_hardening() -> None:
    api_js = Path(__file__).resolve().parents[1] / "src" / "utils" / "api.js"
    txt = api_js.read_text(encoding="utf-8")
    # DEF-02: CSV formula neutralization
    assert "/^[=+\\-@\\t\\r]/" in txt
    assert "str = `'${str}`" in txt
    # DEF-03: Default timeout AbortController + external signal propagation
    assert "new AbortController()" in txt
    assert "TimeoutError" in txt
    assert "clearTimeout(timer)" in txt


def test_universal_viewer_html_escape_and_protected_path_refusal(tmp_path: Path) -> None:
    sample = [{"note": "=SUM(A1)", "html": "<script>alert(1)</script>", "secret": "sk-1234567890abcdef"}]
    out_html = tmp_path / "check.html"
    r = export_rows(sample, fmt="html", out_path=out_html, allowed_roots=[tmp_path], redact=True)
    assert r.get("status") == "OK"
    htxt = out_html.read_text(encoding="utf-8")
    assert "<script>" not in htxt
    assert "sk-1234567890abcdef" not in htxt

    refused = False
    try:
        export_rows(
            sample, fmt="csv",
            out_path=Path(__file__).resolve().parents[1] / "artifacts" / "world_model" / "blocked.csv",
            allowed_roots=[tmp_path], redact=True,
        )
    except ValueError:
        refused = True
    assert refused is True
