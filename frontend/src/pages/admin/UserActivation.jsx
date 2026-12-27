import React, { useEffect, useState } from 'react';
import { CheckCircle2, Search, XCircle } from 'lucide-react';
import { apiRequest } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import { EmptyState, StatusBadge } from '../../components/Badges';

export default function UserActivation() {
  const { addToast } = useToast();
  const [users, setUsers] = useState([]);
  const [audits, setAudits] = useState([]);
  const [search, setSearch] = useState('');
  const [reasons, setReasons] = useState({});

  const load = async () => {
    const res = await apiRequest(`/api/admin/users?status=Pending&role=user&search=${encodeURIComponent(search)}`);
    setUsers(res.items || []);
    setAudits(res.audit_history || []);
  };

  useEffect(() => { load().catch(() => {}); }, []);

  const act = async (uid, status) => {
    try {
      const res = await apiRequest(`/api/admin/users/${uid}/status`, {
        method: 'POST',
        body: { status, reason: reasons[uid] || '' },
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
        <h1 className="text-2xl font-bold">Consumer Account Activation</h1>
        <p className="text-sm text-slate-500">Review pending consumer registrations before granting portal access.</p>
      </div>

      <div className="fg-card p-4 flex gap-2">
        <div className="relative flex-1">
          <Search className="w-4 h-4 absolute left-3 top-3 text-slate-400" />
          <input className="fg-input pl-9" placeholder="Search pending accounts..." value={search} onChange={(e) => setSearch(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && load()} />
        </div>
        <button onClick={load} className="fg-btn-primary">Search</button>
      </div>

      {users.length === 0 ? (
        <EmptyState title="No pending account requests" description="All consumer registrations have been reviewed." />
      ) : (
        <div className="grid md:grid-cols-2 gap-4">
          {users.map((u) => (
            <div key={u.id} className="fg-card p-5 space-y-3">
              <div className="flex items-start justify-between">
                <div>
                  <h3 className="font-bold">{u.name}</h3>
                  <p className="text-xs font-mono text-slate-500">@{u.id} · {u.email} · {u.phone}</p>
                </div>
                <StatusBadge status={u.status} />
              </div>
              <input
                className="fg-input text-xs"
                placeholder="Optional approval/rejection remarks"
                value={reasons[u.id] || ''}
                onChange={(e) => setReasons({ ...reasons, [u.id]: e.target.value })}
              />
              <div className="flex gap-2">
                <button onClick={() => act(u.id, 'Active')} className="fg-btn-primary flex-1 text-xs">
                  <CheckCircle2 className="w-4 h-4" /> Approve & Activate
                </button>
                <button onClick={() => act(u.id, 'Rejected')} className="fg-btn-danger flex-1 text-xs">
                  <XCircle className="w-4 h-4" /> Reject
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      <div className="fg-card p-5 space-y-2">
        <h2 className="font-bold text-sm">Recent Account Audit Trail</h2>
        {audits.slice(0, 10).map((a) => (
          <div key={a.id} className="text-xs flex justify-between py-1.5 border-b border-slate-100 dark:border-slate-800">
            <span><strong>{a.action}</strong> → @{a.target_id} (by {a.actor_id})</span>
            <span className="text-slate-400">{a.created_at}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
