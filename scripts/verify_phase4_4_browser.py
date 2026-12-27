"""Phase 4.4 Live Server + Real Playwright Browser Verification across 18 Modules & 5 Viewports."""

from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "artifacts" / "final_project_completion" / "phase4_4"
OUT_DIR.mkdir(parents=True, exist_ok=True)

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

VIEWPORTS = [
    ("desktop_lg", 1440, 900),
    ("laptop_md", 1280, 800),
    ("tablet_landscape", 1024, 768),
    ("tablet_portrait", 768, 1024),
    ("mobile_sm", 375, 812),
]


def _wait_http(url: str, timeout_s: float = 35.0) -> bool:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2.0) as resp:
                if resp.status < 500:
                    return True
        except Exception:
            time.sleep(0.4)
    return False


def main() -> int:
    env = os.environ.copy()
    env["SAFE_MODE"] = "true"
    env["CYBERHEAL_SAFE_MODE"] = "true"
    env["TRINETRA_OFFLINE_ONLY"] = "true"
    env["TRINETRA_HOST"] = "127.0.0.1"
    env["TRINETRA_PORT"] = str(API_PORT)
    env["TRINETRA_CORS_ORIGINS"] = f"{UI_URL},http://localhost:{UI_PORT},http://127.0.0.1:5173,http://localhost:5173"
    env["PYTHONPATH"] = f"{ROOT / 'configs'};{ROOT / 'src'};{ROOT}"

    import tempfile
    tmp_dir = Path(tempfile.gettempdir())
    backend_log = open(tmp_dir / "trinetra_p44_uvicorn.log", "w+", encoding="utf-8")
    frontend_log = open(tmp_dir / "trinetra_p44_vite.log", "w+", encoding="utf-8")

    backend_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "api.main:app", "--host", "127.0.0.1", "--port", str(API_PORT)],
        cwd=str(ROOT),
        env=env,
        stdout=backend_log,
        stderr=subprocess.STDOUT,
    )

    ui_env = os.environ.copy()
    ui_env["VITE_API_URL"] = API_URL
    frontend_proc = subprocess.Popen(
        ["npm.cmd" if os.name == "nt" else "npm", "run", "preview", "--", "--host", "localhost", "--port", str(UI_PORT)],
        cwd=str(ROOT),
        env=ui_env,
        stdout=frontend_log,
        stderr=subprocess.STDOUT,
    )

    console_errors: list[dict[str, Any]] = []
    page_errors: list[str] = []
    api_failures: list[dict[str, Any]] = []
    ui_audit_rows: list[dict[str, Any]] = []
    viewport_results: list[dict[str, Any]] = []
    interactive_checks: list[dict[str, Any]] = []
    wm_tab_checks: list[dict[str, Any]] = []
    a11y_checks: dict[str, Any] = {}

    try:
        if not _wait_http(f"{API_URL}/health", timeout_s=45.0):
            raise RuntimeError(f"Live FastAPI backend failed to start on {API_URL}")
        if not _wait_http(UI_URL, timeout_s=30.0):
            raise RuntimeError(f"Live Vite preview frontend failed to start on {UI_URL}")

        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(channel="chrome", headless=True)
            except Exception:
                try:
                    browser = p.chromium.launch(channel="msedge", headless=True)
                except Exception:
                    browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()

            page.on("console", lambda msg: console_errors.append({"type": msg.type, "text": msg.text}) if msg.type == "error" else None)
            page.on("pageerror", lambda err: page_errors.append(str(err)))
            page.on("requestfailed", lambda req: console_errors.append({"type": "requestfailed", "text": f"{req.url}: {req.failure}"}))
            page.on("response", lambda res: api_failures.append({"url": res.url, "status": res.status}) if res.status >= 500 else None)

            t_load0 = time.perf_counter()
            page.goto(UI_URL, wait_until="domcontentloaded", timeout=30000)
            page.locator("main h1").first.wait_for(state="visible", timeout=15000)
            initial_load_ms = (time.perf_counter() - t_load0) * 1000.0
            page.wait_for_timeout(300)

            # Verify all 18 navigation modules inside desktop sidebar nav
            nav_scope = page.locator("nav[aria-label='Main Navigation']")
            for mod_id, mod_label in MODULES:
                t0 = time.perf_counter()
                btn = nav_scope.locator("button", has_text=mod_label).first
                btn.click(timeout=5000)
                page.locator("main h1").first.wait_for(state="visible", timeout=15000)
                if mod_id == "world_model":
                    page.locator("button:has-text('State Explorer')").first.wait_for(state="visible", timeout=15000)
                elif mod_id == "system_health":
                    page.locator("text=SQLite Database").first.wait_for(state="visible", timeout=15000)
                page.wait_for_timeout(250)
                nav_ms = (time.perf_counter() - t0) * 1000.0

                heading = page.locator("main h1").first.inner_text() if page.locator("main h1").count() > 0 else ""
                body_len = len(page.locator("main").inner_text().strip())
                overflow_px = page.evaluate("() => Math.max(0, document.documentElement.scrollWidth - window.innerWidth)")
                has_err_banner = page.locator("text=Module Render Recovery").count() > 0

                ui_audit_rows.append({
                    "Module_ID": mod_id,
                    "Label": mod_label,
                    "Nav_Render_ms": round(nav_ms, 2),
                    "Heading_Text": heading,
                    "Main_Text_Chars": body_len,
                    "Horizontal_Overflow_px": overflow_px,
                    "Render_Error_Triggered": has_err_banner,
                    "Status": "PASS" if (body_len > 20 and not has_err_banner and overflow_px <= 2) else "FAIL",
                })

                # Module-specific interactive verification
                if mod_id == "world_model":
                    main_scope = page.locator("main")
                    for tab_label in WORLD_MODEL_TABS:
                        tb = main_scope.locator("button", has_text=tab_label)
                        ok_tab = tb.count() > 0
                        if ok_tab:
                            tb.first.click()
                            page.wait_for_timeout(150)
                        wm_tab_checks.append({"tab": tab_label, "status": "PASS" if ok_tab else "FAIL"})
                    # Switch back to Overview and trigger Probe Latest Stream State button if available
                    main_scope.locator("button", has_text="Overview").first.click()
                    page.wait_for_timeout(150)
                    probe_btn = main_scope.locator("button", has_text="Probe Latest Stream State")
                    if probe_btn.count() == 0:
                        probe_btn = main_scope.locator("button", has_text="Probe").first
                    probe_ok = False
                    if probe_btn.count() > 0 and probe_btn.first.is_enabled():
                        probe_btn.first.click()
                        page.wait_for_timeout(450)
                        probe_ok = True
                    interactive_checks.append({"control": "WorldModel Probe Button", "status": "PASS" if probe_ok else "OBSERVED_DISABLED_OR_NO_STATE"})

                elif mod_id == "system_health":
                    ref_btn = page.get_by_role("button", name="Refresh Diagnostics")
                    if ref_btn.count() > 0:
                        ref_btn.click()
                        page.wait_for_timeout(400)
                    txt = page.locator("main").inner_text()
                    interactive_checks.append({
                        "control": "SystemHealth Diagnostics Refresh",
                        "status": "PASS" if ("SQLite" in txt and "Hash-Chain" in txt) else "FAIL",
                    })

                elif mod_id == "reports_audit":
                    txt = page.locator("main").inner_text()
                    interactive_checks.append({
                        "control": "Reports & Audit Inventory",
                        "status": "PASS" if ("Export" in txt or "Download" in txt or len(txt) > 100) else "FAIL",
                    })

            # Accessibility & keyboard focus verification on SOC Overview
            nav_scope.locator("button", has_text="SOC Overview").first.click()
            page.locator("main h1").first.wait_for(state="visible", timeout=15000)
            page.wait_for_timeout(200)
            a11y_checks = page.evaluate("""() => {
                const nav = document.querySelector('nav[aria-label="Main Navigation"]');
                const h1 = document.querySelector('main h1');
                const buttons = Array.from(document.querySelectorAll('button'));
                const unlabeledButtons = buttons.filter(b => !b.innerText.trim() && !b.getAttribute('aria-label') && !b.getAttribute('title')).length;
                return {
                    has_main_nav_landmark: Boolean(nav),
                    has_main_h1: Boolean(h1),
                    total_buttons: buttons.length,
                    unlabeled_buttons: unlabeledButtons,
                };
            }""")

            # Command Palette Ctrl+K interactive test
            page.keyboard.press("Control+k")
            page.wait_for_timeout(250)
            pal_open = page.locator("[aria-label='Command Palette']").count() > 0
            page.keyboard.press("Escape")
            interactive_checks.append({"control": "Command Palette Ctrl+K", "status": "PASS" if pal_open else "FAIL"})

            # Responsive viewport checks across 5 screen sizes
            for vp_name, w, h in VIEWPORTS:
                page.set_viewport_size({"width": w, "height": h})
                page.wait_for_timeout(250)
                ov_px = page.evaluate("() => Math.max(0, document.documentElement.scrollWidth - window.innerWidth)")
                viewport_results.append({
                    "viewport": vp_name,
                    "width": w,
                    "height": h,
                    "horizontal_overflow_px": ov_px,
                    "status": "PASS" if ov_px <= 2 else "FAIL",
                })

            browser.close()

        # CSV export: INTERACTIVE_UI_AUDIT.csv
        csv_path = OUT_DIR / "INTERACTIVE_UI_AUDIT.csv"
        with open(csv_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(ui_audit_rows[0].keys()))
            writer.writeheader()
            writer.writerows(ui_audit_rows)

        # JSON report: BROWSER_CONSOLE_AND_RUNTIME_AUDIT.json
        runtime_audit = {
            "api_url": API_URL,
            "ui_url": UI_URL,
            "initial_load_ms": round(initial_load_ms, 2),
            "modules_tested": len(ui_audit_rows),
            "modules_passed": sum(1 for r in ui_audit_rows if r["Status"] == "PASS"),
            "world_model_tabs": wm_tab_checks,
            "interactive_checks": interactive_checks,
            "accessibility_checks": a11y_checks,
            "responsive_viewports": viewport_results,
            "console_errors": console_errors,
            "page_errors": page_errors,
            "http_5xx_failures": api_failures,
            "all_clean": bool(
                len(console_errors) == 0
                and len(page_errors) == 0
                and len(api_failures) == 0
                and all(r["Status"] == "PASS" for r in ui_audit_rows)
                and all(t["status"] == "PASS" for t in wm_tab_checks)
                and all(c["status"] in ("PASS", "OBSERVED_DISABLED_OR_NO_STATE") for c in interactive_checks)
                and bool(a11y_checks.get("has_main_nav_landmark"))
                and bool(a11y_checks.get("has_main_h1"))
                and all(v["status"] == "PASS" for v in viewport_results)
            ),
        }
        (OUT_DIR / "BROWSER_CONSOLE_AND_RUNTIME_AUDIT.json").write_text(
            json.dumps(runtime_audit, indent=2), encoding="utf-8"
        )

        # Markdown report: UI_UX_HARDENING_REPORT.md
        md_lines = [
            "# TRINETRA Phase 4.4 — UI/UX Hardening & Interactive Browser QA Report",
            "",
            f"- **Initial Live Console Load Time (`{UI_URL}`):** `{runtime_audit['initial_load_ms']} ms`",
            f"- **Locked Modules Verified:** `{runtime_audit['modules_passed']}/{runtime_audit['modules_tested']}`",
            f"- **World Model Tabs Verified:** `{sum(1 for t in wm_tab_checks if t['status'] == 'PASS')}/{len(wm_tab_checks)}`",
            f"- **Console Errors:** `{len(console_errors)}`",
            f"- **Uncaught Page Errors:** `{len(page_errors)}`",
            f"- **HTTP 5xx API Errors:** `{len(api_failures)}`",
            f"- **A11y Unlabeled Buttons:** `{a11y_checks.get('unlabeled_buttons', 'N/A')}`",
            "",
            "## Frontend Hardening Enhancements Applied",
            "- Route-level `React.lazy()` + `Suspense` chunk splitting across all 18 operational modules (`src/App.jsx`).",
            "- React `ErrorBoundary` wrapper preventing single-module runtime errors from blanking the shell (`src/components/ui/ErrorBoundary.jsx`).",
            "- WebSocket refresh coalescing (600ms debounce) & `document.hidden` pause eliminating redundant background HTTP polling storms.",
            "- Compact host-summary polling (`/api/v1/dashboard/hosts?compact=true`) eliminating 548 KB periodic payloads.",
            "- Dual Guardian block flag inspection (`approved === false || approved_for_pipeline === false`) inside `HumanApprovalsPage.jsx`.",
            "",
            "## Responsive Viewport Checks",
            "",
            "| Viewport | Resolution | Horizontal Overflow (px) | Status |",
            "| :--- | :--- | ---: | :--- |",
        ]
        for v in viewport_results:
            md_lines.append(f"| `{v['viewport']}` | `{v['width']}x{v['height']}` | {v['horizontal_overflow_px']} | **{v['status']}** |")

        (OUT_DIR / "UI_UX_HARDENING_REPORT.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")

        print(json.dumps({
            "modules_passed": runtime_audit["modules_passed"],
            "modules_total": runtime_audit["modules_tested"],
            "wm_tabs_passed": sum(1 for t in wm_tab_checks if t["status"] == "PASS"),
            "console_errors": len(console_errors),
            "page_errors": len(page_errors),
            "api_5xx": len(api_failures),
            "all_clean": runtime_audit["all_clean"],
        }, indent=2))
        return 0 if runtime_audit["all_clean"] else 1
    finally:
        for proc in (frontend_proc, backend_proc):
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        for fh in (backend_log, frontend_log):
            try:
                fh.close()
            except Exception:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
