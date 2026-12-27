"""TRINETRA Phase 6.6 Isolated Authenticated Playwright Browser E2E Suite & Screenshot Capture."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import time
import urllib.request
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
SHOTS_DIR = REPO_ROOT / "artifacts" / "phase6_6_screenshots"
CACHE_OUT = Path("D:/TRINETRA/phase6_4_cache/phase6_6_browser_e2e.json")


def _wait_port(host: str, port: int, timeout_s: float = 30.0) -> bool:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=1.0):
                return True
        except OSError:
            time.sleep(0.4)
    return False


def _wait_http(url: str, timeout_s: float = 120.0) -> bool:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2.0) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def main() -> None:
    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path("D:/TRINETRA/tmp/e2e_isolation_66")
    tmp_dir.mkdir(parents=True, exist_ok=True)

    iso_db = tmp_dir / "cyberheal_e2e_66.db"
    src_db = REPO_ROOT / "artifacts/incidents/cyberheal.db"
    if src_db.is_file():
        shutil.copy2(src_db, iso_db)
    iso_shadow_db = tmp_dir / "shadow_e2e_66.db"
    if iso_shadow_db.exists():
        iso_shadow_db.unlink()

    token = "trinetra-p66-e2e-operator-token-6642"
    env = os.environ.copy()
    env["PYTHONPATH"] = f"{REPO_ROOT / 'src'};{REPO_ROOT / 'configs'}"
    env["TRINETRA_DB_PATH"] = str(iso_db)
    env["TRINETRA_SHADOW_DB_PATH"] = str(iso_shadow_db)
    env["TRINETRA_LOCAL_AUTH_TOKEN"] = token
    env["TRINETRA_OFFLINE_ONLY"] = "true"
    env["TRINETRA_ENABLE_OMIUM_CLOUD"] = "false"
    env["TRINETRA_ENABLE_WINDOWS_EVENTLOG"] = "false"
    env["TRINETRA_HOST"] = "127.0.0.1"
    env["TRINETRA_PORT"] = "8000"
    env["SAFE_MODE"] = "true"
    env["TMP"] = "D:\\TRINETRA\\tmp"
    env["TEMP"] = "D:\\TRINETRA\\tmp"

    py_exe = str(REPO_ROOT / ".venv" / "Scripts" / "python.exe")
    be_log_fh = (tmp_dir / "backend.log").open("w", encoding="utf-8")
    fe_log_fh = (tmp_dir / "frontend.log").open("w", encoding="utf-8")
    be_proc = subprocess.Popen([py_exe, str(REPO_ROOT / "run_backend.py")], cwd=str(REPO_ROOT), env=env, stdout=be_log_fh, stderr=subprocess.STDOUT)
    fe_proc = subprocess.Popen(
        ["node", str(REPO_ROOT / "node_modules/vite/bin/vite.js"), "preview", "--host", "127.0.0.1", "--port", "4173", "--strictPort"],
        cwd=str(REPO_ROOT), env=env, stdout=fe_log_fh, stderr=subprocess.STDOUT,
    )

    console_errors: list[str] = []
    page_errors: list[str] = []
    bad_api_responses: list[dict[str, Any]] = []
    visited_modules: list[str] = []
    checks: dict[str, Any] = {}

    try:
        if not _wait_http("http://127.0.0.1:8000/health", 120.0):
            be_log_fh.flush()
            raise AssertionError("Backend failed to start -> " + (tmp_dir / "backend.log").read_text(encoding="utf-8", errors="ignore"))
        if not _wait_port("127.0.0.1", 4173, 30.0):
            fe_log_fh.flush()
            raise AssertionError("Frontend failed to start")

        with sync_playwright() as pw:
            launch_args = ["--no-proxy-server", "--host-resolver-rules=MAP localhost 127.0.0.1"]
            browser = None
            for ch in ("chrome", "msedge", None):
                try:
                    kw = {"headless": True, "args": launch_args}
                    if ch:
                        kw["channel"] = ch
                    browser = pw.chromium.launch(**kw)
                    break
                except Exception:
                    continue
            if browser is None:
                raise RuntimeError("No Playwright browser executable available")

            context = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
            page = context.new_page()
            page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: page_errors.append(str(e)))
            page.on("response", lambda r: bad_api_responses.append({"url": r.url, "status": r.status}) if (":8000" in r.url and r.status >= 400) else None)

            page.goto("http://127.0.0.1:4173", wait_until="domcontentloaded", timeout=60000)
            page.evaluate(f"window.sessionStorage.setItem('trinetra_operator_token', '{token}');")
            page.reload(wait_until="networkidle", timeout=60000)
            page.wait_for_timeout(1400)

            sidebar_labels = [
                ("soc_overview", "SOC Overview"),
                ("network_monitoring", "Network Monitoring"),
                ("network_topology", "Network Topology"),
                ("traffic_replay", "Traffic Replay Studio"),
                ("world_model", "World Model"),
                ("threat_intelligence", "Threat Intelligence"),
                ("host_intelligence", "Host Intelligence"),
                ("incident_management", "Incident Management"),
                ("agent_command_centre", "AI Agent Command Centre"),
                ("guardian_safety", "Guardian & Safety"),
                ("human_approvals", "Human Approvals"),
                ("response_verification", "Response & Verification"),
                ("analytics_research", "Analytics & Research"),
                ("security_events", "Security Event Explorer"),
                ("reports_audit", "Reports & Audit"),
                ("notifications", "Notifications"),
                ("system_health", "System Health"),
                ("settings", "Settings"),
            ]
            for mod_id, label in sidebar_labels:
                page.locator("aside button", has_text=label).first.click()
                page.wait_for_timeout(500)
                visited_modules.append(mod_id)

            # 1. Traffic Replay Studio -> Populate flows & topology via deterministic PCAP replay first
            page.locator("aside button", has_text="Traffic Replay Studio").first.click()
            page.wait_for_timeout(600)
            start_replay = page.get_by_role("button", name="Start Replay")
            if start_replay.is_enabled():
                start_replay.click()
                page.wait_for_timeout(1800)

            # 2. Network Monitoring -> Readiness, Scope Auth & Export Checks
            page.locator("aside button", has_text="Network Monitoring").first.click()
            page.wait_for_timeout(900)
            checks["netmon_auth_panel_visible"] = page.get_by_text("Authorized Passive Capture Scope & Controls").is_visible()
            checks["netmon_readiness_shown"] = page.get_by_text("Windows / OS Live Capture Readiness").is_visible() or page.get_by_text("READY").is_visible()
            cbs = page.locator("input[type='checkbox']")
            for i in range(min(3, cbs.count())):
                if not cbs.nth(i).is_checked():
                    cbs.nth(i).check()
            auth_btn = page.get_by_role("button", name="Authorize Scope")
            if auth_btn.is_enabled():
                auth_btn.click()
                page.wait_for_timeout(800)
            checks["netmon_scope_authorized"] = page.get_by_text("AUTHORIZED (").first.is_visible()
            with page.expect_download() as dl_info:
                page.get_by_role("button", name="Export Stats JSON").click()
            checks["netmon_export_filename"] = dl_info.value.suggested_filename
            page.screenshot(path=str(SHOTS_DIR / "01_network_monitoring_live.png"), full_page=True)
            revoke_btn = page.get_by_role("button", name="Revoke Auth")
            if revoke_btn.is_enabled():
                revoke_btn.click()
                page.wait_for_timeout(400)

            # 3. Network Topology -> Passive L3/L4 Disclosure, Search & Timestamps
            page.locator("aside button", has_text="Network Topology").first.click()
            page.wait_for_timeout(800)
            checks["topology_disclosure_visible"] = page.get_by_text("Passive L3/L4 Observation Disclosure").is_visible()
            page.screenshot(path=str(SHOTS_DIR / "02_network_topology_passive.png"), full_page=True)

            # 4. SOC Overview (Desktop & Tablet)
            page.locator("aside button", has_text="SOC Overview").first.click()
            page.wait_for_timeout(800)
            checks["soc_overview_live_visible"] = page.get_by_text("Live Capture & Shadow").is_visible()
            page.screenshot(path=str(SHOTS_DIR / "03_soc_overview_desktop.png"), full_page=True)
            page.set_viewport_size({"width": 768, "height": 1024})
            page.wait_for_timeout(400)
            page.screenshot(path=str(SHOTS_DIR / "08_network_monitoring_tablet.png"), full_page=False)
            page.set_viewport_size({"width": 1440, "height": 900})

            # 5. Security Event Explorer -> Shadow Category Option
            page.locator("aside button", has_text="Security Event Explorer").first.click()
            page.wait_for_timeout(700)
            checks["events_live_filter_present"] = page.locator("option[value='LIVE_SHADOW_OBSERVATION']").count() > 0
            page.screenshot(path=str(SHOTS_DIR / "04_security_event_explorer.png"), full_page=True)

            # 6. Guardian & Safety -> Live Auth + Emergency Shutdown Check
            page.locator("aside button", has_text="Guardian & Safety").first.click()
            page.wait_for_timeout(700)
            page.get_by_role("button", name="Emergency Shadow Shutdown").click()
            page.wait_for_timeout(700)
            checks["guardian_emergency_lock_ok"] = page.get_by_role("button", name="Clear Emergency Lock").is_visible()
            page.screenshot(path=str(SHOTS_DIR / "05_guardian_live_safety.png"), full_page=True)
            page.get_by_role("button", name="Clear Emergency Lock").click()
            page.wait_for_timeout(400)

            # 7. World Model & System Health
            page.locator("aside button", has_text="World Model").first.click()
            page.wait_for_timeout(600)
            page.screenshot(path=str(SHOTS_DIR / "06_world_model_live.png"), full_page=True)

            page.locator("aside button", has_text="System Health").first.click()
            page.wait_for_timeout(700)
            checks["system_health_capture_visible"] = page.get_by_text("Capture Worker & Readiness").is_visible()
            page.screenshot(path=str(SHOTS_DIR / "07_system_health_live.png"), full_page=True)

            browser.close()
    finally:
        for p in (fe_proc, be_proc):
            try:
                subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True, check=False)
            except Exception:
                pass
        for fh in (be_log_fh, fe_log_fh):
            try:
                fh.close()
            except Exception:
                pass

    out = {
        "phase": "6.6",
        "visited_modules_count": len(visited_modules),
        "visited_modules": visited_modules,
        "checks": checks,
        "console_errors_count": len(console_errors),
        "console_errors": console_errors,
        "page_errors_count": len(page_errors),
        "page_errors": page_errors,
        "bad_api_responses_count": len(bad_api_responses),
        "bad_api_responses": bad_api_responses,
        "screenshots_saved": sorted([p.name for p in SHOTS_DIR.glob("*.png")]),
    }
    CACHE_OUT.parent.mkdir(parents=True, exist_ok=True)
    CACHE_OUT.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))
    assert len(visited_modules) == 18
    assert len(console_errors) == 0, f"Console errors: {console_errors}"
    assert len(page_errors) == 0, f"Page errors: {page_errors}"
    assert len(bad_api_responses) == 0, f"Bad API responses: {bad_api_responses}"
    assert all(bool(v) for v in checks.values()), f"Failed check: {checks}"


if __name__ == "__main__":
    main()
