import React, { useEffect, useState } from 'react';
import { ShieldAlert, AlertTriangle } from 'lucide-react';
import { apiRequest } from '../../services/api';
import { RiskBadge, StatusBadge } from '../../components/Badges';

export default function RiskMonitoring() {
  const [data, setData] = useState(null);

  useEffect(() => {
    apiRequest('/api/admin/risk-monitoring').then(setData).catch(() => {});
  }, []);

  if (!data) return null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Risk Monitoring Queue</h1>
        <p className="text-sm text-slate-500">Prioritized complaints requiring human attention. Unassessed cases must never be treated as safe.</p>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
        {Object.entries(data.distribution || {}).map(([k, v]) => (
          <div key={k} className="fg-card p-4 text-center">
            <p className="text-2xl font-extrabold">{v}</p>
            <div className="mt-1"><RiskBadge risk={k} /></div>
          </div>
        ))}
      </div>

      {data.urgent_queue?.length > 0 && (
        <div className="p-4 rounded-2xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 space-y-2">
          <p className="font-bold text-sm text-rose-800 dark:text-rose-200 flex items-center gap-2">
            <AlertTriangle className="w-4 h-4" /> Immediate Human Attention Queue ({data.urgent_queue.length})
          </p>
          {data.urgent_queue.map((c) => (
            <div key={c.id} className="text-xs flex justify-between items-center bg-white/80 dark:bg-slate-900/80 p-2.5 rounded-xl">
              <span><strong>{c.tracking_id}</strong> · {c.product} ({c.symptoms || c.description.slice(0, 60)})</span>
              <span className="font-mono font-bold text-rose-600">{c.risk_score}/100</span>
            </div>
          ))}
        </div>
      )}

      <div className="space-y-3">
        {(data.cases || []).map((c) => (
          <div key={c.id} className="fg-card p-5 space-y-2">
            <div className="flex flex-wrap justify-between items-center gap-2">
              <div className="flex items-center gap-2">
                <ShieldAlert className="w-4 h-4 text-emerald-600" />
                <span className="font-mono text-xs font-bold">{c.tracking_id}</span>
                <span className="font-bold">{c.product}</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="font-mono text-xs font-bold">{c.risk_score}/100</span>
                <RiskBadge risk={c.risk} />
                <StatusBadge status={c.status} />
              </div>
            </div>
            {c.risk_detail?.factors?.length > 0 && (
              <div className="text-xs text-slate-600 dark:text-slate-400 space-y-1">
                {c.risk_detail.factors.map((f, idx) => (
                  <p key={idx}>• <strong>{f.factor} (+{f.points}):</strong> {f.detail}</p>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
