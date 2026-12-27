"""Conversational multilingual AI Food Safety Assistant routes with SSE streaming."""
import json
from flask import Blueprint, Response, g, jsonify, request, stream_with_context

from backend.config import Config
from backend.middleware.auth import require_auth
from backend.middleware.security import wrap_untrusted_data
from backend.models.database import get_connection, transaction, utc_now_iso
from backend.models.repositories import CaseRepository
from backend.services.knowledge_service import retrieve_relevant_chunks
from backend.services.language_service import detect_language
from backend.services.llm_service import generate_chat, get_ollama_health, stream_chat

assistant_bp = Blueprint("assistant", __name__, url_prefix="/api/assistant")

SUGGESTED_QUESTIONS = [
    "What is the difference between 'Best Before' and 'Expiry Date' under FSSAI guidance?",
    "I noticed foul odor and swollen packaging in my dairy product. What should I do right now?",
    "What evidence should I preserve before filing a food safety complaint?",
    "నా ఆహార ప్యాకెట్ గడువు ముగిసింది, నేను ఏమి చేయాలి?",
    "मेरे खरीदे हुए दूध के पैकेट में बदबू आ रही है, क्या करूँ?",
]


def _prepare_assistant_context(user_id: str, user_role: str, message: str, case_id):
    case_ctx = None
    if case_id:
        c = CaseRepository.get_by_id(int(case_id))
        if c and (user_role == "admin" or c["owner"] == user_id):
            case_ctx = c

    lang_info = detect_language(message)
    chunks = retrieve_relevant_chunks(f"{message} {case_ctx['product'] if case_ctx else ''}", top_k=3)
    citations = [
        {"doc_id": ch["doc_id"], "title": ch["title"], "source": ch["source"], "category": ch["category"]}
        for ch in chunks
    ]

    kb_text = "\n\n".join(
        f"[{ch['title']} | Source: {ch['source']}]\n{ch['content']}" for ch in chunks
    ) or "No matching verified guidance entries."
    case_snippet = (
        f"Linked Case #{case_ctx['id']} ({case_ctx['tracking_id']}): Product='{case_ctx['product']}', "
        f"Status='{case_ctx['status']}', Risk='{case_ctx['risk']}', Expiry='{case_ctx.get('expiry_date') or 'unspecified'}'"
        if case_ctx else "No specific complaint linked."
    )
    prompt = (
        f"Reply in the user's language ({lang_info['language_name']}). "
        "Clearly distinguish general educational guidance from official regulatory references (FSSAI/WHO). "
        "Do NOT invent government helpline numbers, statutes, or laws. "
        "NEVER approve refunds, close complaints, modify case records, or make medical diagnoses.\n\n"
        f"Case Context: {case_snippet}\n\n"
        f"Verified Knowledge Base References:\n{kb_text}\n\n"
        + wrap_untrusted_data("user_question", message, max_len=3000)
    )
    return case_ctx, lang_info, chunks, citations, prompt


def _offline_fallback_reply(chunks, error_reason: str = "") -> str:
    prefix = (
        f"**Local AI model is unavailable right now** ({error_reason}).\n\n"
        if error_reason else "**Local Ollama AI is currently offline**, so here is direct guidance retrieved from the FoodGuard verified knowledge base:\n\n"
    )
    body = (
        "\n\n".join(f"### {c['title']}\n*Source: {c['source']}*\n\n{c['content']}" for c in chunks)
        or "Preserve packaging and purchase receipts, do not consume food showing spoilage or unusual odor, and submit a complaint for human administrator review."
    )
    return (
        prefix
        + body
        + "\n\n---\n*Distinction:* General guidance is separate from official FSSAI/WHO references. This assistant cannot approve refunds or modify case status."
    )


@assistant_bp.get("/messages")
@require_auth
def get_history():
    with get_connection() as conn:
        rows = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM assistant_messages WHERE user_id = ? ORDER BY id ASC LIMIT 100",
                (g.current_user["id"],),
            ).fetchall()
        ]
    for r in rows:
        try:
            r["citations"] = json.loads(r.get("citations_json") or "[]")
        except Exception:
            r["citations"] = []
    return jsonify({
        "messages": rows,
        "suggested_questions": SUGGESTED_QUESTIONS,
        "ollama": get_ollama_health(),
    })


@assistant_bp.delete("/messages")
@require_auth
def clear_history():
    with transaction() as conn:
        conn.execute("DELETE FROM assistant_messages WHERE user_id = ?", (g.current_user["id"],))
    return jsonify({"message": "Conversation cleared."})


@assistant_bp.post("/chat")
@require_auth
def chat_with_assistant():
    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "").strip()
    case_id = data.get("case_id")

    if not message:
        return jsonify({"error": "Message cannot be empty."}), 400
    if len(message) > 3000:
        return jsonify({"error": "Message is too long (max 3000 characters)."}), 400

    case_ctx, lang_info, chunks, citations, prompt = _prepare_assistant_context(
        g.current_user["id"], g.current_user["role"], message, case_id
    )

    now = utc_now_iso()
    with transaction() as conn:
        conn.execute(
            "INSERT INTO assistant_messages (user_id, case_id, role, content, citations_json, model_used, created_at) VALUES (?, ?, 'user', ?, '[]', '', ?)",
            (g.current_user["id"], case_ctx["id"] if case_ctx else None, message, now),
        )

    health = get_ollama_health()
    model_used = Config.OLLAMA_MODEL if health.get("ready") else "knowledge-retrieval-fallback"

    if health.get("ready"):
        try:
            reply = generate_chat(prompt)
        except Exception as exc:
            model_used = "knowledge-retrieval-fallback"
            reply = _offline_fallback_reply(chunks, str(exc))
    else:
        reply = _offline_fallback_reply(chunks)

    with transaction() as conn:
        conn.execute(
            "INSERT INTO assistant_messages (user_id, case_id, role, content, citations_json, model_used, created_at) VALUES (?, ?, 'assistant', ?, ?, ?, ?)",
            (
                g.current_user["id"],
                case_ctx["id"] if case_ctx else None,
                reply,
                json.dumps(citations, ensure_ascii=False),
                model_used,
                utc_now_iso(),
            ),
        )

    return jsonify({
        "reply": reply,
        "citations": citations,
        "detected_language": lang_info,
        "model_used": model_used,
    })


@assistant_bp.post("/chat/stream")
@require_auth
def chat_with_assistant_stream():
    """Server-Sent Events endpoint streaming tokens live from Ollama (with offline fallback)."""
    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "").strip()
    case_id = data.get("case_id")
    skip_user_save = bool(data.get("retry"))

    if not message:
        return jsonify({"error": "Message cannot be empty."}), 400
    if len(message) > 3000:
        return jsonify({"error": "Message is too long (max 3000 characters)."}), 400

    uid = g.current_user["id"]
    urole = g.current_user["role"]
    case_ctx, lang_info, chunks, citations, prompt = _prepare_assistant_context(uid, urole, message, case_id)

    if not skip_user_save:
        with transaction() as conn:
            conn.execute(
                "INSERT INTO assistant_messages (user_id, case_id, role, content, citations_json, model_used, created_at) VALUES (?, ?, 'user', ?, '[]', '', ?)",
                (uid, case_ctx["id"] if case_ctx else None, message, utc_now_iso()),
            )

    def generate_sse():
        health = get_ollama_health()
        full_tokens = []
        model_used = Config.OLLAMA_MODEL if health.get("ready") else "knowledge-retrieval-fallback"
        yield f"data: {json.dumps({'type': 'meta', 'citations': citations, 'model_used': model_used, 'detected_language': lang_info})}\n\n"

        if health.get("ready"):
            try:
                for tok in stream_chat(prompt):
                    full_tokens.append(tok)
                    yield f"data: {json.dumps({'type': 'token', 'token': tok})}\n\n"
            except Exception as exc:
                if not full_tokens:
                    model_used = "knowledge-retrieval-fallback"
                    fb = _offline_fallback_reply(chunks, str(exc))
                    full_tokens.append(fb)
                    yield f"data: {json.dumps({'type': 'token', 'token': fb})}\n\n"
        else:
            fb = _offline_fallback_reply(chunks)
            full_tokens.append(fb)
            yield f"data: {json.dumps({'type': 'token', 'token': fb})}\n\n"

        final_text = "".join(full_tokens).strip()
        if final_text:
            with transaction() as conn:
                conn.execute(
                    "INSERT INTO assistant_messages (user_id, case_id, role, content, citations_json, model_used, created_at) VALUES (?, ?, 'assistant', ?, ?, ?, ?)",
                    (uid, case_ctx["id"] if case_ctx else None, final_text, json.dumps(citations, ensure_ascii=False), model_used, utc_now_iso()),
                )
        yield f"data: {json.dumps({'type': 'done', 'model_used': model_used})}\n\n"

    return Response(stream_with_context(generate_sse()), mimetype="text/event-stream")
