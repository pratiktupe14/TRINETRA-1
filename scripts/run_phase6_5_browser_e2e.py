"""TRINETRA Phase 6.5 Isolated Authenticated Playwright Browser E2E Suite & Screenshot Capture."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
SHOTS_DIR = REPO_ROOT / "artifacts" / "phase6_5_screenshots"
CACHE_OUT = Path("D:/TRINETRA/phase6_4_cache/e2e_browser_results.json")


def _wait_port(host: str, port: int, timeout_s: float = 30.0) -> bool:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=1.0):
                return True
        except OSError:
            time.sleep(0.4)
    return False


def _wait_http(url: str, timeout_s: float = 30.0) -> bool:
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
    tmp_dir = Path("D:/TRINETRA/tmp/e2e_isolation")
    tmp_dir.mkdir(parents=True, exist_ok=True)

    # Isolated DB copies so operational cyberheal.db & shadow_telemetry.db remain untouched
    iso_db = tmp_dir / "cyberheal_e2e.db"
    src_db = REPO_ROOT / "artifacts/incidents/cyberheal.db"
    if src_db.is_file():
        shutil.copy2(src_db, iso_db)
    iso_shadow_db = tmp_dir / "shadow_e2e.db"
    if iso_shadow_db.exists():
        iso_shadow_db.unlink()

    token = "trinetra-p65-e2e-operator-token-8821"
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
    be_proc = subprocess.Popen(
        [py_exe, str(REPO_ROOT / "run_backend.py")],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=be_log_fh,
        stderr=subprocess.STDOUT,
    )
    fe_proc = subprocess.Popen(
        ["node", str(REPO_ROOT / "node_modules/vite/bin/vite.js"), "preview", "--host", "127.0.0.1", "--port", "4173", "--strictPort"],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=fe_log_fh,
        stderr=subprocess.STDOUT,
    )

    console_errors: list[str] = []
    page_errors: list[str] = []
    bad_api_responses: list[dict[str, Any]] = []
    visited_modules: list[str] = []
    checks: dict[str, Any] = {}

    try:
        if not _wait_http("http://127.0.0.1:8000/health", 75.0):
            be_log_fh.flush()
            raise AssertionError("Backend failed to start on :8000 -> " + (tmp_dir / "backend.log").read_text(encoding="utf-8", errors="ignore"))
        if not _wait_port("127.0.0.1", 4173, 30.0):
            fe_log_fh.flush()
            raise AssertionError("Vite preview failed to start on :4173 -> " + (tmp_dir / "frontend.log").read_text(encoding="utf-8", errors="ignore"))

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, args=["--host-resolver-rules=MAP localhost 127.0.0.1"])
            context = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
            page = context.new_page()

            page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: page_errors.append(str(e)))
            page.on("response", lambda r: bad_api_responses.append({"url": r.url, "status": r.status}) if (":8000" in r.url and r.status >= 400) else None)

            # Set authenticated operator token cleanly before app initialization
            page.goto("http://127.0.0.1:4173", wait_until="domcontentloaded")
            page.evaluate(f"window.sessionStorage.setItem('trinetra_operator_token', '{token}');")
            page.reload(wait_until="networkidle")
            page.wait_for_timeout(1200)

            # 1. Verify all 18 sidebar modules load without error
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
                btn = page.locator("aside button", has_text=label).first
                btn.click()
                page.wait_for_timeout(600)
                visited_modules.append(mod_id)

            # Interactive checks + Screenshots across all 8 updated modules
            # A. SOC Overview (Desktop 1440x900 & Tablet 768x1024)
            page.locator("aside button", has_text="SOC Overview").first.click()
            page.wait_for_timeout(900)
            checks["soc_overview_shadow_card"] = page.get_by_text("Production vs Shadow Intelligence Isolation").is_visible()
            page.screenshot(path=str(SHOTS_DIR / "01_soc_overview_desktop.png"), full_page=True)

            page.set_viewport_size({"width": 768, "height": 1024})
            page.wait_for_timeout(500)
            page.screenshot(path=str(SHOTS_DIR / "09_soc_overview_tablet.png"), full_page=False)
            page.set_viewport_size({"width": 1440, "height": 900})

            # D. Traffic Replay Studio (run BEFORE World Model / Threat Intel so live replay data populates!)
            page.locator("aside button", has_text="Traffic Replay Studio").first.click()
            page.wait_for_timeout(700)
            enable_btn = page.get_by_role("button", name="Enable Shadow Mode")
            if enable_btn.is_visible():
                enable_btn.click()
                page.wait_for_timeout(700)
            replay_btn = page.get_by_role("button", name="Run Recorded Shadow Replay")
            replay_btn.click()
            page.wait_for_timeout(4500)
            checks["replay_dataset_executed"] = page.get_by_text("Evaluated").is_visible()
            page.screenshot(path=str(SHOTS_DIR / "04_traffic_replay_shadow.png"), full_page=True)

            # B. World Model -> Research Registry & Multi-Horizon Tab
            page.locator("aside button", has_text="World Model").first.click()
            page.wait_for_timeout(700)
            page.get_by_role("button", name="Research Registry & Multi-Horizon (P6.5)").click()
            page.wait_for_timeout(900)
            checks["world_model_registry_visible"] = page.get_by_text("Research Model Registry").is_visible()
            page.screenshot(path=str(SHOTS_DIR / "02_world_model_registry.png"), full_page=True)

            # C. Threat Intelligence -> Shadow Probabilities Tab
            page.locator("aside button", has_text="Threat Intelligence").first.click()
            page.wait_for_timeout(700)
            page.get_by_role("button", name="Shadow Probabilities & Disagreement (P6.5)").click()
            page.wait_for_timeout(900)
            checks["threat_intel_shadow_visible"] = page.get_by_text("Shadow Threat Evidence").is_visible()
            page.screenshot(path=str(SHOTS_DIR / "03_threat_intel_shadow.png"), full_page=True)

            # E. Analytics & Research -> Phase 6.4/6.5 Fusion Tab + Export Check
            page.locator("aside button", has_text="Analytics & Research").first.click()
            page.wait_for_timeout(700)
            page.get_by_role("button", name="Phase 6.4/6.5 Fusion, Calibration & KPIs").click()
            page.wait_for_timeout(900)
            checks["analytics_fusion_visible"] = page.get_by_text("Phase 6.4/6.5 Multi-Model Threat Fusion Comparison").is_visible()
            with page.expect_download() as dl_info:
                page.get_by_role("button", name="Export Telemetry JSON").click()
            dl = dl_info.value
            checks["export_filename"] = dl.suggested_filename
            page.screenshot(path=str(SHOTS_DIR / "05_analytics_fusion_p65.png"), full_page=True)

            # F. Agent Command Centre -> Offline Simulation Section
            page.locator("aside button", has_text="AI Agent Command Centre").first.click()
            page.wait_for_timeout(800)
            checks["command_centre_sim_visible"] = page.get_by_text("Isolated Research CyberHeal Workflows").is_visible()
            page.screenshot(path=str(SHOTS_DIR / "06_agent_command_sim.png"), full_page=True)

            # G. Guardian & Safety -> Emergency Shutdown & Clear Lock Test
            page.locator("aside button", has_text="Guardian & Safety").first.click()
            page.wait_for_timeout(800)
            page.get_by_role("button", name="Emergency Shadow Shutdown").click()
            page.wait_for_timeout(800)
            checks["guardian_emergency_lock_visible"] = page.get_by_role("button", name="Clear Emergency Lock").is_visible()
            page.screenshot(path=str(SHOTS_DIR / "07_guardian_shadow_safety.png"), full_page=True)
            page.get_by_role("button", name="Clear Emergency Lock").click()
            page.wait_for_timeout(500)

            # H. System Health -> Shadow Worker Health Card
            page.locator("aside button", has_text="System Health").first.click()
            page.wait_for_timeout(800)
            checks["system_health_shadow_visible"] = page.get_by_text("Phase 6.5 Shadow Intelligence Worker").is_visible()
            page.screenshot(path=str(SHOTS_DIR / "08_system_health_shadow.png"), full_page=True)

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
        "phase": "6.5",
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
    assert all(bool(v) for k, v in checks.items() if k != "export_filename"), f"Failed UI check: {checks}"


if __name__ == "__main__":
    main()
