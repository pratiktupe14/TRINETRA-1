"""TRINETRA Phase 6.9.1 Authenticated 18-Module Playwright UI Validator & Screenshot Capture.

Launches FastAPI backend (:8000) and Vite production preview (:5173) against an isolated
copy of operational SQLite DB on D:\\TRINETRA\\tmp\\phase6_9_1_ui_iso, injects operator auth
token, visits all 18 sidebar modules + interactive dossier/research tabs, checks for
console/page/API>=400 errors, captures screenshots under artifacts/phase6_9_1_screenshots/,
and terminates cleanly.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ISO_ROOT = Path(r"D:\TRINETRA\tmp\phase6_9_1_ui_iso")
if ISO_ROOT.exists():
    shutil.rmtree(ISO_ROOT, ignore_errors=True)
ISO_ROOT.mkdir(parents=True, exist_ok=True)

shutil.copy2(REPO / "artifacts" / "incidents" / "cyberheal.db", ISO_ROOT / "cyberheal.db")
shutil.copy2(REPO / "artifacts" / "incidents" / "incident_store.json", ISO_ROOT / "incident_store.json")
shutil.copy2(REPO / "artifacts" / "rlm" / "learning_records.jsonl", ISO_ROOT / "learning_records.jsonl")

os.environ["TRINETRA_DB_PATH"] = str(ISO_ROOT / "cyberheal.db")
os.environ["TRINETRA_INCIDENT_STORE_JSON"] = str(ISO_ROOT / "incident_store.json")
os.environ["TRINETRA_RLM_PATH"] = str(ISO_ROOT / "learning_records.jsonl")
os.environ["TRINETRA_EXPERIENCE_STORE_PATH"] = str(ISO_ROOT / "incident_experiences.jsonl")
os.environ["TRINETRA_RECOMMENDATION_REGISTRY_PATH"] = str(ISO_ROOT / "learning_recommendations.json")
os.environ["TRINETRA_SHADOW_DB_PATH"] = str(ISO_ROOT / "shadow.db")
os.environ["TRINETRA_OPERATOR_TOKEN_PATH"] = str(ISO_ROOT / "operator_token.txt")
os.environ["SAFE_MODE"] = "true"
os.environ["CYBERHEAL_SAFE_MODE"] = "true"

sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "configs"))

from api.security import get_or_create_local_operator_token  # noqa: E402


def main() -> None:
    shot_dir = REPO / "artifacts" / "phase6_9_1_screenshots"
    if shot_dir.exists():
        shutil.rmtree(shot_dir, ignore_errors=True)
    shot_dir.mkdir(parents=True, exist_ok=True)
    token = get_or_create_local_operator_token()

    env = dict(os.environ)
    env["PYTHONPATH"] = f"{REPO};{REPO / 'src'};{REPO / 'configs'}"
    be = subprocess.Popen(
        [str(REPO / ".venv" / "Scripts" / "python.exe"), "-m", "uvicorn", "api.main:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=str(REPO), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    fe = subprocess.Popen(
        ["cmd", "/c", "npm", "run", "preview", "--", "--host", "127.0.0.1", "--port", "5173"],
        cwd=str(REPO), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    be_ready, fe_ready = False, False
    for _ in range(90):
        try:
            with urllib.request.urlopen("http://127.0.0.1:8000/api/v1/health", timeout=2.0) as r:
                if r.status == 200:
                    be_ready = True
                    break
        except Exception:
            time.sleep(0.5)
    for _ in range(40):
        try:
            with urllib.request.urlopen("http://127.0.0.1:5173/", timeout=2.0) as r:
                if r.status == 200:
                    fe_ready = True
                    break
        except Exception:
            time.sleep(0.4)

    modules = [
        ("01_soc_overview", "SOC Overview"),
        ("02_network_monitoring", "Network Monitoring"),
        ("03_network_topology", "Network Topology"),
        ("04_traffic_replay_studio", "Traffic Replay Studio"),
        ("05_world_model", "World Model"),
        ("06_threat_intelligence", "Threat Intelligence"),
        ("07_host_intelligence", "Host Intelligence"),
        ("08_incident_management", "Incident Management"),
        ("09_agent_command_centre", "AI Agent Command Centre"),
        ("10_guardian_safety", "Guardian & Safety"),
        ("11_human_approvals", "Human Approvals"),
        ("12_response_verification", "Response & Verification"),
        ("13_analytics_research", "Analytics & Research"),
        ("14_security_event_explorer", "Security Event Explorer"),
        ("15_reports_audit", "Reports & Audit"),
        ("16_notifications", "Notifications"),
        ("17_system_health", "System Health"),
        ("18_settings", "Settings"),
    ]
    console_errors, page_errors, bad_api, visited, captured = [], [], [], [], []
    ui_checks: dict[str, bool] = {}

    from playwright.sync_api import sync_playwright
    try:
        if not (be_ready and fe_ready):
            raise RuntimeError(f"Servers failed readiness check: be_ready={be_ready}, fe_ready={fe_ready}")
        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(headless=True, channel="chrome")
            except Exception:
                browser = p.chromium.launch(headless=True, channel="msedge")
            page = browser.new_context(viewport={"width": 1440, "height": 900}).new_page()
            page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: page_errors.append(str(e)))
            page.on("response", lambda r: bad_api.append({"url": r.url, "status": r.status}) if "/api/" in r.url and r.status >= 400 else None)

            page.goto("http://127.0.0.1:5173/", wait_until="domcontentloaded", timeout=45000)
            page.evaluate(f"window.sessionStorage.setItem('trinetra_operator_token', {json.dumps(token)});")
            page.reload(wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(1600)

            for slug, mod_label in modules:
                btn = page.locator("nav button, aside button").filter(has_text=mod_label).first
                if btn.count() > 0:
                    btn.click()
                    page.wait_for_timeout(1200)
                    try:
                        page.wait_for_function("() => document.querySelectorAll('.animate-pulse').length === 0", timeout=8000)
                    except Exception:
                        pass
                    page.wait_for_timeout(400)

                    fname = f"{slug}.png"
                    page.screenshot(path=str(shot_dir / fname), full_page=False)
                    captured.append(fname)
                    visited.append(mod_label)

                    body_txt = page.inner_text("body")
                    if mod_label == "SOC Overview":
                        ui_checks["soc_overview_real_data"] = "SAFE_MODE" in body_txt and "Incident" in body_txt
                    elif mod_label == "World Model":
                        cg_tab = page.locator("button").filter(has_text="Candidate G Multi-Domain Research").first
                        if cg_tab.count() > 0:
                            cg_tab.click()
                            page.wait_for_timeout(700)
                            t_wm = page.inner_text("body")
                            ui_checks["world_model_candidate_g_tab"] = "G3_joint_domain_a" in t_wm
                            page.screenshot(path=str(shot_dir / "05b_world_model_candidate_g.png"), full_page=False)
                    elif mod_label == "Incident Management":
                        first_inc = page.locator("button").filter(has_text="INC-").first
                        if first_inc.count() > 0:
                            first_inc.click()
                            page.wait_for_timeout(700)
                            rlm_tab = page.locator("button").filter(has_text="Reflective Learning").first
                            if rlm_tab.count() > 0:
                                rlm_tab.click()
                                page.wait_for_timeout(700)
                                t_rlm = page.inner_text("body")
                                ui_checks["incident_dossier_rlm_tab"] = ("Offline RLM Governance Only" in t_rlm) or ("Retrieved Similar Historical Incidents" in t_rlm)
                                page.screenshot(path=str(shot_dir / "08b_incident_rlm_dossier.png"), full_page=False)
                    elif mod_label == "System Health":
                        ui_checks["system_health_sqlite_12_tables"] = "12 normalized CyberHeal SQLite tables" in body_txt

            browser.close()
    finally:
        for ph in (fe, be):
            try:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(ph.pid)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False, timeout=5)
            except Exception:
                pass
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", "Get-NetTCPConnection -LocalPort 8000,5173 -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False, timeout=8,
        )
        shutil.rmtree(ISO_ROOT, ignore_errors=True)

    res = {
        "backend_ready": be_ready,
        "frontend_ready": fe_ready,
        "visited_modules_count": len(visited),
        "visited_modules": visited,
        "screenshots_captured_count": len(captured),
        "screenshots": captured,
        "ui_checks": ui_checks,
        "console_errors": console_errors,
        "page_errors": page_errors,
        "bad_api_responses": bad_api,
        "zero_errors": (len(console_errors) == 0 and len(page_errors) == 0 and len(bad_api) == 0),
    }
    (REPO / "TRINETRA_PHASE6_9_1_UI_EVIDENCE.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps({
        "visited": len(visited),
        "screenshots": len(captured),
        "ui_checks": ui_checks,
        "console_errors": len(console_errors),
        "page_errors": len(page_errors),
        "bad_api_responses": len(bad_api),
    }, indent=2))


if __name__ == "__main__":
    main()
