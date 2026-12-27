"""Lightweight knowledge base management, chunking, RAG retrieval, and verified awareness guides."""
import io
import json
import math
import re
from typing import Any, Dict, List, Optional

from backend.models.database import get_connection, transaction, utc_now_iso


VERIFIED_AWARENESS_TOPICS = [
    {
        "id": "expiry-dates",
        "title": "Expiry, Use-By, and Best-Before Dates",
        "category": "Labeling & Dates",
        "source_name": "FSSAI Labelling & Display Regulations",
        "source_url": "https://www.fssai.gov.in/",
        "is_regulatory": True,
        "summary": "'Use By' or 'Expiry Date' marks the date after which food should not be sold or eaten for safety reasons. 'Best Before' indicates optimal quality; however, un-expired food can still be unsafe if packaging is damaged or improperly stored.",
        "tips": [
            "Always check manufacturing, best-before, and expiry dates together.",
            "Look for tampered, smudged, or re-stickered date labels.",
            "Do not consume perishable food if packaging is swollen or leaking even before the printed expiry date.",
        ],
    },
    {
        "id": "food-hygiene",
        "title": "WHO Five Keys to Safer Food",
        "category": "Food Hygiene & Storage",
        "source_name": "World Health Organization (WHO)",
        "source_url": "https://www.who.int/activities/promoting-safe-food-handling",
        "is_regulatory": False,
        "summary": "Educational guidance from WHO: keep clean, separate raw and cooked foods, cook thoroughly, keep food at safe temperatures, and use safe water and raw materials.",
        "tips": [
            "Refrigerate dairy, meat, and cooked leftovers promptly below 5°C.",
            "Avoid cross-contamination between raw produce/meats and ready-to-eat foods.",
            "Discard food showing unusual discoloration, foul odor, or visible mold-like growth.",
        ],
    },
    {
        "id": "packaging-damage",
        "title": "Packaging Integrity & Foreign Material",
        "category": "Packaging Safety",
        "source_name": "FoodGuard Consumer Guidance",
        "source_url": "https://foscos.fssai.gov.in/",
        "is_regulatory": False,
        "summary": "Bulging cans, torn vacuum seals, broken tamper-evident caps, and moisture inside dry goods increase spoilage risk.",
        "tips": [
            "Inspect seals and tamper bands before opening.",
            "Take clear photos of damaged packaging and batch codes before discarding.",
            "Keep the physical wrapper and purchase receipt for complaint verification.",
        ],
    },
    {
        "id": "complaint-procedure",
        "title": "Consumer Complaint & Evidence Preservation",
        "category": "Consumer Procedures",
        "source_name": "FSSAI Food Safety Connect",
        "source_url": "https://foscos.fssai.gov.in/consumergrievance",
        "is_regulatory": True,
        "summary": "Official complaints require clear product details, batch/lot info, purchase receipt, and honest description. FoodGuard AI assists with documentation and triage, while formal regulatory escalation requires authorized submission.",
        "tips": [
            "Preserve the purchase invoice/bill showing seller name and date.",
            "Upload clear images of the product label and defect.",
            "Seek immediate medical attention if severe symptoms occur after consumption.",
        ],
    },
]


def _tokenize(text: str) -> List[str]:
    return re.findall(r"[a-z0-9\u0c00-\u0c7f\u0900-\u097f]{2,}", (text or "").lower())


def _chunk_text(text: str, chunk_size: int = 500, overlap: int = 80) -> List[str]:
    clean = (text or "").strip()
    if not clean:
        return []
    if len(clean) <= chunk_size:
        return [clean]
    chunks: List[str] = []
    start = 0
    while start < len(clean):
        end = min(len(clean), start + chunk_size)
        chunks.append(clean[start:end].strip())
        if end == len(clean):
            break
        start = max(0, end - overlap)
    return chunks


def list_documents(status: Optional[str] = None, search: str = "") -> List[Dict[str, Any]]:
    clauses = ["1=1"]
    params: List[Any] = []
    if status:
        clauses.append("status = ?")
        params.append(status)
    if search.strip():
        like = f"%{search.strip()}%"
        clauses.append("(title LIKE ? OR body LIKE ? OR source LIKE ? OR category LIKE ?)")
        params.extend([like, like, like, like])
    with get_connection() as conn:
        docs = [
            dict(r)
            for r in conn.execute(
                f"SELECT * FROM knowledge WHERE {' AND '.join(clauses)} ORDER BY id DESC", params
            ).fetchall()
        ]
        for d in docs:
            d["versions"] = [
                dict(v)
                for v in conn.execute(
                    "SELECT version, title, source, edited_by, created_at FROM knowledge_versions WHERE doc_id = ? ORDER BY version DESC",
                    (d["id"],),
                ).fetchall()
            ]
        return docs


def create_document(
    title: str,
    body: str,
    source: str,
    category: str,
    actor_id: str,
) -> int:
    now = utc_now_iso()
    chunks = _chunk_text(body)
    with transaction() as conn:
        cur = conn.execute(
            """
            INSERT INTO knowledge (title, body, source, category, version, status, created_by, created_at, updated_at)
            VALUES (?, ?, ?, ?, 1, 'Active', ?, ?, ?)
            """,
            (title.strip(), body.strip(), source.strip(), category.strip() or "General", actor_id, now, now),
        )
        doc_id = int(cur.lastrowid)
        conn.execute(
            "INSERT INTO knowledge_versions (doc_id, version, title, body, source, edited_by, created_at) VALUES (?, 1, ?, ?, ?, ?, ?)",
            (doc_id, title.strip(), body.strip(), source.strip(), actor_id, now),
        )
        for idx, ch in enumerate(chunks):
            conn.execute(
                "INSERT INTO knowledge_chunks (doc_id, chunk_index, content, tokens_json) VALUES (?, ?, ?, ?)",
                (doc_id, idx, ch, json.dumps(sorted(set(_tokenize(ch))), ensure_ascii=False)),
            )
        return doc_id


def update_document(
    doc_id: int,
    title: Optional[str] = None,
    body: Optional[str] = None,
    source: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    actor_id: str = "admin",
) -> bool:
    now = utc_now_iso()
    with transaction() as conn:
        row = conn.execute("SELECT * FROM knowledge WHERE id = ?", (doc_id,)).fetchone()
        if not row:
            return False
        next_title = title.strip() if title is not None else row["title"]
        next_body = body.strip() if body is not None else row["body"]
        next_source = source.strip() if source is not None else row["source"]
        next_cat = category.strip() if category is not None else row["category"]
        next_status = status if status in {"Active", "Archived"} else row["status"]
        next_ver = int(row["version"] or 1) + (1 if body is not None or title is not None else 0)

        conn.execute(
            """
            UPDATE knowledge
            SET title = ?, body = ?, source = ?, category = ?, status = ?, version = ?, updated_at = ?
            WHERE id = ?
            """,
            (next_title, next_body, next_source, next_cat, next_status, next_ver, now, doc_id),
        )
        if next_ver > int(row["version"] or 1):
            conn.execute(
                "INSERT INTO knowledge_versions (doc_id, version, title, body, source, edited_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (doc_id, next_ver, next_title, next_body, next_source, actor_id, now),
            )
            conn.execute("DELETE FROM knowledge_chunks WHERE doc_id = ?", (doc_id,))
            for idx, ch in enumerate(_chunk_text(next_body)):
                conn.execute(
                    "INSERT INTO knowledge_chunks (doc_id, chunk_index, content, tokens_json) VALUES (?, ?, ?, ?)",
                    (doc_id, idx, ch, json.dumps(sorted(set(_tokenize(ch))), ensure_ascii=False)),
                )
        return True


def extract_text_from_knowledge_upload(filename: str, data: bytes) -> str:
    lower = filename.lower()
    if lower.endswith(".txt"):
        return data.decode("utf-8", errors="replace").strip()
    if lower.endswith(".pdf"):
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        return "\n".join((p.extract_text() or "").strip() for p in reader.pages).strip()
    raise ValueError("Knowledge upload supports .txt and .pdf files only.")


def retrieve_relevant_chunks(query: str, top_k: int = 4) -> List[Dict[str, Any]]:
    """Lightweight TF/BM25-style retrieval suited for low-RAM machines."""
    q_tokens = set(_tokenize(query))
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT kc.id AS chunk_id, kc.doc_id, kc.chunk_index, kc.content, kc.tokens_json,
                   k.title, k.source, k.category, k.version
            FROM knowledge_chunks kc
            JOIN knowledge k ON k.id = kc.doc_id
            WHERE k.status = 'Active'
            """
        ).fetchall()

    if not rows:
        return []

    scored: List[Dict[str, Any]] = []
    num_docs = len(rows)
    df: Dict[str, int] = {}
    doc_tokens_list = []
    for r in rows:
        toks = set(json.loads(r["tokens_json"] or "[]")) or set(_tokenize(r["content"]))
        doc_tokens_list.append(toks)
        for t in toks:
            df[t] = df.get(t, 0) + 1

    for r, toks in zip(rows, doc_tokens_list):
        if not q_tokens:
            score = 0.1
        else:
            overlap = q_tokens & toks
            score = sum(math.log((num_docs + 1) / (df.get(t, 0) + 1)) + 1.0 for t in overlap)
        if score > 0 or not q_tokens:
            scored.append({
                "doc_id": r["doc_id"],
                "chunk_id": r["chunk_id"],
                "title": r["title"],
                "source": r["source"],
                "category": r["category"],
                "version": r["version"],
                "content": r["content"],
                "score": round(score, 3),
            })

    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:top_k]
