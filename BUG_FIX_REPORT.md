# FoodGuard AI — Bug Fix Report

This report documents every bug discovered during autonomous QA, `FG-2026-0004` live testing, and end-to-end browser verification, along with root causes, fixes, regression tests, and verified results.

---

### BUG-01: Invoice Table Header Extracted as Product Name & Batch Number (`Qty`)
- **Affected Module:** `backend/services/parser_service.py` (`extract_invoice_fields`), `backend/agents/orchestrator.py` (`Consistency Agent`)
- **Reproduction Steps:** Upload `demo_bread_invoice.pdf` containing column header `Product Batch Qty Amount (INR)` above row `FreshBake Fresh Wheat Bread BREAD001 1 40.00` and run investigation.
- **Root Cause:** Greedy regex matched `"Product Batch Qty Amount (INR)"` as `product_name` and `"Qty"` as `batch_number`.
- **Files Modified:** `backend/services/parser_service.py`
- **Fix Implemented:** Filtered out tabular column header lines (`_COLUMN_HEADER_STOPWORDS`), added structured row parsing for lines immediately following column headers, and preserved raw vs. normalized fields separately.
- **Regression Test:** `test_invoice_tabular_parsing_and_ocr_batch_normalization` in `backend/tests/test_phase28_accuracy_and_pdf.py`.
- **Verification Result:** `product_name = "FreshBake Fresh Wheat Bread"`, `batch_number = "BREAD001"`, `mismatches = []`.

---

### BUG-02: Stale `v2.0` Extraction Cache Reused After Parser Upgrade
- **Affected Module:** `backend/config.py`, `backend/services/extraction_service.py`, `backend/services/summary_service.py`
- **Reproduction Steps:** Reinvestigate `FG-2026-0004` (Job #6) with existing evidence `#5` cached under `EXTRACTOR_VERSION = "v2.0"`.
- **Root Cause:** `Config.EXTRACTOR_VERSION` remained `"v2.0"`, so cache lookups returned stale `extracted_metadata_json` containing `"Qty"`.
- **Files Modified:** `backend/config.py`, `backend/services/extraction_service.py`, `backend/services/summary_service.py`
- **Fix Implemented:** Bumped `EXTRACTOR_VERSION` to `"v3.0"`, re-ran deterministic expiry & invoice parsing on cache hits, and added in-memory `< v3.0` re-parsing in `summary_service.py` without mutating historical DB rows.
- **Regression Test:** `test_fg2026_0004_cache_invalidation_role_reversal_counts_and_risk_40`.
- **Verification Result:** `FG-2026-0004` summary reports `invoice.mismatch_count = 0`.

---

### BUG-03: OCR Character Confusion (`BREADo01` vs `BREAD001`) Flagged as Contradiction
- **Affected Module:** `backend/services/parser_service.py`, `backend/agents/orchestrator.py`
- **Reproduction Steps:** Compare label text `Batch/ Lot:BREADo01` against complaint/invoice `BREAD001`.
- **Root Cause:** Exact case-insensitive string equality treated OCR `o`/`0` confusion as a metadata mismatch (`+5` risk penalty).
- **Files Modified:** `backend/services/parser_service.py`, `backend/agents/orchestrator.py`
- **Fix Implemented:** Added `normalize_ocr_code` and `codes_match_with_ocr_tolerance` while preserving `batch_number_raw` separately and logging OCR normalization in `uncertainty`.
- **Regression Test:** `test_invoice_tabular_parsing_and_ocr_batch_normalization`.
- **Verification Result:** `codes_match_with_ocr_tolerance("BREAD001", "BREADo01") == (True, True)`.

---

### BUG-04: Telugu Buyer/Seller Role Reversal & Hallucinated Returns/Disposals
- **Affected Module:** `backend/services/language_service.py`, `backend/agents/orchestrator.py`
- **Reproduction Steps:** Translate `"గడువు ముగిసిన బ్రెడ్‌ను నాకు విక్రయించారు"` (`"Expired bread was sold to me"`) via `qwen2.5:1.5b`.
- **Root Cause:** Glossary mapped `"విక్రయించారు"` as `"sold"` without passive `"to me"` context, and post-validation did not catch `"I sold"` reversals.
- **Files Modified:** `backend/services/language_service.py`, `backend/routes/admin_routes.py`, `frontend/src/pages/admin/AiInvestigation.jsx`
- **Fix Implemented:** Added `"నాకు విక్రయించారు": "was sold to me"`, `"నా డబ్బును తిరిగి ఇప్పించండి": "please refund my money"`, `_detect_translation_hallucinations` buyer/seller role-reversal check, and `POST /api/admin/cases/<cid>/translation` bilingual human review override preserved across reinvestigations.
- **Regression Test:** `test_translation_hallucination_detector_flags_french_bread_and_discard`, `test_fg2026_0004_cache_invalidation_role_reversal_counts_and_risk_40`.
- **Verification Result:** Inaccurate `"I sold..."` translations are flagged as `uncertain`; human-reviewed translations are preserved.

---

### BUG-05: Within-Case Duplicate Attachments Inflated Mismatch & Evidence Counts
- **Affected Module:** `backend/services/duplicate_service.py`, `backend/routes/evidence_routes.py`, `backend/agents/orchestrator.py`, `backend/services/summary_service.py`
- **Reproduction Steps:** Upload `demo_bread_invoice.pdf` and `demo_bread_label.png` twice on the same case (`5` attachments, `3` unique SHA-256 files).
- **Root Cause:** Deduplication only checked cross-case matches; `orchestrator.py` looped over all `5` attachments and `upload_case_evidence` allowed identical SHA-256 uploads.
- **Files Modified:** `backend/services/duplicate_service.py`, `backend/routes/evidence_routes.py`, `backend/agents/orchestrator.py`, `backend/services/summary_service.py`, `frontend/src/pages/consumer/TrackComplaint.jsx`
- **Fix Implemented:** Added `deduplicate_evidences`, `409` duplicate upload prevention on identical SHA-256 within a case, and separate reporting of `total_attachments`, `unique_count`, `redundant_duplicates`, and `unique_readable_documents`.
- **Regression Test:** `test_within_case_deduplication_and_upload_prevention`, `test_fg2026_0004_cache_invalidation_role_reversal_counts_and_risk_40`.
- **Verification Result:** Verified `FG-2026-0004` counts: `5` attachments, `3` unique files, `2` redundant duplicates, `2` unique readable documents.

---

### BUG-06: Telugu & Hindi Characters Rendered as Black Squares in PDF Reports
- **Affected Module:** `backend/services/report_service.py`
- **Reproduction Steps:** Generate PDF report for a Telugu (`te`) or Hindi (`hi`) complaint using default ReportLab `Helvetica`.
- **Root Cause:** ReportLab `Helvetica` lacks Indic glyphs and ReportLab lacks OpenType Indic GSUB/GPOS shaping.
- **Files Modified:** `backend/services/report_service.py`, `backend/routes/consumer_routes.py`, `backend/routes/admin_routes.py`
- **Fix Implemented:** Built headless Edge Chromium HTML-to-PDF renderer with `Nirmala UI` / `Gautami` / `Mangal` Indic font stack, page numbers (`Page X of Y`), full latest 11-stage table without truncation, historical appendix, and ReportLab Unicode TTF fallback.
- **Regression Test:** `test_multilingual_pdf_rendering_english_telugu_hindi` + visual Edge PDF screenshots (`docs/screenshots/pdf_verify_te.png`, `docs/screenshots/pdf_verify_hi.png`).
- **Verification Result:** Telugu, Hindi, and English PDFs render cleanly with zero black squares, zero raw HTML entities, and proper shaping.

---

### BUG-07: `401` Stale In-Flight Requests on Logout & `TrackComplaint` `lang` ReferenceError
- **Affected Module:** `frontend/src/services/api.js`, `frontend/src/context/AuthContext.jsx`, `frontend/src/pages/consumer/TrackComplaint.jsx`, `frontend/src/App.jsx`
- **Reproduction Steps:** Rapidly sign out immediately after uploading evidence or switching pages in `TrackComplaint`.
- **Root Cause:** `logout()` cleared the server session before in-flight fetches aborted; `App.jsx` passed an undefined `lang` identifier to `TrackComplaint`.
- **Files Modified:** `frontend/src/services/api.js`, `frontend/src/context/AuthContext.jsx`, `frontend/src/pages/consumer/TrackComplaint.jsx`, `frontend/src/App.jsx`
- **Fix Implemented:** Added `abortActiveRequests()` in `api.js` invoked at the start of `logout()`, optimistic `setUser(null)`, and `useTheme().lang` directly inside `TrackComplaint.jsx`.
- **Verification Result:** 36-step Playwright Edge E2E completed with `errors=[]` and `http_fails=[]`.
