# FoodGuard AI — 11-Stage Agentic Workflow (`AI_AGENT_WORKFLOW.md`)

FoodGuard AI replaces synchronous, unvalidated LLM loops with a persistent background **11-stage evidence-grounded agent workflow** (`backend/agents/orchestrator.py`). Deterministic Python handles hashing, date math, scoring, and DB queries; `qwen2.5:1.5b` (via Ollama) is invoked selectively for translation and grounded synthesis, with automatic fallback if Ollama is offline.

---

## 1. Agent Pipeline Diagram

```mermaid
flowchart LR
    A["1. Intake Agent (Deterministic)"] --> B["2. Language Agent (Script + Qwen2.5)"]
    B --> C["3. Evidence Extraction (PyPDF / RapidOCR / Whisper)"]
    C --> D["4. Expiry Verification (Flexible Date Parser)"]
    D --> E["5. Consistency Agent (Complaint vs Evidence)"]
    E --> F["6. Duplicate Detection (SHA-256 + dHash + Text)"]
    F --> G["7. Risk Assessment (Deterministic Rules)"]
    G --> H["8. Knowledge Retrieval (BM25/TF Chunks)"]
    H --> I["9. Resolution Recommendation (Qwen2.5 / Fallback)"]
    I --> J["10. Critic Agent (Contradiction & Unsupported Claim Guard)"]
    J --> K["11. Human Review Gateway (Requires Admin Sign-Off)"]
```

---

## 2. Agent Specifications

| # | Agent | Mode | Structured Output & Safeguards |
|---|---|---|---|
| 1 | Intake Agent | Deterministic | Validates required fields, flags missing optional purchase/batch/symptom metadata. |
| 2 | Language Agent | Script/Lexical + Qwen2.5 | Detects `en`, `te`, `hi`, or code-switched text; translates to English while preserving original text intact. |
| 3 | Evidence Extraction Agent | PyPDF + RapidOCR + Faster-Whisper | Caches outputs by `(SHA-256, extractor_version)`; scanned PDFs fall back to RapidOCR; verifies disk byte integrity. |
| 4 | Expiry Verification Agent | Deterministic | Parses ISO, `DD/MM/YYYY`, `DD-MM-YYYY`, `Mon YYYY`; flags ambiguity & expired-before-purchase without assuming un-expired = safe. |
| 5 | Consistency Agent | Deterministic | Compares extracted invoice/label product, batch, purchase date, and seller against complaint fields. |
| 6 | Duplicate Detection Agent | Deterministic | Checks exact SHA-256, image dHash Hamming distance, complaint vocabulary Jaccard, and repeated invoice IDs (advisory only). |
| 7 | Risk Assessment Agent | Deterministic | Transparent 0–100 score across symptoms, hazard keywords, expiry, category, and mismatches; flags urgent cases. |
| 8 | Knowledge Retrieval Agent | Deterministic RAG | Retrieves top relevant verified FSSAI/WHO & admin KB chunks. |
| 9 | Resolution Recommendation Agent | Qwen2.5 JSON + Fallback | Bounded JSON retry (`max_retries=1`); prompt-injection wrapped in `<UNTRUSTED_...>`; falls back cleanly if Ollama is offline. |
| 10 | Critic Agent | Deterministic Audit | Flags missing evidence, contradictions, duplicate signals, and uncertain translations. |
| 11 | Human Review Gateway | Deterministic Gate | Moves case strictly to `Human Review`; never auto-closes cases or auto-approves refunds. |
