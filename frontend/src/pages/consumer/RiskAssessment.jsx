import React, { useEffect, useState } from 'react';
import { ShieldAlert, AlertTriangle } from 'lucide-react';
import { apiRequest } from '../../services/api';
import { RiskBadge } from '../../components/Badges';
import { useToast } from '../../context/ToastContext';

export default function RiskAssessment() {
  const { addToast } = useToast();
  const [cases, setCases] = useState([]);
  const [mode, setMode] = useState('case');
  const [caseId, setCaseId] = useState('');
  const [scenario, setScenario] = useState({ description: '', symptoms: '', category: 'Dairy & Milk', expiry_date: '', purchase_date: '' });
  const [result, setResult] = useState(null);

  useEffect(() => {
    apiRequest('/api/consumer/cases?per_page=50').then((r) => {
      setCases(r.items || []);
      if (r.items?.length) setCaseId(String(r.items[0].id));
    }).catch(() => {});
  }, []);

  const evaluate = async (e) => {
    e.preventDefault();
    try {
      const body = mode === 'case' ? { case_id: Number(caseId) } : scenario;
      const res = await apiRequest('/api/consumer/risk/assess', { method: 'POST', body });
      setResult(res.risk);
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Transparent Evidence-Based Risk Assessment</h1>
        <p className="text-sm text-slate-500">Deterministic triage scoring across symptoms, expiry, category, and evidence consistency. Not a medical diagnosis.</p>
      </div>

      <form onSubmit={evaluate} className="fg-card p-6 space-y-4">
        <div className="flex gap-2 text-xs font-semibold">
          <button type="button" onClick={() => setMode('case')} className={`px-3 py-1.5 rounded-lg ${mode === 'case' ? 'bg-emerald-600 text-white' : 'bg-slate-100 dark:bg-slate-800'}`}>Assess Existing Case</button>
          <button type="button" onClick={() => setMode('scenario')} className={`px-3 py-1.5 rounded-lg ${mode === 'scenario' ? 'bg-emerald-600 text-white' : 'bg-slate-100 dark:bg-slate-800'}`}>Quick Scenario Check</button>
        </div>

        {mode === 'case' ? (
          <select className="fg-input" value={caseId} onChange={(e) => setCaseId(e.target.value)} required>
            {cases.map((c) => <option key={c.id} value={c.id}>{c.tracking_id || `#${c.id}`} · {c.product}</option>)}
          </select>
        ) : (
          <div className="space-y-3">
            <textarea className="fg-input" rows={3} required placeholder="Describe hazard, odor, mold, or packaging damage" value={scenario.description} onChange={(e) => setScenario({ ...scenario, description: e.target.value })} />
            <div className="grid sm:grid-cols-3 gap-3">
              <input className="fg-input" placeholder="Symptoms (e.g. vomiting)" value={scenario.symptoms} onChange={(e) => setScenario({ ...scenario, symptoms: e.target.value })} />
              <input type="date" className="fg-input" value={scenario.expiry_date} onChange={(e) => setScenario({ ...scenario, expiry_date: e.target.value })} />
              <input type="date" className="fg-input" value={scenario.purchase_date} onChange={(e) => setScenario({ ...scenario, purchase_date: e.target.value })} />
            </div>
          </div>
        )}
        <button type="submit" className="fg-btn-primary"><ShieldAlert className="w-4 h-4" /> Compute Risk Assessment</button>
      </form>

      {result && (
        <div className="fg-card p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <span className="text-sm font-bold">Computed Risk Level:</span>
              <RiskBadge risk={result.risk_level} />
            </div>
            <span className="font-mono font-bold text-lg">{result.score}/100</span>
          </div>

          <div className="w-full h-3 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
            <div className="h-full bg-emerald-600 transition-all" style={{ width: `${result.score}%` }} />
          </div>

          {result.requires_urgent_review && (
            <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 text-xs text-rose-800 dark:text-rose-200 font-semibold">
              Flagged for urgent human reviewer triage. Seek medical care immediately if experiencing severe symptoms.
            </div>
          )}

          <div className="space-y-2">
            <h3 className="text-xs font-bold uppercase text-slate-500">Contributing Factors</h3>
            {result.factors.length === 0 ? <p className="text-xs text-slate-500">No high-risk triggers detected.</p> : result.factors.map((f, i) => (
              <div key={i} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-xs">
                <div className="flex justify-between font-semibold"><span>{f.factor}</span><span>+{f.points} pts</span></div>
                <p className="text-slate-500 mt-1">{f.detail}</p>
              </div>
            ))}
          </div>

          {result.missing_info?.length > 0 && (
            <div className="text-xs text-amber-700 dark:text-amber-300 space-y-1">
              <p className="font-semibold">Missing Information:</p>
              {result.missing_info.map((m, i) => <p key={i}>• {m}</p>)}
            </div>
          )}

          <p className="text-[11px] text-slate-500 flex items-center gap-1.5 pt-2 border-t border-slate-100 dark:border-slate-800">
            <AlertTriangle className="w-3.5 h-3.5" /> {result.disclaimer}
          </p>
        </div>
      )}
    </div>
  );
}
