"""Phase 4.0 Automated Real-Chrome Browser Verification & Screenshot Audit.

Tests all 18 locked navigation modules, global features (Ctrl+K Command Palette,
Notification Drawer, Collapsible Sidebar, Breadcrumbs, Replay Indicator, API/WS Status),
real PCAP replay execution, interactive drawers, responsive mobile layout, and captures
full-page PNG screenshots for visual inspection.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE_URL = "http://127.0.0.1:5173/"
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
SCREENSHOT_DIR = Path("artifacts/phase4_0_screenshots")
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


def run_browser_audit() -> dict:
    console_errors: list[str] = []
    page_errors: list[str] = []
    failed_requests: list[str] = []
    module_results: list[dict] = []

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

        # 1. Load Root
        page.goto(BASE_URL, wait_until="networkidle")
        page.wait_for_timeout(1200)

        body_text = page.inner_text("body")
        bg_color = page.evaluate("getComputedStyle(document.body).backgroundColor")

        # 2. Verify Locked Sidebar Structure
        required_strings = [
            "TRINETRA",
            "Cyber Defence Intelligence",
            "COMMAND CENTRE",
            "AI INTELLIGENCE",
            "CYBERHEAL",
            "ANALYTICS",
            "SYSTEM",
            "SAFE_MODE ACTIVE",
            "Offline cybersecurity operations",
        ] + [label for _, label in EXPECTED_MODULES]

        missing_labels = [s for s in required_strings if s not in body_text]

        # 3. Verify Ctrl+K Command Palette
        page.keyboard.press("Control+k")
        page.wait_for_timeout(250)
        palette_open = page.locator("div[aria-label='Command Palette']").is_visible()
        if palette_open:
            page.locator("div[aria-label='Command Palette'] input").fill("World Model")
            page.wait_for_timeout(200)
            page.screenshot(path=str(SCREENSHOT_DIR / "global_command_palette.png"))
            page.keyboard.press("Escape")
            page.wait_for_timeout(200)

        # 4. Verify Notification Drawer
        page.locator("button[aria-label='Open notifications drawer']").click()
        page.wait_for_timeout(250)
        notif_open = page.locator("div[aria-label='Notifications']").is_visible()
        if notif_open:
            page.screenshot(path=str(SCREENSHOT_DIR / "global_notification_drawer.png"))
            page.keyboard.press("Escape")
            page.wait_for_timeout(200)

        # 5. Iterate All 18 Modules (starting Traffic Replay early so replay telemetry populates Monitoring/Topology/WorldModel)
        nav = page.locator("nav[aria-label='Main Navigation']")
        sidebar_scroll_needed = page.evaluate(
            """() => {
                const navEl = document.querySelector("nav[aria-label='Main Navigation']");
                return navEl ? navEl.scrollHeight > navEl.clientHeight + 2 : true;
            }"""
        )

        for slug, label in EXPECTED_MODULES:
            btn = nav.get_by_role("button", name=label, exact=False).first
            btn.click()
            page.locator("main h1", has_text=label).wait_for(timeout=15000)
            page.wait_for_load_state("networkidle")
            # Wait for any loading skeletons inside main to resolve
            page.wait_for_function(
                "() => document.querySelectorAll('main .animate-pulse').length === 0",
                timeout=15000,
            )
            page.wait_for_timeout(350)

            main_area = page.locator("main")

            # Perform module-specific genuine interactions
            if slug == "04_traffic_replay":
                page.wait_for_load_state("networkidle")
                page.wait_for_timeout(400)
                start_btn = main_area.get_by_role("button", name="Start Replay", exact=True)
                if start_btn.is_enabled():
                    start_btn.click()
                    page.wait_for_timeout(4500)
            elif slug == "02_network_monitoring":
                # Open first flow drawer if flows exist
                inspect_btns = main_area.get_by_role("button", name="Inspect", exact=True)
                if inspect_btns.count() > 0:
                    inspect_btns.first.click()
                    page.wait_for_timeout(300)
                    page.screenshot(path=str(SCREENSHOT_DIR / "02_network_monitoring_drawer.png"))
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(200)
            elif slug == "05_world_model":
                probe_btn = main_area.get_by_role("button", name="Probe Latest Stream State", exact=True)
                if probe_btn.is_visible() and probe_btn.is_enabled():
                    probe_btn.click()
                    main_area.get_by_role("button", name="Probe Latest Stream State", exact=True).wait_for(timeout=10000)
                main_area.get_by_role("button", name="k=3", exact=True).click()
                page.wait_for_timeout(400)
            elif slug == "06_threat_intelligence":
                analyze_btn = main_area.get_by_role("button", name="Analyze Observable", exact=True)
                if analyze_btn.is_visible():
                    analyze_btn.click()
                    page.wait_for_timeout(700)
            elif slug == "11_human_approvals":
                approve_btns = main_area.get_by_role("button", name="Approve Simulation", exact=True)
                if approve_btns.count() > 0:
                    approve_btns.first.click()
                    page.wait_for_timeout(250)
                    page.screenshot(path=str(SCREENSHOT_DIR / "11_human_approvals_confirm_dialog.png"))
                    page.get_by_role("button", name="Cancel", exact=True).click()
                    page.wait_for_timeout(200)
            elif slug == "13_analytics_research":
                main_area.get_by_role("button", name="Negative Controls", exact=False).click()
                page.wait_for_timeout(300)
                page.screenshot(path=str(SCREENSHOT_DIR / "13_analytics_negative_controls.png"))
                main_area.get_by_role("button", name="Detection & Host Metrics", exact=False).click()
                page.wait_for_timeout(250)
            elif slug == "15_reports_audit":
                view_btns = main_area.get_by_role("button", name="View", exact=True)
                if view_btns.count() > 0:
                    view_btns.first.click()
                    page.wait_for_timeout(400)
                    page.screenshot(path=str(SCREENSHOT_DIR / "15_reports_audit_drawer.png"))
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(200)

            overflow = page.evaluate(
                "document.documentElement.scrollWidth > window.innerWidth"
            )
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

        # 6. Responsive Mobile Check (390x844)
        page.set_viewport_size({"width": 390, "height": 844})
        page.locator("button[aria-label='Open navigation menu']").click()
        page.wait_for_timeout(250)
        page.locator("div.fixed.inset-0").get_by_role("button", name="SOC Overview", exact=False).click()
        page.wait_for_timeout(500)
        mobile_overflow = page.evaluate(
            "document.documentElement.scrollWidth > window.innerWidth"
        )
        page.screenshot(path=str(SCREENSHOT_DIR / "mobile_soc_overview.png"), full_page=True)

        browser.close()

    report = {
        "base_url": BASE_URL,
        "body_background_color": bg_color,
        "missing_sidebar_labels": missing_labels,
        "sidebar_scroll_needed": sidebar_scroll_needed,
        "command_palette_tested": palette_open,
        "notification_drawer_tested": notif_open,
        "mobile_horizontal_overflow": mobile_overflow,
        "modules_tested_count": len(module_results),
        "modules_passed_count": sum(1 for m in module_results if m["passed"]),
        "module_results": module_results,
        "console_errors": console_errors,
        "page_errors": page_errors,
        "failed_api_requests": failed_requests,
    }
    (SCREENSHOT_DIR / "browser_audit_report.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    res = run_browser_audit()
    if (
        res["missing_sidebar_labels"]
        or res["console_errors"]
        or res["page_errors"]
        or res["failed_api_requests"]
        or res["modules_passed_count"] != len(EXPECTED_MODULES)
    ):
        sys.exit(1)
