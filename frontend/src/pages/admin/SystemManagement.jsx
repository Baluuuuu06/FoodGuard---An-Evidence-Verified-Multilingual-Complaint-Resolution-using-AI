import AutomationSettings from './AutomationSettings';
import React, { useEffect, useState } from 'react';
import { RefreshCw, Server, Database, Cpu, HardDrive } from 'lucide-react';
import { apiRequest } from '../../services/api';
import PageHeader from '../../components/PageHeader';
import AppearanceSettings from '../../components/AppearanceSettings';

export default function SystemManagement() {
  const [diag, setDiag] = useState(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = async (force = false) => {
    setRefreshing(true);
    try {
      const res = await apiRequest(`/api/system/diagnostics${force ? '?refresh=1' : ''}`);
      setDiag(res);
    } finally {
      setRefreshing(false);
    }
  };

  useEffect(() => { load(false).catch(() => {}); }, []);

  const [automation, setAutomation] = useState(false);
  const [visited, setVisited] = useState(false);

  return (
    <div className="space-y-6">
      <PageHeader
        title="System Management"
        description={automation ? "Choose which cases run automatically and when to involve a reviewer." : "Check local services, storage and database health."}
        actions={!automation && 
          <button onClick={() => load(true).catch(() => {})} disabled={refreshing} className="fg-btn-primary text-xs">
            <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? 'animate-spin' : ''}`} /> Refresh Live Checks
          </button>
        }
      />

      <div className="system-nav" role="group" aria-label="System sections">
        <button aria-pressed={!automation} onClick={() => setAutomation(false)}>Diagnostics</button>
        <button aria-pressed={automation} onClick={() => { setVisited(true); setAutomation(true); }}>Automation Settings</button>
      </div>
      {visited && <div hidden={!automation}><AutomationSettings /></div>}
      <div hidden={automation} className="space-y-6">
      {!diag ? <p role="status">{refreshing ? 'Checking services...' : 'Diagnostics unavailable. Try Refresh Live Checks.'}</p> : <>
      <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
        <div className="fg-card p-4 space-y-1">
          <p className="font-bold flex items-center gap-1.5"><Database className="w-4 h-4 text-emerald-600" /> SQLite Database</p>
          <p>{diag.database.engine}</p>
          <p className="text-slate-500">Size: {(diag.database.size_bytes / 1024).toFixed(1)} KB</p>
        </div>
        <div className="fg-card p-4 space-y-1">
          <p className="font-bold flex items-center gap-1.5"><Cpu className="w-4 h-4 text-emerald-600" /> Ollama & Qwen2.5</p>
          <p className={diag.ai.ollama.ready ? 'text-emerald-600 font-semibold' : 'text-amber-600 font-semibold'}>
            {diag.ai.ollama.ready ? 'Ready' : 'Offline / Model Missing'}
          </p>
          <p className="text-slate-500">{diag.ai.ollama.status}</p>
        </div>
        <div className="fg-card p-4 space-y-1">
          <p className="font-bold flex items-center gap-1.5"><Server className="w-4 h-4 text-emerald-600" /> OCR & Speech</p>
          <p>OCR: {diag.ai.ocr.available ? 'Available' : 'Unavailable'} ({diag.ai.ocr.engine})</p>
          <p>Speech: {diag.ai.speech.available ? 'Available' : 'Unavailable'} ({diag.ai.speech.engine})</p>
        </div>
        <div className="fg-card p-4 space-y-1">
          <p className="font-bold flex items-center gap-1.5"><HardDrive className="w-4 h-4 text-emerald-600" /> Worker & Storage</p>
          <p>Worker: {diag.ai.worker.running ? 'Running' : 'Stopped'}</p>
          <p className="text-slate-500">Uploads: {(diag.storage.uploads_bytes / 1024 / 1024).toFixed(2)} MB</p>
        </div>
      </div>

      <div className="grid lg:grid-cols-2 gap-6 text-xs">
        <div className="fg-card p-5 space-y-2">
          <h2 className="font-bold text-sm">Active Configuration (Sanitized)</h2>
          {Object.entries(diag.configuration).map(([k, v]) => (
            <div key={k} className="flex justify-between py-1 border-b border-slate-100 dark:border-slate-800">
              <span className="font-mono text-slate-500">{k}</span>
              <span className="font-semibold">{String(v)}</span>
            </div>
          ))}
        </div>

        <div className="fg-card p-5 space-y-3">
          <h2 className="font-bold text-sm">Database Table Counts & Migrations</h2>
          <div className="grid grid-cols-2 gap-2">
            {Object.entries(diag.database.table_counts).map(([tbl, cnt]) => (
              <div key={tbl} className="p-2 rounded-lg bg-slate-50 dark:bg-slate-950 flex justify-between">
                <span className="font-mono">{tbl}</span>
                <span className="font-bold">{cnt}</span>
              </div>
            ))}
          </div>
          <div className="pt-2">
            <p className="font-semibold mb-1">Applied Schema Migrations:</p>
            {diag.database.migrations.map((m) => (
              <p key={m.version} className="text-[var(--fg-muted)]">v{m.version}: {m.name} ({m.applied_at})</p>
            ))}
          </div>
        </div>
      </div>

      </>}
      <AppearanceSettings />
      </div>
    </div>
  );
}
