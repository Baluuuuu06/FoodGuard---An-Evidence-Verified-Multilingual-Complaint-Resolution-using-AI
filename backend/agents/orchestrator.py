"""11-stage evidence-grounded agentic investigation workflow with live LLM validation and fallbacks."""
import json
import re
import time
from typing import Any, Callable, Dict, List, Optional

from backend.config import Config
from backend.middleware.security import wrap_untrusted_data
from backend.models.database import get_connection, transaction, utc_now_iso
from backend.models.repositories import CaseRepository, EvidenceRepository, PolicyRepository
from backend.services.decision_engine import evaluate_autonomous_policy, evaluate_evidence_sufficiency
from backend.services.workflow_orchestrator import WorkflowOrchestrator
from backend.services.duplicate_service import analyze_duplicates, deduplicate_evidences
from backend.services.extraction_service import extract_evidence_record
from backend.services.knowledge_service import retrieve_relevant_chunks
from backend.services.language_service import detect_language, translate_to_english
from backend.services.llm_service import generate_structured_json, get_ollama_health
from backend.services.parser_service import codes_match_with_ocr_tolerance, evaluate_expiry_status
from backend.services.risk_service import compute_deterministic_risk


def _record_agent_log(
    case_id: int,
    job_id: Optional[int],
    agent_name: str,
    status: str,
    findings: str,
    evidence_refs: List[str],
    uncertainty: str,
    missing_info: List[str],
    recommended_action: str,
    duration_ms: int,
    model_used: str = "deterministic",
    execution_mode: str = "deterministic",
    error_message: str = "",
    retry_count: int = 0,
) -> Dict[str, Any]:
    payload = {
        "agent_name": agent_name,
        "execution_status": status,
        "execution_mode": execution_mode,
        "model_used": model_used,
        "findings": findings,
        "evidence_references": evidence_refs,
        "uncertainty": uncertainty,
        "missing_information": missing_info,
        "recommended_action": recommended_action,
        "duration_ms": duration_ms,
    }
    now = utc_now_iso()
    with transaction() as conn:
        conn.execute(
            """
            INSERT INTO logs (
                case_id, job_id, agent, result, created, status, started_at, completed_at,
                duration_ms, model_used, error_message, retry_count, structured_output_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                case_id,
                job_id,
                agent_name,
                findings,
                now,
                status,
                now,
                now,
                duration_ms,
                model_used,
                error_message,
                retry_count,
                json.dumps(payload, ensure_ascii=False),
            ),
        )
    return payload


def run_case_investigation(
    case_id: int,
    job_id: Optional[int] = None,
    progress_cb: Optional[Callable[[str, int], None]] = None,
    is_cancelled_cb: Optional[Callable[[], bool]] = None,
) -> Dict[str, Any]:
    """Execute the 11 logical FoodGuard investigation agents for a complaint."""
    case = CaseRepository.get_by_id(case_id)
    if not case:
        raise ValueError(f"Case #{case_id} not found.")

    def step(stage: str, pct: int):
        if is_cancelled_cb and is_cancelled_cb():
            raise InterruptedError("Investigation cancelled by administrator.")
        if progress_cb:
            progress_cb(stage, pct)

    trace_outputs: List[Dict[str, Any]] = []
    all_evidences = EvidenceRepository.list_for_case(case_id)
    dedup_bundle = deduplicate_evidences(all_evidences)
    evidences = dedup_bundle["unique_items"]
    within_case_dups = dedup_bundle["within_case_duplicates"]
    ollama_health = get_ollama_health(force_refresh=True)
    llm_ready = bool(ollama_health.get("ready"))

    # 1. Intake Agent (Deterministic)
    step("Intake Agent", 8)
    t0 = time.perf_counter()
    missing_intake = []
    for req_field in ("product", "description"):
        if not (case.get(req_field) or "").strip():
            missing_intake.append(f"Missing {req_field}")
    for opt_field in ("batch_number", "purchase_date", "expiry_date", "seller_name", "symptoms"):
        if not (case.get(opt_field) or "").strip():
            missing_intake.append(f"Optional metadata not provided: {opt_field}")
    intake_findings = (
        f"Normalized complaint #{case_id} ({case.get('tracking_id')}) for '{case.get('product')}'. "
        f"Category: {case.get('category') or 'Other'}. Attachments: {len(all_evidences)} ({len(evidences)} unique file(s))."
    )
    trace_outputs.append(_record_agent_log(
        case_id, job_id, "Intake Agent", "Completed", intake_findings,
        [f"case:{case_id}"], "", missing_intake,
        "Proceed to language detection and evidence extraction.",
        int((time.perf_counter() - t0) * 1000),
        model_used="deterministic", execution_mode="deterministic",
    ))

    # 2. Language Agent (Script detection + selective live Qwen translation)
    step("Language Agent", 18)
    t0 = time.perf_counter()
    lang_info = detect_language(case.get("description", ""), preferred_hint=case.get("language", "auto"))
    detected_lang = lang_info["language"]
    if case.get("translation_status") == "human_reviewed" and (case.get("human_translated_description") or "").strip():
        trans_res = {
            "original_text": case.get("description", ""),
            "translated_text": case.get("human_translated_description", ""),
            "translation_status": "human_reviewed",
            "uncertainty": "",
        }
    else:
        trans_res = translate_to_english(case.get("description", ""), detected_lang, case_context=case)
        with transaction() as conn:
            conn.execute(
                """
                UPDATE cases
                SET detected_language = ?, translated_description = ?, translation_status = ?, updated_at = ?
                WHERE id = ?
                """,
                (detected_lang, trans_res["translated_text"], trans_res["translation_status"], utc_now_iso(), case_id),
            )
        case["translated_description"] = trans_res["translated_text"]
    case["detected_language"] = detected_lang

    lang_mode = "deterministic"
    lang_model = "deterministic"
    if detected_lang != "en":
        if trans_res["translation_status"] == "human_reviewed":
            lang_mode = "human_reviewed"
            lang_model = f"human:{case.get('translation_reviewed_by') or 'admin'}"
        elif trans_res["translation_status"] in {"completed", "uncertain"}:
            lang_mode = "live_llm"
            lang_model = Config.OLLAMA_MODEL
        elif trans_res["translation_status"] == "pending_ai_unavailable":
            lang_mode = "fallback_offline"
        else:
            lang_mode = "fallback_error"

    lang_findings = (
        f"Detected language: {lang_info['language_name']} ({detected_lang}). "
        f"Code-switched: {lang_info['code_switched']}. Translation status: {trans_res['translation_status']}."
    )
    if trans_res["translated_text"] and detected_lang != "en":
        lang_findings += f" English working translation: {trans_res['translated_text'][:350]}"
    trace_outputs.append(_record_agent_log(
        case_id, job_id, "Language Agent", "Completed", lang_findings,
        [f"case:{case_id}"], trans_res.get("uncertainty", ""), [],
        "Preserve original complaint text alongside English working translation.",
        int((time.perf_counter() - t0) * 1000),
        model_used=lang_model, execution_mode=lang_mode,
    ))

    # 3. Evidence Extraction Agent (PyPDF, RapidOCR, Faster-Whisper)
    step("Evidence Extraction Agent", 32)
    t0 = time.perf_counter()
    extracted_summaries: List[str] = []
    ev_refs: List[str] = []
    ev_missing: List[str] = []
    extracted_expiry_candidates: List[Dict[str, Any]] = []
    invoice_analyses: List[Dict[str, Any]] = []

    ocr_uncertainty_notes: List[str] = []
    wrong_doc_files: List[str] = []
    for ev in evidences:
        ev_refs.append(f"evidence:{ev['id']}:{ev['name']}")
        res = extract_evidence_record(ev, case_context=case)
        ev["extraction_status"] = res["status"]
        ev["extracted_text"] = res["text"]
        ev["integrity_ok"] = res.get("integrity_ok", True)
        meta = res["metadata"]
        ev["extracted_metadata_json"] = json.dumps(meta, ensure_ascii=False)
        doc_cls = meta.get("document_classification") or {}
        if doc_cls.get("doc_type") == "investigation_report":
            wrong_doc_files.append(ev["name"])
            extracted_summaries.append(
                f"[{ev['name']}] (WRONG DOCUMENT TYPE: Previous FoodGuard investigation report — excluded from purchase/expiry proof)"
            )
            ev_missing.append(f"'{ev['name']}' is a FoodGuard investigation report, not a purchase invoice or packaging label.")
            continue
        try:
            corrected = json.loads(ev.get("human_corrected_fields_json") or "{}")
        except Exception:
            corrected = {}
        extracted_summaries.append(
            f"[{ev['name']}] ({ev['evidence_type']}, status={res['status']}, integrity_ok={res['integrity_ok']}): "
            f"{(res['text'] or 'No readable text')[:400]}"
        )
        if meta.get("expiry_fields"):
            ef = dict(meta["expiry_fields"])
            if corrected.get("batch_number"):
                ef["batch_number"] = corrected["batch_number"]
            if corrected.get("expiry_date"):
                ef["expiry_date"] = {"raw": corrected["expiry_date"], "iso": corrected["expiry_date"], "ambiguous": False}
            extracted_expiry_candidates.append({"source": ev["name"], **ef})
        if meta.get("invoice_analysis"):
            ia = dict(meta["invoice_analysis"])
            if corrected:
                ia_fields = dict(ia.get("fields") or {})
                for k in ("product_name", "batch_number", "purchase_date", "seller_name", "invoice_number"):
                    if corrected.get(k):
                        ia_fields[k] = corrected[k]
                ia["fields"] = ia_fields
            for uf in ia.get("uncertain_fields") or []:
                ocr_uncertainty_notes.append(f"{ev['name']}: {uf}")
            invoice_analyses.append({"source": ev["name"], **ia})

    if not evidences:
        ev_missing.append("No evidence files uploaded for extraction.")
    ev_findings = "\n".join(extracted_summaries) if extracted_summaries else "No evidence files attached."
    trace_outputs.append(_record_agent_log(
        case_id, job_id, "Evidence Extraction Agent", "Completed", ev_findings,
        ev_refs, "" if evidences else "No uploaded files to verify.", ev_missing,
        "Verify extracted dates and invoice fields.",
        int((time.perf_counter() - t0) * 1000),
        model_used="rapidocr/pypdf/faster-whisper", execution_mode="deterministic",
    ))

    # 4. Expiry Verification Agent (Deterministic — separates OCR/PDF verified vs consumer-reported dates)
    step("Expiry Verification Agent", 44)
    t0 = time.perf_counter()
    extracted_exp_str = ""
    exp_source = "complaint_form (consumer-reported, unverified)" if (case.get("expiry_date") or "").strip() else "none"
    for cand in extracted_expiry_candidates:
        exp_obj = cand.get("expiry_date") or cand.get("use_by_date") or cand.get("best_before_date")
        if exp_obj and exp_obj.get("raw"):
            extracted_exp_str = exp_obj.get("iso") or exp_obj.get("raw")
            exp_source = cand.get("source", "evidence_ocr")
            break
    purchase_ref = case.get("purchase_date") or ""
    for inv in invoice_analyses:
        inv_pdate = (inv.get("fields") or {}).get("purchase_date")
        if not purchase_ref and inv_pdate:
            purchase_ref = inv_pdate

    expiry_eval = evaluate_expiry_status(
        extracted_exp_str,
        user_confirmed_str=case.get("expiry_date") or None,
        purchase_str=purchase_ref or None,
    )
    days_exp_before = expiry_eval.get("days_expired_before_purchase")
    verified_label = "Verified from uploaded evidence" if expiry_eval.get("expiry_verified") else "Consumer-reported only (unverified by label/invoice OCR)"
    exp_findings = (
        f"Status: {expiry_eval['status']}. Verification: {verified_label}. Source: {exp_source}. "
        f"Evaluated date: {expiry_eval.get('evaluated_date') or 'Unknown'}. "
        f"Days difference from today: {expiry_eval.get('days_difference')}. "
        f"Expired before purchase: {expiry_eval.get('expired_before_purchase')}"
        + (f" ({days_exp_before} day(s) before purchase)." if days_exp_before is not None else ".")
    )
    exp_missing = []
    if not expiry_eval.get("evaluated_date"):
        exp_missing.append("Verified expiry date could not be extracted.")
    elif not expiry_eval.get("expiry_verified"):
        exp_missing.append("Printed expiry date on packaging/label has not yet been confirmed by OCR or human review.")
    trace_outputs.append(_record_agent_log(
        case_id, job_id, "Expiry Verification Agent", "Completed", exp_findings,
        ev_refs or [f"case:{case_id}"],
        expiry_eval["parse_note"] if expiry_eval.get("ambiguous") else ("" if expiry_eval.get("expiry_verified") else "Consumer-entered expiry date is not yet confirmed by label OCR."),
        exp_missing,
        expiry_eval["safety_disclaimer"],
        int((time.perf_counter() - t0) * 1000),
        model_used="deterministic", execution_mode="deterministic",
    ))

    # 5. Consistency Agent (Deterministic checks + selective live LLM cross-check)
    step("Consistency Agent", 56)
    t0 = time.perf_counter()
    all_mismatches: List[Dict[str, Any]] = []
    for inv in invoice_analyses:
        for mm in inv.get("mismatches", []):
            all_mismatches.append({"source": inv["source"], **mm})
    for cand in extracted_expiry_candidates:
        c_batch = (case.get("batch_number") or "").strip()
        e_batch = (cand.get("batch_number") or "").strip()
        e_batch_raw = (cand.get("batch_number_raw") or e_batch).strip()
        if c_batch and e_batch:
            matched, used_norm = codes_match_with_ocr_tolerance(c_batch, e_batch)
            if not matched:
                all_mismatches.append({
                    "source": cand.get("source"),
                    "field": "batch_number",
                    "complaint_value": c_batch,
                    "invoice_value": e_batch_raw,
                    "severity": "Medium",
                    "detail": "Label batch number differs from complaint batch number.",
                })
            elif used_norm or (e_batch_raw and e_batch_raw != e_batch):
                ocr_uncertainty_notes.append(
                    f"{cand.get('source')}: label batch '{e_batch_raw}' matches '{c_batch}' after OCR character normalization."
                )

    cons_mode = "deterministic"
    cons_model = "deterministic"
    cons_retries = 0
    cons_err = ""
    if all_mismatches:
        cons_findings = f"Found {len(all_mismatches)} deterministic inconsistency(ies): " + "; ".join(
            f"{m['field']} ({m['complaint_value']} vs {m['invoice_value']})" for m in all_mismatches
        )
    else:
        cons_findings = "No explicit field contradictions detected between complaint metadata and extracted evidence."

    if detected_lang != "en" and trans_res["translation_status"] not in {"completed", "human_reviewed"}:
        cons_findings += (
            f" Note: Working English translation status is '{trans_res['translation_status']}'; "
            "structured product/brand/date metadata is prioritized over machine translation."
        )
    if ocr_uncertainty_notes:
        cons_findings += " Extraction notes: " + "; ".join(ocr_uncertainty_notes)

    if case.get("translation_status") == "human_reviewed" and (case.get("human_translated_description") or "").strip():
        working_en = case["human_translated_description"]
    elif trans_res["translation_status"] == "completed" and (case.get("translated_description") or "").strip():
        working_en = case["translated_description"]
    elif detected_lang == "en":
        working_en = case.get("description") or ""
    else:
        working_en = (
            f"Structured complaint summary (uncertain machine translation omitted): "
            f"Product={case.get('product')}, Brand={case.get('brand')}, Seller={case.get('seller_name')}, "
            f"Purchase={case.get('purchase_date')}, Mfg={case.get('mfg_date')}, Expiry={case.get('expiry_date')}, "
            f"Symptoms={case.get('symptoms') or 'None reported'}."
        )
    if llm_ready and evidences:
        cons_prompt = (
            "Compare the structured complaint metadata against the extracted evidence snippets below. "
            "Anchor on complaint_product, complaint_brand, and extracted evidence text—never repeat translation errors or invent facts. "
            "Report ONLY observable consistencies or contradictions grounded in the supplied text. "
            "Return JSON with string keys: consistency_summary (plain text string), flagged_contradictions (list), uncertainty (string).\n"
            + wrap_untrusted_data(
                "consistency_input",
                json.dumps({
                    "complaint_product": case.get("product"),
                    "complaint_brand": case.get("brand"),
                    "seller_name": case.get("seller_name"),
                    "purchase_date": case.get("purchase_date"),
                    "consumer_expiry_date": case.get("expiry_date"),
                    "translation_status": trans_res["translation_status"],
                    "complaint_text": working_en,
                    "deterministic_mismatches": all_mismatches,
                    "evidence_snippets": extracted_summaries[:4],
                }, ensure_ascii=False),
                max_len=4500,
            )
        )
        c_parsed, cons_retries, cons_err = generate_structured_json(
            cons_prompt, required_keys=["consistency_summary", "flagged_contradictions", "uncertainty"], max_retries=2
        )
        if c_parsed:
            cons_mode = "live_llm"
            cons_model = Config.OLLAMA_MODEL
            raw_sum = c_parsed["consistency_summary"]
            if isinstance(raw_sum, dict):
                parts = [f"{k}: {', '.join(map(str, v)) if isinstance(v, list) else v}" for k, v in raw_sum.items() if v]
                summary_text = "; ".join(parts) or "Cross-check completed."
            elif isinstance(raw_sum, list):
                summary_text = "; ".join(map(str, raw_sum))
            else:
                summary_text = str(raw_sum)
            cons_findings = f"{cons_findings}\nLLM Cross-Check ({Config.OLLAMA_MODEL}): {summary_text}"
        else:
            cons_mode = "fallback_error"

    trace_outputs.append(_record_agent_log(
        case_id, job_id, "Consistency Agent", "Completed", cons_findings,
        ev_refs or [f"case:{case_id}"],
        "" if evidences else "Limited comparison without uploaded evidence.",
        [] if evidences else ["Upload invoice and label photo for full cross-verification."],
        "Review flagged mismatches before approving resolution." if all_mismatches else "Evidence aligns with complaint metadata.",
        int((time.perf_counter() - t0) * 1000),
        model_used=cons_model, execution_mode=cons_mode, error_message=cons_err, retry_count=cons_retries,
    ))

    # 6. Duplicate Detection Agent
    step("Duplicate Detection Agent", 66)
    t0 = time.perf_counter()
    dup_report = analyze_duplicates(target_case_id=case_id)
    dup_hits = dup_report["total_signals"]
    dup_findings = (
        f"Unique files: {len(evidences)} of {len(all_evidences)} attachment(s) "
        f"(within-case duplicates excluded from repeated scoring: {len(within_case_dups)}). "
        f"Cross-case SHA-256 matches: {len(dup_report['exact_matches'])}, "
        f"Perceptual image matches: {len(dup_report['perceptual_matches'])}, "
        f"Text similarity matches: {len(dup_report['text_matches'])}, "
        f"Repeated invoice refs: {len(dup_report['invoice_matches'])}. "
        "Note: Duplicate signals are advisory only and never automatic proof of fraud."
    )
    trace_outputs.append(_record_agent_log(
        case_id, job_id, "Duplicate Detection Agent", "Completed", dup_findings,
        ev_refs, "", [],
        "Inspect overlapping cases manually if duplicate signals > 0." if dup_hits else "No duplicate signals detected.",
        int((time.perf_counter() - t0) * 1000),
        model_used="deterministic", execution_mode="deterministic",
    ))

    # 7. Risk Assessment Agent (Calibrated deterministic scoring)
    step("Risk Assessment Agent", 76)
    t0 = time.perf_counter()
    risk_result = compute_deterministic_risk(
        case, evidences, expiry_eval=expiry_eval, mismatches=all_mismatches, duplicate_hits=dup_hits
    )
    with transaction() as conn:
        conn.execute(
            """
            INSERT INTO risk_assessments (
                case_id, risk_level, score, factors_json, missing_info_json,
                requires_urgent_review, ai_explanation, assessed_by, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'deterministic+agent', ?)
            """,
            (
                case_id,
                risk_result["risk_level"],
                risk_result["score"],
                json.dumps(risk_result["factors"], ensure_ascii=False),
                json.dumps(risk_result["missing_info"], ensure_ascii=False),
                1 if risk_result["requires_urgent_review"] else 0,
                risk_result["disclaimer"],
                utc_now_iso(),
            ),
        )
        conn.execute(
            "UPDATE cases SET risk = ?, risk_score = ?, updated_at = ? WHERE id = ?",
            (risk_result["risk_level"], risk_result["score"], utc_now_iso(), case_id),
        )
    risk_findings = (
        f"Deterministic Risk Level: {risk_result['risk_level']} (Score: {risk_result['score']}/100). "
        f"Urgent human review: {risk_result['requires_urgent_review']}. "
        f"Factors: {', '.join(f['factor'] for f in risk_result['factors']) or 'None triggered'}."
    )
    trace_outputs.append(_record_agent_log(
        case_id, job_id, "Risk Assessment Agent", "Completed", risk_findings,
        ev_refs or [f"case:{case_id}"], risk_result["disclaimer"], risk_result["missing_info"],
        "Prioritize urgent human triage." if risk_result["requires_urgent_review"] else "Standard review queue.",
        int((time.perf_counter() - t0) * 1000),
        model_used="deterministic", execution_mode="deterministic",
    ))

    # 8. Knowledge Retrieval Agent
    step("Knowledge Retrieval Agent", 84)
    t0 = time.perf_counter()
    rag_query = f"{case.get('product', '')} {case.get('category', '')} {case.get('translated_description') or case.get('description', '')}"
    kb_chunks = retrieve_relevant_chunks(rag_query, top_k=3)
    kb_findings = (
        "Retrieved guidance: " + "; ".join(f"[{c['title']} ({c['source']})]" for c in kb_chunks)
        if kb_chunks else "No active knowledge base chunks matched."
    )
    trace_outputs.append(_record_agent_log(
        case_id, job_id, "Knowledge Retrieval Agent", "Completed", kb_findings,
        [f"kb:{c['doc_id']}" for c in kb_chunks], "", [],
        "Apply cited prototype/regulatory guidance in reviewer decision.",
        int((time.perf_counter() - t0) * 1000),
        model_used="bm25-retrieval", execution_mode="deterministic",
    ))

    # 9. Resolution Recommendation Agent (Live Qwen2.5 or explicit fallback)
    step("Resolution Recommendation Agent", 91)
    t0 = time.perf_counter()
    model_used = "deterministic-fallback"
    rec_mode = "fallback_offline"
    retries_used = 0
    err_msg = ""

    has_vision_model = bool(Config.OLLAMA_VISION_MODEL)
    human_verified_visual = any(ev.get("verification_status") == "Verified" for ev in evidences)
    readable_evidence_count = sum(1 for ev in evidences if ev.get("extraction_status") == "Extracted")

    if not evidences:
        fallback_rec = "Request Additional Evidence: ask consumer to upload label photo and purchase invoice before resolution."
    elif readable_evidence_count == 0 and not human_verified_visual:
        fallback_rec = (
            "Request Additional Evidence / Human Visual Review: uploaded evidence has no readable OCR/invoice text and "
            "no automated vision model inspected the photo; verify product label, expiry date, and invoice before refund or replacement."
        )
    elif (expiry_eval.get("expired_before_purchase") or expiry_eval.get("expired_at_evaluation")) and expiry_eval.get("expiry_verified"):
        fallback_rec = "Recommend Human Refund / Replacement Review: extracted evidence indicates expired product relative to purchase/current date."
    elif expiry_eval.get("expired_before_purchase") or expiry_eval.get("expired_at_evaluation"):
        fallback_rec = "Human Review & Label Verification: consumer reported an expired product, pending OCR/invoice or human confirmation."
    elif risk_result["requires_urgent_review"]:
        fallback_rec = "Recommend Escalation & Urgent Human Review: severe symptoms or acute physical hazard reported."
    else:
        fallback_rec = "Route to Human Review: evaluate uploaded evidence and consumer claim for appropriate resolution."

    rec_findings = fallback_rec
    rec_uncertainty = "Advisory recommendation only; requires authorized human approval."

    if llm_ready:
        context_payload = {
            "tracking_id": case.get("tracking_id"),
            "product": case.get("product"),
            "brand": case.get("brand"),
            "seller_name": case.get("seller_name"),
            "purchase_date": case.get("purchase_date"),
            "mfg_date": case.get("mfg_date"),
            "expiry_date": case.get("expiry_date"),
            "description_en": working_en,
            "translation_status": trans_res["translation_status"],
            "symptoms": case.get("symptoms") or "None reported",
            "expiry_status": expiry_eval.get("status"),
            "expiry_verified_by_ocr": bool(expiry_eval.get("expiry_verified")),
            "expiry_source": exp_source,
            "wrong_document_uploads": wrong_doc_files,
            "has_vision_model": has_vision_model,
            "human_verified_visual": human_verified_visual,
            "risk_level": risk_result["risk_level"],
            "risk_score": risk_result["score"],
            "mismatches": all_mismatches,
            "duplicate_signals": dup_hits,
            "evidence_refs": ev_refs,
            "evidence_snippets": extracted_summaries[:4],
            "guidance": [{"title": c["title"], "source": c["source"], "text": c["content"][:250]} for c in kb_chunks],
        }
        prompt = (
            "Based ONLY on the verified structured findings below, propose a concise resolution recommendation "
            "for the human reviewer (request more evidence, refund review, replacement review, or escalation). "
            "STRICT RULES:\n"
            "1. Cite ONLY evidence filenames or KB titles actually present below.\n"
            "2. If has_vision_model is false and human_verified_visual is false, NEVER claim the image shows mold, spoilage, or damage.\n"
            "3. If expiry_verified_by_ocr is false, clearly state the expiry date is consumer-reported and NOT yet confirmed by OCR/invoice.\n"
            "4. Manufacturing date before purchase date is NORMAL. Only expiry date before purchase date is an expiry complaint finding.\n"
            "5. NEVER invent product returns or claim 'consumer will refund'. NEVER declare a legal/regulatory violation or diagnose illness.\n"
            "Return JSON with keys: recommendation, rationale, cited_evidence, uncertainty.\n"
            + wrap_untrusted_data("case_summary", json.dumps(context_payload, ensure_ascii=False), max_len=5500)
        )
        parsed, retries_used, err_msg = generate_structured_json(
            prompt, required_keys=["recommendation", "rationale", "uncertainty"], max_retries=2
        )
        if parsed:
            candidate_text = f"{parsed['recommendation']} — {parsed['rationale']}"
            low_cand = candidate_text.lower()
            unsupported_visual = (not has_vision_model and not human_verified_visual) and bool(
                re.search(r"\b(image|photo|picture|visual).{0,35}(shows?|confirms?|reveals?|displays?).{0,25}(mold|fungus|spoilage|contamination)", low_cand)
            )
            unsupported_legal = "violation of" in low_cand or "violates" in low_cand or "illegal" in low_cand
            hallucinated_draft = bool(
                re.search(r"\b(?:did not buy|returning this product|will refund|returned the product)\b", low_cand)
            ) or bool(wrong_doc_files)
            if unsupported_visual or unsupported_legal or hallucinated_draft:
                rec_mode = "live_llm_guarded"
                model_used = Config.OLLAMA_MODEL
                rec_findings = (
                    f"Request Additional Evidence: incorrect document(s) uploaded ({', '.join(wrong_doc_files)}); upload your purchase receipt."
                    if wrong_doc_files else fallback_rec
                )
                rec_uncertainty = (
                    "LLM draft contained ungrounded or contradictory claims and was replaced with evidence-grounded deterministic recommendation."
                )
            else:
                model_used = Config.OLLAMA_MODEL
                rec_mode = "live_llm"
                rec_findings = candidate_text
                rec_uncertainty = str(parsed.get("uncertainty") or rec_uncertainty)
        else:
            rec_mode = "fallback_error"

    trace_outputs.append(_record_agent_log(
        case_id, job_id, "Resolution Recommendation Agent", "Completed", rec_findings,
        ev_refs, rec_uncertainty, risk_result["missing_info"], rec_findings,
        int((time.perf_counter() - t0) * 1000),
        model_used=model_used, execution_mode=rec_mode, error_message=err_msg, retry_count=retries_used,
    ))

    # 10. Critic Agent (Deterministic + Live Qwen2.5 unsupported claim verification)
    step("Critic Agent", 96)
    t0 = time.perf_counter()
    critic_notes = []
    critic_flags: List[str] = []
    if not evidences:
        critic_notes.append("No physical or invoice evidence uploaded; conclusions rely purely on consumer text.")
        critic_flags.append("no_evidence")
    if evidences and readable_evidence_count == 0 and not human_verified_visual:
        critic_notes.append("Uploaded image/document yielded no readable OCR/PDF text and has no vision/human visual verification.")
        critic_flags.append("unreadable_evidence_no_vision")
    if expiry_eval.get("evaluated_date") and not expiry_eval.get("expiry_verified"):
        critic_notes.append("Expiry date relies on consumer input only and is unverified by packaging OCR or invoice.")
        critic_flags.append("unverified_consumer_expiry")
    if wrong_doc_files:
        critic_notes.append(
            f"Incorrect document type uploaded ({', '.join(wrong_doc_files)}): FoodGuard investigation report cannot serve as purchase proof."
        )
        critic_flags.append("wrong_document_type")
    if all_mismatches:
        critic_notes.append(f"{len(all_mismatches)} evidence mismatch(es) require human verification.")
        critic_flags.append("metadata_mismatch")
    if dup_hits:
        critic_notes.append(f"{dup_hits} duplicate signal(s) detected; verify provenance without assuming fraud.")
        critic_flags.append("duplicate_signal")
    if detected_lang != "en" and trans_res["translation_status"] not in {"completed", "human_reviewed"}:
        critic_notes.append(f"Non-English translation status is '{trans_res['translation_status']}'; bilingual human review required.")
        critic_flags.append("translation_uncertain")
    if rec_mode == "live_llm_guarded":
        critic_notes.append("Resolution draft attempted unsupported visual/legal claims and was overridden by safety guardrails.")
        critic_flags.append("guarded_llm_draft")
    if not critic_notes:
        critic_notes.append("Deterministic audit: findings trace directly to uploaded evidence and calibrated rules.")

    critic_mode = "deterministic"
    critic_model = "deterministic"
    critic_retries = 0
    critic_err = ""
    critic_findings = " ".join(critic_notes)

    if llm_ready:
        critic_prompt = (
            "Audit the proposed recommendation below against the actual evidence references, vision capability, and expiry verification status. "
            "If translation_status is not 'completed', or expiry_verified is false, or readable_evidence_count is 0, you MUST flag the case for human review and NOT return 'Pass'. "
            "Return JSON with keys: audit_verdict, unsupported_claims, missing_evidence.\n"
            + wrap_untrusted_data(
                "critic_input",
                json.dumps({
                    "actual_product": case.get("product"),
                    "actual_brand": case.get("brand"),
                    "translation_status": trans_res["translation_status"],
                    "expiry_verified": bool(expiry_eval.get("expiry_verified")),
                    "readable_evidence_count": readable_evidence_count,
                    "has_vision_model": has_vision_model,
                    "actual_evidence_refs": ev_refs,
                    "recommendation": rec_findings,
                    "risk_level": risk_result["risk_level"],
                }, ensure_ascii=False),
                max_len=3500,
            )
        )
        cr_parsed, critic_retries, critic_err = generate_structured_json(
            critic_prompt, required_keys=["audit_verdict", "unsupported_claims", "missing_evidence"], max_retries=2
        )
        if cr_parsed:
            critic_mode = "live_llm"
            critic_model = Config.OLLAMA_MODEL
            verdict = str(cr_parsed["audit_verdict"]).strip()
            if critic_flags and verdict.lower().startswith("pass"):
                verdict = f"Flagged — Human Review Required ({', '.join(critic_flags)})"
            critic_findings = f"{critic_findings}\nLLM Critic Audit ({Config.OLLAMA_MODEL}): {verdict}"
        else:
            critic_mode = "fallback_error"

    trace_outputs.append(_record_agent_log(
        case_id, job_id, "Critic Agent", "Completed", critic_findings,
        ev_refs, "LLM outputs constrained to deterministic evidence facts.", risk_result["missing_info"],
        "Proceed to Autonomous Decision and Human Escalation Gateway.",
        int((time.perf_counter() - t0) * 1000),
        model_used=critic_model, execution_mode=critic_mode, error_message=critic_err, retry_count=critic_retries,
    ))

    # 11. Autonomous Decision and Human Escalation Gateway
    step("Autonomous Decision and Human Escalation Gateway", 100)
    t0 = time.perf_counter()
    policy = PolicyRepository.get_all()
    with get_connection() as conn:
        failed_jobs_count = int(
            conn.execute(
                "SELECT COUNT(*) AS c FROM investigation_jobs WHERE case_id = ? AND status = 'Failed'", (case_id,)
            ).fetchone()["c"]
        )

    sufficiency = evaluate_evidence_sufficiency(
        case=case,
        evidences=all_evidences,
        unique_evidences=evidences,
        expiry_eval=expiry_eval,
        invoice_analyses=invoice_analyses,
        mismatches=all_mismatches,
        dup_report=dup_report,
        lang_info=lang_info,
        trans_res=trans_res,
    )
    policy_decision = evaluate_autonomous_policy(
        case=case,
        sufficiency=sufficiency,
        expiry_eval=expiry_eval,
        risk_result=risk_result,
        critic_flags=critic_flags,
        policy=policy,
        failed_jobs_count=failed_jobs_count,
    )

    gateway_msg = (
        f"Autonomous Decision & Human Escalation Gateway routed case to '{policy_decision['target_status']}' "
        f"(Route: {policy_decision['route']}). {policy_decision['reason']} "
        "Note: Refund/replacement recommendations remain advisory and internal closure never confirms seller payment."
    )
    trace_outputs.append(_record_agent_log(
        case_id, job_id, "Autonomous Decision and Human Escalation Gateway", "Completed", gateway_msg,
        [f"case:{case_id}"], "", policy_decision.get("missing_codes") or [],
        policy_decision["decision_label"],
        int((time.perf_counter() - t0) * 1000),
        model_used="deterministic-policy", execution_mode="deterministic",
    ))

    formatted_report = "\n\n".join(
        f"[{item['agent_name']}] ({item['execution_mode']} | {item['model_used']} | {item['duration_ms']}ms)\n{item['findings']}"
        for item in trace_outputs
    )
    with transaction() as conn:
        conn.execute("UPDATE cases SET report = ?, updated_at = ? WHERE id = ?", (formatted_report, utc_now_iso(), case_id))

    inv_result = {
        "case_id": case_id,
        "risk": risk_result,
        "expiry": expiry_eval,
        "duplicates": dup_report,
        "mismatches": all_mismatches,
        "sufficiency": sufficiency,
        "policy_decision": policy_decision,
        "agents": trace_outputs,
    }
    WorkflowOrchestrator.handle_investigation_completed(case_id, job_id, inv_result)
    return inv_result
