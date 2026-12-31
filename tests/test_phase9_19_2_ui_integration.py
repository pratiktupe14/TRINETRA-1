"""Independent regression tests for Phase 9.19.2 UI/UX, Unified Nav, DEF-05 & UV Exports."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from shield_rca.v3.network_intelligence.universal_viewer import export_rows, get_supported_formats

ROOT = Path(__file__).resolve().parents[1]


def test_phase9_19_2_design_tokens_and_primitives() -> None:
    css = (ROOT / "src" / "index.css").read_text(encoding="utf-8")
    for tok in ("#f5f7fb", "#2457d6", "#173a91", "#10213b", "#15803d", "#b45309", "#b91c1c", "#0369a1"):
        assert tok in css.lower(), f"Missing token {tok}"
    assert "prefers-reduced-motion" in css
    prim = (ROOT / "src" / "components" / "ui" / "Primitives.jsx").read_text(encoding="utf-8")
    for fn in ("EvidenceBadge", "DataFreshnessIndicator", "ResourceWarning"):
        assert f"export function {fn}" in prim


def test_phase9_19_2_unified_nav_preserves_all_legacy_routes() -> None:
    unav = (ROOT / "src" / "config" / "unifiedNavigation.js").read_text(encoding="utf-8")
    domains = re.findall(r"id:\s*'(u_\d+_[a-z_]+)'", unav)
    assert len(domains) == 15
    assert "getRouteMigrationMap" in unav
    assert "UNIFIED_NAV_GROUPS" in unav
    shell = (ROOT / "src" / "components" / "layout" / "AppShell.jsx").read_text(encoding="utf-8")
    assert "trinetra_nav_mode" in shell
    assert "trinetra_favorite_pages" in shell
    assert "data-route-id" in shell
    assert "aria-current" in shell
    assert "Filter workspaces" in shell
    assert "toggleGroup" in shell
    assert "No matching workspaces" in shell
    cmd = (ROOT / "src" / "components" / "layout" / "CommandPalette.jsx").read_text(encoding="utf-8")
    assert "18 Modules Locked" not in cmd
    assert "15 Domains" in cmd
    assert "action_world_model" in unav
    assert "itemFilter" in unav
    prim = (ROOT / "src" / "components" / "ui" / "Primitives.jsx").read_text(encoding="utf-8")
    assert 'role="tablist"' in prim
    assert 'role="tab"' in prim
    assert "aria-selected" in prim


def test_phase9_19_2_def05_polling_lifecycle_abort_and_dedup() -> None:
    app_jsx = (ROOT / "src" / "App.jsx").read_text(encoding="utf-8")
    assert "syncAbortRef" in app_jsx
    assert "syncInFlightRef" in app_jsx
    assert "err?.name === 'AbortError'" in app_jsx
    assert "syncAbortRef.current?.abort()" in app_jsx


def test_phase9_19_2_universal_viewer_md_yaml_and_sha256(tmp_path: Path) -> None:
    fmts = get_supported_formats()["export"]
    assert fmts["md"] == "AVAILABLE"
    assert fmts["yaml"] == "AVAILABLE"
    assert fmts["ods"] == "DEPENDENCY_MISSING"

    rows = [{"id": "001", "note": "safe | pipe", "secret": "sk-9999999999999999", "html": "<script>x</script>"}]
    for fmt in ("md", "yaml", "csv", "json"):
        op = tmp_path / f"out.{fmt}"
        res = export_rows(rows, fmt=fmt, out_path=op, allowed_roots=[tmp_path], redact=True, title="P9.19.2")
        assert res["status"] == "OK"
        assert res["output_sha256"] == hashlib.sha256(op.read_bytes()).hexdigest()
        assert "sk-9999999999999999" not in op.read_text(encoding="utf-8")
