# FoodGuard AI — Administrator Monitoring & Intervention Guide

In FoodGuard AI v3.0.0, administrators no longer act as manual bottlenecks for routine complaints. Instead, the **Autonomous AI Operations Centre** (`Administrator Portal -> Overview -> Dashboard`) serves as the control tower.

## 1. Operations Centre Telemetry

- **Autonomous Mode & Health Banner:** Shows live state (`Active (Event-Driven)` vs. `Paused (Manual Mode)`), local Ollama (`qwen2.5:1.5b`) readiness, and Background Worker status (`Running` / `Active job`).
- **10 Operational KPIs:** Total Complaints, Auto Investigated, Auto Proposed, Auto Closed Reviews, Pending Consumer Evidence, Human Intervention Queue, Failed Investigations, Automation Success Rate (`%`), Avg Processing (`sec`), and Manual Intervention Rate (`%`).
- **Human Intervention Queue:** Surfaces complaints flagged with `Human Review`, `Escalated`, `Investigation Failed`, or `human_intervention_required = 1` alongside exact deterministic escalation reasons.
- **Live Autonomous Workflow Feed:** Displays persisted `workflow_events` (`ConsumerRegistered`, `ComplaintSubmitted`, `InvestigationQueued`, `AdditionalEvidenceRequired`, `ResolutionProposed`, `ComplaintReviewClosed`, `HumanReviewRequired`).

## 2. Administrator Controls

1. **Pause / Resume Automation:** Click **Pause Automation** in the Operations Centre header (`POST /api/admin/automation/toggle`) to halt all automatic transitions immediately without stopping the server; click **Resume Automation** to restore autonomous execution.
2. **Edit Automation Policies & Thresholds:** Use the **Automation Policy & Escalation Thresholds** form (`PUT /api/admin/automation/policies`) to adjust toggle switches, `Escalation Risk Score Threshold` (`25–100`), `Max Auto Evidence Requests`, and `Max Auto Reinvestigations`.
3. **Manual Override & Fallback Tools:**
   - **AI Investigation:** Manually click **Queue Investigation Job**, inspect any historical job via the selector, or save verified translations in **Bilingual Translation Review**.
   - **Evidence Verification:** Inspect OCR text, zoom/rotate packaging photos, or record human-corrected fields with an audit trail.
   - **Resolution Management & Case Escalation:** Override recommendations, approve/reject/close disputed cases, manage escalations, or reactivate/suspend consumer accounts in **User Management**.
