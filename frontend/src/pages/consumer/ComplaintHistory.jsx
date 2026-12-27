import React, { useEffect, useState } from 'react';
import { Eye, FileDown, RotateCcw, Search, XCircle } from 'lucide-react';
import { apiDownload, apiRequest } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import { EmptyState, RiskBadge, SkeletonBlock, StatusBadge } from '../../components/Badges';
import EvidencePreviewModal from '../../components/EvidencePreviewModal';
import ConfirmModal from '../../components/ConfirmModal';

export default function ComplaintHistory() {
  const { addToast } = useToast();
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [status, setStatus] = useState('');
  const [sort, setSort] = useState('newest');
  const [loading, setLoading] = useState(true);
  const [detail, setDetail] = useState(null);
  const [previewEv, setPreviewEv] = useState(null);
  const [confirmWithdraw, setConfirmWithdraw] = useState(null);

  const load = async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ page: String(page), per_page: '10', search, status, sort });
      const res = await apiRequest(`/api/consumer/cases?${params}`);
      setItems(res.items || []);
      setTotal(res.total || 0);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, [page, status, sort]);

  const openDetail = async (cid) => {
    const res = await apiRequest(`/api/consumer/cases/${cid}`);
    setDetail(res);
  };

  const withdrawCase = async () => {
    if (!confirmWithdraw) return;
    try {
      await apiRequest(`/api/consumer/cases/${confirmWithdraw}/withdraw`, { method: 'POST', body: { reason: 'Withdrawn by consumer' } });
      addToast('Complaint withdrawn.', 'info');
      setConfirmWithdraw(null);
      setDetail(null);
      load();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const reopenCase = async (cid) => {
    try {
      await apiRequest(`/api/consumer/cases/${cid}/reopen`, { method: 'POST', body: { reason: 'Consumer requested re-evaluation' } });
      addToast('Complaint reopened.', 'success');
      openDetail(cid);
      load();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Complaint History</h1>
        <p className="text-sm text-slate-500">Search, filter, inspect evidence previews, download PDF reports, or reopen/withdraw cases.</p>
      </div>

      {/* Filters */}
      <div className="fg-card p-4 grid sm:grid-cols-4 gap-3">
        <div className="sm:col-span-2 relative">
          <Search className="w-4 h-4 absolute left-3 top-3 text-slate-400" />
          <input className="fg-input pl-9" placeholder="Search product, tracking ID..." value={search} onChange={(e) => setSearch(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && load()} />
        </div>
        <select className="fg-input" value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
          <option value="">All Statuses</option>
          <option>Submitted</option>
          <option>Evidence Processing</option>
          <option>AI Investigation</option>
          <option>Human Review</option>
          <option>Resolution Proposed</option>
          <option>Resolved</option>
          <option>Needs More Evidence</option>
          <option>Escalated</option>
          <option>Withdrawn</option>
        </select>
        <div className="flex gap-2">
          <select className="fg-input" value={sort} onChange={(e) => setSort(e.target.value)}>
            <option value="newest">Newest First</option>
            <option value="oldest">Oldest First</option>
            <option value="risk_high">Highest Risk</option>
          </select>
          <button onClick={() => { setPage(1); load(); }} className="fg-btn-primary">Filter</button>
        </div>
      </div>

      {loading ? <SkeletonBlock rows={4} /> : items.length === 0 ? (
        <EmptyState title="No matching complaints" description="Adjust your filters or submit a new complaint." />
      ) : (
        <div className="space-y-3">
          {items.map((c) => (
            <div key={c.id} className="fg-card p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div className="space-y-1 min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs font-bold text-emerald-600">{c.tracking_id || `#${c.id}`}</span>
                  <h3 className="font-bold text-base truncate">{c.product}</h3>
                  <StatusBadge status={c.status} />
                  <RiskBadge risk={c.risk} />
                </div>
                <p className="text-xs text-slate-500 line-clamp-2">{c.description}</p>
                <p className="text-[11px] text-slate-400">Created: {c.created} · Evidence files: {c.evidence_count}</p>
              </div>
              <div className="flex flex-wrap gap-2 shrink-0">
                <button onClick={() => openDetail(c.id)} className="fg-btn-secondary py-1.5 px-3 text-xs">
                  <Eye className="w-3.5 h-3.5" /> Details
                </button>
                <button onClick={() => apiDownload(`/api/consumer/cases/${c.id}/report.pdf`, `${c.tracking_id || c.id}_report.pdf`)} className="fg-btn-primary py-1.5 px-3 text-xs">
                  <FileDown className="w-3.5 h-3.5" /> PDF
                </button>
              </div>
            </div>
          ))}
          <div className="flex justify-between items-center pt-2 text-xs text-slate-500">
            <span>Showing page {page} ({total} total)</span>
            <div className="flex gap-2">
              <button disabled={page <= 1} onClick={() => setPage((p) => p - 1)} className="fg-btn-secondary py-1 px-3">Previous</button>
              <button disabled={page * 10 >= total} onClick={() => setPage((p) => p + 1)} className="fg-btn-secondary py-1 px-3">Next</button>
            </div>
          </div>
        </div>
      )}

      {/* Detail Modal */}
      {detail && (
        <div className="fixed inset-0 z-40 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm">
          <div className="fg-card max-w-3xl w-full max-h-[88vh] overflow-y-auto p-6 space-y-4">
            <div className="flex justify-between items-start">
              <div>
                <span className="font-mono text-xs text-emerald-600 font-bold">{detail.case.tracking_id}</span>
                <h2 className="text-xl font-bold">{detail.case.product}</h2>
              </div>
              <button onClick={() => setDetail(null)} className="fg-btn-secondary py-1 px-3 text-xs">Close</button>
            </div>
            <p className="text-sm">{detail.case.description}</p>
            {detail.case.translated_description && detail.case.translated_description !== detail.case.description && (
              <div className="p-3 rounded-xl bg-teal-50 dark:bg-teal-950/40 text-xs">
                <strong>English Translation:</strong> {detail.case.translated_description}
              </div>
            )}
            <div className="space-y-2">
              <h3 className="text-xs font-bold uppercase text-slate-500">Attached Evidence ({detail.evidence.length})</h3>
              <div className="flex flex-wrap gap-2">
                {detail.evidence.map((ev) => (
                  <button key={ev.id} onClick={() => setPreviewEv(ev)} className="fg-btn-secondary py-1.5 px-3 text-xs">
                    <Eye className="w-3.5 h-3.5" /> {ev.name}
                  </button>
                ))}
              </div>
            </div>
            {detail.case.report && (
              <details>
                <summary className="cursor-pointer text-xs font-bold text-emerald-600">Investigation Report</summary>
                <pre className="mt-2 p-3 rounded-xl bg-slate-50 dark:bg-slate-950 text-xs whitespace-pre-wrap font-mono">{detail.case.report}</pre>
              </details>
            )}
            <div className="flex flex-wrap gap-2 pt-3 border-t border-slate-200 dark:border-slate-800">
              {['Resolved', 'Withdrawn', 'Needs More Evidence'].includes(detail.case.status) && (
                <button onClick={() => reopenCase(detail.case.id)} className="fg-btn-secondary text-xs">
                  <RotateCcw className="w-3.5 h-3.5" /> Reopen Complaint
                </button>
              )}
              {!['Resolved', 'Withdrawn'].includes(detail.case.status) && (
                <button onClick={() => setConfirmWithdraw(detail.case.id)} className="fg-btn-danger text-xs">
                  <XCircle className="w-3.5 h-3.5" /> Withdraw
                </button>
              )}
            </div>
          </div>
        </div>
      )}

      <EvidencePreviewModal evidence={previewEv} onClose={() => setPreviewEv(null)} />
      <ConfirmModal
        open={Boolean(confirmWithdraw)}
        danger
        title="Withdraw Complaint?"
        description="Withdrawing stops active investigation. You can reopen it later if needed."
        confirmLabel="Withdraw Complaint"
        onConfirm={withdrawCase}
        onCancel={() => setConfirmWithdraw(null)}
      />
    </div>
  );
}
