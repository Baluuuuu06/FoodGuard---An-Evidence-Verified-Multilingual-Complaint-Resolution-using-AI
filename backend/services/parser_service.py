"""Deterministic parsers for expiry dates, structured invoices, and visual indicator checks."""
import datetime
import re
from typing import Any, Dict, List, Optional, Tuple


MONTH_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}


def parse_flexible_date(raw: str) -> Tuple[Optional[datetime.date], bool, str]:
    """
    Parse dates in ISO (YYYY-MM-DD), DD/MM/YYYY, DD-MM-YYYY, MM/DD/YYYY, Mon DD YYYY, or MM/YYYY.
    Returns (date_or_None, is_ambiguous, note).
    """
    text = (raw or "").strip()
    if not text:
        return None, False, "Empty date"

    # ISO YYYY-MM-DD or YYYY/MM/DD
    m = re.fullmatch(r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})", text)
    if m:
        try:
            return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3))), False, "ISO YYYY-MM-DD"
        except ValueError:
            return None, False, "Invalid ISO calendar date"

    # Numeric DD/MM/YYYY or DD-MM-YYYY (or ambiguous MM/DD/YYYY when both <= 12)
    m = re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})", text)
    if m:
        a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if y < 100:
            y += 2000
        ambiguous = (1 <= a <= 12) and (1 <= b <= 12) and (a != b)
        # Prefer DD/MM/YYYY (Indian/FSSAI standard) when day > 12 or ambiguous
        try:
            if a > 12:
                return datetime.date(y, b, a), False, "DD/MM/YYYY"
            if b > 12:
                return datetime.date(y, a, b), False, "MM/DD/YYYY"
            return datetime.date(y, b, a), ambiguous, "Parsed as DD/MM/YYYY (ambiguous with MM/DD/YYYY)" if ambiguous else "DD/MM/YYYY"
        except ValueError:
            return None, False, "Invalid day/month/year date"

    # Month name formats: 05 Dec 2026 or Dec 2026
    m = re.fullmatch(r"(\d{1,2})\s+([A-Za-z]{3,9})[,\s]+(\d{4})", text)
    if m and m.group(2).lower() in MONTH_MAP:
        try:
            return datetime.date(int(m.group(3)), MONTH_MAP[m.group(2).lower()], int(m.group(1))), False, "Named month date"
        except ValueError:
            return None, False, "Invalid named month date"

    m = re.fullmatch(r"([A-Za-z]{3,9})[-/\s]+(\d{4})", text)
    if m and m.group(1).lower() in MONTH_MAP:
        import calendar
        y = int(m.group(2))
        mo = MONTH_MAP[m.group(1).lower()]
        last_day = calendar.monthrange(y, mo)[1]
        return datetime.date(y, mo, last_day), True, "Month/Year only; interpreted as end of month — confirm exact day"

    m = re.fullmatch(r"(\d{2})[-/](\d{4})", text)
    if m:
        import calendar
        mo, y = int(m.group(1)), int(m.group(2))
        if 1 <= mo <= 12:
            last_day = calendar.monthrange(y, mo)[1]
            return datetime.date(y, mo, last_day), True, "MM/YYYY only; interpreted as end of month — confirm exact day"

    return None, False, "Unrecognized date format"


_COLUMN_HEADER_STOPWORDS = {
    "qty", "quantity", "amount", "inr", "price", "total", "date",
    "product", "item", "description", "no", "number", "batch", "lot", "rate",
}

_INVOICE_NO_STOPWORDS = {
    "text", "number", "no", "not", "date", "check", "verification", "analysis",
    "report", "details", "amount", "copy", "for", "of", "the", "is", "was",
    "missing", "available", "unknown", "none", "only", "pdf", "image", "or",
}


def classify_document_type(text: str, file_name: str = "", evidence_type: str = "other") -> Dict[str, Any]:
    """Deterministically classify uploaded evidence into invoice, packaging label, photo, voice, or prior FoodGuard report."""
    raw = (text or "").strip()
    low = raw.lower()
    fname_low = (file_name or "").lower()

    if evidence_type == "audio":
        return {"doc_type": "voice_complaint", "label": "Voice Complaint Audio", "reason": "Audio complaint recording."}

    # Check prior FoodGuard investigation report FIRST so its text is never parsed as purchase proof
    report_markers = (
        "foodguard ai — complaint resolution",
        "foodguard ai - complaint resolution",
        "executive investigation summary",
        "complete latest 11-stage investigation",
        "appendix: historical investigation runs",
        "critic warnings & unresolved uncertainties",
        "complaint & product details",
    )
    if sum(1 for m in report_markers if m in low) >= 2 or (
        "tracking id: fg-" in low and ("report" in fname_low or "investigation report" in low)
    ):
        return {
            "doc_type": "investigation_report",
            "label": "Previous FoodGuard Investigation Report (Wrong Document Type)",
            "reason": "File matches a FoodGuard AI complaint report, not a purchase invoice or packaging label.",
        }

    if not raw:
        return {
            "doc_type": "product_photo" if evidence_type == "image" else "unreadable_document",
            "label": "Product Photograph (No Printed Text)" if evidence_type == "image" else "Unreadable Document",
            "reason": "No printed text was extracted by OCR/PDF reader.",
        }

    invoice_hits = sum(
        1 for kw in ("invoice", "bill no", "tax invoice", "receipt", "grand total", "subtotal", "amount paid", "gstin", "purchase date")
        if kw in low
    )
    label_hits = sum(
        1 for kw in ("batch", "mfg", "manufactured", "exp.", "expiry", "best before", "use by", "net quantity", "mrp", "ingredients", "refrigerated")
        if kw in low
    )

    if evidence_type == "pdf" and invoice_hits >= 1 and ("total" in low or "amount" in low or "invoice" in low):
        return {
            "doc_type": "purchase_invoice",
            "label": "Purchase Invoice / Receipt",
            "reason": "Document contains invoice/billing markers.",
        }
    if label_hits >= 2:
        return {
            "doc_type": "packaging_label",
            "label": "Packaging / Expiry Label",
            "reason": "Contains batch/date/packaging label markers.",
        }
    if invoice_hits >= 2 and ("total" in low or "amount" in low):
        return {
            "doc_type": "purchase_invoice",
            "label": "Purchase Invoice / Receipt",
            "reason": "Contains billing/receipt markers.",
        }
    if label_hits == 1 or re.search(r"\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}", raw):
        return {
            "doc_type": "packaging_label",
            "label": "Packaging / Label Image",
            "reason": "Contains packaging or date stamp text.",
        }
    return {
        "doc_type": "product_photo" if evidence_type == "image" else "unclassified_document",
        "label": "Product Photo" if evidence_type == "image" else "General Document",
        "reason": "Readable text did not match standard invoice or expiry label structures.",
    }


def is_demo_fixture_text(text: str) -> bool:
    low = (text or "").lower()
    return any(
        marker in low
        for marker in (
            "demo only",
            "fictional test",
            "for foodguard ai software testing only",
            "synthetic test",
            "demo evidence",
        )
    )


def normalize_ocr_code(raw: str) -> str:
    """
    Normalize common OCR character confusions (e.g. BREADo01 -> BREAD001, MlLK002 -> MILK002)
    in alphanumeric batch/invoice codes while preserving the original raw value separately.
    """
    s = (raw or "").strip()
    if not s:
        return ""
    normalized = re.sub(r"(?<=[A-Za-z0-9\-_])[oO](?=[0-9])|(?<=[0-9])[oO](?=[A-Za-z0-9]|$)", "0", s)
    normalized = re.sub(r"(?<=[0-9])[lI](?=[0-9])|(?<=[0-9])[lI]$", "1", normalized)
    return normalized


def _ocr_canonical_key(code: str) -> str:
    """Collapse I / l / 1 and O / 0 ambiguities for tolerant equality comparison."""
    s = normalize_ocr_code(code).lower()
    s = s.replace("l", "i").replace("1", "i").replace("|", "i").replace("0", "o")
    return re.sub(r"[^a-z0-9]", "", s)


def codes_match_with_ocr_tolerance(a: str, b: str) -> Tuple[bool, bool]:
    """Return (matches, ocr_normalized_used) accounting for O/0 and I/l/1 OCR ambiguities."""
    ca = (a or "").strip().lower()
    cb = (b or "").strip().lower()
    if not ca or not cb:
        return False, False
    if ca == cb:
        return True, False
    na = normalize_ocr_code(a).lower()
    nb = normalize_ocr_code(b).lower()
    if na == nb:
        return True, True
    if _ocr_canonical_key(a) and _ocr_canonical_key(a) == _ocr_canonical_key(b):
        return True, True
    return False, False


def extract_expiry_fields(text: str) -> Dict[str, Any]:
    """Deterministically extract batch, mfg, expiry, best-before, use-by, and product hints from OCR/PDF text."""
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    joined = "\n".join(lines)

    def _find_date_after(patterns: List[str]) -> Optional[Dict[str, Any]]:
        for pat in patterns:
            m = re.search(pat, joined, re.IGNORECASE)
            if m:
                raw_val = m.group(1).strip()
                parsed, ambiguous, note = parse_flexible_date(raw_val)
                return {
                    "raw": raw_val,
                    "iso": parsed.isoformat() if parsed else None,
                    "ambiguous": ambiguous,
                    "note": note,
                }
        return None

    date_token = r"(\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}|\d{1,2}\s+[A-Za-z]{3,9}[,\s]+\d{4}|[A-Za-z]{3,9}[-/\s]+\d{4}|\d{2}[-/]\d{4})"

    mfg = _find_date_after([
        rf"(?:manufactured|mfg\.?(?:\s*date)?|pkd\.?(?:\s*date)?|packed)\s*[:\-]?\s*{date_token}"
    ])
    expiry = _find_date_after([
        rf"(?:expiry(?:\s*date)?|exp\.?(?:\s*date)?)\s*[:\-]?\s*{date_token}"
    ])
    best_before = _find_date_after([
        rf"(?:best\s*before|b\.?b\.?)\s*[:\-]?\s*{date_token}"
    ])
    use_by = _find_date_after([
        rf"(?:use\s*by)\s*[:\-]?\s*{date_token}"
    ])

    batch_match = re.search(
        r"(?:batch(?:\s*/\s*lot)?(?:\s*no\.?)?|lot(?:\s*no\.?)?)\s*[:\-]?\s*([A-Za-z0-9\-_/]{2,30})",
        joined,
        re.IGNORECASE,
    )
    batch_raw = batch_match.group(1).strip() if batch_match else ""
    if batch_raw.lower() in _COLUMN_HEADER_STOPWORDS:
        batch_raw = ""
    batch_number = normalize_ocr_code(batch_raw)

    # Product candidate: first non-banner line that isn't a metadata label
    product_hint = ""
    for ln in lines:
        low = ln.lower()
        if is_demo_fixture_text(ln) or "invoice" in low:
            continue
        if any(k in low for k in ("batch", "manufactured", "expiry", "mrp", "total", "date", "qty", "seller")):
            continue
        if len(ln) >= 3:
            product_hint = ln[:120]
            break

    return {
        "product_hint": product_hint,
        "batch_number": batch_number,
        "batch_number_raw": batch_raw,
        "is_demo_fixture": is_demo_fixture_text(joined),
        "manufacturing_date": mfg,
        "expiry_date": expiry,
        "best_before_date": best_before,
        "use_by_date": use_by,
        "raw_dates_found": re.findall(date_token, joined),
    }


def evaluate_expiry_status(
    expiry_str: Optional[str],
    user_confirmed_str: Optional[str] = None,
    purchase_str: Optional[str] = None,
    reference_date: Optional[datetime.date] = None,
) -> Dict[str, Any]:
    """Verify expiry status cleanly without assuming un-expired products are safe."""
    today = reference_date or datetime.date.today()
    chosen_raw = (user_confirmed_str or expiry_str or "").strip()
    parsed, ambiguous, note = parse_flexible_date(chosen_raw)

    if not parsed:
        return {
            "status": "Uncertain / Missing Date",
            "extracted_date": expiry_str or "",
            "user_confirmed_date": user_confirmed_str or "",
            "evaluated_date": None,
            "current_date": today.isoformat(),
            "days_difference": None,
            "ambiguous": bool(chosen_raw),
            "parse_note": note,
            "expired_at_evaluation": None,
            "expired_before_purchase": None,
            "safety_disclaimer": "Missing or unreadable expiry date requires manual label verification. Never assume safety without inspection.",
        }

    days_diff = (parsed - today).days
    expired_now = days_diff < 0

    expired_before_purchase = None
    days_expired_before_purchase = None
    if purchase_str:
        p_date, _, _ = parse_flexible_date(purchase_str)
        if p_date:
            expired_before_purchase = parsed < p_date
            if expired_before_purchase:
                days_expired_before_purchase = (p_date - parsed).days

    if expired_before_purchase:
        status = "Expired Before Purchase"
    elif expired_now:
        status = "Expired"
    elif days_diff <= 7:
        status = "Near Expiry (<=7 days)"
    else:
        status = "Not Past Expiry Date (Safety Not Guaranteed)"

    expiry_verified = bool((expiry_str or "").strip()) and not bool((user_confirmed_str or "").strip() and not (expiry_str or "").strip())
    expiry_source = "extracted_evidence" if (expiry_str or "").strip() else ("consumer_reported" if (user_confirmed_str or "").strip() else "none")

    return {
        "status": status,
        "extracted_date": expiry_str or "",
        "user_confirmed_date": user_confirmed_str or "",
        "evaluated_date": parsed.isoformat(),
        "current_date": today.isoformat(),
        "days_difference": days_diff,
        "days_expired_before_purchase": days_expired_before_purchase,
        "expiry_source": expiry_source,
        "expiry_verified": expiry_verified,
        "ambiguous": ambiguous and not bool(user_confirmed_str),
        "parse_note": note,
        "expired_at_evaluation": expired_now,
        "expired_before_purchase": expired_before_purchase,
        "safety_disclaimer": (
            "Passing an expiry date indicates potential non-compliance or spoilage risk. "
            "Not being past the printed expiry date does NOT establish that food is safe if stored improperly, damaged, or contaminated."
        ),
    }


def extract_invoice_fields(text: str, case_context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Extract structured invoice metadata from PDF/OCR text and compare with complaint details."""
    joined = (text or "").strip()
    if not joined:
        return {
            "readable": False,
            "fields": {},
            "mismatches": [],
            "missing_fields": ["invoice_number", "purchase_date", "seller_name", "product_name", "quantity", "total_amount"],
            "uncertain_fields": [],
            "note": "No readable text could be extracted from this invoice. Manual review required.",
        }

    lines = [ln.strip() for ln in joined.splitlines() if ln.strip()]
    non_header_lines = [
        ln for ln in lines
        if not re.search(r"\b(?:product|item|description)\b.*\b(?:qty|quantity|amount|price|batch)\b", ln, re.I)
    ]
    searchable_text = "\n".join(non_header_lines)

    def _search(patterns: List[str], text_src: str = searchable_text) -> str:
        for pat in patterns:
            m = re.search(pat, text_src, re.IGNORECASE | re.MULTILINE)
            if m:
                return m.group(1).strip()
        return ""

    inv_no = ""
    for pat in [
        r"(?:invoice(?:\s*no\.?|\s*number|\s*#)|bill\s*no\.?)\s*[:\-#]?\s*([A-Za-z0-9\-_/]{2,40})",
        r"\binvoice\s*[:\-]\s*([A-Za-z0-9\-_/]{2,40})",
    ]:
        for m in re.finditer(pat, searchable_text, re.IGNORECASE | re.MULTILINE):
            cand = m.group(1).strip()
            if cand.lower() in _INVOICE_NO_STOPWORDS or cand.lower() in _COLUMN_HEADER_STOPWORDS:
                continue
            if re.search(r"\d", cand) or "-" in cand or "/" in cand or len(cand) >= 4:
                inv_no = cand
                break
        if inv_no:
            break
    p_date_raw = _search([r"(?:purchase\s*date|invoice\s*date|bill\s*date|date)\s*[:\-]?\s*(\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4})"])
    p_date_parsed, p_ambig, _ = parse_flexible_date(p_date_raw)
    seller = _search([r"(?:seller|store|merchant|shop|vendor|sold\s*by)\s*[:\-]?\s*([^\n\r]{2,80})"])
    if not seller:
        for ln in non_header_lines:
            if any(k in ln.lower() for k in ("supermarket", "mart", "store", "bakery", "dairy", "traders", "groceries")):
                seller = ln[:80]
                break

    product = _search([r"^(?:product|item(?:\s*name)?|description)\s*[:\-]\s*([^\n\r]{2,100})"])
    batch_raw = _search([r"^(?:batch(?:\s*no\.?)?|lot(?:\s*no\.?)?)\s*[:\-]\s*([A-Za-z0-9\-_/]{2,30})"])
    qty = _search([r"^(?:qty|quantity)\s*[:\-]\s*([0-9]+(?:\s*[A-Za-z]+)?)"])
    price = _search([r"(?:unit\s*price|price|mrp|rate)\s*[:\-]?\s*((?:INR|Rs\.?|₹)?\s*[0-9]+(?:\.[0-9]{1,2})?)"])
    total = _search([r"(?:total(?:\s*amount)?|grand\s*total|net\s*amount|amount\s*paid)\s*[:\-]?\s*((?:INR|Rs\.?|₹)?\s*[0-9]+(?:\.[0-9]{1,2})?)"])

    for idx, ln in enumerate(lines):
        if re.search(r"\b(?:product|item|description)\b.*\b(?:qty|quantity|amount|price|batch)\b", ln, re.I):
            for row_ln in lines[idx + 1:idx + 4]:
                if re.match(r"^total\b", row_ln, re.I) or is_demo_fixture_text(row_ln):
                    continue
                m_row = re.match(
                    r"^(.+?)\s+([A-Za-z0-9\-_]*\d+[A-Za-z0-9\-_]*)\s+(\d+)\s+((?:INR|Rs\.?|₹)?\s*[0-9]+(?:\.[0-9]{1,2})?)$",
                    row_ln,
                    re.I,
                )
                if m_row:
                    if not product:
                        product = m_row.group(1).strip()
                    if not batch_raw:
                        batch_raw = m_row.group(2).strip()
                    if not qty:
                        qty = m_row.group(3).strip()
                    if not total:
                        total = m_row.group(4).strip()
                    break
            break

    if product.lower() in _COLUMN_HEADER_STOPWORDS or re.search(r"\bqty\b.*\bamount\b", product, re.I):
        product = ""
    if batch_raw.lower() in _COLUMN_HEADER_STOPWORDS:
        batch_raw = ""
    batch = normalize_ocr_code(batch_raw)

    raw_fields = {
        "invoice_number": inv_no,
        "purchase_date": p_date_raw,
        "seller_name": seller,
        "product_name": product,
        "batch_number": batch_raw,
        "quantity": qty,
        "unit_price": price,
        "total_amount": total,
    }
    fields = {
        "invoice_number": inv_no,
        "purchase_date": p_date_parsed.isoformat() if p_date_parsed else p_date_raw,
        "seller_name": seller,
        "product_name": product,
        "batch_number": batch,
        "quantity": qty,
        "unit_price": price,
        "total_amount": total,
    }

    missing = [k for k, v in fields.items() if not v and k != "batch_number"]
    uncertain: List[str] = []
    if p_ambig:
        uncertain.append("purchase_date (ambiguous DD/MM vs MM/DD format)")
    if batch_raw and batch and batch_raw != batch:
        uncertain.append(f"batch_number (OCR normalized '{batch_raw}' -> '{batch}')")

    mismatches: List[Dict[str, str]] = []
    if case_context:
        c_prod = (case_context.get("product") or "").strip().lower()
        if c_prod and product:
            c_tokens = {t for t in re.findall(r"[a-z0-9]{3,}", c_prod) if t not in {"sample", "pack", "food"}}
            i_tokens = {t for t in re.findall(r"[a-z0-9]{3,}", product.lower()) if t not in {"sample", "pack", "food"}}
            if c_tokens and i_tokens and not (c_tokens & i_tokens):
                mismatches.append({
                    "field": "product_name",
                    "complaint_value": case_context.get("product", ""),
                    "invoice_value": product,
                    "severity": "High",
                    "detail": "Product name on invoice does not match reported complaint product.",
                })
        c_batch = (case_context.get("batch_number") or "").strip()
        if c_batch and batch:
            matched, used_norm = codes_match_with_ocr_tolerance(c_batch, batch)
            if not matched:
                mismatches.append({
                    "field": "batch_number",
                    "complaint_value": c_batch,
                    "invoice_value": batch_raw or batch,
                    "severity": "Medium",
                    "detail": "Batch number on invoice differs from complaint entry.",
                })
            elif used_norm:
                uncertain.append(f"batch_number matched after OCR normalization ({batch_raw or batch} ~ {c_batch})")
        c_pdate = (case_context.get("purchase_date") or "").strip()
        if c_pdate and p_date_parsed:
            c_parsed, _, _ = parse_flexible_date(c_pdate)
            if c_parsed and c_parsed != p_date_parsed:
                mismatches.append({
                    "field": "purchase_date",
                    "complaint_value": c_parsed.isoformat(),
                    "invoice_value": p_date_parsed.isoformat(),
                    "severity": "Medium",
                    "detail": "Purchase date on invoice differs from date entered in complaint.",
                })
        c_seller = (case_context.get("seller_name") or "").strip().lower()
        if c_seller and seller and c_seller not in seller.lower() and seller.lower() not in c_seller:
            mismatches.append({
                "field": "seller_name",
                "complaint_value": case_context.get("seller_name", ""),
                "invoice_value": seller,
                "severity": "Low",
                "detail": "Seller name on invoice differs from complaint seller.",
            })

    return {
        "readable": True,
        "fields": fields,
        "raw_fields": raw_fields,
        "is_demo_fixture": is_demo_fixture_text(joined),
        "mismatches": mismatches,
        "missing_fields": missing,
        "uncertain_fields": uncertain,
        "note": "Extracted deterministically from invoice text. Missing or ambiguous values are never fabricated.",
    }
