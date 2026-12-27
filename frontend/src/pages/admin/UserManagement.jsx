import React, { useEffect, useState } from 'react';
import { KeyRound, Search, ShieldOff, UserCheck, Eye } from 'lucide-react';
import { apiRequest } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import { StatusBadge } from '../../components/Badges';

export default function UserManagement() {
  const { addToast } = useToast();
  const [users, setUsers] = useState([]);
  const [statusFilter, setStatusFilter] = useState('');
  const [search, setSearch] = useState('');
  const [detail, setDetail] = useState(null);
  const [tempPwInfo, setTempPwInfo] = useState(null);

  const load = async () => {
    const params = new URLSearchParams({ status: statusFilter, search });
    const res = await apiRequest(`/api/admin/users?${params}`);
    setUsers(res.items || []);
  };

  useEffect(() => { load().catch(() => {}); }, [statusFilter]);

  const setUserStatus = async (uid, status) => {
    try {
      const res = await apiRequest(`/api/admin/users/${uid}/status`, { method: 'POST', body: { status, reason: `Set to ${status} by admin` } });
      addToast(res.message, 'success');
      load();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const resetPassword = async (uid) => {
    try {
      const res = await apiRequest(`/api/admin/users/${uid}/reset-password`, { method: 'POST', body: {} });
      setTempPwInfo({ uid, password: res.temporary_password });
      addToast(res.message, 'success');
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const viewUser = async (uid) => {
    const res = await apiRequest(`/api/admin/users/${uid}/history`);
    setDetail(res);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">User Management</h1>
        <p className="text-sm text-slate-500">Manage account states (Active, Pending, Rejected, Suspended), reset passwords, and inspect user complaint history.</p>
      </div>

      <div className="fg-card p-4 flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="w-4 h-4 absolute left-3 top-3 text-slate-400" />
          <input className="fg-input pl-9" placeholder="Search ID, name, email..." value={search} onChange={(e) => setSearch(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && load()} />
        </div>
        <select className="fg-input w-44" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">All Statuses</option>
          <option>Active</option>
          <option>Pending</option>
          <option>Suspended</option>
          <option>Rejected</option>
        </select>
        <button onClick={load} className="fg-btn-primary">Search</button>
      </div>

      {tempPwInfo && (
        <div className="p-4 rounded-xl bg-amber-50 dark:bg-amber-950/50 border border-amber-200 text-xs flex justify-between items-center">
          <span>Temporary password for <strong>@{tempPwInfo.uid}</strong>: <code className="font-mono font-bold px-2 py-0.5 bg-white dark:bg-slate-900 rounded">{tempPwInfo.password}</code> (Share securely; user must change on login)</span>
          <button onClick={() => setTempPwInfo(null)} className="underline">Dismiss</button>
        </div>
      )}

      <div className="fg-card overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 text-slate-500">
            <tr>
              <th className="p-3.5">User</th>
              <th className="p-3.5">Contact</th>
              <th className="p-3.5">Role</th>
              <th className="p-3.5">Cases</th>
              <th className="p-3.5">Status</th>
              <th className="p-3.5 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {users.map((u) => (
              <tr key={u.id}>
                <td className="p-3.5">
                  <p className="font-bold">{u.name}</p>
                  <p className="font-mono text-slate-500">@{u.id}</p>
                </td>
                <td className="p-3.5">
                  <p>{u.email}</p>
                  <p className="text-slate-500">{u.phone}</p>
                </td>
                <td className="p-3.5 uppercase font-semibold">{u.role}</td>
                <td className="p-3.5">{u.complaint_count}</td>
                <td className="p-3.5"><StatusBadge status={u.status} /></td>
                <td className="p-3.5 text-right">
                  <div className="inline-flex flex-wrap gap-1.5 justify-end">
                    <button onClick={() => viewUser(u.id)} className="fg-btn-secondary py-1 px-2.5 text-xs"><Eye className="w-3.5 h-3.5" /></button>
                    {u.role !== 'admin' && (
                      <>
                        {u.status !== 'Active' ? (
                          <button onClick={() => setUserStatus(u.id, 'Active')} className="fg-btn-primary py-1 px-2.5 text-xs"><UserCheck className="w-3.5 h-3.5" /> Activate</button>
                        ) : (
                          <button onClick={() => setUserStatus(u.id, 'Suspended')} className="fg-btn-danger py-1 px-2.5 text-xs"><ShieldOff className="w-3.5 h-3.5" /> Suspend</button>
                        )}
                        <button onClick={() => resetPassword(u.id)} className="fg-btn-secondary py-1 px-2.5 text-xs" title="Reset Password"><KeyRound className="w-3.5 h-3.5" /></button>
                      </>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {detail && (
        <div className="fixed inset-0 z-40 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm">
          <div className="fg-card max-w-2xl w-full p-6 space-y-4 max-h-[85vh] overflow-y-auto">
            <div className="flex justify-between items-center">
              <h2 className="font-bold text-lg">{detail.user.name} (@{detail.user.id})</h2>
              <button onClick={() => setDetail(null)} className="fg-btn-secondary py-1 px-3 text-xs">Close</button>
            </div>
            <p className="text-xs text-slate-500">{detail.user.email} · {detail.user.phone} · Last login: {detail.user.last_login_at || 'Never'}</p>
            <h3 className="text-xs font-bold uppercase text-slate-500">Submitted Complaints ({detail.total_cases})</h3>
            <div className="space-y-2">
              {detail.cases.map((c) => (
                <div key={c.id} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-xs flex justify-between">
                  <span><strong>{c.tracking_id}</strong> · {c.product}</span>
                  <StatusBadge status={c.status} />
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
