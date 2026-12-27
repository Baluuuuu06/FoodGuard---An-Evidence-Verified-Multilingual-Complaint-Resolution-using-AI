# FoodGuard AI — Updated HOD Demonstration Guide (v3.0.0 Autonomous Edition)

This 5–8 minute sequence demonstrates how FoodGuard AI handles a **zero-admin routine complaint autonomously** alongside **exception-based human intervention** at `http://127.0.0.1:5000`.

## Quick Reference Demo Fixtures (`sample_inputs/`)
- Unreadable test photo (or take any blank image) → triggers automatic `Needs More Evidence`.
- Packaging Label: `sample_inputs\bread_label.png` (Batch `BREAD001`/`BREADo01`, Expiry `2026-12-05`).
- Purchase Invoice PDF: `sample_inputs\bread_invoice.pdf` (`DEMO-BREAD001`, Purchase Date `2026-12-08`, Total `INR 45.00`).
- Voice Sample: `sample_inputs\bread_voice.wav`.

## Part A: Zero-Admin Routine Lifecycle (No Admin Login Needed!)
1. **Consumer Registration (`/` → Register):** Register a new consumer (e.g., `demo_auto_2026`). Show that validated consumers activate **automatically** (`Active`) and sign in immediately without waiting for admin approval.
2. **Submit Complaint (`Register Complaint`):**
   - Enter `Sample Fresh Bread - 400g` (`FreshBake`), leave Food Category on **Auto-detect** (also type `Full Cream Milk` momentarily to demonstrate `Dairy & Milk` auto-detection, never `Bakery & Bread`).
   - Use Purchase Date `2026-12-08`, Batch `BREAD001`, Expiry `2026-12-05`, Symptoms `None (Product not consumed)`.
   - Attach an unreadable image first and submit → page notes investigation started automatically (`InvestigationQueued`).
3. **Live Consumer Progress (`Track Complaint`):**
   - Auto-polling tracks all 11 stages live until the **Autonomous Decision & Human Escalation Gateway** finishes and automatically transitions the case to **`Needs More Evidence`**, clearly telling the consumer which documents are missing (`1. Complaint Outcome` & `5. What You Should Do Next`).
4. **Consumer Uploads Requested Evidence (`bread_label.png` + `bread_invoice.pdf`):**
   - Upload directly from `Track Complaint` → Status updates automatically and queues a fresh reinvestigation job (`auto_reinvestigations_count = 1`), preserving Job #1 history.
5. **Automatic Resolution Proposal & Closure:**
   - Within ~10s, Stage 11 verifies the expiry (`2026-12-05` before `2026-12-08`) and invoice total (`INR 45.00`), setting status to **`Resolution Proposed`** (`Recommend Refund Review`, advisory only).
   - Consumer clicks **Accept Resolution** → `ResolutionAccepted` satisfies `auto_close_on_accept` and **automatically closes the internal complaint review** (`Resolved` + `ComplaintReviewClosed`), distinguishing internal review closure from real-world payment.
   - Click **Download Full PDF Report** to inspect the multilingual PDF (`Page 1–N`).

## Part B: Exception Safety Net & Admin AI Operations Centre
1. Sign into **Admin Portal** → **Dashboard (`Autonomous AI Operations Centre`)**.
2. Point out live telemetry (`Auto Investigated`, `Auto Proposed`, `Auto Closed Reviews`, `Live Autonomous Workflow Feed`, **Pause Automation** button, and **Policy & Escalation Thresholds**).
3. Explain **Exception Escalation**: Cases with severe symptoms (e.g., `vomiting`), high risk (`>= 70`), prompt injection, or consumer-rejected resolutions appear in **Human Intervention Queue** and never auto-close without administrator approval.
