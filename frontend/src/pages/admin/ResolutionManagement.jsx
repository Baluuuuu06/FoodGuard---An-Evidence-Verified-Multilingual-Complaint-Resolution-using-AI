import React, { useEffect, useState } from 'react';
import { Scale, CheckCircle2 } from 'lucide-react';
import { apiRequest } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import { RiskBadge, StatusBadge } from '../../components/Badges';

const DECISIONS = [
  'Request Additional Evidence',
  'Approve Resolution Recommendation',
  'Reject Recommendation',
  'Recommend Refund Review',
  'Recommend Replacement Review',
  'Escalate Case',
  'Close Complaint',
  'Reopen Complaint',
];

export default function ResolutionManagement() {
  const { addToast } = useToast();
  const [cases, setCases] = useState([]);
  const [caseId, setCaseId] = useState('');
  const [decision, setDecision] = useState(DECISIONS[1]);
  const [reason, setReason] = useState('');
  const [refundRec, setRefundRec] = useState(false);
  const [replaceRec, setReplaceRec] = useState(false);

  const load = async () => {
    const res = await apiRequest('/api/admin/cases?per_page=100');
    setCases(res.items || []);
    if (!caseId && res.items?.length) setCaseId(String(res.items[0].id));
  };

  useEffect(() => { load().catch(() => {}); }, []);

  const submitDecision = async (e) => {
    e.preventDefault();
    try {
      const res = await apiRequest(`/api/admin/cases/${caseId}/resolution`, {
        method: 'POST',
        body: { decision, reason, refund_recommended: refundRec, replacement_recommended: replaceRec },
      });
      addToast(res.message, 'success');
      setReason('');
      load();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Human-Controlled Resolution Management</h1>
        <p className="text-sm text-slate-500">All refunds, closures, evidence requests, and escalations require explicit human reviewer approval and reason.</p>
      </div>

      <form onSubmit={submitDecision} className="fg-card p-6 space-y-4">
        <div className="grid sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium mb-1">Select Complaint</label>
            <select className="fg-input" value={caseId} onChange={(e) => setCaseId(e.target.value)} required>
              {cases.map((c) => <option key={c.id} value={c.id}>{c.tracking_id || `#${c.id}`} · {c.product} ({c.status})</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Human Reviewer Decision</label>
            <select className="fg-input" value={decision} onChange={(e) => setDecision(e.target.value)}>
              {DECISIONS.map((d) => <option key={d} value={d}>{d}</option>)}
            </select>
          </div>
        </div>
        <div>
          <label className="block text-xs font-medium mb-1">Reviewer Justification / Remarks *</label>
          <textarea rows={3} className="fg-input" required placeholder="Document evidence-based rationale for audit trail..." value={reason} onChange={(e) => setReason(e.target.value)} />
        </div>
        <div className="flex flex-wrap gap-5 text-xs">
          <label className="flex items-center gap-2 cursor-pointer">
            <input type="checkbox" checked={refundRec} onChange={(e) => setRefundRec(e.target.checked)} /> Flag for Refund Review
          </label>
          <label className="flex items-center gap-2 cursor-pointer">
            <input type="checkbox" checked={replaceRec} onChange={(e) => setReplaceRec(e.target.checked)} /> Flag for Replacement Review
          </label>
        </div>
        <button type="submit" disabled={!caseId} className="fg-btn-primary">
          <Scale className="w-4 h-4" /> Record Authorized Decision
        </button>
      </form>

      <div className="space-y-3">
        {cases.map((c) => (
          <div key={c.id} className="fg-card p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <span className="font-mono text-xs font-bold text-emerald-600">{c.tracking_id}</span>
                <span className="font-bold text-sm">{c.product}</span>
              </div>
              <p className="text-xs text-slate-500">{c.description}</p>
              {c.resolution_decision && (
                <p className="text-xs text-teal-700 dark:text-teal-300 flex items-center gap-1">
                  <CheckCircle2 className="w-3.5 h-3.5" /> {c.resolution_decision} (by {c.reviewer_id}): {c.reviewer_notes}
                </p>
              )}
            </div>
            <div className="flex gap-1.5 shrink-0">
              <StatusBadge status={c.status} />
              <RiskBadge risk={c.risk} />
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
