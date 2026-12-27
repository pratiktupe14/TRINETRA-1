"""Phase 6.8.2 Authenticated Playwright Browser UI Validation across all 18 modules.

Specifically validates:
1. All 18 navigation modules load with zero console errors, zero page errors, zero HTTP >= 400.
2. Incident Management dossier 'Reflective Learning' tab renders cleanly with RLM & similarity views.
3. World Model 'Candidate G Multi-Domain Research' tab renders Candidate G metrics cleanly.
4. Analytics & Research 'Candidate G Multi-Domain & Calibration' tab renders calibration/ablation tables cleanly.
5. Cleanly shuts down Uvicorn (8000) and Vite Preview (5173) and uses an isolated DB copy.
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
ISO_ROOT = Path(r"D:\TRINETRA\tmp\phase6_8_2_ui_iso")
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
os.environ["TRINETRA_OPERATOR_TOKEN_PATH"] = str(ISO_ROOT / "operator_token.txt")
os.environ["SAFE_MODE"] = "true"
os.environ["CYBERHEAL_SAFE_MODE"] = "true"

sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "configs"))

from api.security import get_or_create_local_operator_token


def main() -> None:
    shot_dir = REPO / "artifacts" / "phase6_8_2_screenshots"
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
            with urllib.request.urlopen("http://127.0.0.1:8000/api/v1/shadow/candidate-g-research", timeout=2.0) as r:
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
        "SOC Overview", "Network Monitoring", "Network Topology", "Traffic Replay Studio",
        "World Model", "Threat Intelligence", "Host Intelligence", "Incident Management",
        "AI Agent Command Centre", "Guardian & Safety", "Human Approvals",
        "Response & Verification", "Analytics & Research", "Security Event Explorer",
        "Reports & Audit", "Notifications", "System Health", "Settings",
    ]
    console_errors, page_errors, bad_api, visited = [], [], [], []
    ui_signals = {}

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

            page.goto("http://127.0.0.1:5173/", wait_until="domcontentloaded", timeout=25000)
            page.evaluate(f"window.sessionStorage.setItem('trinetra_operator_token', {json.dumps(token)});")
            page.reload(wait_until="domcontentloaded", timeout=25000)
            page.wait_for_timeout(1600)

            for mod_label in modules:
                btn = page.locator("nav button, aside button").filter(has_text=mod_label).first
                if btn.count() > 0:
                    btn.click()
                    try:
                        page.wait_for_function("() => document.querySelectorAll('.animate-pulse').length === 0", timeout=8000)
                    except Exception:
                        pass
                    page.wait_for_timeout(500)

                    if mod_label == "World Model":
                        cg_tab = page.locator("button").filter(has_text="Candidate G Multi-Domain Research").first
                        if cg_tab.count() > 0:
                            cg_tab.click()
                            page.wait_for_timeout(900)
                        ui_signals["world_model_candidate_g"] = "SHADOW_ONLY" in page.content() and "G3_joint_domain_a" in page.content()
                        page.screenshot(path=str(shot_dir / "01_world_model_candidate_g.png"), full_page=False)

                    elif mod_label == "Incident Management":
                        first_inc = page.locator("button").filter(has_text="INC-").first
                        if first_inc.count() > 0:
                            first_inc.click()
                            try:
                                page.wait_for_function("() => document.querySelectorAll('.animate-pulse').length === 0", timeout=10000)
                            except Exception:
                                pass
                            page.wait_for_timeout(600)
                        rlm_tab = page.locator("button").filter(has_text="Reflective Learning").first
                        if rlm_tab.count() > 0:
                            rlm_tab.click()
                            try:
                                page.wait_for_function("() => document.querySelectorAll('.animate-pulse').length === 0", timeout=10000)
                            except Exception:
                                pass
                            page.wait_for_timeout(900)
                        txt = page.inner_text("body")
                        ui_signals["incident_reflective_learning_tab"] = ("Offline RLM Governance Only" in txt) or ("Retrieved Similar Historical Incidents" in txt)
                        page.screenshot(path=str(shot_dir / "02_incident_reflective_learning_tab.png"), full_page=False)

                    elif mod_label == "Analytics & Research":
                        cg_atab = page.locator("button").filter(has_text="Candidate G Multi-Domain & Calibration").first
                        if cg_atab.count() > 0:
                            cg_atab.click()
                            try:
                                page.wait_for_function("() => document.querySelectorAll('.animate-pulse').length === 0", timeout=10000)
                            except Exception:
                                pass
                            page.wait_for_timeout(900)
                        txt = page.inner_text("body")
                        ui_signals["analytics_candidate_g_tab"] = "Calibration & Operating Confusion Matrix" in txt and "G3_joint_domain_a" in txt
                        page.screenshot(path=str(shot_dir / "03_analytics_candidate_g_calibration.png"), full_page=False)

                    visited.append(mod_label)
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
        "ui_signals": ui_signals,
        "console_errors": console_errors,
        "page_errors": page_errors,
        "bad_api_responses": bad_api,
        "screenshots": [
            "01_world_model_candidate_g.png",
            "02_incident_reflective_learning_tab.png",
            "03_analytics_candidate_g_calibration.png",
        ],
    }
    (REPO / "TRINETRA_PHASE6_8_2_UI_EVIDENCE.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps({
        "visited": len(visited),
        "ui_signals": ui_signals,
        "errors": len(console_errors) + len(page_errors) + len(bad_api),
    }, indent=2))


if __name__ == "__main__":
    main()
