"""Duplicate & near-duplicate detection across SHA-256, perceptual image hash, text, and invoice references."""
import json
import re
from typing import Any, Dict, List, Optional

from backend.config import Config
from backend.models.database import get_connection
from backend.services.extraction_service import compute_dhash, hamming_distance_hex


def _tokenize(text: str) -> set:
    return set(re.findall(r"[a-z0-9\u0c00-\u0c7f\u0900-\u097f]{3,}", (text or "").lower()))


def _jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def deduplicate_evidences(evidences: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Collapse identical SHA-256 attachments within the same complaint into unique evidence items
    while preserving all original records for audit/display. Excludes consumer-withdrawn attachments from active scoring.
    Prefers Human Reviewed / Verified records over Pending Review when choosing the canonical item.
    """
    active_evidences = [ev for ev in evidences if ev.get("verification_status") != "Withdrawn"]
    withdrawn_items = [ev for ev in evidences if ev.get("verification_status") == "Withdrawn"]
    rank = {"Verified": 3, "Human Reviewed": 2}
    by_digest: Dict[str, List[Dict[str, Any]]] = {}
    for ev in active_evidences:
        key = ev.get("digest") or f"id:{ev.get('id')}"
        by_digest.setdefault(key, []).append(ev)

    unique_items: List[Dict[str, Any]] = []
    within_case_duplicates: List[Dict[str, Any]] = []
    for digest, grp in by_digest.items():
        ordered = sorted(
            grp,
            key=lambda x: (rank.get(x.get("verification_status"), 0), -int(x.get("id") or 0)),
            reverse=True,
        )
        canonical = ordered[0]
        unique_items.append(canonical)
        for dup in ordered[1:]:
            within_case_duplicates.append({
                "evidence_id": dup.get("id"),
                "duplicate_of_id": canonical.get("id"),
                "name": dup.get("name"),
                "digest": digest,
                "note": f"Identical SHA-256 file within same complaint (matches #{canonical.get('id')} {canonical.get('name')}). Excluded from repeated scoring.",
            })

    return {
        "unique_items": unique_items,
        "within_case_duplicates": within_case_duplicates,
        "withdrawn_items": withdrawn_items,
        "total_attachments": len(active_evidences),
        "unique_count": len(unique_items),
        "withdrawn_count": len(withdrawn_items),
    }


def analyze_duplicates(
    target_case_id: Optional[int] = None,
    text_threshold: Optional[float] = None,
    image_distance: Optional[int] = None,
) -> Dict[str, Any]:
    t_thresh = text_threshold if text_threshold is not None else Config.DUPLICATE_TEXT_THRESHOLD
    i_dist = image_distance if image_distance is not None else Config.DUPLICATE_IMAGE_DISTANCE

    with get_connection() as conn:
        cases = [dict(r) for r in conn.execute("SELECT * FROM cases ORDER BY id ASC").fetchall()]
        evidences = [dict(r) for r in conn.execute("SELECT * FROM evidence ORDER BY id ASC").fetchall()]

    # Ensure perceptual hashes exist for existing images if missing
    for e in evidences:
        if e.get("evidence_type") == "image" and not e.get("perceptual_hash"):
            fpath = Config.UPLOAD_DIR / e["path"]
            if fpath.is_file():
                e["perceptual_hash"] = compute_dhash(fpath)

    # 1. Exact SHA-256 duplicate groups across distinct cases
    by_digest: Dict[str, List[Dict[str, Any]]] = {}
    for e in evidences:
        by_digest.setdefault(e["digest"], []).append(e)

    exact_matches = []
    for digest, group in by_digest.items():
        case_ids = sorted({g["case_id"] for g in group})
        if len(case_ids) > 1:
            if target_case_id is None or target_case_id in case_ids:
                exact_matches.append({
                    "type": "exact_sha256",
                    "digest": digest,
                    "case_ids": case_ids,
                    "files": [{"evidence_id": g["id"], "case_id": g["case_id"], "name": g["name"]} for g in group],
                    "note": "Identical file SHA-256 across multiple cases. Review signal only — not proof of fraud.",
                })

    # 2. Perceptual image hash near-duplicates
    image_evs = [e for e in evidences if e.get("evidence_type") == "image" and e.get("perceptual_hash")]
    perceptual_matches = []
    seen_pairs = set()
    for i in range(len(image_evs)):
        for j in range(i + 1, len(image_evs)):
            a, b = image_evs[i], image_evs[j]
            if a["case_id"] == b["case_id"] or a["digest"] == b["digest"]:
                continue
            if target_case_id is not None and target_case_id not in (a["case_id"], b["case_id"]):
                continue
            dist = hamming_distance_hex(a["perceptual_hash"], b["perceptual_hash"])
            if dist <= i_dist:
                pair = tuple(sorted([a["id"], b["id"]]))
                if pair not in seen_pairs:
                    seen_pairs.add(pair)
                    perceptual_matches.append({
                        "type": "perceptual_image_hash",
                        "hamming_distance": dist,
                        "case_ids": sorted([a["case_id"], b["case_id"]]),
                        "files": [
                            {"evidence_id": a["id"], "case_id": a["case_id"], "name": a["name"]},
                            {"evidence_id": b["id"], "case_id": b["case_id"], "name": b["name"]},
                        ],
                        "note": f"Visually similar images (dHash distance {dist} <= {i_dist}). Review signal only.",
                    })

    # 3. Complaint text similarity
    text_matches = []
    for i in range(len(cases)):
        for j in range(i + 1, len(cases)):
            ca, cb = cases[i], cases[j]
            if target_case_id is not None and target_case_id not in (ca["id"], cb["id"]):
                continue
            ta = _tokenize(f"{ca.get('product', '')} {ca.get('description', '')}")
            tb = _tokenize(f"{cb.get('product', '')} {cb.get('description', '')}")
            sim = round(_jaccard(ta, tb), 3)
            if sim >= t_thresh and len(ta) >= 2 and len(tb) >= 2:
                text_matches.append({
                    "type": "text_similarity",
                    "similarity": sim,
                    "case_ids": [ca["id"], cb["id"]],
                    "products": [ca.get("product"), cb.get("product")],
                    "note": f"Complaint descriptions share {int(sim * 100)}% vocabulary overlap.",
                })

    # 4. Repeated invoice reference numbers
    by_invoice: Dict[str, List[Dict[str, Any]]] = {}
    for e in evidences:
        meta = json.loads(e.get("extracted_metadata_json") or "{}")
        inv_no = (meta.get("invoice_analysis") or {}).get("fields", {}).get("invoice_number", "").strip()
        if inv_no:
            by_invoice.setdefault(inv_no.lower(), []).append({"evidence_id": e["id"], "case_id": e["case_id"], "name": e["name"], "invoice_number": inv_no})

    invoice_matches = []
    for inv_key, items in by_invoice.items():
        cids = sorted({x["case_id"] for x in items})
        if len(cids) > 1:
            if target_case_id is None or target_case_id in cids:
                invoice_matches.append({
                    "type": "repeated_invoice_reference",
                    "invoice_number": items[0]["invoice_number"],
                    "case_ids": cids,
                    "files": items,
                    "note": "Same invoice number appears across multiple complaints. Review signal only.",
                })

    within_case_dups: List[Dict[str, Any]] = []
    evidence_counts = {"total_attachments": 0, "unique_files": 0}
    if target_case_id is not None:
        case_evs = [e for e in evidences if e["case_id"] == target_case_id]
        dedup_res = deduplicate_evidences(case_evs)
        within_case_dups = dedup_res["within_case_duplicates"]
        evidence_counts = {
            "total_attachments": dedup_res["total_attachments"],
            "unique_files": dedup_res["unique_count"],
        }

    return {
        "thresholds": {"text_similarity": t_thresh, "image_hamming_distance": i_dist},
        "exact_matches": exact_matches,
        "perceptual_matches": perceptual_matches,
        "text_matches": text_matches,
        "invoice_matches": invoice_matches,
        "within_case_duplicates": within_case_dups,
        "evidence_counts": evidence_counts,
        "total_signals": len(exact_matches) + len(perceptual_matches) + len(text_matches) + len(invoice_matches),
        "disclaimer": "Duplicate or similar evidence is an investigative review signal only and never automatic proof of fraud.",
    }
