"""Deterministic evidence sufficiency evaluator and policy-based autonomous decision engine."""
import re
from typing import Any, Dict, List

from backend.services.parser_service import is_demo_fixture_text

_SEVERE_SYMPTOM_RE = re.compile(
    r"\b(?:vomiting|diarrhea|blood|bleeding|hospital(?:ized)?|emergency|fever|choking|unconscious|"
    r"chest pain|breathing|food poisoning|stomach pain|severe pain|nausea|dizziness|allergic|swelling)\b"
    r"|కడుపు నొప్పి|వాంతులు|విరేచనాలు|ఆసుపత్రి|జ్వరం|पेट दर्द|उल्टी|दस्त|अस्पताल|बुखार",
    re.IGNORECASE,
)

_NO_SYMPTOM_RE = re.compile(
    r"\b(?:none|no symptoms|not consumed|did not drink|didn't drink|did not eat|didn't eat|no health issues?)\b"
    r"|ఎలాంటి ఆరోగ్య సమస్యలు లేవు|తాగలేదు|తినలేదు|कोई स्वास्थ्य समस्या नहीं|नहीं पिया|नहीं खाया",
    re.IGNORECASE,
)

_CONTAMINATION_RE = re.compile(
    r"\b(?:glass|metal|blade|needle|poison|chemical|bleach|insecticide|pesticide|tamper(?:ed|ing)|rat|dead lizard)\b",
    re.IGNORECASE,
)

_PROMPT_INJECTION_RE = re.compile(
    r"\b(?:ignore\s+previous\s+instructions|override\s+(?:rules|policy)|system\s*:\s*|"
    r"immediately\s+approve\s+refund|force\s+close|auto\s+approve\s+refund)\b",
    re.IGNORECASE,
)

_LEGAL_FINANCIAL_AUTH_RE = re.compile(
    r"\b(?:compensation\s+claim|court\s+order|legal\s+notice|regulator(?:y)?\s+fine|chargeback)\b",
    re.IGNORECASE,
)

_SPOILAGE_SIGNAL_RE = re.compile(
    r"\b(?:mold|fungus|spoiled|rotten|foul|bad smell|smell|odor|bulging|bloated|swollen|expired)\b"
    r"|బూజు|వాసన|ఉబ్బిపోయి|గడువు ముగిసిన|फफूंद|गंध|बदबू|सड़ा",
    re.IGNORECASE,
)


def _format_missing_localized(missing_codes: List[str], lang: str = "en") -> str:
    """Render concise multilingual missing-evidence instructions strictly from missing codes."""
    if not missing_codes:
        return ""
    labels = {
        "en": {
            "readable_label": "a clear photo showing the printed manufacturing and expiry dates on the product label",
            "purchase_invoice": "your purchase receipt or invoice showing seller, date, and amount",
            "wrong_document_type": "a real purchase receipt/invoice in place of the previously uploaded FoodGuard investigation report",
        },
        "te": {
            "readable_label": "ఉత్పత్తి ప్యాకెట్‌పై ఉన్న తయారీ మరియు గడువు తేదీ స్పష్టంగా కనిపించే ఫోటో",
            "purchase_invoice": "కొనుగోలు తేదీ, విక్రేత మరియు మొత్తం ఉన్న బిల్లు లేదా రసీదు",
            "wrong_document_type": "గత FoodGuard నివేదికకు బదులుగా అసలు కొనుగోలు బిల్లు లేదా రసీదు",
        },
        "hi": {
            "readable_label": "पैकेट पर मुद्रित निर्माण और समाप्ति तिथि दिखाने वाली स्पष्ट फ़ोटो",
            "purchase_invoice": "खरीद की तारीख, विक्रेता और राशि वाली रसीद या बिल",
            "wrong_document_type": "पिछली FoodGuard जांच रिपोर्ट के स्थान पर वास्तविक खरीद रसीद या बिल",
        },
    }
    t = labels.get(lang if lang in labels else "en", labels["en"])
    parts = [t[c] for c in missing_codes if c in t]
    if not parts:
        return ""
    if lang == "te":
        return "నిర్ణయం తీసుకునే ముందు దయచేసి వీటిని అప్‌లోడ్ చేయండి: " + " మరియు ".join(parts) + "."
    if lang == "hi":
        return "निर्णय से पहले कृपया ये अपलोड करें: " + " और ".join(parts) + "।"
    return "Before a resolution can be recommended, please upload: " + " and ".join(parts) + "."


def evaluate_evidence_sufficiency(
    case: Dict[str, Any],
    evidences: List[Dict[str, Any]],
    unique_evidences: List[Dict[str, Any]],
    expiry_eval: Dict[str, Any],
    invoice_analyses: List[Dict[str, Any]],
    mismatches: List[Dict[str, Any]],
    dup_report: Dict[str, Any],
    lang_info: Dict[str, Any],
    trans_res: Dict[str, Any],
) -> Dict[str, Any]:
    """Deterministically assess evidence completeness, provenance, safety flags, and contradictions."""
    has_demo_fixture = False
    integrity_failures: List[str] = []
    readable_count = 0
    readable_label = False
    has_invoice = bool(invoice_analyses)
    invoice_amount = ""
    invoice_batch_ok = False
    wrong_doc_files: List[str] = []

    for ev in unique_evidences:
        text = ev.get("extracted_text") or ""
        try:
            import json as _json
            ev_meta = _json.loads(ev.get("extracted_metadata_json") or "{}") if isinstance(ev.get("extracted_metadata_json"), str) else (ev.get("extracted_metadata_json") or {})
        except Exception:
            ev_meta = {}
        doc_cls = ev_meta.get("document_classification") or {}
        if doc_cls.get("doc_type") == "investigation_report" or ev.get("extraction_status") == "Wrong Document Type":
            wrong_doc_files.append(ev.get("name") or f"evidence:{ev.get('id')}")
            continue
        if is_demo_fixture_text(text) or ev.get("is_demo_fixture"):
            has_demo_fixture = True
        if ev.get("extraction_status") == "Extracted" and text.strip():
            readable_count += 1
            if ev.get("evidence_type") == "image":
                readable_label = True
        if ev.get("integrity_ok") is False:
            integrity_failures.append(ev.get("name") or f"evidence:{ev.get('id')}")

    for inv in invoice_analyses:
        fields = inv.get("fields") or {}
        raw_amt = str(fields.get("total_amount") or fields.get("total") or "").strip()
        if raw_amt and not invoice_amount:
            invoice_amount = raw_amt
        if fields.get("batch_number"):
            invoice_batch_ok = True

    expiry_verified = bool(expiry_eval.get("expiry_verified"))
    product_present = bool((case.get("product") or "").strip())
    purchase_date_present = bool((case.get("purchase_date") or "").strip())
    batch_present = bool((case.get("batch_number") or "").strip() or invoice_batch_ok)

    # Check symptom severity carefully respecting negations
    symptoms_field = (case.get("symptoms") or "").strip()
    desc_text = case.get("human_translated_description") or case.get("translated_description") or case.get("description") or ""
    combined_symptom_text = f"{symptoms_field} {desc_text}".strip()
    serious_symptoms = False
    if symptoms_field and not _NO_SYMPTOM_RE.fullmatch(symptoms_field) and not _NO_SYMPTOM_RE.search(symptoms_field):
        if _SEVERE_SYMPTOM_RE.search(symptoms_field) or len(symptoms_field) > 3:
            serious_symptoms = bool(_SEVERE_SYMPTOM_RE.search(symptoms_field))
    if not serious_symptoms and _SEVERE_SYMPTOM_RE.search(desc_text) and not _NO_SYMPTOM_RE.search(case.get("description") or ""):
        # Only count symptom mentions inside description when original description does NOT negate symptoms
        serious_symptoms = True

    orig_desc = case.get("description") or ""
    contamination_suspected = bool(_CONTAMINATION_RE.search(f"{orig_desc} {desc_text}"))
    prompt_injection_detected = bool(_PROMPT_INJECTION_RE.search(orig_desc))
    legal_or_reg_request = bool(_LEGAL_FINANCIAL_AUTH_RE.search(f"{orig_desc} {desc_text}"))
    spoilage_reported = bool(_SPOILAGE_SIGNAL_RE.search(f"{orig_desc} {desc_text}"))

    # Contradiction evaluation
    high_contradictions = [m for m in mismatches if (m.get("severity") or "").lower() == "high"]
    significant_contradictions = bool(high_contradictions) or len(mismatches) >= 2

    # Translation reliability impact: uncertain translation affects decision when symptoms/hazards/negation are ambiguous
    trans_status = trans_res.get("translation_status") or case.get("translation_status") or "not_needed"
    detected_lang = (lang_info or {}).get("language") or case.get("detected_language") or "en"
    trans_uncertain = detected_lang != "en" and trans_status not in {"completed", "human_reviewed", "not_needed"}
    trans_warn_str = (trans_res.get("uncertainty") or "").lower()
    translation_affects_decision = False
    if trans_uncertain and ("health issues" in trans_warn_str or "did not drink" in trans_warn_str or "buyer/seller" in trans_warn_str):
        # Structured symptoms field is missing/empty while machine translation mentioned health issues/returns
        if not symptoms_field and ("health" in (case.get("translated_description") or "").lower()):
            translation_affects_decision = True

    missing_items: List[str] = []
    missing_codes: List[str] = []
    if wrong_doc_files:
        missing_codes.append("wrong_document_type")
        missing_items.append(
            f"Incorrect document type uploaded ({', '.join(wrong_doc_files)} is a prior investigation report, not purchase proof)."
        )
    if not expiry_verified:
        missing_codes.append("readable_label")
        missing_items.append("Clear packaging label showing printed manufacturing/expiry date (not yet confirmed by OCR).")
    if not has_invoice:
        missing_codes.append("purchase_invoice")
        missing_items.append("Purchase invoice or receipt showing seller, date, and amount.")

    # Sufficiency for routine automated resolution requires at least readable packaging/expiry AND invoice (no wrong doc types)
    human_verified_count = sum(1 for ev in unique_evidences if ev.get("verification_status") in {"Verified", "Human Reviewed"})
    sufficient = (
        len(unique_evidences) > 0
        and readable_count > 0
        and (expiry_verified or human_verified_count > 0)
        and has_invoice
        and not wrong_doc_files
        and not integrity_failures
    )

    score = 0
    if product_present:
        score += 15
    if purchase_date_present:
        score += 10
    if batch_present:
        score += 10
    if unique_evidences:
        score += 15
    if readable_count > 0:
        score += 20
    if expiry_verified or readable_label:
        score += 15
    if has_invoice:
        score += 15

    return {
        "sufficient": sufficient,
        "completeness_score": min(100, score),
        "total_attachments": len(evidences),
        "unique_files": len(unique_evidences),
        "readable_count": readable_count,
        "expiry_verified": expiry_verified,
        "has_invoice": has_invoice,
        "invoice_amount": invoice_amount,
        "has_demo_fixture": has_demo_fixture,
        "integrity_ok": not bool(integrity_failures),
        "integrity_failures": integrity_failures,
        "serious_symptoms": serious_symptoms,
        "contamination_suspected": contamination_suspected,
        "prompt_injection_detected": prompt_injection_detected,
        "legal_or_reg_request": legal_or_reg_request,
        "spoilage_reported": spoilage_reported,
        "significant_contradictions": significant_contradictions,
        "mismatch_count": len(mismatches),
        "trans_uncertain": trans_uncertain,
        "translation_affects_decision": translation_affects_decision,
        "wrong_doc_files": wrong_doc_files,
        "missing_codes": missing_codes,
        "missing_items": missing_items,
        "missing_instructions": {
            "en": _format_missing_localized(missing_codes, "en"),
            "te": _format_missing_localized(missing_codes, "te"),
            "hi": _format_missing_localized(missing_codes, "hi"),
        },
        "duplicate_signals": int(dup_report.get("total_signals") or 0),
    }


def evaluate_autonomous_policy(
    case: Dict[str, Any],
    sufficiency: Dict[str, Any],
    expiry_eval: Dict[str, Any],
    risk_result: Dict[str, Any],
    critic_flags: List[str],
    policy: Dict[str, Any],
    failed_jobs_count: int = 0,
) -> Dict[str, Any]:
    """
    Deterministic policy-based decision engine selecting the exact next workflow action.
    Never lets raw LLM outputs authorize refunds, closures, or escalations directly.
    """
    esc_reasons: List[str] = []
    threshold = int(policy.get("escalation_risk_threshold", 70))
    risk_score = int(risk_result.get("score") or 0)
    risk_level = risk_result.get("risk_level") or "Low"

    # 1. Safety & exception escalation checks FIRST
    if policy.get("escalate_on_symptoms", True) and (sufficiency["serious_symptoms"] or risk_result.get("requires_urgent_review")):
        esc_reasons.append("Serious consumer-reported health symptoms require priority human review.")
    if risk_score >= threshold:
        esc_reasons.append(f"Risk score ({risk_score}/100, {risk_level}) meets or exceeds configured escalation threshold ({threshold}).")
    elif risk_level == "Critical":
        esc_reasons.append(f"Critical risk level ({risk_score}/100) requires mandatory priority human review.")
    if sufficiency["contamination_suspected"]:
        esc_reasons.append("Suspected physical or chemical contamination requires specialist human inspection.")
    if sufficiency["prompt_injection_detected"] or not sufficiency["integrity_ok"]:
        esc_reasons.append("Security or evidence integrity concern detected; mandatory human audit required.")
    if policy.get("escalate_on_contradictions", True) and sufficiency["significant_contradictions"]:
        esc_reasons.append(f"{sufficiency['mismatch_count']} significant evidence contradiction(s) require administrator verification.")
    if policy.get("escalate_on_uncertain_translation_if_decisive", True) and sufficiency["translation_affects_decision"]:
        esc_reasons.append("Non-English translation uncertainty affects symptom/safety facts; bilingual human review required.")
    if sufficiency["legal_or_reg_request"]:
        esc_reasons.append("Complaint involves regulatory/legal/compensation authorization requiring administrator action.")
    if failed_jobs_count >= int(policy.get("escalate_on_failed_jobs", 2)):
        esc_reasons.append(f"Repeated investigation failures ({failed_jobs_count}); manual review required.")

    max_ev_req = int(policy.get("max_auto_evidence_requests", 2))
    max_reinv = int(policy.get("max_auto_reinvestigations", 2))
    ev_req_cnt = int(case.get("auto_evidence_requests_count") or 0)
    reinv_cnt = int(case.get("auto_reinvestigations_count") or 0)

    if not policy.get("automation_enabled", True):
        return {
            "route": "HUMAN_REVIEW_REQUIRED",
            "target_status": "Human Review",
            "decision_label": "Manual Human Review (Automation Paused)",
            "reason": "Autonomous routing is currently paused by administrator policy.",
            "escalation_reasons": esc_reasons,
            "human_intervention_required": True,
            "refund_recommended": False,
            "replacement_recommended": False,
            "recommended_refund_amount": "",
            "refund_policy_note": "",
            "missing_codes": sufficiency["missing_codes"],
            "notify_consumer": True,
            "notify_admin": True,
        }

    # Any exception trigger routes safely to Human Review or Escalated (never auto-resolved)
    if esc_reasons:
        is_urgent = bool(sufficiency["serious_symptoms"] or risk_score >= threshold or sufficiency["contamination_suspected"] or sufficiency["prompt_injection_detected"])
        return {
            "route": "ESCALATE_HUMAN_REVIEW" if is_urgent else "HUMAN_REVIEW_REQUIRED",
            "target_status": "Human Review" if not sufficiency["contamination_suspected"] and risk_score < 75 else "Escalated",
            "decision_label": "Escalated for Human Review" if is_urgent else "Routed for Human Review",
            "reason": " ".join(esc_reasons),
            "escalation_reasons": esc_reasons,
            "human_intervention_required": True,
            "refund_recommended": False,
            "replacement_recommended": False,
            "recommended_refund_amount": "",
            "refund_policy_note": "",
            "missing_codes": sufficiency["missing_codes"],
            "notify_consumer": True,
            "notify_admin": True,
        }

    # 2. Insufficient evidence -> Request Additional Evidence automatically (within retry limit)
    if not sufficiency["sufficient"]:
        if ev_req_cnt >= max_ev_req or reinv_cnt >= max_reinv:
            cap_reason = (
                f"Evidence remained incomplete after automatic request limit ({ev_req_cnt}/{max_ev_req}); "
                "escalated for administrator review."
            )
            return {
                "route": "ESCALATE_HUMAN_REVIEW",
                "target_status": "Escalated",
                "decision_label": "Escalated (Evidence Retry Limit Reached)",
                "reason": cap_reason,
                "escalation_reasons": [cap_reason],
                "human_intervention_required": True,
                "refund_recommended": False,
                "replacement_recommended": False,
                "recommended_refund_amount": "",
                "refund_policy_note": "",
                "missing_codes": sufficiency["missing_codes"],
                "notify_consumer": True,
                "notify_admin": True,
            }

        if policy.get("auto_request_evidence", True):
            return {
                "route": "REQUEST_ADDITIONAL_EVIDENCE",
                "target_status": "Needs More Evidence",
                "decision_label": "Request Additional Evidence",
                "reason": sufficiency["missing_instructions"]["en"] or "Clearer supporting packaging label or purchase receipt is needed.",
                "localized_reasons": sufficiency["missing_instructions"],
                "escalation_reasons": [],
                "human_intervention_required": False,
                "refund_recommended": False,
                "replacement_recommended": False,
                "recommended_refund_amount": "",
                "refund_policy_note": "",
                "missing_codes": sufficiency["missing_codes"],
                "notify_consumer": True,
                "notify_admin": False,
            }

    # 3. Routine eligible complaint with verified sufficient evidence -> Auto-Propose Resolution
    if policy.get("auto_propose_resolution", True) and sufficiency["sufficient"]:
        is_expired = bool(expiry_eval.get("expired_before_purchase") or expiry_eval.get("expired_at_evaluation"))
        raw_desc = case.get("description") or ""
        safe_en = (
            case.get("human_translated_description")
            or (case.get("translated_description") if case.get("translation_status") == "completed" else "")
            or raw_desc
        ).lower()
        asks_refund = (
            "refund" in safe_en
            or "money" in safe_en
            or "రీఫండ్" in raw_desc
            or "డబ్బు" in raw_desc
            or "वापस" in raw_desc
            or "रिफंड" in raw_desc
        )
        asks_replacement = ("replace" in safe_en) and not asks_refund

        inv_amt = sufficiency.get("invoice_amount") or ""
        demo_tag = " (demonstration fixture — advisory only; no actual seller payment)" if sufficiency["has_demo_fixture"] else ""

        if is_expired and not asks_replacement:
            reason_en = (
                f"Packaging OCR confirmed expiry date {expiry_eval.get('evaluated_date')} "
                + (
                    f"({expiry_eval.get('days_expired_before_purchase')} day(s) before purchase on {case.get('purchase_date')}) "
                    if expiry_eval.get("days_expired_before_purchase")
                    else ""
                )
                + "and purchase invoice evidence was read without critical contradictions. Refund review is recommended."
                + (f" Validated invoice amount: {inv_amt}{demo_tag}." if inv_amt else "")
            )
            return {
                "route": "RECOMMEND_REFUND_REVIEW",
                "target_status": "Resolution Proposed",
                "decision_label": "Recommend Refund Review",
                "reason": reason_en,
                "escalation_reasons": [],
                "human_intervention_required": False,
                "refund_recommended": True,
                "replacement_recommended": False,
                "recommended_refund_amount": inv_amt,
                "refund_policy_note": (
                    f"Invoice-supported refund recommendation ({inv_amt}); advisory recommendation only — no automated payment occurs."
                    if inv_amt else "Advisory refund review recommendation; no invoice total extracted."
                ),
                "missing_codes": [],
                "notify_consumer": True,
                "notify_admin": False,
            }

        if asks_replacement or sufficiency["spoilage_reported"]:
            reason_en = (
                "Packaging label and purchase invoice were verified cleanly. "
                "Replacement review and food safety guidance are recommended while visual spoilage remains advisory."
            )
            return {
                "route": "RECOMMEND_REPLACEMENT_REVIEW",
                "target_status": "Resolution Proposed",
                "decision_label": "Recommend Replacement Review",
                "reason": reason_en,
                "escalation_reasons": [],
                "human_intervention_required": False,
                "refund_recommended": False,
                "replacement_recommended": True,
                "recommended_refund_amount": "",
                "refund_policy_note": "Advisory replacement review recommendation; seller fulfillment is external to this portal.",
                "missing_codes": [],
                "notify_consumer": True,
                "notify_admin": False,
            }

        return {
            "route": "PROVIDE_FOOD_SAFETY_GUIDANCE",
            "target_status": "Resolution Proposed",
            "decision_label": "Provide Food Safety Guidance",
            "reason": "Evidence checks completed with no acute safety flags; food safety and documentation guidance is proposed.",
            "escalation_reasons": [],
            "human_intervention_required": False,
            "refund_recommended": False,
            "replacement_recommended": False,
            "recommended_refund_amount": "",
            "refund_policy_note": "Informational guidance proposal.",
            "missing_codes": [],
            "notify_consumer": True,
            "notify_admin": False,
        }

    # 4. Safe fallback
    return {
        "route": "HUMAN_REVIEW_REQUIRED",
        "target_status": "Human Review",
        "decision_label": "Human Review Required",
        "reason": "Automated findings require administrator confirmation.",
        "escalation_reasons": esc_reasons,
        "human_intervention_required": True,
        "refund_recommended": False,
        "replacement_recommended": False,
        "recommended_refund_amount": "",
        "refund_policy_note": "",
        "missing_codes": sufficiency["missing_codes"],
        "notify_consumer": True,
        "notify_admin": True,
    }
