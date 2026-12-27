"""TRINETRA Phase 4.1 — Real-Chrome Browser QA & Screenshot Audit.

Verifies all 18 locked navigation modules, all 7 World Model tabs, Phase 4.1
Analytics & System Health views, strictly read-only governance (no Promote button),
zero console/page/API errors, and saves full-page PNG screenshots under
artifacts/final_project_completion/phase4_1/screenshots/.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE_URL = "http://127.0.0.1:5173/"
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
SCREENSHOT_DIR = Path("artifacts/final_project_completion/phase4_1/screenshots")
SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

EXPECTED_MODULES = [
    ("01_soc_overview", "SOC Overview"),
    ("04_traffic_replay", "Traffic Replay Studio"),
    ("02_network_monitoring", "Network Monitoring"),
    ("03_network_topology", "Network Topology"),
    ("05_world_model", "World Model"),
    ("06_threat_intelligence", "Threat Intelligence"),
    ("07_host_intelligence", "Host Intelligence"),
    ("08_incident_management", "Incident Management"),
    ("09_agent_command_centre", "AI Agent Command Centre"),
    ("10_guardian_safety", "Guardian & Safety"),
    ("11_human_approvals", "Human Approvals"),
    ("12_response_verification", "Response & Verification"),
    ("13_analytics_research", "Analytics & Research"),
    ("14_security_events", "Security Event Explorer"),
    ("15_reports_audit", "Reports & Audit"),
    ("16_notifications", "Notifications"),
    ("17_system_health", "System Health"),
    ("18_settings", "Settings"),
]

WORLD_MODEL_TABS = [
    ("05_wm_tab1_overview", "Overview"),
    ("05_wm_tab2_state_explorer", "State Explorer"),
    ("05_wm_tab3_forecast_explorer", "Forecast Explorer"),
    ("05_wm_tab4_model_comparison", "Model Comparison"),
    ("05_wm_tab5_feature_analysis", "Feature Analysis"),
    ("05_wm_tab6_shadow_evaluation", "Shadow Evaluation"),
    ("05_wm_tab7_model_governance", "Model Governance"),
]


def run_browser_audit() -> dict:
    console_errors: list[str] = []
    page_errors: list[str] = []
    failed_requests: list[str] = []
    module_results: list[dict] = []
    wm_tabs_verified: list[dict] = []
    promote_button_found = False

    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=CHROME_PATH,
            headless=True,
            args=["--no-sandbox", "--disable-gpu"],
        )
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        page.on(
            "console",
            lambda msg: console_errors.append(msg.text) if msg.type == "error" else None,
        )
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.on(
            "response",
            lambda res: failed_requests.append(f"{res.status} {res.url}")
            if res.status >= 400 and "/api/" in res.url
            else None,
        )

        page.goto(BASE_URL, wait_until="networkidle")
        page.wait_for_timeout(1000)

        body_text = page.inner_text("body")
        bg_color = page.evaluate("getComputedStyle(document.body).backgroundColor")

        required_strings = [
            "TRINETRA",
            "Cyber Defence Intelligence",
            "COMMAND CENTRE",
            "AI INTELLIGENCE",
            "CYBERHEAL",
            "ANALYTICS",
            "SYSTEM",
            "SAFE_MODE ACTIVE",
        ] + [label for _, label in EXPECTED_MODULES]
        missing_labels = [s for s in required_strings if s not in body_text]

        nav = page.locator("nav[aria-label='Main Navigation']")
        for slug, label in EXPECTED_MODULES:
            btn = nav.get_by_role("button", name=label, exact=False).first
            btn.click()
            page.locator("main h1", has_text=label).wait_for(timeout=15000)
            page.wait_for_load_state("networkidle")
            page.wait_for_function(
                "() => document.querySelectorAll('main .animate-pulse').length === 0",
                timeout=15000,
            )
            page.wait_for_timeout(300)
            main_area = page.locator("main")

            if slug == "04_traffic_replay":
                start_btn = main_area.get_by_role("button", name="Start Replay", exact=True)
                if start_btn.is_visible() and start_btn.is_enabled():
                    start_btn.click()
                    page.wait_for_timeout(3500)
            elif slug == "05_world_model":
                probe_btn = main_area.get_by_role("button", name="Probe Latest Stream State", exact=True)
                if probe_btn.is_visible() and probe_btn.is_enabled():
                    probe_btn.click()
                    page.wait_for_timeout(800)
                k3_btn = main_area.get_by_role("button", name="k=3", exact=True)
                if k3_btn.is_visible():
                    k3_btn.click()
                    page.wait_for_timeout(300)
                # Inspect all 7 World Model tabs
                for t_slug, t_label in WORLD_MODEL_TABS:
                    t_btn = main_area.get_by_role("button", name=t_label, exact=False).first
                    t_btn.click()
                    page.wait_for_timeout(350)
                    t_overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
                    # Ensure no unauthorized promote button exists anywhere in governance view
                    if main_area.get_by_role("button", name="Promote", exact=False).count() > 0:
                        promote_button_found = True
                    page.screenshot(path=str(SCREENSHOT_DIR / f"{t_slug}.png"), full_page=True)
                    wm_tabs_verified.append({
                        "tab": t_label,
                        "horizontal_overflow": t_overflow,
                        "screenshot": str(SCREENSHOT_DIR / f"{t_slug}.png").replace("\\", "/"),
                    })
                # Leave State Explorer active for main screenshot
                main_area.get_by_role("button", name="Overview", exact=False).first.click()
                page.wait_for_timeout(250)
            elif slug == "13_analytics_research":
                main_area.get_by_role("button", name="Forecasting", exact=False).first.click()
                page.wait_for_timeout(350)
                page.screenshot(path=str(SCREENSHOT_DIR / "13_analytics_forecasting_7model.png"), full_page=True)
                main_area.get_by_role("button", name="Inference & Shadow Overhead", exact=False).first.click()
                page.wait_for_timeout(350)
                page.screenshot(path=str(SCREENSHOT_DIR / "13_analytics_optimization_overhead.png"), full_page=True)
                main_area.get_by_role("button", name="Detection & Protocol C", exact=False).first.click()
                page.wait_for_timeout(250)

            overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
            heading = page.locator("main h1").first.inner_text() if page.locator("main h1").count() > 0 else ""
            shot_path = SCREENSHOT_DIR / f"{slug}.png"
            page.screenshot(path=str(shot_path), full_page=True)
            module_results.append({
                "module": label,
                "heading": heading,
                "horizontal_overflow": overflow,
                "screenshot": str(shot_path).replace("\\", "/"),
                "passed": heading.strip() == label and not overflow,
            })

        browser.close()

    report = {
        "base_url": BASE_URL,
        "body_background_color": bg_color,
        "missing_sidebar_labels": missing_labels,
        "modules_tested_count": len(module_results),
        "modules_passed_count": sum(1 for m in module_results if m["passed"]),
        "world_model_tabs_verified": wm_tabs_verified,
        "promote_button_found": promote_button_found,
        "module_results": module_results,
        "console_errors": console_errors,
        "page_errors": page_errors,
        "failed_api_requests": failed_requests,
    }
    (SCREENSHOT_DIR / "browser_audit_phase4_1.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    print(json.dumps({k: v for k, v in report.items() if k != "module_results"}, indent=2))
    return report


if __name__ == "__main__":
    res = run_browser_audit()
    if (
        res["missing_sidebar_labels"]
        or res["console_errors"]
        or res["page_errors"]
        or res["failed_api_requests"]
        or res["promote_button_found"]
        or res["modules_passed_count"] != len(EXPECTED_MODULES)
        or len(res["world_model_tabs_verified"]) != 7
    ):
        sys.exit(1)
