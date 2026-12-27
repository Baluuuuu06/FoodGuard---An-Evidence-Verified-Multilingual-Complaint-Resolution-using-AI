# FoodGuard AI — Known Limitations (v3.0.0)

1. **No Automated Visual Spoilage Detection (4 GB VRAM Hardware Constraint):**
   - `OLLAMA_VISION_MODEL` is unconfigured (`""`) on the target 4 GB VRAM hardware (`RTX 3050`), so automated photo processing runs `RapidOCR` printed-text extraction only.
   - Photos without printed text return `No Readable Text`, causing Stage 11 (`Autonomous Decision and Human Escalation Gateway`) to route the case to **`Needs More Evidence`** or **`Human Review`** rather than claiming visual mold/spoilage detection.

2. **Lightweight 1.5B Local Model (`qwen2.5:1.5b`) Multilingual Translation Precision:**
   - `qwen2.5:1.5b` can misread Telugu/Hindi negation, manufacturing vs. expiry labels, per-packet vs. per-litre units, or invent returns/health events.
   - Expanded glossary anchors and semantic checks detect these errors and mark them `uncertain`. Routine missing-evidence or non-contradictory steps rely on verified structured metadata (`product`, `brand`, `dates`, `symptoms`), while safety-critical uncertainties escalate to bilingual human review.

3. **OCR / SHA-256 Verification Scope:**
   - SHA-256 confirms post-upload file integrity, and `RapidOCR` / `PyPDF` extract printed text. Neither technology proves forensic document authenticity or detects edited bills prior to upload.

4. **Internal Review Closure vs. Real-World Financial / Regulatory Execution:**
   - Even when eligible routine cases are closed automatically (`Resolved`, `INTERNAL_REVIEW_CLOSED`) after consumer acceptance, FoodGuard AI executes **documentation review closure only** — it never triggers an automated financial refund, bank transfer, seller compliance action, or external legal filing.

5. **Historical Production Records:**
   - Pre-upgrade cases (`FG-2026-0001` through `FG-2026-0006`) remain preserved intact in `foodguard.db` without destructive edits.
