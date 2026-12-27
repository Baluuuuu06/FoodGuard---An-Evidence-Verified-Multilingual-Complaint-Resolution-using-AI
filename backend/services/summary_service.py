"""Persisted investigation summary builders for Consumer Transparency and Admin Final Summary."""
import json
import re
from typing import Any, Dict, List, Optional

from backend.config import Config
from backend.models.database import get_connection
from backend.models.repositories import CaseRepository, EvidenceRepository, JobRepository
from backend.services.duplicate_service import analyze_duplicates, deduplicate_evidences
from backend.services.parser_service import (
    classify_document_type,
    evaluate_expiry_status,
    extract_expiry_fields,
    extract_invoice_fields,
    is_demo_fixture_text,
)


_LANG_STRINGS = {
    "en": {
        "completed": "Completed",
        "in_progress": "In Progress",
        "not_started": "Not Started",
        "failed": "Failed / Interrupted",
        "awaiting_admin": "Awaiting Administrator Review",
        "needs_evidence": "Additional Evidence Requested",
        "resolution_proposed": "Resolution Proposed by Administrator",
        "resolved": "Resolved",
        "escalated": "Escalated for Priority Follow-Up",
        "under_review": "Under Administrator Review",
        "expiry_verified_ocr": "Confirmed from uploaded packaging/document OCR",
        "expiry_reported_only": "Consumer-reported only (not yet confirmed by packaging OCR/invoice)",
        "expiry_none": "No expiry date provided or extracted",
        "refund_note": "Recommendation only — not an automated payment or financial transaction.",
        "vision_limitation": "Automated photo analysis reads printed text only; visual spoilage or safety requires human/laboratory review.",
        "next_upload": "Upload a clear photo of the printed expiry/batch label or purchase invoice from this page.",
        "next_wait_admin": "Your investigation summary is ready. An administrator is reviewing the findings and will propose or approve a resolution.",
        "next_review_decision": "Review the administrator's proposed decision and download your PDF report if needed.",
        "next_resolved": "Your complaint has been resolved. You can download the final PDF report or share feedback.",
        "next_escalated": "Your complaint has been escalated for priority follow-up by an administrator.",
        "next_pending_ai": "Your complaint is queued for automated evidence & safety review.",
        "outcome_submitted": "We received your complaint. It is waiting to be reviewed.",
        "outcome_processing": "Your complaint and uploaded files are currently being checked.",
        "outcome_human_review": "Our initial checks are complete. An administrator is reviewing your complaint and evidence.",
        "outcome_needs_evidence": "We need clearer supporting evidence (such as a packaging label photo or purchase receipt) before making a decision.",
        "outcome_resolution_proposed": "An administrator has proposed a resolution for your complaint. Please review and respond below.",
        "outcome_rejected": "You rejected the proposed resolution. Your complaint is back under administrator review.",
        "outcome_reinvestigation": "You requested a re-investigation. Your complaint has been reopened for further review.",
        "outcome_resolved": "Your internal complaint review is closed.",
        "outcome_escalated": "Your complaint has been escalated for priority review by an administrator.",
        "internal_closure_note": "Important: Internal review closure confirms our investigation review is complete. It does not confirm that a seller issued a refund, replaced the item, or changed their practices.",
        "no_financial_tx": "No payment or bank transfer has been processed through this portal.",
    },
    "te": {
        "completed": "పూర్తయింది",
        "in_progress": "ప్రగతిలో ఉంది",
        "not_started": "ఇంకా ప్రారంభం కాలేదు",
        "failed": "విఫలమైంది / ఆగిపోయింది",
        "awaiting_admin": "అడ్మినిస్ట్రేటర్ సమీక్ష కోసం వేచి ఉంది",
        "needs_evidence": "అదనపు ఆధారాలు అవసరం",
        "resolution_proposed": "అడ్మినిస్ట్రేటర్ పరిష్కారాన్ని ప్రతిపాదించారు",
        "resolved": "పరిష్కరించబడింది",
        "escalated": "ప్రాధాన్యత సమీక్ష కోసం ఎస్కలేట్ చేయబడింది",
        "under_review": "అడ్మినిస్ట్రేటర్ సమీక్షలో ఉంది",
        "expiry_verified_ocr": "అప్‌లోడ్ చేసిన ప్యాకేజింగ్/డాక్యుమెంట్ OCR ద్వారా నిర్ధారించబడింది",
        "expiry_reported_only": "వినియోగదారు నమోదు చేసినది మాత్రమే (OCR/బిల్లు ద్వారా ఇంకా నిర్ధారించబడలేదు)",
        "expiry_none": "గడువు తేదీ నమోదు చేయబడలేదు లేదా గుర్తించబడలేదు",
        "refund_note": "సిఫార్సు మాత్రమే — ఇది స్వయంచాలక చెల్లింపు లేదా ఆర్థిక లావాదేవీ కాదు.",
        "vision_limitation": "ఫోటో విశ్లేషణ ముద్రించిన అక్షరాలను మాత్రమే చదువుతుంది; నాణ్యత/భద్రత నిర్ధారణకు మానవ/ల్యాబ్ పరిశీలన అవసరం.",
        "next_upload": "స్పష్టమైన గడువు తేదీ లేబుల్ లేదా కొనుగోలు బిల్లు ఫోటోను ఇక్కడే అప్‌లోడ్ చేయండి.",
        "next_wait_admin": "AI విచారణ పూర్తయింది. అడ్మినిస్ట్రేటర్ ఫలితాలను సమీక్షించి తుది నిర్ణయం తీసుకుంటారు.",
        "next_review_decision": "అడ్మినిస్ట్రేటర్ ప్రతిపాదించిన పరిష్కారాన్ని పరిశీలించి PDF నివేదికను డౌన్‌లోడ్ చేసుకోండి.",
        "next_resolved": "మీ ఫిర్యాదు పరిష్కరించబడింది. తుది PDF నివేదికను డౌన్‌లోడ్ చేసుకోవచ్చు లేదా అభిప్రాయం తెలపవచ్చు.",
        "next_escalated": "మీ ఫిర్యాదు ప్రాధాన్యత సమీక్ష కోసం ఎస్కలేట్ చేయబడింది.",
        "next_pending_ai": "మీ ఫిర్యాదు ఆధారాల పరిశీలన కోసం క్యూలో ఉంది.",
        "outcome_submitted": "మీ ఫిర్యాదు స్వీకరించబడింది. ఇది సమీక్ష కోసం వేచి ఉంది.",
        "outcome_processing": "మీ ఫిర్యాదు మరియు అప్‌లోడ్ చేసిన ఆధారాలను ప్రస్తుతం పరిశీలిస్తున్నాము.",
        "outcome_human_review": "ప్రాథమిక తనిఖీలు పూర్తయ్యాయి. అడ్మినిస్ట్రేటర్ మీ ఫిర్యాదు మరియు ఆధారాలను సమీక్షిస్తున్నారు.",
        "outcome_needs_evidence": "నిర్ణయం తీసుకునే ముందు మాకు స్పష్టమైన ప్యాకేజింగ్ లేబుల్ ఫోటో లేదా కొనుగోలు బిల్లు అవసరం.",
        "outcome_resolution_proposed": "అడ్మినిస్ట్రేటర్ ఒక పరిష్కారాన్ని ప్రతిపాదించారు. దయచేసి క్రింద పరిశీలించి మీ సమాధానం ఇవ్వండి.",
        "outcome_rejected": "ప్రతిపాదించిన పరిష్కారాన్ని మీరు తిరస్కరించారు. మీ ఫిర్యాదు మళ్లీ సమీక్షలో ఉంది.",
        "outcome_reinvestigation": "మీరు పునర్విచారణ కోరారు. తదుపరి సమీక్ష కోసం ఫిర్యాదు మళ్లీ తెరవబడింది.",
        "outcome_resolved": "మీ అంతర్గత ఫిర్యాదు సమీక్ష పూర్తయి మూసివేయబడింది.",
        "outcome_escalated": "మీ ఫిర్యాదు ప్రాధాన్యత సమీక్ష కోసం ఎస్కలేట్ చేయబడింది.",
        "internal_closure_note": "గమనిక: అంతర్గత సమీక్ష ముగింపు అనేది మా విచారణ మాత్రమే పూర్తయిందని సూచిస్తుంది. విక్రేత రీఫండ్ ఇచ్చాడని లేదా నియమాలు పాటించాడని దీని అర్థం కాదు.",
        "no_financial_tx": "ఈ పోర్టల్ ద్వారా ఎటువంటి చెల్లింపు లేదా బ్యాంక్ బదిలీ జరగలేదు.",
    },
    "hi": {
        "completed": "पूर्ण",
        "in_progress": "प्रगति पर है",
        "not_started": "अभी शुरू नहीं हुआ",
        "failed": "विफल / बाधित",
        "awaiting_admin": "प्रशासक समीक्षा की प्रतीक्षा में",
        "needs_evidence": "अतिरिक्त प्रमाण आवश्यक है",
        "resolution_proposed": "प्रशासक द्वारा समाधान प्रस्तावित",
        "resolved": "समाधान हो गया",
        "escalated": "प्राथमिकता समीक्षा के लिए एस्केलेट किया गया",
        "under_review": "प्रशासक की समीक्षा में",
        "expiry_verified_ocr": "अपलोड किए गए पैकेजिंग/दस्तावेज़ OCR से पुष्टि हुई",
        "expiry_reported_only": "केवल उपभोक्ता द्वारा दर्ज (पैकेजिंग OCR/बिल से अभी पुष्टि नहीं हुई)",
        "expiry_none": "कोई समाप्ति तिथि उपलब्ध या प्राप्त नहीं हुई",
        "refund_note": "केवल अनुशंसा — यह स्वचालित भुगतान या वित्तीय लेन-देन नहीं है।",
        "vision_limitation": "स्वचालित फ़ोटो विश्लेषण केवल मुद्रित टेक्स्ट पढ़ता है; खराब होने या सुरक्षा की पुष्टि के लिए मानव/लैब जांच आवश्यक है।",
        "next_upload": "स्पष्ट समाप्ति तिथि लेबल या खरीद रसीद की फ़ोटो यहीं से अपलोड करें।",
        "next_wait_admin": "जांच सारांश तैयार है। प्रशासक निष्कर्षों की समीक्षा कर अंतिम निर्णय लेंगे।",
        "next_review_decision": "प्रशासक के प्रस्तावित निर्णय की समीक्षा करें और आवश्यकता हो तो PDF रिपोर्ट डाउनलोड करें।",
        "next_resolved": "आपकी शिकायत का समाधान हो गया है। आप अंतिम PDF रिपोर्ट डाउनलोड कर सकते हैं या प्रतिक्रिया दे सकते हैं।",
        "next_escalated": "आपकी शिकायत को प्राथमिकता समीक्षा के लिए आगे बढ़ाया गया है।",
        "next_pending_ai": "आपकी शिकायत स्वचालित प्रमाण और सुरक्षा समीक्षा के लिए कतार में है।",
        "outcome_submitted": "हमें आपकी शिकायत मिल गई है। यह समीक्षा की प्रतीक्षा में है।",
        "outcome_processing": "आपकी शिकायत और अपलोड की गई फ़ाइलों की अभी जांच की जा रही है।",
        "outcome_human_review": "प्रारंभिक जांच पूरी हो गई है। प्रशासक आपकी शिकायत और प्रमाणों की समीक्षा कर रहे हैं।",
        "outcome_needs_evidence": "निर्णय लेने से पहले हमें स्पष्ट पैकेजिंग लेबल फ़ोटो या खरीद रसीद की आवश्यकता है।",
        "outcome_resolution_proposed": "प्रशासक ने आपकी शिकायत के लिए एक समाधान प्रस्तावित किया है। कृपया नीचे समीक्षा कर उत्तर दें।",
        "outcome_rejected": "आपने प्रस्तावित समाधान अस्वीकार कर दिया। आपकी शिकायत फिर से प्रशासक समीक्षा में है।",
        "outcome_reinvestigation": "आपने पुनः जांच का अनुरोध किया है। आपकी शिकायत आगे की समीक्षा के लिए फिर खोली गई है।",
        "outcome_resolved": "आपकी आंतरिक शिकायत समीक्षा पूरी होकर बंद कर दी गई है।",
        "outcome_escalated": "आपकी शिकायत प्राथमिकता समीक्षा के लिए एस्केलेट की गई है।",
        "internal_closure_note": "महत्वपूर्ण: आंतरिक समीक्षा बंद होने का अर्थ केवल हमारी जांच प्रक्रिया पूरी होना है। इसका अर्थ यह नहीं है कि विक्रेता ने रिफंड कर दिया है या अनुपालन कर लिया है।",
        "no_financial_tx": "इस पोर्टल के माध्यम से कोई भुगतान या बैंक ट्रांसफ़र नहीं किया गया है।",
    },
}


def _safe_json(raw: Any, default: Any) -> Any:
    if isinstance(raw, (dict, list)):
        return raw
    try:
        return json.loads(raw or json.dumps(default))
    except Exception:
        return default


def _sanitize_consumer_text(text: str) -> str:
    """Strip internal model tags, raw LLM debug prefixes, and prompt artifacts."""
    cleaned = re.sub(r"LLM (?:Cross-Check|Critic Audit)\s*\([^)]+\):\s*", "", text or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _collect_persisted_case_artifacts(case_id: int) -> Optional[Dict[str, Any]]:
    case = CaseRepository.get_by_id(case_id)
    if not case:
        return None
    evidences = EvidenceRepository.list_for_case(case_id)
    with get_connection() as conn:
        logs = [
            dict(r)
            for r in conn.execute("SELECT * FROM logs WHERE case_id = ? ORDER BY id ASC", (case_id,)).fetchall()
        ]
        jobs = [
            dict(r)
            for r in conn.execute("SELECT * FROM investigation_jobs WHERE case_id = ? ORDER BY id DESC", (case_id,)).fetchall()
        ]
        risk_row = conn.execute(
            "SELECT * FROM risk_assessments WHERE case_id = ? ORDER BY id DESC LIMIT 1", (case_id,)
        ).fetchone()
        resolutions = [
            dict(r)
            for r in conn.execute("SELECT * FROM resolutions WHERE case_id = ? ORDER BY id DESC", (case_id,)).fetchall()
        ]
        escalations = [
            dict(r)
            for r in conn.execute("SELECT * FROM case_escalations WHERE case_id = ? ORDER BY id DESC", (case_id,)).fetchall()
        ]
    latest_job = JobRepository.get_latest_for_case(case_id)

    # Prefer the latest completed job's logs (or latest job's logs) for summary
    target_job_id = None
    completed_job = next((j for j in jobs if j.get("status") == "Completed"), None)
    if completed_job:
        target_job_id = completed_job["id"]
    elif latest_job:
        target_job_id = latest_job["id"]

    active_logs = [lg for lg in logs if target_job_id is None or lg.get("job_id") == target_job_id]
    if not active_logs:
        active_logs = logs

    by_agent: Dict[str, Dict[str, Any]] = {}
    for lg in active_logs:
        lg["structured"] = _safe_json(lg.get("structured_output_json"), {})
        by_agent[lg["agent"]] = lg

    dedup_bundle = deduplicate_evidences(evidences)
    unique_evs = dedup_bundle["unique_items"]

    for ev in evidences:
        ev["metadata"] = _safe_json(ev.get("extracted_metadata_json"), {})
        if (ev.get("extracted_text") or "").strip() and (
            ev.get("extractor_version") != Config.EXTRACTOR_VERSION or "document_classification" not in ev["metadata"]
        ):
            doc_cls = classify_document_type(ev["extracted_text"], ev.get("name", ""), ev["evidence_type"])
            ev["metadata"]["document_classification"] = doc_cls
            if doc_cls["doc_type"] == "investigation_report":
                ev["metadata"]["invoice_analysis"] = None
                ev["metadata"]["expiry_fields"] = {}
            else:
                if ev.get("evidence_type") in {"image", "pdf"}:
                    ev["metadata"]["expiry_fields"] = extract_expiry_fields(ev["extracted_text"])
                if ev.get("evidence_type") == "pdf":
                    ev["metadata"]["invoice_analysis"] = extract_invoice_fields(ev["extracted_text"], case_context=case)
        ev["human_corrected"] = _safe_json(ev.get("human_corrected_fields_json"), {})

    # Recompute deterministic expiry & invoice state cleanly from unique valid evidence (excluding prior reports)
    extracted_exp = ""
    expiry_source_name = ""
    invoice_results: List[Dict[str, Any]] = []
    wrong_doc_files: List[str] = []
    has_demo_fixture = False
    for ev in unique_evs:
        meta = ev["metadata"]
        doc_cls = meta.get("document_classification") or {}
        if doc_cls.get("doc_type") == "investigation_report" or ev.get("extraction_status") == "Wrong Document Type":
            wrong_doc_files.append(ev["name"])
            continue
        h_corr = ev.get("human_corrected") or {}
        if is_demo_fixture_text(ev.get("extracted_text") or "") or meta.get("is_demo_fixture"):
            has_demo_fixture = True
        exp_fields = meta.get("expiry_fields") or {}
        exp_obj = exp_fields.get("expiry_date") or exp_fields.get("use_by_date") or exp_fields.get("best_before_date")
        if h_corr.get("expiry_date") and not extracted_exp:
            extracted_exp = h_corr["expiry_date"]
            expiry_source_name = f"{ev['name']} (Human Corrected)"
        elif exp_obj and exp_obj.get("raw") and not extracted_exp:
            extracted_exp = exp_obj.get("iso") or exp_obj.get("raw")
            expiry_source_name = ev["name"]
        if meta.get("invoice_analysis"):
            ia = dict(meta["invoice_analysis"])
            if h_corr:
                flds = dict(ia.get("fields") or {})
                for k in ("product_name", "batch_number", "purchase_date", "seller_name", "invoice_number"):
                    if h_corr.get(k):
                        flds[k] = h_corr[k]
                ia["fields"] = flds
                ia["human_corrected"] = True
            invoice_results.append({"evidence_name": ev["name"], **ia})

    purchase_ref = case.get("purchase_date") or ""
    for inv in invoice_results:
        inv_p = (inv.get("fields") or {}).get("purchase_date")
        if not purchase_ref and inv_p:
            purchase_ref = inv_p

    expiry_eval = evaluate_expiry_status(
        extracted_exp,
        user_confirmed_str=case.get("expiry_date") or None,
        purchase_str=purchase_ref or None,
    )

    duplicates = analyze_duplicates(target_case_id=case_id)
    risk_dict = dict(risk_row) if risk_row else None
    if risk_dict:
        risk_dict["factors"] = _safe_json(risk_dict.get("factors_json"), [])
        risk_dict["missing_info"] = _safe_json(risk_dict.get("missing_info_json"), [])

    return {
        "case": case,
        "evidences": evidences,
        "unique_evidences": unique_evs,
        "dedup_bundle": dedup_bundle,
        "has_demo_fixture": has_demo_fixture,
        "by_agent": by_agent,
        "latest_job": latest_job,
        "risk_row": risk_dict,
        "resolutions": resolutions,
        "escalations": escalations,
        "expiry_eval": expiry_eval,
        "expiry_source_name": expiry_source_name,
        "invoice_results": invoice_results,
        "wrong_doc_files": wrong_doc_files,
        "duplicates": duplicates,
    }


def build_consumer_investigation_summary(case_id: int, lang: str = "en") -> Optional[Dict[str, Any]]:
    """Build sanitized, consumer-friendly investigation summary from persisted DB records."""
    data = _collect_persisted_case_artifacts(case_id)
    if not data:
        return None

    t = _LANG_STRINGS.get(lang if lang in _LANG_STRINGS else "en", _LANG_STRINGS["en"])
    case = data["case"]
    evidences = data["evidences"]
    by_agent = data["by_agent"]
    latest_job = data["latest_job"]
    risk_row = data["risk_row"]
    resolutions = data["resolutions"]
    escalations = data["escalations"]
    expiry_eval = data["expiry_eval"]
    duplicates = data["duplicates"]

    completed_stages = sum(1 for lg in by_agent.values() if lg.get("status") == "Completed")
    total_stages = 11
    if completed_stages >= 11 and (not latest_job or latest_job.get("status") != "Running"):
        inv_status = t["completed"]
        inv_code = "completed"
    elif latest_job:
        j_status = latest_job.get("status")
        if j_status == "Completed":
            inv_status = t["completed"]
            inv_code = "completed"
        elif j_status in {"Queued", "Running"}:
            inv_status = t["in_progress"]
            inv_code = "in_progress"
        else:
            inv_status = t["failed"]
            inv_code = "failed"
    elif completed_stages > 0:
        inv_status = t["in_progress"]
        inv_code = "in_progress"
    else:
        inv_status = t["not_started"]
        inv_code = "not_started"

    # 1. Consumer-Reported Information
    trans_status = case.get("translation_status") or "not_needed"
    trans_warning = ""
    lang_agent_log = by_agent.get("Language Agent")
    if lang_agent_log and (lang_agent_log.get("structured") or {}).get("uncertainty"):
        trans_warning = str(lang_agent_log["structured"]["uncertainty"])
    elif trans_status == "uncertain":
        trans_warning = "Automated translation is marked uncertain; original complaint text is preserved for human review."

    consumer_reported = {
        "product": case.get("product") or "",
        "brand": case.get("brand") or "",
        "category": case.get("category") or "",
        "seller_name": case.get("seller_name") or "",
        "purchase_location": case.get("purchase_location") or "",
        "purchase_date": case.get("purchase_date") or "",
        "expiry_date": case.get("expiry_date") or "",
        "symptoms": case.get("symptoms") or "",
        "original_text": case.get("description") or "",
        "detected_language": case.get("detected_language") or "en",
        "english_translation": case.get("human_translated_description") or case.get("translated_description") or "",
        "ai_working_translation": case.get("translated_description") or "",
        "human_translated_description": case.get("human_translated_description") or "",
        "translation_reviewed_by": case.get("translation_reviewed_by") or "",
        "translation_reviewed_at": case.get("translation_reviewed_at") or "",
        "translation_status": trans_status,
        "translation_review_note": trans_warning if trans_status != "human_reviewed" else "",
    }

    # 2. Automatically Extracted Evidence & Expiry / Invoice / Duplicate Checks
    unique_evs = data["unique_evidences"]
    evidence_items = []
    human_verified_count = 0
    for ev in evidences:
        if ev.get("verification_status") in {"Verified", "Human Reviewed"}:
            human_verified_count += 1
        evidence_items.append({
            "id": ev["id"],
            "name": ev["name"],
            "evidence_type": ev["evidence_type"],
            "extraction_status": ev.get("extraction_status") or "Pending",
            "verification_status": ev.get("verification_status") or "Pending Review",
            "reviewer_notes": ev.get("reviewer_notes") or "",
            "text_preview": (ev.get("extracted_text") or "")[:240],
        })
    unique_readable_count = sum(1 for ev in unique_evs if ev.get("extraction_status") == "Extracted")
    readable_count = unique_readable_count

    if expiry_eval.get("expiry_verified"):
        expiry_source_label = f"{t['expiry_verified_ocr']} ({data['expiry_source_name']})"
    elif expiry_eval.get("evaluated_date"):
        expiry_source_label = t["expiry_reported_only"]
    else:
        expiry_source_label = t["expiry_none"]

    expiry_verification = {
        "status": expiry_eval.get("status") or "Uncertain / Missing Date",
        "evaluated_date": expiry_eval.get("evaluated_date"),
        "verified_by_evidence": bool(expiry_eval.get("expiry_verified")),
        "source_label": expiry_source_label,
        "days_expired_before_purchase": expiry_eval.get("days_expired_before_purchase"),
        "expired_before_purchase": expiry_eval.get("expired_before_purchase"),
        "days_difference_from_today": expiry_eval.get("days_difference"),
    }

    if data["invoice_results"]:
        inv0 = data["invoice_results"][0]
        inv_fields = inv0.get("fields") or {}
        mismatches = inv0.get("mismatches") or []
        invoice_verification = {
            "checked": True,
            "file_name": inv0.get("evidence_name"),
            "invoice_number": inv_fields.get("invoice_number") or "",
            "purchase_date": inv_fields.get("purchase_date") or "",
            "seller": inv_fields.get("seller") or "",
            "mismatch_count": len(mismatches),
            "status": "Mismatches Detected" if mismatches else "Extracted & Cross-Checked",
        }
    else:
        invoice_verification = {
            "checked": False,
            "file_name": "",
            "invoice_number": "",
            "purchase_date": "",
            "seller": "",
            "mismatch_count": 0,
            "status": "No purchase invoice PDF/image uploaded yet",
        }

    dedup_bundle = data["dedup_bundle"]
    dup_total = int(duplicates.get("total_signals") or 0)
    within_dups = len(dedup_bundle["within_case_duplicates"])
    duplicate_check = {
        "signals_found": dup_total,
        "within_case_duplicates": within_dups,
        "total_attachments": dedup_bundle["total_attachments"],
        "unique_files": dedup_bundle["unique_count"],
        "unique_readable_documents": unique_readable_count,
        "status": (
            f"{dedup_bundle['total_attachments']} attachments · {dedup_bundle['unique_count']} unique files · "
            f"{within_dups} redundant duplicates · {unique_readable_count} unique readable documents"
            + ("; cross-case signals found (advisory only)" if dup_total > 0 else "")
        ),
    }

    # 3. Verified Findings vs Missing Evidence vs Limitations
    verified_findings: List[str] = []
    if human_verified_count > 0:
        verified_findings.append(f"{human_verified_count} uploaded evidence item(s) verified by a reviewer.")
    if expiry_eval.get("expiry_verified") and expiry_eval.get("evaluated_date"):
        verified_findings.append(f"Packaging/document OCR confirmed expiry date {expiry_eval['evaluated_date']} ({expiry_eval['status']}).")
    if data["invoice_results"]:
        verified_findings.append(f"Invoice metadata extracted from {data['invoice_results'][0]['evidence_name']}.")
    if not verified_findings:
        verified_findings.append("No packaging text or invoice details could be automatically verified yet; awaiting clear label/invoice OCR or administrator inspection.")

    missing_evidence: List[str] = []
    if not evidences:
        missing_evidence.append("No packaging photo or purchase invoice attached.")
    elif readable_count == 0:
        missing_evidence.append("Uploaded image/file did not yield readable printed text (expiry date/batch/invoice number).")
    if not data["invoice_results"]:
        missing_evidence.append("Purchase invoice/receipt needed to verify purchase date and seller.")
    if risk_row:
        for item in risk_row.get("missing_info") or []:
            if item not in missing_evidence:
                missing_evidence.append(item)

    limitations: List[str] = [t["vision_limitation"]]
    if trans_warning:
        limitations.append(trans_warning)
    critic_log = by_agent.get("Critic Agent")
    if critic_log:
        critic_str = critic_log.get("structured") or {}
        if critic_str.get("uncertainty"):
            limitations.append(_sanitize_consumer_text(str(critic_str["uncertainty"])))
        critic_res = _sanitize_consumer_text(critic_log.get("result") or "")
        if "human review" in critic_res.lower() or "flagged" in critic_res.lower() or "unverified" in critic_res.lower():
            limitations.append("Automated audit flagged items requiring administrator confirmation before final action.")

    # 4. AI Recommendations & Risk Assessment
    risk_score = int((risk_row or {}).get("score") if risk_row else (case.get("risk_score") or 0))
    risk_category = (risk_row or {}).get("risk_level") or case.get("risk") or "Unassessed"
    risk_factors = [
        {
            "factor": f.get("factor"),
            "points": f.get("points"),
            "reason": f.get("reason"),
        }
        for f in ((risk_row or {}).get("factors") or [])
    ]

    rec_log = by_agent.get("Resolution Recommendation Agent")
    rec_mode_raw = ((rec_log or {}).get("structured") or {}).get("execution_mode") or ""
    critic_failed = bool(
        critic_log
        and (
            "fail" in (critic_log.get("result") or "").lower()
            or "wrong_document_type" in (critic_log.get("result") or "").lower()
            or rec_mode_raw == "live_llm_guarded"
        )
    )
    if case.get("auto_decision_reason"):
        ai_rec_text = _sanitize_consumer_text(case["auto_decision_reason"])
    elif critic_failed:
        ai_rec_text = _sanitize_consumer_text(
            "Automated recommendation was constrained by verification checks; human review or corrected evidence is required before proceeding."
        )
    else:
        ai_rec_text = _sanitize_consumer_text((rec_log or {}).get("result") or "")
    if ai_rec_text and ("violation of" in ai_rec_text.lower() or "violates" in ai_rec_text.lower()):
        ai_rec_text = re.sub(r",?\s*which is a violation of[^.]*\.", ".", ai_rec_text, flags=re.IGNORECASE)
    if not ai_rec_text:
        ai_rec_text = "Automated recommendation will appear once the investigation completes."

    # Simple complaint analysis
    simple_analysis_parts = [
        f"Complaint for {case.get('product') or 'food product'}"
        + (f" ({case.get('brand')})" if case.get("brand") else "")
        + f" in category '{case.get('category') or 'Other'}'."
    ]
    if evidences:
        simple_analysis_parts.append(
            f"{dedup_bundle['total_attachments']} attachment(s), {dedup_bundle['unique_count']} unique file(s), "
            f"{within_dups} redundant duplicate(s), {unique_readable_count} unique readable document(s)."
        )
    else:
        simple_analysis_parts.append("No evidence files attached yet.")
    if data["has_demo_fixture"]:
        simple_analysis_parts.append("Fictional demonstration evidence detected — not genuine proof of purchase or regulatory violation.")
    if expiry_eval.get("evaluated_date"):
        simple_analysis_parts.append(
            f"Expiry check: {expiry_eval['status']} ({'OCR verified' if expiry_eval.get('expiry_verified') else 'consumer-reported'})."
        )

    # 5. Administrator Review & Resolution Workflow
    latest_res = resolutions[0] if resolutions else None
    latest_esc = escalations[0] if escalations else None
    status = case.get("status") or "Submitted"

    # Pull structured evidence sufficiency & localized missing instructions if recorded
    sufficiency = _safe_json(case.get("evidence_sufficiency_json"), {})
    localized_missing = ((sufficiency.get("missing_instructions") or {}).get(lang)) or ""

    if status == "Needs More Evidence":
        review_status_label = t["needs_evidence"]
        next_steps = localized_missing or case.get("auto_decision_reason") or t["next_upload"]
    elif status == "Resolution Proposed":
        review_status_label = t["resolution_proposed"]
        next_steps = t["next_review_decision"]
    elif status == "Resolved":
        review_status_label = t["resolved"]
        next_steps = t["next_resolved"]
    elif status == "Escalated":
        review_status_label = t["escalated"]
        next_steps = t["next_escalated"]
    elif status in {"Human Review", "Under Review"}:
        review_status_label = t["awaiting_admin"]
        next_steps = t["next_wait_admin"]
    else:
        review_status_label = status
        next_steps = t["next_pending_ai"] if inv_code != "completed" else t["next_wait_admin"]

    consumer_resp_status = case.get("consumer_resolution_status") or ""
    if status == "Resolved":
        outcome_headline = t["resolved"]
        outcome_explanation = t["outcome_resolved"]
        action_hints = ["download_report"]
    elif status == "Needs More Evidence":
        outcome_headline = t["needs_evidence"]
        outcome_explanation = t["outcome_needs_evidence"]
        action_hints = ["upload_evidence"]
    elif status == "Resolution Proposed":
        outcome_headline = t["resolution_proposed"]
        outcome_explanation = t["outcome_resolution_proposed"]
        action_hints = ["respond_resolution", "download_report"] if not consumer_resp_status else ["download_report"]
    elif consumer_resp_status == "Rejected" and status in {"Under Review", "Human Review"}:
        outcome_headline = t["under_review"]
        outcome_explanation = t["outcome_rejected"]
        action_hints = ["upload_evidence", "download_report"]
    elif consumer_resp_status == "Reinvestigation Requested" or status == "Reopened":
        outcome_headline = "Re-investigation Requested" if lang == "en" else ("పునర్విచారణ కోరబడింది" if lang == "te" else "पुनः जांच का अनुरोध")
        outcome_explanation = t["outcome_reinvestigation"]
        action_hints = ["upload_evidence", "download_report"]
    elif status == "Escalated":
        outcome_headline = t["escalated"]
        outcome_explanation = t["outcome_escalated"]
        action_hints = ["download_report"]
    elif status in {"Human Review", "Under Review"}:
        outcome_headline = t["awaiting_admin"]
        outcome_explanation = t["outcome_human_review"]
        action_hints = ["upload_evidence", "download_report"]
    elif status in {"Evidence Processing", "AI Investigation"}:
        outcome_headline = t["in_progress"]
        outcome_explanation = t["outcome_processing"]
        action_hints = ["download_report"]
    else:
        outcome_headline = t["not_started"]
        outcome_explanation = t["outcome_submitted"]
        action_hints = ["upload_evidence"]

    # Deterministic plain-language evidence buckets
    ev_verified_bucket: List[str] = []
    ev_reported_bucket: List[str] = []
    ev_missing_bucket: List[str] = []
    ev_demo_bucket: List[str] = []
    ev_uncertain_bucket: List[str] = []

    if expiry_eval.get("expiry_verified") and expiry_eval.get("evaluated_date"):
        ev_verified_bucket.append(
            f"Printed expiry date {expiry_eval['evaluated_date']} confirmed from {data['expiry_source_name']}."
        )
    elif expiry_eval.get("evaluated_date"):
        ev_reported_bucket.append(
            f"Expiry date {expiry_eval['evaluated_date']} was entered by you (not yet confirmed by a clear label or bill)."
        )
    if data["invoice_results"]:
        inv_f = data["invoice_results"][0].get("fields") or {}
        inv_amt = inv_f.get("total_amount") or inv_f.get("total") or ""
        ev_verified_bucket.append(
            f"Invoice file '{data['invoice_results'][0]['evidence_name']}' was read"
            + (f" (amount: {inv_amt})." if inv_amt else ".")
        )
    if human_verified_count > 0:
        ev_verified_bucket.append(f"{human_verified_count} uploaded file(s) were reviewed by an administrator.")
    if case.get("product"):
        ev_reported_bucket.append(
            f"Product reported: {case.get('product')}"
            + (f" ({case.get('brand')})" if case.get("brand") else "")
            + (f", purchased {case.get('purchase_date')}" if case.get("purchase_date") else "")
            + "."
        )
    if case.get("description"):
        ev_reported_bucket.append("Your written complaint description is preserved verbatim in its original language.")
    if data["has_demo_fixture"]:
        ev_demo_bucket.append(
            "Sample/fictional demonstration files are attached. They are used for demonstration only and are not genuine proof of purchase."
        )
    wrong_docs = data.get("wrong_doc_files") or []
    if wrong_docs:
        ev_missing_bucket.insert(
            0,
            f"Incorrect document uploaded ({', '.join(wrong_docs)} is a previous FoodGuard investigation report, not a purchase invoice or label). Please replace or withdraw it.",
        )
        ev_uncertain_bucket.insert(
            0,
            f"'{', '.join(wrong_docs)}' was excluded from purchase verification because it is a FoodGuard investigation report.",
        )
        if not any(wrong_d in m for m in missing_evidence for wrong_d in wrong_docs):
            missing_evidence.insert(0, f"Wrong document type ({', '.join(wrong_docs)}): please upload purchase receipt.")
    if not evidences:
        ev_missing_bucket.append("No packaging photo or purchase bill uploaded yet.")
    elif readable_count == 0:
        ev_missing_bucket.append("The uploaded photo/file did not show clear readable dates, batch numbers, or bill text.")
    if not data["invoice_results"]:
        ev_missing_bucket.append("Purchase bill / receipt is missing (needed to confirm purchase date, seller, and amount).")
    if trans_status == "uncertain":
        ev_uncertain_bucket.append("Automated translation of your complaint needs human review; your original text is kept safely.")
    if data["invoice_results"] and (data["invoice_results"][0].get("mismatches") or []):
        ev_uncertain_bucket.append("Some details on the uploaded bill differ from what was entered on the complaint form and need checking.")
    ev_uncertain_bucket.append(t["vision_limitation"])

    # Supported refund amount strictly from extracted invoice evidence or validated case column
    recommended_refund_amount = (case.get("recommended_refund_amount") or "").strip()
    refund_amount_source = ""
    if data["invoice_results"]:
        inv_f = data["invoice_results"][0].get("fields") or {}
        raw_amt = str(inv_f.get("total_amount") or inv_f.get("total") or "").strip()
        if raw_amt and not recommended_refund_amount:
            recommended_refund_amount = raw_amt
        if recommended_refund_amount:
            refund_amount_source = (
                f"From demo invoice '{data['invoice_results'][0]['evidence_name']}' (demonstration only)"
                if data["has_demo_fixture"]
                else f"From uploaded invoice '{data['invoice_results'][0]['evidence_name']}'"
            )

    # Sanitized agent log list strictly for optional Technical Details accordion
    technical_agents = [
        {
            "agent": lg.get("agent"),
            "status": lg.get("status"),
            "duration_ms": lg.get("duration_ms") or 0,
            "execution_mode": (lg.get("structured") or {}).get("execution_mode") or lg.get("model_name") or "",
            "summary": _sanitize_consumer_text(lg.get("result") or ""),
        }
        for lg in by_agent.values()
    ]

    refund_or_replace = "None"
    if latest_res:
        rr = []
        if latest_res.get("refund_recommended"):
            rr.append("Refund Review Recommended")
        if latest_res.get("replacement_recommended"):
            rr.append("Replacement Review Recommended")
        refund_or_replace = " & ".join(rr) if rr else "No refund/replacement recommended"

    admin_decision = {
        "review_status": review_status_label,
        "case_status": status,
        "approved_resolution": (latest_res or {}).get("decision") or case.get("resolution_decision") or "",
        "administrator_remarks": case.get("reviewer_notes") or (latest_res or {}).get("reason") or "",
        "decision_reason": (latest_res or {}).get("reason") or "",
        "refund_or_replacement": refund_or_replace,
        "refund_recommended": bool((latest_res or {}).get("refund_recommended")),
        "replacement_recommended": bool((latest_res or {}).get("replacement_recommended")),
        "recommended_refund_amount": recommended_refund_amount,
        "refund_amount_source": refund_amount_source,
        "refund_disclaimer": t["refund_note"] if latest_res and (latest_res.get("refund_recommended") or latest_res.get("replacement_recommended")) else t["no_financial_tx"],
        "internal_closure_note": t["internal_closure_note"],
        "additional_evidence_requested": status == "Needs More Evidence",
        "additional_evidence_note": (latest_res or {}).get("reason") if status == "Needs More Evidence" else "",
        "escalation": {
            "escalated": bool(latest_esc) or status == "Escalated",
            "priority": (latest_esc or {}).get("priority") or "",
            "follow_up_status": (latest_esc or {}).get("follow_up_status") or "",
            "reason": (latest_esc or {}).get("reason") or "",
        },
        "resolution_completion_date": case.get("updated_at") if status == "Resolved" else "",
        "consumer_response": {
            "status": consumer_resp_status,
            "notes": case.get("consumer_resolution_notes") or "",
            "responded_at": case.get("consumer_resolution_at") or "",
        },
        "pdf_report_url": f"/api/consumer/cases/{case_id}/report.pdf",
    }

    return {
        "case_id": case_id,
        "tracking_id": case.get("tracking_id"),
        "language": lang,
        "complaint_outcome": {
            "headline": outcome_headline,
            "explanation": outcome_explanation,
            "status_label": review_status_label,
        },
        "evidence_buckets": {
            "verified": ev_verified_bucket,
            "consumer_reported": ev_reported_bucket,
            "missing": ev_missing_bucket,
            "demo_fixtures": ev_demo_bucket,
            "uncertain": ev_uncertain_bucket,
        },
        "what_to_do_next": {
            "summary": next_steps,
            "action_hints": action_hints,
        },
        "final_outcome": {
            "administrator_decision": admin_decision["approved_resolution"] or review_status_label,
            "consumer_response_status": consumer_resp_status,
            "final_review_status": status,
            "internal_closure_only": status == "Resolved",
            "internal_closure_note": t["internal_closure_note"],
            "pdf_report_url": admin_decision["pdf_report_url"],
        },
        "technical_details": {
            "completed_stages": completed_stages,
            "total_stages": total_stages,
            "risk_score": risk_score,
            "risk_category": risk_category,
            "contributing_factors": risk_factors,
            "agents": technical_agents,
        },
        "investigation": {
            "completion_status": inv_status,
            "completion_code": inv_code,
            "completed_stages": completed_stages,
            "total_stages": total_stages,
            "last_completed_at": (latest_job or {}).get("completed_at") or "",
        },
        "simple_complaint_analysis": " ".join(simple_analysis_parts),
        "consumer_reported": consumer_reported,
        "evidence_verification": {
            "items": evidence_items,
            "unique_count": dedup_bundle["unique_count"],
            "total_attachments": dedup_bundle["total_attachments"],
            "redundant_duplicates": within_dups,
            "unique_readable_documents": unique_readable_count,
            "has_demo_fixture": data["has_demo_fixture"],
            "demo_notice": (
                "Sample invoices and packaging labels in this case are fictional demonstration evidence, "
                "not genuine proof of purchase or regulatory violations."
            ) if data["has_demo_fixture"] else "",
            "expiry": expiry_verification,
            "invoice": invoice_verification,
            "duplicates": duplicate_check,
        },
        "verified_findings": verified_findings,
        "risk_assessment": {
            "score": risk_score,
            "category": risk_category,
            "contributing_factors": risk_factors,
            "requires_urgent_review": bool((risk_row or {}).get("requires_urgent_review")),
        },
        "ai_recommendation": {
            "summary": ai_rec_text,
            "advisory_only": True,
            "disclaimer": "AI recommendation is advisory only and takes effect only after authorized administrator review.",
        },
        "missing_evidence": missing_evidence,
        "uncertainty_and_limitations": limitations,
        "administrator_review": admin_decision,
        "next_steps": next_steps,
    }


def build_admin_final_summary(case_id: int) -> Optional[Dict[str, Any]]:
    """Build consolidated administrator summary displayed above the 11-agent timeline."""
    data = _collect_persisted_case_artifacts(case_id)
    if not data:
        return None
    case = data["case"]
    evidences = data["evidences"]
    by_agent = data["by_agent"]
    risk_row = data["risk_row"]
    expiry_eval = data["expiry_eval"]

    completed_stages = sum(1 for lg in by_agent.values() if lg.get("status") == "Completed")
    rec_log = by_agent.get("Resolution Recommendation Agent") or {}
    critic_log = by_agent.get("Critic Agent") or {}

    critic_text = critic_log.get("result") or ""
    critic_warnings: List[str] = []
    if critic_text:
        for line in critic_text.splitlines():
            line = line.strip()
            if line:
                critic_warnings.append(line)

    missing_evidence = list((risk_row or {}).get("missing_info") or [])
    if not evidences and "No evidence files uploaded." not in missing_evidence:
        missing_evidence.append("No evidence files uploaded.")

    human_requirements: List[str] = [
        "Authorized administrator sign-off required before refund, replacement, or external escalation."
    ]
    if case.get("detected_language", "en") != "en" and case.get("translation_status") != "completed":
        human_requirements.append(f"Bilingual review advised: translation status is '{case.get('translation_status')}'.")
    if not expiry_eval.get("expiry_verified") and expiry_eval.get("evaluated_date"):
        human_requirements.append("Verify consumer-reported expiry date against physical label/invoice.")
    if any(ev.get("verification_status") == "Pending Review" for ev in evidences):
        human_requirements.append("Complete visual/document verification in Evidence Verification.")

    dedup_bundle = data["dedup_bundle"]
    unique_evs = data["unique_evidences"]
    readable_cnt = sum(1 for ev in unique_evs if ev.get("extraction_status") == "Extracted")
    within_dups = len(dedup_bundle["within_case_duplicates"])
    return {
        "overall_outcome": (
            f"{completed_stages}/11 stages completed · Current status: {case.get('status')}"
            if completed_stages else f"Investigation not yet run · Status: {case.get('status')}"
        ),
        "completed_stages": completed_stages,
        "evidence_counts": {
            "total_attachments": dedup_bundle["total_attachments"],
            "unique_files": dedup_bundle["unique_count"],
            "redundant_duplicates": within_dups,
            "unique_readable_documents": readable_cnt,
        },
        "has_demo_fixture": data["has_demo_fixture"],
        "evidence_findings": (
            f"{dedup_bundle['total_attachments']} attachment(s) · {dedup_bundle['unique_count']} unique file(s) · "
            f"{within_dups} redundant duplicate(s) · {readable_cnt} unique readable document(s). "
            f"Expiry: {expiry_eval.get('status')} ({'OCR verified' if expiry_eval.get('expiry_verified') else 'consumer-reported only'})."
            + (" [Fictional demo evidence]" if data["has_demo_fixture"] else "")
        ),
        "risk_assessment": {
            "level": (risk_row or {}).get("risk_level") or case.get("risk") or "Unassessed",
            "score": int((risk_row or {}).get("score") if risk_row else (case.get("risk_score") or 0)),
            "factors": [f.get("factor") for f in ((risk_row or {}).get("factors") or [])],
            "requires_urgent_review": bool((risk_row or {}).get("requires_urgent_review")),
        },
        "recommended_resolution": rec_log.get("result") or "Pending investigation run.",
        "missing_evidence": missing_evidence,
        "auto_decision_code": case.get("auto_decision_code") or "",
        "auto_decision_reason": case.get("auto_decision_reason") or "",
        "escalation_reasons": _safe_json(case.get("escalation_reasons_json"), []),
        "human_intervention_required": bool(case.get("human_intervention_required")),
        "automated_flow": bool(case.get("automated_flow")),
        "critic_warnings": critic_warnings,
        "human_review_requirements": human_requirements,
    }
