import React, { useEffect, useState } from 'react';
import { FileDown, FileSpreadsheet } from 'lucide-react';
import { apiDownload, apiRequest } from '../../services/api';

export default function ReportExport() {
  const [cases, setCases] = useState([]);
  const [status, setStatus] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');

  useEffect(() => {
    apiRequest('/api/admin/cases?per_page=100').then((r) => setCases(r.items || [])).catch(() => {});
  }, []);

  const exportCsv = () => {
    const params = new URLSearchParams();
    if (status) params.set('status', status);
    if (dateFrom) params.set('date_from', dateFrom);
    if (dateTo) params.set('date_to', dateTo);
    apiDownload(`/api/admin/export.csv?${params}`, 'foodguard_admin_export.csv');
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Report Export (CSV & PDF)</h1>
        <p className="text-sm text-slate-500">Formula-injection-safe CSV exports with date/status filters and individual case PDF resolution reports.</p>
      </div>

      <div className="fg-card p-6 space-y-4">
        <h2 className="font-bold text-base">Filtered CSV Export</h2>
        <div className="grid sm:grid-cols-4 gap-3 items-end">
          <div>
            <label className="block text-xs font-medium mb-1">Status Filter</label>
            <select className="fg-input" value={status} onChange={(e) => setStatus(e.target.value)}>
              <option value="">All Statuses</option>
              <option>Submitted</option>
              <option>Human Review</option>
              <option>Resolution Proposed</option>
              <option>Resolved</option>
              <option>Escalated</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">From Date</label>
            <input type="date" className="fg-input" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">To Date</label>
            <input type="date" className="fg-input" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
          </div>
          <button onClick={exportCsv} className="fg-btn-primary">
            <FileSpreadsheet className="w-4 h-4" /> Download Safe CSV
          </button>
        </div>
      </div>

      <div className="fg-card p-6 space-y-3">
        <h2 className="font-bold text-base">Individual Complaint PDF Reports</h2>
        <div className="grid md:grid-cols-2 gap-3">
          {cases.map((c) => (
            <div key={c.id} className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 flex items-center justify-between gap-2 text-xs">
              <div>
                <span className="font-mono font-bold text-emerald-600">{c.tracking_id}</span> · <strong>{c.product}</strong>
                <p className="text-slate-500">{c.status} · {c.risk}</p>
              </div>
              <button onClick={() => apiDownload(`/api/admin/cases/${c.id}/report.pdf`, `${c.tracking_id || c.id}_resolution.pdf`)} className="fg-btn-secondary py-1.5 px-3 text-xs">
                <FileDown className="w-3.5 h-3.5" /> PDF
              </button>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
