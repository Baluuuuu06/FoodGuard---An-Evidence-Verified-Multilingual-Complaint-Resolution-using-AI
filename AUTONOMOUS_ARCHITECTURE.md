# FoodGuard AI — Autonomous Agentic Architecture (v3.0.0)

## 1. Architectural Shift: v2.0.0 vs. v3.0.0

FoodGuard AI v2.0.0 relied on an administrator to manually activate new consumer accounts, manually click **Queue Investigation Job**, manually request missing evidence, and manually close every routine complaint.

FoodGuard AI v3.0.0 upgrades the platform into an **event-driven, policy-bounded autonomous complaint investigation and resolution architecture** while preserving human administrator oversight for exceptions, high-risk health events, security alerts, contradictions, and manual overrides.

### Before (v2.0.0 — Admin-Dependent)

```mermaid
flowchart LR
  C1[Consumer Registers] --> W1[Pending: Waits for Admin]
  W1 --> C2[Consumer Submits Complaint]
  C2 --> W2[Submitted: Waits for Admin Queue]
  W2 --> I1[11 Agents -> Always Human Review Gateway]
  I1 --> W3[Waits for Admin Decision / Request Evidence]
  W3 --> C3[Consumer Responds]
  C3 --> W4[Waits for Admin Closure]
```

### After (v3.0.0 — Autonomous with Exception-Based Human Safety Net)

```mermaid
flowchart TD
  R["ConsumerRegistered"] -->|"auto_activate_consumers = true"| A["Active Consumer Account"]
  S["ComplaintSubmitted"] -->|"auto_queue_investigation = true"| Q["InvestigationQueued (Worker)"]
  Q --> P["Agents 1-10: Language, OCR/PyPDF/Whisper, Expiry, Consistency, Duplicates, Risk, KB, Draft, Critic"]
  P --> G["Stage 11: Autonomous Decision & Human Escalation Gateway"]
  G -->|"Exception / High Risk / Symptoms / Contradictions / Cap Exceeded"| H["Human Review / Escalated -> Admin Intervention Queue"]
  G -->|"Missing Readable Label or Invoice"| E["Needs More Evidence -> Consumer Notified (EN/TE/HI)"]
  E -->|"Consumer Uploads New Non-Duplicate File"| U["EvidenceUploaded -> Auto-Reinvestigation (Loop Capped)"]
  U --> P
  G -->|"Sufficient Verified Evidence & Routine Risk"| PR["ResolutionProposed -> Consumer Accept / Reject / Re-investigate"]
  PR -->|"ResolutionAccepted & auto_close_on_accept = true"| CL["Resolved (Internal Complaint Review Closed) + Multilingual PDF"]
  PR -->|"ResolutionRejected"| H
  PR -->|"ReinvestigationRequested"| Q
```

## 2. Core Components

1. **Event-Driven Orchestrator (`backend/services/workflow_orchestrator.py`):**
   - Persists idempotent events in `workflow_events` (`ConsumerRegistered`, `ComplaintSubmitted`, `InvestigationQueued`, `InvestigationCompleted`, `AdditionalEvidenceRequired`, `EvidenceUploaded`, `ReinvestigationCompleted`, `ResolutionProposed`, `ResolutionAccepted`, `ResolutionRejected`, `ReinvestigationRequested`, `HumanReviewRequired`, `ComplaintReviewClosed`).
   - Prevents duplicate queued jobs and skips redundant reinvestigations when identical SHA-256 duplicates are uploaded (`allow_duplicate=false`).
   - Tracks retry counters (`auto_evidence_requests_count`, `auto_reinvestigations_count`) and escalates once configured caps are reached.

2. **Deterministic Evidence Sufficiency Evaluator & Policy Decision Engine (`backend/services/decision_engine.py`):**
   - `evaluate_evidence_sufficiency(...)` computes evidence completeness (`0–100`), OCR/invoice provenance, negative symptom/consumption accuracy, contamination/prompt-injection alerts, contradictions, and demo fixture flags.
   - `evaluate_autonomous_policy(...)` applies deterministic safety rules first, then routes routine incomplete evidence (`Needs More Evidence`) or verified routine evidence (`Resolution Proposed`) without permitting raw LLM text to authorize transitions or fabricate payments.

3. **Persistent Background Worker (`backend/services/worker_service.py`):**
   - Claims `Queued` jobs asynchronously (`FOODGUARD_WORKER_POLL_SECONDS`), recovers interrupted `Running` jobs on restart, and delegates completion/failure transitions directly to `WorkflowOrchestrator`.

4. **Database Schema (Migration v6 — Non-Destructive):**
   - `workflow_events` table, `automation_policies` table, `investigation_jobs.trigger_source`, and autonomous telemetry columns on `cases`.
   - Zero destructive changes; all pre-existing v1–v5 records and 30 modules remain intact.
