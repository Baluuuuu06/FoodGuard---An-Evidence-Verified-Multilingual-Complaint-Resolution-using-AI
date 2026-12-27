# FoodGuard AI — Automation Policy & Governance Rules

Every autonomous state transition in FoodGuard AI v3.0.0 is governed by persistent policies stored in the `automation_policies` SQLite table and configurable live through the **Autonomous AI Operations Centre** (`PUT /api/admin/automation/policies` and `POST /api/admin/automation/toggle`).

## 1. Configurable Policies & Default Values

| Policy Key | Default | Governance Purpose |
| :--- | :---: | :--- |
| `automation_enabled` | `true` | Master pause/resume switch for autonomous workflow actions. When `false`, registrations wait (`Pending`) and investigations require manual admin queuing/review. |
| `auto_activate_consumers` | `true` | Automatically activates validated consumer registrations while retaining rate-limiting, duplicate ID/email checks, and suspension capability. |
| `auto_queue_investigation` | `true` | Automatically queues the 11-stage investigation upon `POST /api/consumer/cases`. |
| `auto_request_evidence` | `true` | Automatically routes cases with unreadable/incomplete evidence to `Needs More Evidence` with localized `EN`/`TE`/`HI` missing-item explanations. |
| `auto_reinvestigate_on_upload` | `true` | Automatically runs a fresh investigation when new non-duplicate evidence is uploaded. |
| `auto_propose_resolution` | `true` | Automatically proposes routine advisory resolutions (`Recommend Refund Review`, `Recommend Replacement Review`, or `Provide Food Safety Guidance`) once verified evidence is sufficient and safe. |
| `auto_close_on_accept` | `true` | Automatically closes the **internal complaint review** (`Resolved`) when the consumer accepts an eligible proposed resolution. |
| `max_auto_evidence_requests` | `2` | Cap on automatic missing-evidence cycles before escalating to `Escalated` for human review. |
| `max_auto_reinvestigations` | `2` | Cap on automatic reinvestigations per complaint to prevent infinite loops. |
| `escalation_risk_threshold` | `70` | Deterministic risk score threshold (`High`/`Critical`) triggering mandatory human review. |
| `escalate_on_symptoms` | `true` | Immediately escalates complaints reporting serious symptoms (e.g., vomiting, diarrhea, hospitalization) without ignoring negations. |
| `escalate_on_contradictions` | `true` | Escalates cases with `High` severity or `>= 2` deterministic label/invoice contradictions. |
| `escalate_on_uncertain_translation_if_decisive` | `true` | Escalates when non-English translation uncertainty affects safety/symptom facts; permits safe routine routing using verified structured metadata otherwise. |
| `escalate_on_rejected_resolution` | `true` | Routes consumer-rejected proposals directly to `Human Review` (`human_intervention_required = 1`). |
| `escalate_on_failed_jobs` | `2` | Escalates complaints to an administrator after repeated background worker failures. |

## 2. Boundary Between Autonomous Actions and Mandatory Human Authority

### Autonomous (No Admin Login Required for Eligible Routine Cases)
- Validated consumer account activation (`ConsumerRegistered`).
- Complaint intake categorization (`infer_food_category`) and background investigation queuing (`InvestigationQueued`).
- Evidence sufficiency scoring, duplicate filtering, deterministic expiry math, and risk calibration.
- Requesting missing packaging labels or purchase bills (`Needs More Evidence`) within retry caps.
- Re-investigating newly uploaded non-duplicate evidence while preserving job history.
- Proposing advisory routine resolutions grounded in validated packaging OCR and invoice totals (`ResolutionProposed`).
- Closing the **internal complaint review** (`ComplaintReviewClosed`) once accepted by the consumer when no human intervention hold applies.

### Mandatory Human Administrator Review / Authorization
- Serious health symptoms, chemical/physical contamination, tampering, or `score >= 70`.
- Suspected prompt injection or file SHA-256 integrity mismatch.
- Significant metadata contradictions or safety-critical translation ambiguity.
- Disputed/rejected proposed resolutions (`ResolutionRejected`) or exhausted evidence/reinvestigation caps.
- Any real-world financial payout, seller compliance enforcement, regulatory notice, or legal action — FoodGuard AI **never executes payments or guarantees seller compliance**.
