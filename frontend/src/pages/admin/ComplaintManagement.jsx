import React, { useEffect, useState } from 'react';
import { Search, SlidersHorizontal } from 'lucide-react';
import { apiRequest } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import { RiskBadge, StatusBadge } from '../../components/Badges';

export default function ComplaintManagement({ onNavigate, onSelectCaseForWorkspace }) {
  const { addToast } = useToast();
  const [cases, setCases] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('');
  const [editing, setEditing] = useState(null);

  const load = async () => {
    const params = new URLSearchParams({ page: String(page), per_page: '12', search, status });
    const res = await apiRequest(`/api/admin/cases?${params}`);
    setCases(res.items || []);
    setTotal(res.total || 0);
  };

  useEffect(() => { load().catch(() => {}); }, [page, status]);

  const saveCaseMeta = async (e) => {
    e.preventDefault();
    try {
      await apiRequest(`/api/admin/cases/${editing.id}`, {
        method: 'PATCH',
        body: {
          status: editing.status,
          priority: editing.priority,
          assigned_to: editing.assigned_to,
          remarks: editing.remarks || 'Updated in Complaint Management',
        },
      });
      addToast('Complaint updated.', 'success');
      setEditing(null);
      load();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Complaint Management</h1>
        <p className="text-sm text-slate-500">Search, assign reviewers, adjust priority, and manage lifecycle status.</p>
      </div>

      <div className="fg-card p-4 flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="w-4 h-4 absolute left-3 top-3 text-slate-400" />
          <input className="fg-input pl-9" placeholder="Search case ID, product, consumer..." value={search} onChange={(e) => setSearch(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && load()} />
        </div>
        <select className="fg-input w-48" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
          <option value="">All Statuses</option>
          <option>Submitted</option>
          <option>Evidence Processing</option>
          <option>AI Investigation</option>
          <option>Human Review</option>
          <option>Under Review</option>
          <option>Resolution Proposed</option>
          <option>Resolved</option>
          <option>Needs More Evidence</option>
          <option>Escalated</option>
        </select>
        <button onClick={() => { setPage(1); load(); }} className="fg-btn-primary">Filter</button>
      </div>

      <div className="fg-card overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 text-slate-500">
            <tr>
              <th className="p-3.5">Case</th>
              <th className="p-3.5">Consumer</th>
              <th className="p-3.5">Priority / Assignee</th>
              <th className="p-3.5">Status / Risk</th>
              <th className="p-3.5 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {cases.map((c) => (
              <tr key={c.id}>
                <td className="p-3.5">
                  <span className="font-mono font-bold text-emerald-600">{c.tracking_id || `#${c.id}`}</span>
                  <p className="font-semibold">{c.product}</p>
                  <p className="text-slate-500 line-clamp-1 max-w-xs">{c.description}</p>
                </td>
                <td className="p-3.5 font-mono">@{c.owner}</td>
                <td className="p-3.5">
                  <span className="font-semibold">{c.priority || 'Normal'}</span>
                  <p className="text-slate-500">{c.assigned_to || 'Unassigned'}</p>
                </td>
                <td className="p-3.5 space-y-1">
                  <div><StatusBadge status={c.status} /></div>
                  <div><RiskBadge risk={c.risk} /></div>
                </td>
                <td className="p-3.5 text-right space-x-1.5">
                  <button onClick={() => setEditing({ ...c, remarks: '' })} className="fg-btn-secondary py-1 px-2.5 text-xs">
                    <SlidersHorizontal className="w-3.5 h-3.5" /> Manage
                  </button>
                  <button onClick={() => { onSelectCaseForWorkspace?.(c.id); onNavigate(4); }} className="fg-btn-primary py-1 px-2.5 text-xs">
                    Investigate
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="flex justify-between items-center text-xs text-slate-500">
        <span>Page {page} ({total} complaints)</span>
        <div className="flex gap-2">
          <button disabled={page <= 1} onClick={() => setPage((p) => p - 1)} className="fg-btn-secondary py-1 px-3">Previous</button>
          <button disabled={page * 12 >= total} onClick={() => setPage((p) => p + 1)} className="fg-btn-secondary py-1 px-3">Next</button>
        </div>
      </div>

      {editing && (
        <div className="fixed inset-0 z-40 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm">
          <form onSubmit={saveCaseMeta} className="fg-card max-w-md w-full p-6 space-y-4">
            <h2 className="font-bold text-base">Update {editing.tracking_id}</h2>
            <div>
              <label className="block text-xs font-medium mb-1">Status</label>
              <select className="fg-input" value={editing.status} onChange={(e) => setEditing({ ...editing, status: e.target.value })}>
                <option>Submitted</option>
                <option>Evidence Processing</option>
                <option>AI Investigation</option>
                <option>Human Review</option>
                <option>Under Review</option>
                <option>Resolution Proposed</option>
                <option>Resolved</option>
                <option>Needs More Evidence</option>
                <option>Escalated</option>
                <option>Reopened</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Priority</label>
              <select className="fg-input" value={editing.priority || 'Normal'} onChange={(e) => setEditing({ ...editing, priority: e.target.value })}>
                <option>Low</option>
                <option>Normal</option>
                <option>High</option>
                <option>Urgent</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Assigned Reviewer</label>
              <input className="fg-input" placeholder="Reviewer ID" value={editing.assigned_to || ''} onChange={(e) => setEditing({ ...editing, assigned_to: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Remarks</label>
              <input className="fg-input" placeholder="Reason for update" value={editing.remarks} onChange={(e) => setEditing({ ...editing, remarks: e.target.value })} />
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setEditing(null)} className="fg-btn-secondary">Cancel</button>
              <button type="submit" className="fg-btn-primary">Save Changes</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
