# FoodGuard AI — End-to-End Live Demonstration Guide (`DEMO_GUIDE.md`)

Use this 15-step guide to demonstrate all FoodGuard AI capabilities live with Ollama (`qwen2.5:1.5b`) and the built-in fixtures in `sample_inputs/`.

---

## Preparation
1. Ensure Ollama is running (`http://127.0.0.1:11434`) with `qwen2.5:1.5b` pulled (`ollama list`).
2. Run `start.bat` and open `http://127.0.0.1:5000`.
3. Verify the top-bar badge reads **`AI Online · qwen2.5:1.5b`**.
4. If no admin account exists yet, select **Admin Portal** on the landing page and initialize your administrator account (10+ char password), then sign out before starting at Step 1.

---

## 15-Step Live Walkthrough

1. **Consumer Registration:** Open **Register**, create a consumer account (e.g., `telugu_demo`, `telugu@sacet.ac.in`, `9876543210`). Any valid email domain is accepted.
2. **Administrator Activation:** Sign in to **Admin Portal** → **User Activation** → approve `telugu_demo` (`Active`), then sign out.
3. **Submit Telugu Food Complaint:** Sign in as `telugu_demo` → **Register Complaint**. Fill product `Sample Fresh Bread - 400g`, batch `BREAD001`, purchase date `2026-12-09`, expiry date `2026-12-05`, description `నేను నిన్న ఒక షాపులో బ్రెడ్ కొనుగోలు చేశాను. ప్యాకెట్ తెరిచిన తర్వాత బ్రెడ్ మీద బూజు కనిపించింది. దయచేసి ఈ సమస్యను పరిశీలించండి.`, symptoms `stomach pain`.
4. **Upload Product Label & Invoice:** Attach `sample_inputs/bread_label.png` and `sample_inputs/bread_invoice.pdf` and submit to generate tracking ID (e.g., `FG-2026-0004`).
5. **Preview Evidence & Verify SHA-256:** Open **Evidence Upload**, click **Preview** on `bread_label.png`, test Zoom In/Out, 90° Rotate, Fullscreen, side-by-side OCR text, and click **Verify SHA-256**.
6. **Evidence Extraction & Calibrated Risk:** Visit **Expiry Verification** (`Expired Before Purchase`), **Invoice Analysis** (mismatches highlighted without fabricated fields), **Food Image Analysis** (OCR separated from visual inspection checklist), and **Risk Assessment** (`High` calibrated risk with contributing factors and non-diagnostic disclaimer).
7. **Live Streaming AI Assistant:** Open **AI Safety Assistant**, ask a question (English, Telugu, or Hindi), observe token streaming, live FSSAI/WHO KB citations, and Stop/Retry controls.
8. **AI Investigation Execution:** Sign in as Administrator → **AI Investigation** → select `FG-2026-0004` → click **Queue Investigation Job**. Monitor non-blocking progress through all 11 agent stages with real `qwen2.5:1.5b` timings and `execution_mode`.
9. **Multilingual Translation Check:** Verify original Telugu complaint text is preserved intact alongside verified English translation (`completed`).
10. **Human Decision Gate:** Open **Resolution Management** → select `FG-2026-0004` → choose **Recommend Refund Review**, enter reviewer remarks, and click **Record Authorized Decision**.
11. **Consumer Notification:** Sign back in as `telugu_demo` → click the top-bar Notification Bell (`Unread` counter → **Recommend Refund Review** alert).
12. **Track Updated Complaint:** Open **Track Complaint** to inspect the multi-stage progression (`Resolution Proposed`) and audit remarks.
13. **Download Resolution Report:** Open **Resolution Reports** → click **Download Full PDF Resolution Report**.
14. **Submit Feedback:** Open **Feedback** → select `FG-2026-0004`, submit a 5-star rating and review.
15. **Admin Analytics & System Diagnostics:** Sign in as Administrator → check **Analytics** (real category/language/evidence charts + `5/5` satisfaction + 11-agent table) and **System Management** (WAL SQLite, `qwen2.5:1.5b` ready, RapidOCR, Faster-Whisper, migrations `v1`–`v4`).

> **Automated Verification Script:** `.venv\Scripts\python.exe scripts/e2e_browser_verify.py` executes this complete workflow automatically in headless Microsoft Edge against an isolated DB copy and saves screenshots to `docs/screenshots/phase25_*.png`.
