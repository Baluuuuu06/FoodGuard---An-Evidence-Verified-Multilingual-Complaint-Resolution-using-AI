import React, { useEffect, useState } from 'react';
import { CalendarCheck2, AlertTriangle } from 'lucide-react';
import { apiRequest } from '../../services/api';
import { useToast } from '../../context/ToastContext';

export default function ExpiryVerification() {
  const { addToast } = useToast();
  const [cases, setCases] = useState([]);
  const [caseId, setCaseId] = useState('');
  const [confirmedDate, setConfirmedDate] = useState('');
  const [purchaseDate, setPurchaseDate] = useState('');
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    apiRequest('/api/consumer/cases?per_page=50').then((r) => setCases(r.items || [])).catch(() => {});
  }, []);

  const verify = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await apiRequest('/api/consumer/expiry/verify', {
        method: 'POST',
        body: {
          case_id: caseId ? Number(caseId) : null,
          user_confirmed_date: confirmedDate,
          purchase_date: purchaseDate,
        },
      });
      setResult(res);
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Evidence-Assisted Expiry Verification</h1>
        <p className="text-sm text-slate-500">Extracts manufacturing, expiry, best-before, use-by, and batch dates via OCR/PDF and supports DD/MM/YYYY or ISO formats.</p>
      </div>

      <form onSubmit={verify} className="fg-card p-6 space-y-4">
        <div>
          <label className="block text-xs font-medium mb-1">Optional: Auto-extract from Complaint Evidence</label>
          <select className="fg-input" value={caseId} onChange={(e) => setCaseId(e.target.value)}>
            <option value="">-- Manual check only --</option>
            {cases.map((c) => <option key={c.id} value={c.id}>{c.tracking_id || `#${c.id}`} · {c.product}</option>)}
          </select>
        </div>
        <div className="grid sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium mb-1">User-Confirmed Expiry Date (YYYY-MM-DD or DD/MM/YYYY)</label>
            <input className="fg-input" placeholder="e.g. 05/12/2026 or 2026-12-05" value={confirmedDate} onChange={(e) => setConfirmedDate(e.target.value)} />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Purchase Date (Optional)</label>
            <input className="fg-input" placeholder="e.g. 2026-12-09 or 09/12/2026" value={purchaseDate} onChange={(e) => setPurchaseDate(e.target.value)} />
          </div>
        </div>
        <button type="submit" disabled={loading} className="fg-btn-primary">
          <CalendarCheck2 className="w-4 h-4" /> {loading ? 'Analyzing...' : 'Verify Expiry Status'}
        </button>
      </form>

      {result && (
        <div className="fg-card p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-bold text-lg">{result.evaluation.status}</h2>
            <span className="text-xs px-2.5 py-1 rounded-full bg-slate-100 dark:bg-slate-800">Source: {result.evidence_source}</span>
          </div>
          <div className="grid sm:grid-cols-3 gap-3 text-xs">
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
              <p className="text-slate-500">Extracted / Confirmed Date</p>
              <p className="font-bold text-sm mt-0.5">{result.evaluation.evaluated_date || 'Missing'}</p>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
              <p className="text-slate-500">Current Date</p>
              <p className="font-bold text-sm mt-0.5">{result.evaluation.current_date}</p>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
              <p className="text-slate-500">Days Remaining / Since Expiry</p>
              <p className="font-bold text-sm mt-0.5">{result.evaluation.days_difference !== null ? `${result.evaluation.days_difference} days` : 'N/A'}</p>
            </div>
          </div>

          {result.evaluation.ambiguous && (
            <div className="p-3 rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 text-xs text-amber-800 dark:text-amber-200">
              <strong>Ambiguity Notice:</strong> {result.evaluation.parse_note}. Confirm exact printed date above.
            </div>
          )}

          {result.extracted_candidates?.length > 0 && (
            <div className="space-y-2">
              <h3 className="text-xs font-bold uppercase text-slate-500">Extracted Label Fields</h3>
              {result.extracted_candidates.map((c) => (
                <div key={c.evidence_id} className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 text-xs space-y-1">
                  <p className="font-semibold">{c.name}</p>
                  <p>Batch: {c.batch_number || 'Not found'} · Mfg: {c.manufacturing_date?.iso || 'Not found'} · Expiry: {c.expiry_date?.iso || 'Not found'}</p>
                </div>
              ))}
            </div>
          )}

          <p className="text-xs text-slate-500 flex items-start gap-2 pt-2 border-t border-slate-100 dark:border-slate-800">
            <AlertTriangle className="w-4 h-4 text-amber-500 shrink-0" /> {result.evaluation.safety_disclaimer}
          </p>
        </div>
      )}
    </div>
  );
}
