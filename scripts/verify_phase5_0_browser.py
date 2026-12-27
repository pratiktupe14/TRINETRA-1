"""Phase 5.0 Live Server + Real Playwright Browser Verification, 7 Viewports & 30 Genuine Screenshots."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "artifacts" / "final_project_completion" / "phase5_0"
SHOT_DIR = OUT_DIR / "screenshots"
OUT_DIR.mkdir(parents=True, exist_ok=True)
SHOT_DIR.mkdir(parents=True, exist_ok=True)

API_PORT = 8000
UI_PORT = 4173
API_URL = f"http://localhost:{API_PORT}"
UI_URL = f"http://localhost:{UI_PORT}"

MODULES = [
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

WORLD_MODEL_TABS = [
    "Overview",
    "State Explorer",
    "Forecast Explorer",
    "Model Comparison",
    "Feature Analysis",
    "Shadow Evaluation",
    "Model Governance",
    "Pre-Onset Validation (P4.3)",
]

INCIDENT_TABS = [
    "Overview & Reports",
    "Agent Timeline",
    "Evidence & Provenance",
    "Root Cause Hypotheses",
    "Response Proposal",
    "Guardian & Blast Radius",
    "Human Approvals",
    "Simulation Execution",
    "Verification & Rollback",
    "Reflective Learning",
    "Audit & Hash Chain",
]

VIEWPORTS = [
    ("desktop_fhd", 1920, 1080),
    ("desktop_lg", 1440, 900),
    ("laptop_md", 1280, 800),
    ("tablet_landscape", 1024, 768),
    ("tablet_portrait", 768, 1024),
    ("mobile_sm", 390, 844),
    ("mobile_xs", 375, 812),
]


def _wait_http(url: str, timeout_s: float = 40.0) -> bool:
    dl = time.time() + timeout_s
    while time.time() < dl:
        try:
            with urllib.request.urlopen(url, timeout=2.0) as r:
                if r.status < 500:
                    return True
        except Exception:
            time.sleep(0.35)
    return False


def _save_shot(page, shots: list[dict[str, Any]], filename: str, title: str, context_note: str) -> None:
    p = SHOT_DIR / filename
    page.screenshot(path=str(p), full_page=False)
    data = p.read_bytes()
    shots.append({
        "index": len(shots) + 1,
        "filename": filename,
        "relative_path": f"artifacts/final_project_completion/phase5_0/screenshots/{filename}",
        "title": title,
        "context": context_note,
        "size_bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    })


def main() -> int:
    env = os.environ.copy()
    env["SAFE_MODE"] = "true"
    env["CYBERHEAL_SAFE_MODE"] = "true"
    env["TRINETRA_OFFLINE_ONLY"] = "true"
    env["TRINETRA_HOST"] = "127.0.0.1"
    env["TRINETRA_PORT"] = str(API_PORT)
    env["TRINETRA_CORS_ORIGINS"] = f"{UI_URL},http://127.0.0.1:{UI_PORT},http://localhost:5173,http://127.0.0.1:5173"
    env["PYTHONPATH"] = f"{ROOT / 'configs'};{ROOT / 'src'};{ROOT}"

    tmp_dir = Path(tempfile.gettempdir())
    b_log = open(tmp_dir / "trinetra_p50_uvicorn.log", "w+", encoding="utf-8")
    f_log = open(tmp_dir / "trinetra_p50_vite.log", "w+", encoding="utf-8")

    b_proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "api.main:app", "--host", "127.0.0.1", "--port", str(API_PORT)], cwd=str(ROOT), env=env, stdout=b_log, stderr=subprocess.STDOUT)
    ui_env = os.environ.copy()
    ui_env["VITE_API_URL"] = API_URL
    f_proc = subprocess.Popen(["node", str(ROOT / "node_modules/vite/bin/vite.js"), "preview", "--host", "localhost", "--port", str(UI_PORT), "--strictPort"], cwd=str(ROOT), env=ui_env, stdout=f_log, stderr=subprocess.STDOUT)

    console_errors: list[dict[str, Any]] = []
    page_errors: list[str] = []
    api_failures: list[dict[str, Any]] = []
    module_checks: list[dict[str, Any]] = []
    wm_checks: list[dict[str, Any]] = []
    inc_tab_checks: list[dict[str, Any]] = []
    viewport_checks: list[dict[str, Any]] = []
    interactive_checks: list[dict[str, Any]] = []
    shots: list[dict[str, Any]] = []

    try:
        if not _wait_http(f"{API_URL}/health", 45.0):
            raise RuntimeError(f"Backend did not become healthy on {API_URL}")
        if not _wait_http(UI_URL, 30.0):
            raise RuntimeError(f"Vite preview did not respond on {UI_URL}")

        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(channel="chrome", headless=True)
            except Exception:
                try:
                    browser = p.chromium.launch(channel="msedge", headless=True)
                except Exception:
                    browser = p.chromium.launch(headless=True)

            ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            page = ctx.new_page()
            page.on("console", lambda msg: console_errors.append({"type": msg.type, "text": msg.text}) if msg.type == "error" else None)
            page.on("pageerror", lambda err: page_errors.append(str(err)))
            page.on("requestfailed", lambda req: console_errors.append({"type": "requestfailed", "text": f"{req.url}: {req.failure}"}))
            page.on("response", lambda res: api_failures.append({"url": res.url, "status": res.status}) if res.status >= 500 else None)

            t0_load = time.perf_counter()
            page.goto(UI_URL, wait_until="domcontentloaded", timeout=30000)
            page.locator("main h1").first.wait_for(state="visible", timeout=15000)
            initial_load_ms = round((time.perf_counter() - t0_load) * 1000.0, 2)
            page.wait_for_timeout(450)

            nav = page.locator("nav[aria-label='Main Navigation']")
            main = page.locator("main")

            wm_shot_map = {
                "Overview": ("05_world_model_overview.png", "World Model Overview"),
                "State Explorer": ("06_world_model_state_explorer.png", "World Model State Explorer (280-D)"),
                "Forecast Explorer": ("07_world_model_forecast_explorer.png", "World Model Forecast Explorer"),
                "Model Comparison": ("08_world_model_comparison.png", "World Model 7-Model Benchmark"),
                "Feature Analysis": ("09_world_model_feature_analysis.png", "World Model Feature Analysis"),
                "Shadow Evaluation": ("10_world_model_shadow_evaluation.png", "World Model Candidate C Shadow Evaluation"),
                "Model Governance": ("11_world_model_governance.png", "World Model Governance & Promotion Gates"),
            }
            mod_shot_map = {
                "soc_overview": ("01_soc_overview.png", "SOC Overview Dashboard"),
                "network_monitoring": ("02_network_monitoring.png", "Network Monitoring Flows"),
                "network_topology": ("03_network_topology.png", "Observed Network Topology"),
                "traffic_replay": ("04_traffic_replay_studio.png", "Traffic Replay Studio"),
                "threat_intelligence": ("12_threat_intelligence.png", "Threat Intelligence Correlation"),
                "host_intelligence": ("13_host_intelligence.png", "Host Intelligence & Native NetFlow"),
                "agent_command_centre": ("17_agent_command_centre.png", "CyberHeal AI Agent Command Centre"),
                "guardian_safety": ("18_guardian_safety.png", "Guardian Safety Policies & Evaluations"),
                "human_approvals": ("20_human_approvals.png", "Human Approval Queue & Plan Hash"),
                "response_verification": ("21_response_verification.png", "Response Simulation & Verification"),
                "analytics_research": ("23_analytics_research.png", "Analytics & Empirical Research"),
                "security_events": ("25_security_event_explorer.png", "Security Event Explorer"),
                "reports_audit": ("26_reports_audit.png", "Reports & Audit Chain Integrity"),
                "notifications": ("27_notifications.png", "Operator Notifications"),
                "system_health": ("28_system_health.png", "System Health Diagnostics"),
                "settings": ("29_settings.png", "Operator Settings & Locked Governance"),
            }

            for mod_id, mod_label in MODULES:
                t0 = time.perf_counter()
                nav.locator("button", has_text=mod_label).first.click(timeout=6000)
                page.locator("main h1").first.wait_for(state="visible", timeout=15000)
                if mod_id == "world_model":
                    main.locator("button", has_text="State Explorer").first.wait_for(state="visible", timeout=15000)
                elif mod_id == "system_health":
                    page.locator("text=SQLite Database").first.wait_for(state="visible", timeout=15000)
                elif mod_id == "incident_management":
                    main.locator("button", has_text="Overview & Reports").first.wait_for(state="visible", timeout=15000)
                page.wait_for_timeout(350)
                nav_ms = round((time.perf_counter() - t0) * 1000.0, 2)

                heading = page.locator("main h1").first.inner_text()
                chars = len(main.inner_text().strip())
                ov = page.evaluate("() => Math.max(0, document.documentElement.scrollWidth - window.innerWidth)")
                err_b = page.locator("text=Module Render Recovery").count() > 0
                module_checks.append({
                    "module_id": mod_id,
                    "label": mod_label,
                    "heading": heading,
                    "nav_ms": nav_ms,
                    "text_chars": chars,
                    "overflow_px": ov,
                    "status": "PASS" if (chars > 20 and not err_b and ov <= 2) else "FAIL",
                })

                if mod_id in mod_shot_map:
                    fn, title = mod_shot_map[mod_id]
                    _save_shot(page, shots, fn, title, f"Module {mod_label} (live API + light theme)")

                if mod_id == "world_model":
                    for tab_label in WORLD_MODEL_TABS:
                        tb = main.locator("button", has_text=tab_label)
                        ok_tab = tb.count() > 0
                        if ok_tab:
                            tb.first.click()
                            page.wait_for_timeout(250)
                            if tab_label in wm_shot_map:
                                fn, title = wm_shot_map[tab_label]
                                _save_shot(page, shots, fn, title, f"World Model tab: {tab_label}")
                        wm_checks.append({"tab": tab_label, "status": "PASS" if ok_tab else "FAIL"})

                elif mod_id == "incident_management":
                    # Capture 14, 15, 16 and verify all 11 tabs
                    for itab in INCIDENT_TABS:
                        tb = main.locator("button", has_text=itab)
                        ok_tab = tb.count() > 0
                        if ok_tab:
                            tb.first.click()
                            page.wait_for_timeout(200)
                            if itab == "Overview & Reports":
                                _save_shot(page, shots, "14_incident_management.png", "Incident Management Dossier Overview", "Selected SQLite incident dossier overview")
                            elif itab == "Evidence & Provenance":
                                _save_shot(page, shots, "15_incident_evidence.png", "Incident Evidence & Provenance", "Structured evidence provenance tab")
                            elif itab == "Root Cause Hypotheses":
                                _save_shot(page, shots, "16_root_cause_analysis.png", "Incident Root Cause Analysis", "Bounded RCA hypothesis & limitations tab")
                        inc_tab_checks.append({"tab": itab, "status": "PASS" if ok_tab else "FAIL"})

                    # Filter specifically for BLOCKED_BY_GUARDIAN to capture #19
                    sel = main.locator("select[aria-label='Filter incident status']")
                    if sel.count() > 0:
                        sel.select_option("BLOCKED_BY_GUARDIAN")
                        page.wait_for_timeout(450)
                        first_row = main.locator("tbody tr").first
                        if first_row.count() > 0:
                            first_row.click()
                            page.wait_for_timeout(350)
                        g_tab = main.locator("button", has_text="Guardian & Blast Radius").first
                        if g_tab.count() > 0:
                            g_tab.click()
                            page.wait_for_timeout(250)
                    _save_shot(page, shots, "19_guardian_blocked_response.png", "Guardian Blocked Response Inspection", "Filtered BLOCKED_BY_GUARDIAN incident & Guardian check breakdown")
                    if sel.count() > 0:
                        sel.select_option("ALL")
                        page.wait_for_timeout(200)

                elif mod_id == "response_verification":
                    # Locate a ROLLED_BACK row for #22 Simulated Rollback screenshot
                    search_inp = main.locator("input[placeholder*='Search incident']").first
                    if search_inp.count() > 0:
                        search_inp.fill("ROLLED_BACK")
                        page.wait_for_timeout(250)
                        r_row = main.locator("tbody tr").first
                        if r_row.count() > 0:
                            r_row.click()
                            page.wait_for_timeout(250)
                    _save_shot(page, shots, "22_simulated_rollback.png", "Simulated Rollback State Verification", "ROLLED_BACK_SIMULATED virtual state diff")

                elif mod_id == "analytics_research":
                    # Switch to Phase 4.3 Pre-Onset & Baselines for #24 Scientific Forecasting Results
                    p43_tab = main.locator("button", has_text="Phase 4.3 Pre-Onset").first
                    if p43_tab.count() > 0:
                        p43_tab.click()
                        page.wait_for_timeout(300)
                    _save_shot(page, shots, "24_scientific_forecasting_results.png", "Scientific Pre-Onset Forecasting Validation (Phase 4.3)", "Read-only Phase 4.3 pre-onset ROC/PR/lead-time results & Decision B disclosure")

            # Interactive Operator Auth Modal check (read runtime token file without embedding secret in JS)
            sys.path.insert(0, str(ROOT / "configs"))
            from api.security import get_or_create_local_operator_token
            runtime_op_tok = get_or_create_local_operator_token()
            page.locator("button[aria-label='Operator authorization settings']").click()
            page.wait_for_timeout(150)
            tok_dlg = page.locator("[aria-label='Local Operator Authorization']")
            auth_modal_ok = False
            if tok_dlg.count() > 0:
                tok_dlg.locator("input[type='password']").fill(runtime_op_tok)
                tok_dlg.locator("button[type='submit']").click()
                page.wait_for_timeout(300)
                auth_modal_ok = page.evaluate("() => Boolean(window.sessionStorage.getItem('trinetra_operator_token'))")
            interactive_checks.append({"control": "Operator Auth Session Modal", "status": "PASS" if auth_modal_ok else "FAIL"})

            # Interactive Ctrl+K check
            page.keyboard.press("Control+k")
            page.wait_for_timeout(200)
            pal_ok = page.locator("[aria-label='Command Palette']").count() > 0
            page.keyboard.press("Escape")
            interactive_checks.append({"control": "Command Palette Ctrl+K", "status": "PASS" if pal_ok else "FAIL"})

            # Accessibility landmark & button check
            a11y = page.evaluate("""() => {
                const navEl = document.querySelector('nav');
                const h1El = document.querySelector('main h1');
                const btns = Array.from(document.querySelectorAll('button'));
                const unlabeled = btns.filter(b => !b.innerText.trim() && !b.getAttribute('aria-label') && !b.getAttribute('title')).length;
                return {has_main_nav_landmark: !!navEl, has_main_h1: !!h1El, total_buttons: btns.length, unlabeled_buttons: unlabeled};
            }""")

            # 7 Responsive Viewports including 1920x1080 & 390x844 mobile (#30 screenshot)
            nav.locator("button", has_text="SOC Overview").first.click()
            page.locator("main h1", has_text="SOC Overview").wait_for(state="visible", timeout=10000)
            page.wait_for_timeout(300)
            for vp_name, w, h in VIEWPORTS:
                page.set_viewport_size({"width": w, "height": h})
                page.wait_for_timeout(250)
                ov = page.evaluate("() => Math.max(0, document.documentElement.scrollWidth - window.innerWidth)")
                viewport_checks.append({"viewport": vp_name, "width": w, "height": h, "overflow_px": ov, "status": "PASS" if ov <= 2 else "FAIL"})
                if vp_name == "mobile_sm":
                    _save_shot(page, shots, "30_mobile_layout.png", "Responsive Mobile Layout (390x844)", "SOC Overview responsive mobile viewport (390x844)")

            browser.close()

        shots_sorted = sorted(shots, key=lambda x: x["filename"])
        manifest = {
            "phase": "5.0",
            "total_screenshots": len(shots_sorted),
            "screenshots": shots_sorted,
        }
        (OUT_DIR / "TRINETRA_SCREENSHOT_MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

        all_clean = (
            len(console_errors) == 0
            and len(page_errors) == 0
            and len(api_failures) == 0
            and all(m["status"] == "PASS" for m in module_checks)
            and all(t["status"] == "PASS" for t in wm_checks)
            and all(t["status"] == "PASS" for t in inc_tab_checks)
            and all(i["status"] == "PASS" for i in interactive_checks)
            and all(v["status"] == "PASS" for v in viewport_checks)
            and bool(a11y.get("has_main_nav_landmark"))
            and bool(a11y.get("has_main_h1"))
            and a11y.get("unlabeled_buttons", 1) == 0
            and len(shots_sorted) == 30
        )

        pw_md = [
            "# TRINETRA Phase 5.0 — Playwright Browser QA & Responsive Audit Report",
            "",
            f"- **Initial Live Console Load (`{UI_URL}`):** `{initial_load_ms} ms`",
            f"- **Modules Verified:** `{sum(1 for m in module_checks if m['status'] == 'PASS')}/{len(module_checks)}`",
            f"- **World Model Tabs Verified:** `{sum(1 for t in wm_checks if t['status'] == 'PASS')}/{len(wm_checks)}` (7 core + 1 P4.3 Research tab)",
            f"- **Incident Investigation Tabs Verified:** `{sum(1 for t in inc_tab_checks if t['status'] == 'PASS')}/{len(inc_tab_checks)}`",
            f"- **Responsive Viewports Verified:** `{sum(1 for v in viewport_checks if v['status'] == 'PASS')}/{len(viewport_checks)}` (`1920x1080`, `1440x900`, `1280x800`, `1024x768`, `768x1024`, `390x844`, `375x812`)",
            f"- **Interactive Controls Verified:** `{sum(1 for i in interactive_checks if i['status'] == 'PASS')}/{len(interactive_checks)}` ({', '.join(i['control'] for i in interactive_checks)})",
            f"- **Genuine Screenshots Captured:** `{len(shots_sorted)}/30` (`artifacts/final_project_completion/phase5_0/screenshots/`)",
            f"- **Console Errors / Page Errors / HTTP 5xx:** `{len(console_errors)}` / `{len(page_errors)}` / `{len(api_failures)}`",
            f"- **Accessibility Unlabeled Buttons:** `{a11y.get('unlabeled_buttons')}` / `{a11y.get('total_buttons')}`",
            f"- **All Clean:** **`{all_clean}`**",
            "",
            "## 18 Operational Modules Matrix",
            "| Module ID | Label | Render (ms) | Text Chars | Overflow (px) | Status |",
            "| :--- | :--- | ---: | ---: | ---: | :---: |",
        ]
        for m in module_checks:
            pw_md.append(f"| `{m['module_id']}` | {m['label']} | {m['nav_ms']} | {m['text_chars']} | {m['overflow_px']} | **{m['status']}** |")
        pw_md.extend([
            "",
            "## 7 Responsive Viewport Matrix",
            "| Viewport | Resolution | Horizontal Overflow (px) | Status |",
            "| :--- | :---: | ---: | :---: |",
        ])
        for v in viewport_checks:
            pw_md.append(f"| `{v['viewport']}` | `{v['width']}x{v['height']}` | {v['overflow_px']} | **{v['status']}** |")

        (OUT_DIR / "TRINETRA_PLAYWRIGHT_TEST_REPORT.md").write_text("\n".join(pw_md) + "\n", encoding="utf-8")

        summary = {
            "modules_passed": sum(1 for m in module_checks if m["status"] == "PASS"),
            "modules_total": len(module_checks),
            "wm_tabs_passed": sum(1 for t in wm_checks if t["status"] == "PASS"),
            "incident_tabs_passed": sum(1 for t in inc_tab_checks if t["status"] == "PASS"),
            "interactive_checks": interactive_checks,
            "viewports_passed": sum(1 for v in viewport_checks if v["status"] == "PASS"),
            "screenshots_captured": len(shots_sorted),
            "console_errors": len(console_errors),
            "page_errors": len(page_errors),
            "api_5xx": len(api_failures),
            "all_clean": all_clean,
        }
        print(json.dumps(summary, indent=2), flush=True)
        return 0 if all_clean else 1
    finally:
        for proc in (f_proc, b_proc):
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        for fh in (b_log, f_log):
            try:
                fh.close()
            except Exception:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
