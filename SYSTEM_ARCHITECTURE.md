# FoodGuard AI — System Architecture (`SYSTEM_ARCHITECTURE.md`)

**Project Title:** Evidence-Verified Multilingual Complaint Resolution Using AI  
**Version:** 2.0.0  

---

## 1. Architectural Overview

FoodGuard AI uses a modular client-server architecture designed to run reliably on consumer Windows laptops (8 GB RAM, 4 GB VRAM) without requiring paid cloud APIs:

1. **Presentation Layer (`frontend/`)**: React 18 + Vite + Tailwind CSS + Framer Motion + Lucide React + Recharts. Provides the public landing page, role-gated 15-module Consumer Portal, 15-module Administrator Portal, dark/light theming, and EN/TE/HI localization.
2. **Application & REST API Layer (`backend/routes/`, `backend/middleware/`)**: Flask 3 blueprints enforcing session cookies (`HttpOnly`, `SameSite=Lax`), CSRF header validation (`X-CSRF-Token`), login rate limiting, RBAC, and magic-byte upload verification.
3. **Domain & AI Services (`backend/services/`, `backend/agents/`)**:
   - **Evidence Verification Engine**: SHA-256 hashing, perceptual dHash computation, PyPDF + scanned-PDF OCR fallback, RapidOCR, Faster-Whisper (`tiny`, `int8`, CPU).
   - **Deterministic Parsers & Risk Scorer**: Date flexibility (`DD/MM/YYYY`, ISO), invoice extraction + mismatch highlighting, transparent rule-based risk scoring.
   - **Multilingual Pipeline**: Script & lexical language detection (`en`, `te`, `hi`, code-switched) + Qwen2.5 translation preserving original text.
   - **11-Stage Agentic Orchestrator**: Selective LLM synthesis + Critic + Human Review Gateway.
   - **Persistent Background Worker**: SQLite-backed job queue with stage tracking, cancellation, retry, and startup crash recovery.
4. **Data & Storage Layer (`backend/models/`, `foodguard.db`, `uploads/`)**: SQLite in WAL mode with `PRAGMA foreign_keys = ON`, versioned schema migrations, and SHA-256 extraction caching.

---

## 2. System Architecture Diagram

```mermaid
flowchart TB
    User["Consumer / Administrator Browser (React + Vite + Tailwind)"] -->|HTTPS/HTTP + CSRF| Flask["Flask REST API & Auth Middleware"]
    Flask --> Auth["RBAC, Rate Limiter & Magic-Byte Validator"]
    Flask --> Routes["Blueprints: Auth, Consumer, Admin, Evidence, Assistant, System"]
    Routes --> Repo["Repository Layer (SQLite WAL + FK)"]
    Routes --> Queue["Persistent Investigation Job Queue"]
    Queue --> Worker["Background Investigation Worker Thread"]
    Worker --> Orch["11-Stage Agentic Orchestrator"]
    Orch --> Ext["Evidence Extraction (PyPDF, RapidOCR, Faster-Whisper)"]
    Orch --> Det["Deterministic Parsers (Expiry, Invoice, Risk, Duplicates, RAG)"]
    Orch --> Ollama["Local Ollama Service (qwen2.5:1.5b)"]
    Repo --> DB[("foodguard.db (SQLite)")]
    Ext --> Files[("uploads/ (SHA-256 Verified Files)")]
```

---

## 3. Data Flow Diagram (Complaint to Resolution)

```mermaid
sequenceDiagram
    participant C as Consumer
    participant API as Flask API
    participant DB as SQLite DB
    participant W as Background Worker
    participant AI as Ollama (Qwen2.5 1.5B)
    participant A as Administrator

    C->>API: Submit Complaint (EN/TE/HI) + Evidence Files
    API->>API: Validate Magic Bytes + Compute SHA-256 & dHash
    API->>DB: Store Case + Evidence + Notification
    A->>API: Queue Investigation Job
    API->>DB: Insert Queued Job (Idempotent)
    W->>DB: Claim Job & Run Stages 1-11
    W->>AI: Selective Translation / Recommendation (if online)
    W->>DB: Save Agent Logs, Risk Score, Move to Human Review
    A->>API: Review Findings & Record Human Decision
    API->>DB: Save Resolution + Status History + Notification
    C->>API: Download Verified PDF Report & Submit Feedback
```

---

## 4. Cloud Deployment Limitation (Local Ollama)

Because Ollama runs locally at `http://127.0.0.1:11434`, a browser loading a cloud-hosted frontend cannot directly call the user's `localhost:11434` service due to browser mixed-content/CORS rules and server isolation. When deploying the backend to a cloud host, Ollama must run on the backend host (or a private GPU node accessible to the Flask backend via `OLLAMA_HOST`). When `OLLAMA_HOST` is unreachable, FoodGuard automatically degrades gracefully so all core complaint, evidence, expiry, invoice, risk, and reporting workflows remain operational.
