import React, { useEffect, useState } from 'react';
import { Eye, RefreshCw, ShieldCheck, CheckSquare } from 'lucide-react';
import { apiRequest } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import EvidencePreviewModal from '../../components/EvidencePreviewModal';

export default function EvidenceVerification() {
  const { addToast } = useToast();
  const [items, setItems] = useState([]);
  const [preview, setPreview] = useState(null);
  const [notes, setNotes] = useState({});
  const [statuses, setStatuses] = useState({});

  const load = async () => {
    const res = await apiRequest('/api/admin/evidence');
    setItems(res.items || []);
  };

  useEffect(() => { load().catch(() => {}); }, []);

  const extractNow = async (eid) => {
    try {
      const res = await apiRequest(`/api/admin/evidence/${eid}/extract`, { method: 'POST', body: {} });
      addToast(res.message, 'success');
      load();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const verifyItem = async (eid, fallbackStatus) => {
    try {
      const res = await apiRequest(`/api/admin/evidence/${eid}/verify`, {
        method: 'POST',
        body: {
          verification_status: statuses[eid] || fallbackStatus || 'Human Reviewed',
          notes: notes[eid] || '',
        },
      });
      addToast(res.message, 'success');
      load();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Evidence Verification</h1>
        <p className="text-sm text-slate-500">
          Inspect previews, OCR/PDF/Whisper extractions, and SHA-256 byte integrity. Integrity proves unchanged bytes since upload, NOT authenticity.
        </p>
      </div>

      <div className="space-y-4">
        {items.map((ev) => (
          <div key={ev.id} className="fg-card p-5 space-y-3">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-xs font-bold text-emerald-600">{ev.tracking_id || `Case #${ev.case_id}`}</span>
                  <span className="font-bold text-sm">{ev.name}</span>
                  <span className="text-xs px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800">{ev.evidence_type}</span>
                </div>
                <p className="text-[11px] font-mono text-slate-400 mt-0.5">SHA-256: {ev.digest}</p>
                <p className="text-xs text-slate-500 mt-1">
                  Extraction: <strong>{ev.extraction_status}</strong> · Verification: <strong>{ev.verification_status}</strong>
                  {ev.verified_by && ` (by ${ev.verified_by})`}
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <button onClick={() => setPreview(ev)} className="fg-btn-secondary py-1.5 px-3 text-xs"><Eye className="w-3.5 h-3.5" /> Preview & Integrity</button>
                <button onClick={() => extractNow(ev.id)} className="fg-btn-secondary py-1.5 px-3 text-xs"><RefreshCw className="w-3.5 h-3.5" /> Run Extraction</button>
              </div>
            </div>

            {ev.extracted_text && (
              <pre className="p-3 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-xs font-mono whitespace-pre-wrap max-h-40 overflow-y-auto">
                {ev.extracted_text}
              </pre>
            )}

            <div className="flex flex-wrap gap-2 items-center pt-2 border-t border-slate-100 dark:border-slate-800">
              <select className="fg-input max-w-xs text-xs" value={statuses[ev.id] || ev.verification_status} onChange={(e) => setStatuses({ ...statuses, [ev.id]: e.target.value })}>
                <option>Pending Review</option>
                <option>Relevant</option>
                <option>Partially Relevant</option>
                <option>Inconsistent</option>
                <option>Requires Manual Review</option>
                <option>Human Reviewed</option>
              </select>
              <input className="fg-input flex-1 min-w-[200px] text-xs" placeholder="Reviewer remarks..." value={notes[ev.id] ?? ev.verification_notes ?? ''} onChange={(e) => setNotes({ ...notes, [ev.id]: e.target.value })} />
              <button onClick={() => verifyItem(ev.id, ev.verification_status)} className="fg-btn-primary text-xs">
                <CheckSquare className="w-3.5 h-3.5" /> Save Verification
              </button>
            </div>
          </div>
        ))}
      </div>

      <EvidencePreviewModal evidence={preview} onClose={() => setPreview(null)} />
    </div>
  );
}
