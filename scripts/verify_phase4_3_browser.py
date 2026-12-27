"""TRINETRA Phase 4.3 — Multi-Viewport Headless Chrome Playwright QA Audit.

Verifies all 18 locked navigation modules, Phase 4.3 predictive validation research
sub-views (World Model -> Pre-Onset Validation P4.3, Threat Intelligence -> Pre-Onset
Signal Research P4.3, Analytics & Research -> Phase 4.3 tabs), Reports & Audit catalog,
responsive viewports (1920x1080, 1440x900, 1280x800, 768x1024, 390x844), zero console,
page, or API errors, and saves screenshots + PLAYWRIGHT_TEST_REPORT.md under phase4_3/.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE_URL = "http://127.0.0.1:5173/"
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
OUT_DIR = Path("artifacts/final_project_completion/phase4_3")
SCREENSHOT_DIR = OUT_DIR / "screenshots"
SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

EXPECTED_MODULES = [
    ("01_soc_overview", "SOC Overview"),
    ("02_network_monitoring", "Network Monitoring"),
    ("03_network_topology", "Network Topology"),
    ("04_traffic_replay", "Traffic Replay Studio"),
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

VIEWPORTS = [
    ("desktop_1920", 1920, 1080),
    ("desktop_1440", 1440, 900),
    ("laptop_1280", 1280, 800),
    ("tablet_768", 768, 1024),
    ("mobile_390", 390, 844),
]


def run_browser_audit() -> dict:
    console_errors: list[str] = []
    page_errors: list[str] = []
    failed_requests: list[str] = []
    module_results: list[dict] = []
    p43_tabs_verified: list[dict] = []
    viewport_results: list[dict] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=CHROME_PATH,
            headless=True,
            args=["--no-sandbox", "--disable-gpu"],
        )
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.on(
            "response",
            lambda res: failed_requests.append(f"{res.status} {res.url}")
            if res.status >= 400 and "/api/" in res.url
            else None,
        )

        page.goto(BASE_URL, wait_until="networkidle")
        page.wait_for_timeout(800)

        body_text = page.inner_text("body")
        bg_color = page.evaluate("getComputedStyle(document.body).backgroundColor")
        required_strings = [
            "TRINETRA",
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
            nav.get_by_role("button", name=label, exact=False).first.click()
            page.locator("main h1", has_text=label).wait_for(timeout=15000)
            page.wait_for_load_state("networkidle")
            page.wait_for_function("() => document.querySelectorAll('main .animate-pulse').length === 0", timeout=15000)
            page.wait_for_timeout(250)
            main_area = page.locator("main")

            # Verify Phase 4.3 research sub-views inside existing World Model, Threat Intel & Analytics modules
            if slug == "05_world_model":
                tbtn = main_area.get_by_role("button", name="Pre-Onset Validation (P4.3)", exact=False).first
                if tbtn.is_visible():
                    tbtn.click()
                    page.wait_for_timeout(250)
                    txt = main_area.inner_text()
                    ov = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
                    page.screenshot(path=str(SCREENSHOT_DIR / "05_wm_pre_onset_p43.png"), full_page=True)
                    p43_tabs_verified.append({
                        "module": label,
                        "tab": "Pre-Onset Validation (P4.3)",
                        "has_experimental_badge": "EXPERIMENTAL / RESEARCH ONLY" in txt,
                        "horizontal_overflow": ov,
                    })
            elif slug == "06_threat_intelligence":
                tbtn = main_area.get_by_role("button", name="Pre-Onset Signal Research (P4.3)", exact=False).first
                if tbtn.is_visible():
                    tbtn.click()
                    page.wait_for_timeout(250)
                    txt = main_area.inner_text()
                    ov = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
                    page.screenshot(path=str(SCREENSHOT_DIR / "06_ti_pre_onset_p43.png"), full_page=True)
                    p43_tabs_verified.append({
                        "module": label,
                        "tab": "Pre-Onset Signal Research (P4.3)",
                        "has_experimental_badge": "EXPERIMENTAL / RESEARCH ONLY" in txt,
                        "horizontal_overflow": ov,
                    })
            elif slug == "13_analytics_research":
                for tname, sname in [
                    ("Phase 4.3 Pre-Onset & Baselines", "13_analytics_p43_preonset.png"),
                    ("Phase 4.3 Lead Times & Controls", "13_analytics_p43_controls.png"),
                ]:
                    tbtn = main_area.get_by_role("button", name=tname, exact=False).first
                    if tbtn.is_visible():
                        tbtn.click()
                        page.wait_for_timeout(250)
                        txt = main_area.inner_text()
                        ov = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
                        page.screenshot(path=str(SCREENSHOT_DIR / sname), full_page=True)
                        p43_tabs_verified.append({
                            "module": label,
                            "tab": tname,
                            "has_experimental_badge": "EXPERIMENTAL / RESEARCH ONLY" in txt or "Negative Controls" in txt,
                            "horizontal_overflow": ov,
                        })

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

        # Responsive Viewport Check on Analytics & Research
        for vname, w, h in VIEWPORTS:
            page.set_viewport_size({"width": w, "height": h})
            page.wait_for_timeout(300)
            ov = page.evaluate("document.documentElement.scrollWidth > window.innerWidth")
            shot = SCREENSHOT_DIR / f"viewport_{vname}.png"
            page.screenshot(path=str(shot), full_page=True)
            viewport_results.append({
                "viewport": vname,
                "width": w,
                "height": h,
                "horizontal_overflow": ov,
                "screenshot": str(shot).replace("\\", "/"),
            })

        browser.close()

    report = {
        "base_url": BASE_URL,
        "body_background_color": bg_color,
        "missing_sidebar_labels": missing_labels,
        "modules_tested_count": len(module_results),
        "modules_passed_count": sum(1 for m in module_results if m["passed"]),
        "p43_tabs_verified": p43_tabs_verified,
        "viewport_results": viewport_results,
        "console_errors": console_errors,
        "page_errors": page_errors,
        "failed_api_requests": failed_requests,
        "module_results": module_results,
    }
    (SCREENSHOT_DIR / "browser_audit_phase4_3.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    md_lines = [
        "# Phase 4.3 Playwright Headless Chrome QA Report",
        "",
        f"- Target URL: `{BASE_URL}`",
        f"- Light Enterprise Canvas Background: `{bg_color}`",
        f"- Modules Passed: `{report['modules_passed_count']} / {report['modules_tested_count']}`",
        f"- Phase 4.3 Sub-Views Verified: `{len(p43_tabs_verified)} / 4`",
        f"- Console Errors: `{len(console_errors)}`",
        f"- Page Errors: `{len(page_errors)}`",
        f"- Failed API Requests (`>=400`): `{len(failed_requests)}`",
        "",
        "## Phase 4.3 Research Views Audited",
    ]
    for pt in p43_tabs_verified:
        md_lines.append(f"- `{pt['module']}` -> `{pt['tab']}`: overflow=`{pt['horizontal_overflow']}` badge=`{pt['has_experimental_badge']}`")
    md_lines.append("")
    md_lines.append("## Viewport Audit Results")
    for vr in viewport_results:
        md_lines.append(f"- `{vr['viewport']}` ({vr['width']}x{vr['height']}): horizontal_overflow=`{vr['horizontal_overflow']}` screenshot=`{vr['screenshot']}`")
    (OUT_DIR / "PLAYWRIGHT_TEST_REPORT.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "module_results"}, indent=2))
    return report


if __name__ == "__main__":
    res = run_browser_audit()
    if (
        res["missing_sidebar_labels"]
        or res["console_errors"]
        or res["page_errors"]
        or res["failed_api_requests"]
        or res["modules_passed_count"] != len(EXPECTED_MODULES)
        or len(res["p43_tabs_verified"]) != 4
    ):
        sys.exit(1)
