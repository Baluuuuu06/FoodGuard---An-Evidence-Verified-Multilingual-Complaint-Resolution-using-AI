import React, { useEffect, useState } from 'react';
import { FileSpreadsheet, AlertTriangle } from 'lucide-react';
import { apiRequest } from '../../services/api';
import { useToast } from '../../context/ToastContext';

export default function InvoiceAnalysis() {
  const { addToast } = useToast();
  const [cases, setCases] = useState([]);
  const [caseId, setCaseId] = useState('');
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    apiRequest('/api/consumer/cases?per_page=50').then((r) => {
      setCases(r.items || []);
      if (r.items?.length) setCaseId(String(r.items[0].id));
    }).catch(() => {});
  }, []);

  const analyze = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await apiRequest('/api/consumer/invoice/analyze', { method: 'POST', body: { case_id: Number(caseId) } });
      setData(res);
      if (res.message) addToast(res.message, 'info');
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Structured Invoice Analysis</h1>
        <p className="text-sm text-slate-500">Extracts text and scanned PDF invoices and highlights mismatches against your complaint details.</p>
      </div>

      <form onSubmit={analyze} className="fg-card p-6 flex flex-col sm:flex-row gap-3 items-end">
        <div className="flex-1 w-full">
          <label className="block text-xs font-medium mb-1">Select Complaint with PDF Invoice</label>
          <select className="fg-input" value={caseId} onChange={(e) => setCaseId(e.target.value)} required>
            {cases.map((c) => <option key={c.id} value={c.id}>{c.tracking_id || `#${c.id}`} · {c.product}</option>)}
          </select>
        </div>
        <button type="submit" disabled={loading || !caseId} className="fg-btn-primary shrink-0">
          <FileSpreadsheet className="w-4 h-4" /> {loading ? 'Extracting...' : 'Analyze PDF Invoices'}
        </button>
      </form>

      {data?.results?.map((item) => (
        <div key={item.evidence_id} className="fg-card p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-bold">{item.name}</h2>
            <span className="text-xs px-2.5 py-1 rounded-full bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
              {item.extraction_status}
            </span>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
            {Object.entries(item.analysis.fields || {}).map(([k, v]) => (
              <div key={k} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800">
                <p className="text-slate-400 uppercase text-[10px]">{k.replace('_', ' ')}</p>
                <p className="font-semibold mt-0.5">{v || <span className="text-amber-600 italic">Missing</span>}</p>
              </div>
            ))}
          </div>

          {item.analysis.mismatches?.length > 0 && (
            <div className="p-4 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 space-y-1.5 text-xs">
              <p className="font-bold text-rose-800 dark:text-rose-200 flex items-center gap-1.5">
                <AlertTriangle className="w-4 h-4" /> Complaint vs Invoice Mismatches
              </p>
              {item.analysis.mismatches.map((m, idx) => (
                <p key={idx}>• <strong>{m.field}:</strong> Complaint says "{m.complaint_value}" vs Invoice "{m.invoice_value}" ({m.severity})</p>
              ))}
            </div>
          )}

          {item.analysis.uncertain_fields?.length > 0 && (
            <p className="text-xs text-amber-600">Uncertain fields: {item.analysis.uncertain_fields.join(', ')}</p>
          )}

          <details className="text-xs">
            <summary className="cursor-pointer font-semibold text-emerald-600">View raw extracted invoice text</summary>
            <pre className="mt-2 p-3 rounded-xl bg-slate-50 dark:bg-slate-950 whitespace-pre-wrap font-mono">{item.raw_text || 'No text extracted.'}</pre>
          </details>
        </div>
      ))}
    </div>
  );
}
