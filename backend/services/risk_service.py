"""Calibrated, transparent deterministic food safety risk scoring engine."""
from typing import Any, Dict, List, Optional

from backend.config import Config

RISK_LEVELS = ["Low", "Moderate", "High", "Critical", "Insufficient evidence"]

SYMPTOM_SEVERE_KEYWORDS = {
    "hospital", "hospitalized", "unconscious", "anaphylaxis", "breathing",
    "blood", "poisoning", "severe vomiting", "severe diarrhea", "emergency",
    "ఆసుపత్రి", "విషం", "ఉబ్బసం", "అపస్మారక",
    "अस्पताल", "जहर", "सांस", "बेहोश", "खून",
}

SYMPTOM_MODERATE_KEYWORDS = {
    "vomiting", "diarrhea", "fever", "stomach", "nausea", "pain", "headache",
    "rash", "sick", "cramps", "allergic",
    "వాంతులు", "విరేచనాలు", "కడుపు", "నొప్పి", "వికారం", "జ్వరం",
    "उल्टी", "दस्त", "पेट", "दर्द", "मतली", "बुखार",
}

ACUTE_HAZARD_KEYWORDS = {
    "glass", "metal", "needle", "blade", "chemical", "kerosene", "bleach", "pesticide",
    "గాజు", "బ్లేడ్", "రసాయన",
    "कांच", "ब्लेड", "केमिकल", "कीटनाशक",
}

SPOILAGE_KEYWORDS = {
    "mold", "fungus", "maggot", "worm", "insect", "cockroach", "plastic",
    "rotten", "foul smell", "bad smell", "spoiled", "sour",
    "బూజు", "పురుగులు", "దుర్వాసన", "చెడిపోయిన",
    "फफूंद", "कीड़ा", "बदबू", "सड़ा", "खराब गंध",
}


def compute_deterministic_risk(
    case: Dict[str, Any],
    evidence_list: List[Dict[str, Any]],
    expiry_eval: Optional[Dict[str, Any]] = None,
    mismatches: Optional[List[Dict[str, Any]]] = None,
    duplicate_hits: int = 0,
) -> Dict[str, Any]:
    """
    Compute explainable deterministic risk score (0-100) and contributing factors.
    - Missing evidence alone never implies Critical risk.
    - Duplicate signals never add risk points or imply fraud.
    - Expired products alone do not imply a medical emergency.
    - User-reported symptoms remain clearly distinguished from verified medical findings.
    """
    score = 0
    factors: List[Dict[str, Any]] = []
    missing_info: List[str] = []

    desc = ((case.get("description") or "") + " " + (case.get("translated_description") or "")).lower()
    symptoms = (case.get("symptoms") or "").lower()
    combined_text = f"{desc} {symptoms}"
    category = (case.get("category") or "Other").lower()

    has_evidence = bool(evidence_list)
    readable_ev = 0
    if not has_evidence:
        missing_info.append("No supporting evidence files (label photo, invoice, or audio) attached.")
    else:
        readable_ev = sum(
            1 for e in evidence_list if e.get("extraction_status") in {"Extracted", "Relevant", "Partially Relevant", "Human Reviewed"}
        )
        if readable_ev == 0:
            missing_info.append("Attached evidence yielded no readable text or awaits manual visual inspection.")

    # 1. User-reported symptoms (clearly distinguished from clinical verification)
    sev_hits = sorted({kw for kw in SYMPTOM_SEVERE_KEYWORDS if kw in combined_text})
    mod_hits = sorted({kw for kw in SYMPTOM_MODERATE_KEYWORDS if kw in combined_text})
    if sev_hits:
        score += 45
        factors.append({
            "factor": "Severe User-Reported Symptoms (Unverified Medically)",
            "points": 45,
            "detail": f"Consumer reported acute terms ({', '.join(sev_hits[:5])}). Flagged for urgent human triage; not a clinical diagnosis.",
        })
    elif mod_hits:
        score += 25
        factors.append({
            "factor": "Moderate User-Reported Symptoms (Unverified Medically)",
            "points": 25,
            "detail": f"Consumer reported discomfort ({', '.join(mod_hits[:5])}). Requires human follow-up; not a clinical diagnosis.",
        })
    elif not symptoms.strip() or symptoms.strip().lower() in {"none", "nil", "no"}:
        missing_info.append("No adverse health symptoms reported.")

    # 2. Physical hazards vs general spoilage
    acute_haz = sorted({kw for kw in ACUTE_HAZARD_KEYWORDS if kw in combined_text})
    spoil_haz = sorted({kw for kw in SPOILAGE_KEYWORDS if kw in combined_text})
    if acute_haz:
        score += 30
        factors.append({
            "factor": "Reported Sharp or Chemical Foreign Hazard",
            "points": 30,
            "detail": f"Complaint mentions potential sharp/chemical hazard ({', '.join(acute_haz[:5])}). Requires immediate physical preservation.",
        })
    elif spoil_haz:
        score += 20
        factors.append({
            "factor": "Reported Visible Spoilage / Odor / Pest",
            "points": 20,
            "detail": f"Complaint mentions spoilage indicators ({', '.join(spoil_haz[:5])}). Requires visual/human verification.",
        })

    # 3. Expiry date findings (non-emergency unless paired with severe health risk)
    if expiry_eval:
        if expiry_eval.get("expired_before_purchase"):
            score += 20
            factors.append({
                "factor": "Sold Past Printed Expiry Date",
                "points": 20,
                "detail": f"Evaluated expiry ({expiry_eval.get('evaluated_date')}) precedes purchase date. Commercial non-compliance indicator; not by itself a medical emergency.",
            })
        elif expiry_eval.get("expired_at_evaluation"):
            score += 12
            factors.append({
                "factor": "Past Printed Expiry Date",
                "points": 12,
                "detail": f"Evaluated expiry ({expiry_eval.get('evaluated_date')}) is in the past.",
            })
        elif expiry_eval.get("status") == "Uncertain / Missing Date":
            missing_info.append("Verified expiry date is missing or ambiguous.")
    else:
        missing_info.append("No expiry verification performed yet.")

    # 4. High-perishability / sensitive consumer category
    if any(k in category for k in ("baby", "infant")):
        score += 15
        factors.append({
            "factor": "Vulnerable Consumer Category (Infant/Baby Food)",
            "points": 15,
            "detail": f"Category '{case.get('category')}' warrants heightened triage priority.",
        })
    elif any(k in category for k in ("dairy", "milk", "meat", "poultry", "seafood", "prepared")):
        score += 8
        factors.append({
            "factor": "Perishable Food Category",
            "points": 8,
            "detail": f"Category '{case.get('category')}' has elevated cold-chain/spoilage sensitivity.",
        })

    # 5. Evidence-to-complaint mismatches (minor integrity note, not medical risk)
    if mismatches:
        score += 5
        factors.append({
            "factor": "Evidence-to-Complaint Metadata Mismatch",
            "points": 5,
            "detail": f"{len(mismatches)} field mismatch(es) require manual clarification.",
        })

    # 6. Duplicate signal (0 points, advisory only)
    if duplicate_hits > 0:
        factors.append({
            "factor": "Repeated Evidence Signal (Advisory Only)",
            "points": 0,
            "detail": f"{duplicate_hits} file(s) match hashes/similarity in other cases. Not proof of fraud; adds 0 risk points.",
        })

    score = min(100, score)
    has_emergency_trigger = bool(sev_hits or acute_haz)

    # Cap non-emergency complaints at High unless severe symptoms or sharp/chemical hazards exist
    if (not has_evidence or readable_ev == 0) and score < Config.RISK_THRESHOLD_MODERATE and not has_emergency_trigger:
        risk_level = "Insufficient evidence"
    elif score >= Config.RISK_THRESHOLD_CRITICAL and has_emergency_trigger:
        risk_level = "Critical"
    elif score >= Config.RISK_THRESHOLD_HIGH or (score >= Config.RISK_THRESHOLD_CRITICAL and not has_emergency_trigger):
        risk_level = "High"
    elif score >= Config.RISK_THRESHOLD_MODERATE:
        risk_level = "Moderate"
    elif not has_evidence and score == 0:
        risk_level = "Insufficient evidence"
    else:
        risk_level = "Low"

    requires_urgent = risk_level == "Critical" or bool(sev_hits or acute_haz)

    return {
        "risk_level": risk_level,
        "score": score,
        "thresholds": {
            "moderate": Config.RISK_THRESHOLD_MODERATE,
            "high": Config.RISK_THRESHOLD_HIGH,
            "critical": Config.RISK_THRESHOLD_CRITICAL,
        },
        "has_emergency_trigger": has_emergency_trigger,
        "factors": factors,
        "missing_info": missing_info,
        "requires_urgent_review": requires_urgent,
        "disclaimer": (
            "Risk score is a deterministic, explainable triage indicator based on complaint text and available evidence. "
            "User-reported symptoms are not verified medical diagnoses, and expired items alone do not imply medical emergencies."
        ),
    }
