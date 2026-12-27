"""Complete Live Browser Verification (All 30 Modules, Redesign UX, Transitions, Sidebar & Live Ollama)."""
import shutil
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SCREENSHOT_DIR = ROOT / "docs" / "screenshots"
SAMPLE_DIR = ROOT / "sample_inputs"


def _nav_click(page, idx: int):
    page.locator(f"aside nav button[data-nav-index='{idx}']").click()


def _sign_out(page):
    page.get_by_label("Account menu").click()
    page.get_by_role("button", name="Sign out").click()


def run_phase25_demo(base_url: str = "http://127.0.0.1:5056"):
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    pw_tmp = tempfile.mkdtemp(prefix="fg_pw_")
    errors = []
    console_errors = []
    bad_assets = []
    try:
        with sync_playwright() as p:
            ctx = p.chromium.launch_persistent_context(
                pw_tmp,
                channel="msedge",
                headless=True,
                args=["--no-sandbox"],
                viewport={"width": 1440, "height": 900},
                accept_downloads=True,
            )
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.on("pageerror", lambda err: errors.append(f"PAGEERROR: {err}"))
            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            page.on(
                "response",
                lambda r: bad_assets.append(f"HTTP {r.status} {r.url}")
                if (r.status >= 500 or (r.status >= 400 and ("/assets/" in r.url or "/legacy-static/" in r.url)))
                else None,
            )

            # 1. Landing page + Theme + EN/TE/HI + Viewports
            page.goto(base_url, wait_until="networkidle")
            assert "verifiable evidence" in page.locator("h1").inner_text().lower()
            page.screenshot(path=str(SCREENSHOT_DIR / "redesign_01_landing_light.png"))

            page.get_by_label("Toggle theme").click()
            assert "dark" in (page.locator("html").get_attribute("class") or "")
            page.screenshot(path=str(SCREENSHOT_DIR / "redesign_02_landing_dark.png"))
            page.get_by_label("Toggle theme").click()

            page.get_by_label("Interface language").select_option("te")
            assert "నమ్మదగిన" in page.locator("h1").inner_text()
            page.get_by_label("Interface language").select_option("hi")
            assert "सत्यापित" in page.locator("h1").inner_text()
            page.get_by_label("Interface language").select_option("en")

            for w, h in [(1920, 1080), (1440, 900), (1366, 768), (1024, 768), (768, 1024), (390, 844), (375, 812)]:
                page.set_viewport_size({"width": w, "height": h})
                assert not page.evaluate("document.documentElement.scrollWidth > window.innerWidth + 4"), f"Overflow at {w}x{h}"
            page.set_viewport_size({"width": 1440, "height": 900})

            # 2. First-time Admin Initialization & All 15 Admin Modules + Back/Forward + Sidebar Modes
            page.get_by_role("tab", name="Admin Portal").click()
            page.get_by_placeholder("Admin ID").fill("admin_live")
            page.get_by_placeholder("Full Name").fill("Live Admin")
            page.get_by_placeholder("Admin Email").fill("admlive@sacet.ac.in")
            page.get_by_placeholder("Strong Password (min 10 chars)").fill("AdminLivePass!2026")
            page.get_by_placeholder("Confirm Password").fill("AdminLivePass!2026")
            page.get_by_role("button", name="Initialize Administrator Account").click()
            page.wait_for_selector("text=Administrator Dashboard", timeout=15000)
            page.wait_for_selector("text=AI Online", timeout=10000)

            # Test Compact & Expanded Sidebar + Resize Persistence
            aside = page.locator("aside").first
            page.get_by_label("Collapse sidebar").click()
            page.wait_for_timeout(250)
            assert aside.bounding_box()["width"] <= 80
            page.locator("aside nav button[data-nav-index='4']").hover()
            page.wait_for_selector("[role='tooltip']", timeout=3000)
            page.get_by_label("Expand sidebar").click()
            page.wait_for_timeout(250)

            sep = page.get_by_label("Resize sidebar width")
            sep.focus()
            page.keyboard.press("ArrowRight")
            page.keyboard.press("ArrowRight")
            page.wait_for_timeout(250)
            resized_w = aside.bounding_box()["width"]
            assert resized_w >= 275, f"Expected resized width >= 275, got {resized_w}"

            # Verify all 15 admin modules + rapid switching + Back/Forward
            admin_nav = page.locator("aside nav button[data-nav-index]")
            assert admin_nav.count() == 15
            for i in range(15):
                _nav_click(page, i)
                page.wait_for_timeout(120)

            _nav_click(page, 0)
            _nav_click(page, 11)
            page.wait_for_selector("text=Platform Analytics", timeout=8000)
            page.go_back()
            page.wait_for_selector("text=Administrator Dashboard", timeout=8000)
            page.go_forward()
            page.wait_for_selector("text=Platform Analytics", timeout=8000)
            _nav_click(page, 0)
            _sign_out(page)
            page.wait_for_selector("text=Consumer Sign In", timeout=8000)

            # 3. Consumer Registration
            page.get_by_role("tab", name="Register").click()
            page.get_by_placeholder("Full name").fill("Telugu Demo User")
            page.get_by_placeholder("e.g. ananya_k").fill("telugu_demo")
            page.get_by_placeholder("you@domain.com").fill("telugu@sacet.ac.in")
            page.get_by_placeholder("10-digit mobile").fill("9876543210")
            page.locator("input[type='password']").nth(0).fill("TeluguPass!2026")
            page.locator("input[type='password']").nth(1).fill("TeluguPass!2026")
            page.get_by_role("button", name="Request Account Activation").click()
            page.wait_for_selector("text=Consumer Sign In", timeout=8000)

            # 4. Admin Activates Consumer
            page.get_by_role("tab", name="Admin Portal").click()
            page.get_by_placeholder("Admin ID").fill("admin_live")
            page.get_by_placeholder("Password").fill("AdminLivePass!2026")
            page.get_by_role("button", name="Sign in as Administrator").click()
            page.wait_for_selector("text=Administrator Dashboard", timeout=10000)
            _nav_click(page, 1)
            page.wait_for_selector("text=@telugu_demo", timeout=8000)
            page.get_by_role("button", name="Approve & Activate").first.click()
            page.wait_for_timeout(400)
            _sign_out(page)
            page.wait_for_selector("text=Consumer Sign In", timeout=8000)

            # 5. Immediate Consumer Login + Verify Dashboard + Dark Mode Consumer View
            page.get_by_placeholder("Enter your user ID or email").fill("telugu_demo")
            page.get_by_placeholder("Enter your password").fill("TeluguPass!2026")
            page.get_by_role("button", name="Sign in to Consumer Portal").click()
            page.wait_for_selector("text=Consumer Dashboard", timeout=10000)
            page.wait_for_selector("text=AI Online", timeout=10000)
            page.screenshot(path=str(SCREENSHOT_DIR / "redesign_03_consumer_dashboard.png"))

            # Verify Mobile Drawer (390x844) & Background Scroll Lock
            page.set_viewport_size({"width": 390, "height": 844})
            page.get_by_label("Toggle navigation menu").click()
            page.get_by_label("Close navigation menu").wait_for(state="visible", timeout=5000)
            assert page.evaluate("document.body.style.overflow") == "hidden"
            page.get_by_label("Close navigation menu").click()
            assert page.evaluate("document.body.style.overflow") == ""
            page.set_viewport_size({"width": 1440, "height": 900})

            # 6. Submit Telugu Complaint + Bread Label + Invoice
            _nav_click(page, 1)
            page.get_by_placeholder("e.g. Sample Fresh Bread - 400g").fill("Sample Fresh Bread - 400g")
            page.get_by_placeholder("e.g. BREAD001").fill("BREAD001")
            page.locator("input[type='date']").nth(0).fill("2026-12-09")
            page.locator("input[type='date']").nth(2).fill("2026-12-05")
            page.get_by_role("button", name="Next: Complaint Details").click()
            page.get_by_placeholder("Describe spoilage, expired sale, packaging damage, foul odor, or foreign material...").fill(
                "నేను నిన్న ఒక షాపులో బ్రెడ్ కొనుగోలు చేశాను. ప్యాకెట్ తెరిచిన తర్వాత బ్రెడ్ మీద బూజు కనిపించింది. దయచేసి ఈ సమస్యను పరిశీలించండి."
            )
            page.get_by_placeholder("e.g. nausea, stomach pain, vomiting, or None").fill("stomach pain")
            page.get_by_role("button", name="Next: Attach Evidence").click()
            page.locator("input[type='file']").set_input_files([
                str(SAMPLE_DIR / "bread_label.png"),
                str(SAMPLE_DIR / "bread_invoice.pdf"),
            ])
            page.get_by_role("button", name="Preview Complaint").click()
            page.get_by_role("button", name="Submit Complaint").click()
            page.wait_for_selector("text=Complaint Registered", timeout=30000)

            # 7. Evidence Preview + SHA-256
            _nav_click(page, 3)
            page.wait_for_selector("text=bread_label.png", timeout=8000)
            page.get_by_role("button", name="Preview").first.click()
            page.wait_for_selector("text=Verify SHA-256", timeout=8000)
            page.get_by_title("Zoom In").click()
            page.get_by_title("Rotate Right").click()
            page.get_by_role("button", name="Verify SHA-256").click()
            page.wait_for_selector("text=File byte integrity verified", timeout=8000)
            page.get_by_label("Close preview").click()

            # 8. Risk + Streaming Chatbot + Appearance Preferences + All 15 Consumer Modules
            _nav_click(page, 7)
            page.wait_for_selector("text=Compute Risk Assessment", timeout=8000)
            page.get_by_role("button", name="Compute Risk Assessment").click()
            page.wait_for_selector("text=High", timeout=8000)

            _nav_click(page, 9)
            page.wait_for_selector("text=AI Online (qwen2.5:1.5b)", timeout=10000)
            page.get_by_placeholder("Ask about expiry rules, packaging damage, or complaint steps...").fill(
                "What should I preserve for an expired bread complaint?"
            )
            page.get_by_role("button", name="Send").click()
            page.wait_for_selector("text=Knowledge Base Citations (qwen2.5:1.5b)", timeout=25000)

            _nav_click(page, 14)  # Profile & Appearance Settings
            page.wait_for_selector("text=Appearance, Layout & Motion Preferences", timeout=8000)
            page.get_by_role("tab", name="Dark").click()
            assert "dark" in (page.locator("html").get_attribute("class") or "")
            page.get_by_role("tab", name="Reduced").click()
            assert "fg-reduced-motion" in (page.locator("html").get_attribute("class") or "")
            page.get_by_role("button", name="Reset Defaults").click()
            page.get_by_role("tab", name="Light").click()

            assert page.locator("aside nav button[data-nav-index]").count() == 15
            for i in range(15):
                _nav_click(page, i)
                page.wait_for_timeout(120)

            _sign_out(page)
            page.wait_for_selector("text=Consumer Sign In", timeout=8000)

            # 9. Admin Live AI Investigation + Redesigned Agent Monitoring + Decision
            page.get_by_role("tab", name="Admin Portal").click()
            page.get_by_placeholder("Admin ID").fill("admin_live")
            page.get_by_placeholder("Password").fill("AdminLivePass!2026")
            page.get_by_role("button", name="Sign in as Administrator").click()
            page.wait_for_selector("text=Administrator Dashboard", timeout=10000)

            _nav_click(page, 4)
            page.wait_for_selector("text=Queue Investigation Job", timeout=8000)
            page.get_by_role("button", name="Queue Investigation Job").click()
            page.wait_for_selector("text=Human Review Gateway", timeout=60000)
            page.wait_for_selector("text=qwen2.5:1.5b", timeout=10000)
            page.screenshot(path=str(SCREENSHOT_DIR / "redesign_04_ai_investigation.png"))

            _nav_click(page, 13)  # Redesigned Agent Monitoring
            page.wait_for_selector("text=Total Investigations", timeout=8000)
            page.wait_for_selector("text=Agent Execution Timeline", timeout=8000)
            page.get_by_role("button", name="Expand All").click()
            page.wait_for_selector("text=Full Findings", timeout=5000)
            page.get_by_title("Inspect full record in drawer").first.click()
            page.wait_for_selector("text=Structured Technical Payload", timeout=5000)
            page.get_by_label("Close drawer").click()
            page.wait_for_timeout(300)
            page.screenshot(path=str(SCREENSHOT_DIR / "redesign_05_agent_monitoring.png"))

            _nav_click(page, 9)  # Resolution Management
            page.locator("span", has_text="FG-2026-0004").first.wait_for(state="visible", timeout=8000)
            page.locator("form select").nth(0).select_option("4")
            page.locator("form select").nth(1).select_option("Recommend Refund Review")
            page.get_by_placeholder("Document evidence-based rationale for audit trail...").fill(
                "Verified expired bread on label/invoice; calibrated High risk."
            )
            page.get_by_role("button", name="Record Authorized Decision").click()
            page.locator("span", has_text="Resolution Proposed").first.wait_for(state="visible", timeout=10000)
            _sign_out(page)
            page.wait_for_selector("text=Consumer Sign In", timeout=8000)

            # 10. Consumer Notification, PDF Download, Feedback & Dark Admin Analytics
            page.get_by_placeholder("Enter your user ID or email").fill("telugu_demo")
            page.get_by_placeholder("Enter your password").fill("TeluguPass!2026")
            page.get_by_role("button", name="Sign in to Consumer Portal").click()
            page.wait_for_selector("text=Consumer Dashboard", timeout=10000)

            page.get_by_label("Notifications").click()
            page.wait_for_selector("text=Recommend Refund Review", timeout=8000)

            _nav_click(page, 12)
            with page.expect_download() as dl_info:
                page.get_by_role("button", name="Download Full PDF Resolution Report").first.click()
            assert dl_info.value.suggested_filename.endswith(".pdf")

            _nav_click(page, 13)
            page.get_by_placeholder("Share your experience...").fill("Smooth redesigned workflow.")
            page.get_by_role("button", name="Submit Feedback").click()
            page.wait_for_selector("text=5/5 ★", timeout=8000)
            _sign_out(page)
            page.wait_for_selector("text=Consumer Sign In", timeout=8000)

            page.get_by_tab if hasattr(page, "get_by_tab") else None
            page.get_by_role("tab", name="Admin Portal").click()
            page.get_by_placeholder("Admin ID").fill("admin_live")
            page.get_by_placeholder("Password").fill("AdminLivePass!2026")
            page.get_by_role("button", name="Sign in as Administrator").click()
            page.wait_for_selector("text=Administrator Dashboard", timeout=10000)

            page.get_by_label("Toggle theme").click()
            _nav_click(page, 11)
            page.wait_for_selector("text=By Language", timeout=8000)
            page.wait_for_timeout(500)
            page.screenshot(path=str(SCREENSHOT_DIR / "redesign_06_admin_analytics_dark.png"))

            ctx.close()
    finally:
        shutil.rmtree(pw_tmp, ignore_errors=True)

    assert not errors, f"Page errors: {errors}"
    assert not console_errors, f"Console errors: {console_errors}"
    assert not bad_assets, f"Bad assets: {bad_assets}"
    print("REDESIGN E2E VERIFICATION PASSED ALL 30 MODULES, SIDEBAR MODES, TRANSITIONS & RESPONSIVE VIEWPORTS WITH 0 ERRORS.")


if __name__ == "__main__":
    run_phase25_demo()
