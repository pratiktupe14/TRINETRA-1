"""TRINETRA Phase 6.6.2 Isolated Authenticated Playwright UI Verification & Screenshots."""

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
SHOTS_DIR = REPO_ROOT / "artifacts" / "phase6_6_2_screenshots"
OUT_JSON = REPO_ROOT / "TRINETRA_PHASE6_6_2_UI_EVIDENCE.json"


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


def _kill_proc(proc: subprocess.Popen | None) -> None:
    if proc is None:
        return
    try:
        proc.terminate()
        proc.wait(timeout=8)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def main() -> None:
    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    tmp_dir = Path("D:/TRINETRA/tmp/phase6_6_2_ui")
    tmp_dir.mkdir(parents=True, exist_ok=True)

    iso_db = tmp_dir / "cyberheal_ui_662.db"
    src_db = REPO_ROOT / "artifacts/incidents/cyberheal.db"
    if src_db.is_file():
        shutil.copy2(src_db, iso_db)

    iso_shadow_db = tmp_dir / "shadow_ui_662.db"
    src_shadow = Path("D:/TRINETRA/tmp/phase6_6_2_offline/shadow_live_after.db")
    if src_shadow.is_file():
        shutil.copy2(src_shadow, iso_shadow_db)
    elif iso_shadow_db.exists():
        iso_shadow_db.unlink()

    token = "trinetra-p662-ui-operator-token-8821"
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
        if not _wait_http("http://127.0.0.1:8000/health", 120.0):
            be_log_fh.flush()
            raise AssertionError("Backend failed to start -> " + (tmp_dir / "backend.log").read_text(encoding="utf-8", errors="ignore"))
        if not _wait_http("http://127.0.0.1:4173", 45.0):
            fe_log_fh.flush()
            raise AssertionError("Frontend failed to serve HTTP -> " + (tmp_dir / "frontend.log").read_text(encoding="utf-8", errors="ignore"))

        # Verify backend endpoints with auth directly before UI session
        for ep_name, path in [
            ("shadow_health", "/api/v1/shadow/health"),
            ("shadow_registry", "/api/v1/shadow/registry"),
            ("shadow_predictions", "/api/v1/shadow/predictions?limit=5"),
        ]:
            req = urllib.request.Request(
                f"http://127.0.0.1:8000{path}",
                headers={"Authorization": f"Bearer {token}"},
            )
            with urllib.request.urlopen(req, timeout=5.0) as r:
                payload = json.loads(r.read().decode("utf-8"))
                checks[f"api_{ep_name}_ok"] = r.status == 200
                if ep_name == "shadow_health":
                    wh = payload.get("worker_health") or {}
                    checks["api_shadow_health_fields"] = {
                        "queue_utilization_pct": wh.get("queue_utilization_pct"),
                        "microbatch_size": wh.get("microbatch_size"),
                        "coverage_pct": wh.get("coverage_pct"),
                        "ood_count": wh.get("ood_count"),
                        "abstained_count": wh.get("abstained_count"),
                    }
                elif ep_name == "shadow_registry":
                    contracts = payload.get("preprocessing_contracts") or []
                    checks["api_registry_contracts_count"] = len(contracts)
                elif ep_name == "shadow_predictions":
                    checks["api_shadow_predictions_count"] = len(payload.get("items") or payload.get("predictions") or [])

        with sync_playwright() as pw:
            launch_args = ["--no-proxy-server", "--host-resolver-rules=MAP localhost 127.0.0.1"]
            browser = None
            for ch in ("chrome", "msedge", None):
                try:
                    kw: dict[str, Any] = {"headless": True, "args": launch_args}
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
            page.on(
                "response",
                lambda r: bad_api_responses.append({"url": r.url, "status": r.status})
                if (":8000" in r.url and r.status >= 400)
                else None,
            )

            page.goto("http://127.0.0.1:4173", wait_until="domcontentloaded", timeout=60000)
            page.evaluate(f"window.sessionStorage.setItem('trinetra_operator_token', '{token}');")
            page.reload(wait_until="networkidle", timeout=60000)
            page.wait_for_timeout(1200)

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
                page.wait_for_timeout(450)
                visited_modules.append(mod_id)

            # 1. Populate offline replay windows cleanly via Traffic Replay Studio
            page.locator("aside button", has_text="Traffic Replay Studio").first.click()
            page.wait_for_timeout(600)
            start_replay = page.get_by_role("button", name="Start Replay")
            if start_replay.is_enabled():
                start_replay.click()
                page.wait_for_timeout(1800)

            # 2. World Model -> Research Registry & Multi-Horizon (P6.5) Tab (Phase 6.6.2 updated panels)
            page.locator("aside button", has_text="World Model").first.click()
            page.wait_for_timeout(900)
            fusion_tab = page.locator("button", has_text="Research Registry & Multi-Horizon")
            if fusion_tab.count() > 0:
                fusion_tab.first.scroll_into_view_if_needed()
                fusion_tab.first.click()
                page.wait_for_timeout(1200)
            body_text = page.locator("body").inner_text()
            checks["wm_preprocessing_contract_visible"] = "Preprocessing Contract" in body_text or "Prep Contract" in body_text
            checks["wm_domain_compat_visible"] = "Domain" in body_text and ("OOD" in body_text or "Abstention" in body_text)
            page.screenshot(path=str(SHOTS_DIR / "01_world_model_preprocessing_ood.png"), full_page=True)

            # 3. Threat Intelligence -> Shadow Probabilities & Disagreement (P6.5)
            page.locator("aside button", has_text="Threat Intelligence").first.click()
            page.wait_for_timeout(900)
            shadow_tab = page.locator("button", has_text="Shadow Probabilities & Disagreement")
            if shadow_tab.count() > 0:
                shadow_tab.first.click()
                page.wait_for_timeout(1200)
            ti_text = page.locator("body").inner_text()
            checks["ti_independent_stat_vs_neural_visible"] = (
                "Statistical" in ti_text and ("Experimental" in ti_text or "Neural" in ti_text)
            )
            page.screenshot(path=str(SHOTS_DIR / "02_threat_intel_stat_vs_neural.png"), full_page=True)

            # 4. Network Monitoring -> Shadow Queue & Coverage Card
            page.locator("aside button", has_text="Network Monitoring").first.click()
            page.wait_for_timeout(900)
            nm_text = page.locator("body").inner_text()
            checks["netmon_queue_coverage_card_visible"] = "Shadow Queue & Coverage" in nm_text
            page.screenshot(path=str(SHOTS_DIR / "03_network_monitoring_queue.png"), full_page=True)

            # 5. Network Topology -> IPv4 / IPv6 Filter + Adaptive Dense Labels
            page.locator("aside button", has_text="Network Topology").first.click()
            page.wait_for_timeout(900)
            topo_text = page.locator("body").inner_text()
            checks["topology_ip_filters_visible"] = (
                page.get_by_role("button", name="IPv4").count() > 0
                and page.get_by_role("button", name="IPv6").count() > 0
            )
            checks["topology_all_labels_toggle_visible"] = "All labels" in topo_text
            page.screenshot(path=str(SHOTS_DIR / "04_network_topology_filters.png"), full_page=True)

            # 6. System Health -> Shadow Worker Health Card
            page.locator("aside button", has_text="System Health").first.click()
            page.wait_for_timeout(900)
            sh_text = page.locator("body").inner_text()
            checks["system_health_shadow_worker_visible"] = (
                "Queue" in sh_text and ("Coverage" in sh_text or "Microbatch" in sh_text)
            )
            page.screenshot(path=str(SHOTS_DIR / "05_system_health_shadow_worker.png"), full_page=True)

            # 7. SOC Overview responsive desktop screenshot
            page.locator("aside button", has_text="SOC Overview").first.click()
            page.wait_for_timeout(800)
            page.screenshot(path=str(SHOTS_DIR / "06_soc_overview_desktop.png"), full_page=True)

            context.close()
            browser.close()
    finally:
        _kill_proc(fe_proc)
        _kill_proc(be_proc)
        be_log_fh.close()
        fe_log_fh.close()

    report = {
        "visited_modules_count": len(visited_modules),
        "visited_modules": visited_modules,
        "console_errors": console_errors,
        "page_errors": page_errors,
        "bad_api_responses": bad_api_responses,
        "checks": checks,
        "screenshots": sorted([p.name for p in SHOTS_DIR.glob("*.png")]),
    }
    OUT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    if console_errors or page_errors or bad_api_responses or len(visited_modules) != 18:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
