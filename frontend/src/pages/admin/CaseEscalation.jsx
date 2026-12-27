import React, { useEffect, useState } from 'react';
import { AlertOctagon } from 'lucide-react';
import { apiRequest } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import { StatusBadge } from '../../components/Badges';

export default function CaseEscalation() {
  const { addToast } = useToast();
  const [cases, setCases] = useState([]);
  const [escalations, setEscalations] = useState([]);
  const [form, setForm] = useState({ case_id: '', reason: '', priority: 'High', responsible_reviewer: '', deadline: '' });

  const load = async () => {
    const [cRes, eRes] = await Promise.all([
      apiRequest('/api/admin/cases?per_page=100'),
      apiRequest('/api/admin/escalations'),
    ]);
    setCases(cRes.items || []);
    setEscalations(eRes.items || []);
    if (!form.case_id && cRes.items?.length) setForm((f) => ({ ...f, case_id: String(cRes.items[0].id) }));
  };

  useEffect(() => { load().catch(() => {}); }, []);

  const escalate = async (e) => {
    e.preventDefault();
    try {
      const res = await apiRequest('/api/admin/escalations', { method: 'POST', body: { ...form, case_id: Number(form.case_id) } });
      addToast(res.message, 'success');
      setForm({ ...form, reason: '', deadline: '' });
      load();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const updateFollowUp = async (escId, follow_up_status) => {
    await apiRequest(`/api/admin/escalations/${escId}`, { method: 'PATCH', body: { follow_up_status } });
    addToast('Follow-up status updated.', 'info');
    load();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Case Escalation Management</h1>
        <p className="text-sm text-slate-500">
          Escalate high-risk or unresolved complaints internally with assigned reviewer and deadline. External authority submissions are not automatic unless configured.
        </p>
      </div>

      <form onSubmit={escalate} className="fg-card p-6 space-y-4">
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <div>
            <label className="block text-xs font-medium mb-1">Complaint</label>
            <select className="fg-input" value={form.case_id} onChange={(e) => setForm({ ...form, case_id: e.target.value })} required>
              {cases.map((c) => <option key={c.id} value={c.id}>{c.tracking_id} · {c.product}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Priority</label>
            <select className="fg-input" value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value })}>
              <option>Normal</option>
              <option>High</option>
              <option>Urgent</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Responsible Reviewer</label>
            <input className="fg-input" placeholder="Reviewer ID" value={form.responsible_reviewer} onChange={(e) => setForm({ ...form, responsible_reviewer: e.target.value })} />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Follow-Up Deadline</label>
            <input type="date" className="fg-input" value={form.deadline} onChange={(e) => setForm({ ...form, deadline: e.target.value })} />
          </div>
        </div>
        <div>
          <label className="block text-xs font-medium mb-1">Escalation Reason *</label>
          <textarea rows={2} className="fg-input" required placeholder="State risk triggers or unresolved issues..." value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} />
        </div>
        <button type="submit" disabled={!form.case_id} className="fg-btn-danger">
          <AlertOctagon className="w-4 h-4" /> Escalate Case
        </button>
      </form>

      <div className="space-y-3">
        <h2 className="font-bold text-base">Escalation History ({escalations.length})</h2>
        {escalations.map((e) => (
          <div key={e.id} className="fg-card p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <span className="font-mono font-bold text-rose-600">{e.tracking_id}</span>
                <span className="font-bold">{e.product}</span>
                <StatusBadge status={e.case_status} />
              </div>
              <p>{e.reason}</p>
              <p className="text-slate-500">Priority: {e.priority} · Reviewer: {e.responsible_reviewer} · Deadline: {e.deadline || 'None'}</p>
            </div>
            <select className="fg-input max-w-[200px]" value={e.follow_up_status} onChange={(ev) => updateFollowUp(e.id, ev.target.value)}>
              <option>Open</option>
              <option>In Progress</option>
              <option>Awaiting External Response</option>
              <option>Closed</option>
            </select>
          </div>
        ))}
      </div>
    </div>
  );
}
