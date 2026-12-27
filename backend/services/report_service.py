"""Multilingual shaped PDF resolution report and safe CSV export service."""
import csv
import html
import io
import json
import os
import re
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from backend.middleware.security import sanitize_csv_cell
from backend.services.duplicate_service import deduplicate_evidences
from backend.services.summary_service import build_consumer_investigation_summary


def generate_cases_csv(cases: List[Dict[str, Any]]) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow([
        "Case ID", "Tracking ID", "Owner", "Product", "Brand", "Category",
        "Batch Number", "Purchase Date", "Expiry Date", "Language", "Status",
        "Priority", "Risk Level", "Risk Score", "Resolution Decision",
        "Description", "Translated Description", "Created At",
    ])
    for c in cases:
        row = [
            c.get("id"), c.get("tracking_id"), c.get("owner"), c.get("product"),
            c.get("brand"), c.get("category"), c.get("batch_number"),
            c.get("purchase_date"), c.get("expiry_date"),
            c.get("detected_language") or c.get("language"), c.get("status"),
            c.get("priority"), c.get("risk"), c.get("risk_score"),
            c.get("resolution_decision"), c.get("description"),
            c.get("translated_description"), c.get("created"),
        ]
        writer.writerow([sanitize_csv_cell(v) for v in row])
    return out.getvalue().encode("utf-8-sig")


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def _sanitize_agent_text(text: str, include_admin_internal: bool) -> str:
    if include_admin_internal:
        return text or ""
    cleaned = re.sub(r"LLM (?:Cross-Check|Critic Audit)\s*\([^)]+\):\s*", "", text or "")
    return cleaned.strip()


def _build_report_html(
    case: Dict[str, Any],
    evidences: List[Dict[str, Any]],
    logs: List[Dict[str, Any]],
    risk_record: Dict[str, Any],
    resolutions: List[Dict[str, Any]],
    status_history: List[Dict[str, Any]],
    include_admin_internal: bool = False,
) -> str:
    cid = int(case.get("id") or 0)
    summary = build_consumer_investigation_summary(cid, lang="en") if cid else None
    dedup = deduplicate_evidences(evidences)
    unique_evs = dedup["unique_items"]
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    tracking_label = case.get("tracking_id") or f"FG-{cid}"

    # Separate latest run logs from historical appendix runs
    runs_by_job: Dict[Any, List[Dict[str, Any]]] = {}
    for lg in logs:
        runs_by_job.setdefault(lg.get("job_id"), []).append(lg)
    ordered_jids = sorted(runs_by_job.keys(), key=lambda x: (x is not None, x or 0), reverse=True)
    latest_jid = ordered_jids[0] if ordered_jids else None
    latest_logs = runs_by_job.get(latest_jid, []) if ordered_jids else []
    historical_jids = ordered_jids[1:]

    # Parse risk factors
    factors: List[Dict[str, Any]] = []
    if risk_record:
        try:
            factors = json.loads(risk_record.get("factors_json") or "[]")
        except Exception:
            factors = []

    exp_info = (summary or {}).get("evidence_verification", {}).get("expiry", {})
    inv_info = (summary or {}).get("evidence_verification", {}).get("invoice", {})
    dup_info = (summary or {}).get("evidence_verification", {}).get("duplicates", {})
    admin_rev = (summary or {}).get("administrator_review", {})
    critic_warnings = (summary or {}).get("uncertainty_and_limitations", [])

    # Build HTML tables safely
    ev_rows_html = ""
    for ev in unique_evs:
        ev_rows_html += (
            f"<tr>"
            f"<td>{_esc(ev.get('name'))}</td>"
            f"<td>{_esc(ev.get('evidence_type'))}</td>"
            f"<td>{_esc(ev.get('extraction_status'))}</td>"
            f"<td>{_esc(ev.get('verification_status'))}</td>"
            f"<td class='mono'>{_esc((ev.get('digest') or '')[:16])}...</td>"
            f"</tr>"
        )
    if not ev_rows_html:
        ev_rows_html = "<tr><td colspan='5' class='muted'>No evidence files attached.</td></tr>"

    factor_rows_html = "".join(
        f"<tr><td>{_esc(f.get('factor'))}</td><td class='num'>+{_esc(f.get('points'))}</td><td>{_esc(f.get('detail') or f.get('reason') or '')}</td></tr>"
        for f in factors
    ) or "<tr><td colspan='3' class='muted'>No calibrated risk factors triggered.</td></tr>"

    stage_rows_html = ""
    for idx, lg in enumerate(latest_logs, 1):
        res_txt = _sanitize_agent_text(lg.get("result") or "", include_admin_internal)
        meta_col = f"{_esc(lg.get('status') or 'Completed')} ({_esc(lg.get('duration_ms') or 0)} ms)"
        if include_admin_internal and lg.get("model_used"):
            meta_col += f"<br><span class='muted'>{_esc(lg.get('model_used'))}</span>"
        stage_rows_html += (
            f"<tr>"
            f"<td>{idx}. {_esc(lg.get('agent'))}</td>"
            f"<td>{meta_col}</td>"
            f"<td>{_esc(res_txt)}</td>"
            f"</tr>"
        )
    if not stage_rows_html:
        stage_rows_html = "<tr><td colspan='3' class='muted'>No investigation stages recorded yet.</td></tr>"

    res_rows_html = "".join(
        f"<tr>"
        f"<td>{_esc(r.get('decision'))}</td>"
        f"<td>{_esc(r.get('reviewer_id'))}</td>"
        f"<td>{'Yes (Review)' if r.get('refund_recommended') else 'No'} / {'Yes (Review)' if r.get('replacement_recommended') else 'No'}</td>"
        f"<td>{_esc(r.get('reason'))}</td>"
        f"<td class='mono'>{_esc(r.get('created_at'))}</td>"
        f"</tr>"
        for r in resolutions
    ) or "<tr><td colspan='5' class='muted'>Pending authorized administrator decision.</td></tr>"

    hist_rows_html = "".join(
        f"<tr><td class='mono'>{_esc(h.get('created_at'))}</td><td>{_esc(h.get('new_status'))}</td><td>{_esc(h.get('changed_by'))}</td><td>{_esc(h.get('remarks'))}</td></tr>"
        for h in status_history
    )

    appendix_html = ""
    if historical_jids:
        blocks = []
        for h_jid in historical_jids:
            h_logs = runs_by_job[h_jid]
            rows = "".join(
                f"<tr><td>{_esc(lg.get('agent'))}</td><td>{_esc(lg.get('status'))}</td><td>{_esc(_sanitize_agent_text(lg.get('result') or '', include_admin_internal))}</td></tr>"
                for lg in h_logs
            )
            blocks.append(f"<h4>Historical Run (Job #{_esc(h_jid)})</h4><table><thead><tr><th style='width:24%'>Agent</th><th style='width:14%'>Status</th><th>Findings</th></tr></thead><tbody>{rows}</tbody></table>")
        appendix_html = f"<div class='section page-break'><h2>Appendix: Historical Investigation Runs</h2>{''.join(blocks)}</div>"

    ai_trans = case.get("translated_description") or ""
    human_trans = case.get("human_translated_description") or ""
    consumer_resp = admin_rev.get("consumer_response") or {}

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>FoodGuard AI Report — {_esc(tracking_label)}</title>
<style>
  @page {{ size: A4; margin: 18mm 14mm 18mm 14mm; }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: 'Nirmala UI', 'Gautami', 'Mangal', 'Noto Sans Telugu', 'Noto Sans Devanagari', 'Segoe UI', Arial, sans-serif;
    font-size: 9.5pt;
    line-height: 1.45;
    color: #0f172a;
    margin: 0;
  }}
  .header-banner {{
    border-bottom: 2px solid #059669;
    padding-bottom: 10px;
    margin-bottom: 14px;
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
  }}
  .brand-title {{ font-size: 16pt; font-weight: 700; color: #065f46; margin: 0; }}
  .brand-sub {{ font-size: 8.5pt; color: #475569; margin: 2px 0 0 0; }}
  .meta-right {{ text-align: right; font-size: 8.5pt; color: #334155; }}
  .pill-row {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }}
  .pill {{
    background: #ecfdf5; border: 1px solid #a7f3d0; color: #065f46;
    padding: 4px 9px; border-radius: 6px; font-size: 8.5pt; font-weight: 600;
  }}
  .section {{ margin-bottom: 14px; }}
  .page-break {{ page-break-before: always; }}
  h2 {{
    font-size: 11pt; color: #0f5132; border-left: 3px solid #10b981;
    padding-left: 8px; margin: 14px 0 6px 0; page-break-after: avoid;
  }}
  h4 {{ font-size: 9.5pt; color: #1e293b; margin: 10px 0 4px 0; page-break-after: avoid; }}
  table {{
    width: 100%; border-collapse: collapse; table-layout: fixed; margin-bottom: 8px;
  }}
  th, td {{
    border: 1px solid #cbd5e1; padding: 6px 7px; text-align: left; vertical-align: top;
    word-break: break-word; overflow-wrap: anywhere; font-size: 8.5pt;
  }}
  th {{ background: #f1f5f9; color: #0f172a; font-weight: 700; }}
  tr {{ page-break-inside: avoid; }}
  .card {{
    border: 1px solid #cbd5e1; background: #f8fafc; border-radius: 6px;
    padding: 9px 11px; margin-bottom: 8px; page-break-inside: avoid;
    word-break: break-word; overflow-wrap: anywhere;
  }}
  .warn {{ background: #fffbeb; border-color: #fcd34d; }}
  .mono {{ font-family: Consolas, monospace; font-size: 8pt; }}
  .num {{ text-align: center; font-weight: 700; }}
  .muted {{ color: #64748b; font-size: 8pt; }}
  ul {{ margin: 4px 0 4px 18px; padding: 0; }}
  li {{ margin-bottom: 2px; font-size: 8.5pt; }}
</style>
</head>
<body>
  <div class="header-banner">
    <div>
      <div class="brand-title">FoodGuard AI — Complaint Resolution &amp; Investigation Report</div>
      <div class="brand-sub">Intelligent Food Safety &amp; Complaint Resolution · Smarter Investigations. Safer Food. Trusted Resolutions.</div>
    </div>
    <div class="meta-right">
      <div><strong>Tracking ID:</strong> {_esc(tracking_label)}</div>
      <div><strong>Generated:</strong> {_esc(generated_at)}</div>
    </div>
  </div>

  <div class="pill-row">
    <span class="pill">Case #{_esc(cid)}</span>
    <span class="pill">Status: {_esc(case.get('status'))}</span>
    <span class="pill">Risk: {_esc(case.get('risk'))} ({_esc(case.get('risk_score', 0))}/100)</span>
    <span class="pill">Unique Evidence: {dedup['unique_count']} / {dedup['total_attachments']} attachments</span>
  </div>

  <div class="section">
    <h2>1. Consumer Outcome &amp; Action Summary</h2>
    <div class="card">
      <div><strong>Current Complaint Outcome:</strong> {_esc(((summary or {}).get('complaint_outcome') or {}).get('headline') or case.get('status'))} — {_esc(((summary or {}).get('complaint_outcome') or {}).get('explanation') or (summary or {}).get('simple_complaint_analysis') or '')}</div>
      <div style="margin-top:5px;"><strong>Verified Findings:</strong></div>
      <ul>{"".join(f"<li>{_esc(v)}</li>" for v in (((summary or {}).get('evidence_buckets') or {}).get('verified') or [])) or "<li>No verified packaging or invoice facts confirmed yet.</li>"}</ul>
      <div style="margin-top:5px;"><strong>Unverified / Missing Information:</strong></div>
      <ul>{"".join(f"<li>{_esc(m)}</li>" for m in ((((summary or {}).get('evidence_buckets') or {}).get('missing') or []) + (((summary or {}).get('evidence_buckets') or {}).get('uncertain') or []))[:5]) or "<li>None.</li>"}</ul>
      <div style="margin-top:5px;"><strong>Reason for Current Decision:</strong> {_esc(admin_rev.get('administrator_remarks') or case.get('auto_decision_reason') or admin_rev.get('decision_reason') or 'Investigation checks evaluated deterministic evidence.')}</div>
      <div style="margin-top:5px;"><strong>Recommended Resolution:</strong>
        <span>AI Policy Decision (Advisory): {_esc((summary or {}).get('ai_recommendation', {}).get('summary') or 'Pending investigation')}</span>
        {f" · <strong>Refund Amount:</strong> {_esc(admin_rev.get('recommended_refund_amount'))} (recommendation only)" if admin_rev.get('recommended_refund_amount') else ""}
        <br/><span>Administrator Decision: {_esc(admin_rev.get('approved_resolution') or 'Awaiting Administrator Review')}</span>
      </div>
      <div style="margin-top:5px;color:#065f46;"><strong>Exact Next Action for Consumer:</strong> {_esc((summary or {}).get('next_steps') or 'Monitor Track Complaint for updates.')}</div>
    </div>
  </div>

  <div class="section">
    <h2>2. Complaint &amp; Product Details</h2>
    <table>
      <tbody>
        <tr><th style="width:18%">Consumer ID</th><td style="width:32%">{_esc(case.get('owner'))}</td><th style="width:18%">Created (UTC)</th><td style="width:32%">{_esc(case.get('created'))}</td></tr>
        <tr><th>Product / Brand</th><td>{_esc(case.get('product'))} ({_esc(case.get('brand') or '-')})</td><th>Category</th><td>{_esc(case.get('category') or '-')}</td></tr>
        <tr><th>Batch No.</th><td>{_esc(case.get('batch_number') or '-')}</td><th>Seller / Location</th><td>{_esc(case.get('seller_name') or '-')} ({_esc(case.get('purchase_location') or '-')})</td></tr>
        <tr><th>Purchase Date</th><td>{_esc(case.get('purchase_date') or '-')}</td><th>Expiry / Mfg Date</th><td>{_esc(case.get('expiry_date') or '-')} / {_esc(case.get('mfg_date') or '-')}</td></tr>
        <tr><th>Language</th><td>{_esc(case.get('detected_language') or 'en')} ({_esc(case.get('translation_status') or 'not_needed')})</td><th>Reported Symptoms</th><td>{_esc(case.get('symptoms') or 'None reported')}</td></tr>
      </tbody>
    </table>
    <div class="card">
      <div><strong>Original Complaint Text (Preserved Verbatim):</strong></div>
      <div style="margin-top:3px;">{_esc(case.get('description'))}</div>
      {f"<div style='margin-top:6px;'><strong>AI Working Translation ({_esc(case.get('translation_status'))}):</strong> {_esc(ai_trans)}</div>" if ai_trans and ai_trans != case.get('description') else ""}
      {f"<div style='margin-top:6px;color:#065f46;'><strong>Human-Reviewed Translation ({_esc(case.get('translation_reviewed_by'))}):</strong> {_esc(human_trans)}</div>" if human_trans else ""}
    </div>
  </div>

  <div class="section">
    <h2>3. Evidence, Expiry &amp; Invoice Verification</h2>
    <div class="card">
      <div><strong>Unique Evidence Count:</strong> {dedup['unique_count']} unique file(s) out of {dedup['total_attachments']} active attachment(s). {_esc(dup_info.get('status') or '')}</div>
      <div style="margin-top:3px;"><strong>Expiry Verification:</strong> {_esc(exp_info.get('status') or 'Unknown')} · Source: {_esc(exp_info.get('source_label') or 'Unknown')} {f"· Expired {exp_info.get('days_expired_before_purchase')} day(s) before purchase" if exp_info.get('days_expired_before_purchase') is not None else ""}</div>
      <div style="margin-top:3px;"><strong>Invoice Verification:</strong> {_esc(inv_info.get('status') or 'Not checked')} {f"(Invoice #{_esc(inv_info.get('invoice_number'))})" if inv_info.get('invoice_number') else ""}</div>
      {"<div style='margin-top:4px;color:#92400e;'><strong>Demo Notice:</strong> Case includes sample/fictional demonstration test fixtures.</div>" if (summary or {}).get('evidence_verification', {}).get('has_demo_fixture') else ""}
    </div>
    <table>
      <thead><tr><th style="width:26%">File Name</th><th style="width:12%">Type</th><th style="width:18%">Extraction</th><th style="width:18%">Verification</th><th style="width:26%">SHA-256</th></tr></thead>
      <tbody>{ev_rows_html}</tbody>
    </table>
  </div>

  <div class="section">
    <h2>4. Decisions, Consumer Response &amp; Status History</h2>
    <table>
      <thead><tr><th style="width:22%">Decision</th><th style="width:14%">Actor / Reviewer</th><th style="width:18%">Refund / Replacement</th><th style="width:30%">Reason</th><th style="width:16%">Timestamp</th></tr></thead>
      <tbody>{res_rows_html}</tbody>
    </table>
    {f"<div class='card'><strong>Consumer Response:</strong> {_esc(consumer_resp.get('status'))} {('— ' + _esc(consumer_resp.get('notes'))) if consumer_resp.get('notes') else ''} ({_esc(consumer_resp.get('responded_at'))})</div>" if consumer_resp.get('status') else ""}
    <table>
      <thead><tr><th style="width:20%">Timestamp (UTC)</th><th style="width:18%">Status</th><th style="width:18%">Actor</th><th>Remarks</th></tr></thead>
      <tbody>{hist_rows_html}</tbody>
    </table>
  </div>

  <div class="section">
    <h2>5. Safety, Financial &amp; Internal Review Disclaimers</h2>
    <div class="card muted">
      <p style="margin:0 0 4px 0;">FoodGuard AI provides evidence-assisted documentation and triage. Automated photo OCR reads printed packaging text only and does not detect bacteria, toxins, or chemical contamination.</p>
      <p style="margin:0;">Any refund or replacement recommendation is advisory; closing an internal complaint review confirms documentation review only and does not execute an automated financial payment, bank transfer, or prove seller compliance.</p>
    </div>
  </div>

  <div class="section" style="page-break-before: always;">
    <h2>Technical Appendix: Explainable Risk Assessment</h2>
    <table>
      <thead><tr><th style="width:32%">Risk Factor</th><th style="width:10%">Score</th><th>Explanation</th></tr></thead>
      <tbody>{factor_rows_html}</tbody>
    </table>
  </div>

  <div class="section">
    <h2>Technical Appendix: Complete Latest 11-Stage Investigation (Job #{_esc(latest_jid or 'N/A')})</h2>
    <table>
      <thead><tr><th style="width:24%">Stage / Agent</th><th style="width:18%">Status &amp; Timing</th><th>Complete Findings</th></tr></thead>
      <tbody>{stage_rows_html}</tbody>
    </table>
  </div>

  <div class="section">
    <h2>Technical Appendix: Critic Warnings &amp; Unresolved Uncertainties</h2>
    <div class="card warn">
      <ul>{"".join(f"<li>{_esc(w)}</li>" for w in critic_warnings) or "<li>No unresolved limitations logged.</li>"}</ul>
    </div>
  </div>

  {appendix_html}
</body>
</html>"""


def _render_html_to_pdf_edge(html_doc: str, header_label: str) -> bytes:
    """Render HTML to A4 PDF using headless Edge/Chromium for full Indic OpenType shaping."""
    from playwright.sync_api import sync_playwright

    udir = tempfile.mkdtemp(prefix="fg_pdf_")
    try:
        with sync_playwright() as p:
            ctx = p.chromium.launch_persistent_context(
                udir,
                channel="msedge",
                headless=True,
                args=["--no-sandbox", "--disable-gpu"],
            )
            try:
                page = ctx.pages[0] if ctx.pages else ctx.new_page()
                page.set_content(html_doc, wait_until="load")
                pdf_bytes = page.pdf(
                    format="A4",
                    print_background=True,
                    display_header_footer=True,
                    header_template=(
                        f"<div style='font-size:7.5pt;color:#64748b;width:100%;padding:0 14mm;display:flex;justify-content:space-between;'>"
                        f"<span>FoodGuard AI</span><span>{_esc(header_label)}</span></div>"
                    ),
                    footer_template=(
                        "<div style='font-size:7.5pt;color:#64748b;width:100%;padding:0 14mm;display:flex;justify-content:space-between;'>"
                        "<span>AI-Powered Food Safety Platform</span>"
                        "<span>Page <span class='pageNumber'></span> of <span class='totalPages'></span></span></div>"
                    ),
                    margin={"top": "18mm", "bottom": "18mm", "left": "12mm", "right": "12mm"},
                )
                return pdf_bytes
            finally:
                ctx.close()
    finally:
        shutil.rmtree(udir, ignore_errors=True)


def _render_reportlab_fallback(
    case: Dict[str, Any],
    evidences: List[Dict[str, Any]],
    logs: List[Dict[str, Any]],
    risk_record: Dict[str, Any],
    resolutions: List[Dict[str, Any]],
    status_history: List[Dict[str, Any]],
) -> bytes:
    """Fallback ReportLab renderer using Nirmala/Segoe Unicode TTF if Edge is unavailable."""
    font_name = "Helvetica"
    for candidate in (
        Path(r"C:\Windows\Fonts\Nirmala.ttc"),
        Path(r"C:\Windows\Fonts\segoeui.ttf"),
    ):
        if candidate.is_file():
            try:
                pdfmetrics.registerFont(TTFont("FGUnicode", str(candidate)))
                font_name = "FGUnicode"
                break
            except Exception:
                pass

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, rightMargin=40, leftMargin=40, topMargin=42, bottomMargin=42)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("FGTitle", parent=styles["Heading1"], fontName=font_name, fontSize=15, textColor=colors.HexColor("#0f5132"), spaceAfter=6)
    h2_style = ParagraphStyle("FGH2", parent=styles["Heading2"], fontName=font_name, fontSize=11, textColor=colors.HexColor("#134e4a"), spaceBefore=10, spaceAfter=4)
    body_style = ParagraphStyle("FGBody", parent=styles["Normal"], fontName=font_name, fontSize=9, leading=13)
    esc = _esc
    tracking_label = case.get("tracking_id") or f"FG-{case.get('id')}"
    story = [
        Paragraph("FoodGuard AI — Complaint Resolution & Evidence Report", title_style),
        Paragraph(f"Tracking ID: <b>{esc(tracking_label)}</b> | Status: <b>{esc(case.get('status'))}</b> | Risk: <b>{esc(case.get('risk'))} ({esc(case.get('risk_score', 0))}/100)</b>", body_style),
        Spacer(1, 8),
        Paragraph("Complaint Description", h2_style),
        Paragraph(esc(case.get("description") or ""), body_style),
    ]
    if case.get("human_translated_description") or case.get("translated_description"):
        story.append(Paragraph(f"English Translation: {esc(case.get('human_translated_description') or case.get('translated_description'))}", body_style))
    story.append(Paragraph("Investigation Findings", h2_style))
    for lg in logs:
        story.append(Paragraph(f"<b>{esc(lg.get('agent'))}</b>: {esc(lg.get('result') or '')}", body_style))
    doc.build(story)
    return buf.getvalue()


def generate_case_pdf_report(
    case: Dict[str, Any],
    evidences: List[Dict[str, Any]],
    logs: List[Dict[str, Any]],
    risk_record: Dict[str, Any],
    resolutions: List[Dict[str, Any]],
    status_history: List[Dict[str, Any]],
    include_admin_internal: bool = False,
) -> bytes:
    """Generate a shaped multilingual A4 PDF report (Edge Chromium primary, ReportLab Unicode fallback)."""
    html_doc = _build_report_html(
        case, evidences, logs, risk_record, resolutions, status_history, include_admin_internal=include_admin_internal
    )
    tracking_label = case.get("tracking_id") or f"FG-{case.get('id')}"
    try:
        return _render_html_to_pdf_edge(html_doc, f"Case {tracking_label}")
    except Exception:
        return _render_reportlab_fallback(case, evidences, logs, risk_record, resolutions, status_history)
