import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Activity, CheckCircle2, Clock, Cpu, Eye, Layers, RefreshCw, XCircle
} from 'lucide-react';
import { apiRequest } from '../../services/api';
import PageHeader from '../../components/PageHeader';
import { StatusBadge } from '../../components/Badges';
import { SkeletonLoader } from '../../components/SkeletonLoader';
import AgentExecutionTimeline, {
  ORDERED_AGENT_NAMES,
  inferExecutionMode,
} from '../../components/AgentExecutionTimeline';
import InvestigationDetailsDrawer from '../../components/InvestigationDetailsDrawer';

function calcJobDurationMs(job) {
  if (!job?.started_at || !job?.completed_at) return null;
  const s = Date.parse(job.started_at.replace(' ', 'T') + (job.started_at.includes('Z') ? '' : 'Z'));
  const e = Date.parse(job.completed_at.replace(' ', 'T') + (job.completed_at.includes('Z') ? '' : 'Z'));
  if (Number.isNaN(s) || Number.isNaN(e) || e < s) return null;
  return e - s;
}

export default function AgentMonitoring() {
  const [data, setData] = useState(null);
  const [health, setHealth] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [lastUpdated, setLastUpdated] = useState('');

  // Filters & timeline controls
  const [caseFilter, setCaseFilter] = useState('');
  const [agentFilter, setAgentFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [modeFilter, setModeFilter] = useState('');
  const [expandedIds, setExpandedIds] = useState({});
  const [drawerState, setDrawerState] = useState({ open: false, log: null, job: null });

  const load = useCallback(async () => {
    setRefreshing(true);
    try {
      const [logsRes, healthRes] = await Promise.all([
        apiRequest('/api/admin/agents/logs'),
        apiRequest('/api/health').catch(() => null),
      ]);
      setData(logsRes);
      if (healthRes) setHealth(healthRes);
      setLastUpdated(new Date().toLocaleTimeString());
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const jobs = data?.jobs || [];
  const logs = data?.logs || [];

  const summary = useMemo(() => {
    const completed = jobs.filter((j) => j.status === 'Completed').length;
    const running = jobs.filter((j) => ['Running', 'Queued'].includes(j.status)).length;
    const failed = jobs.filter((j) => ['Failed', 'Cancelled'].includes(j.status)).length;
    const durations = jobs.map(calcJobDurationMs).filter((d) => d !== null);
    const avgSec = durations.length
      ? `${(durations.reduce((a, b) => a + b, 0) / durations.length / 1000).toFixed(2)}s`
      : logs.length
      ? `${Math.round(logs.reduce((a, b) => a + (Number(b.duration_ms) || 0), 0) / logs.length)}ms/stage`
      : 'N/A';
    return { total: jobs.length, completed, running, failed, avgSec };
  }, [jobs, logs]);

  const uniqueCases = useMemo(() => {
    const map = new Map();
    logs.forEach((lg) => {
      const key = String(lg.case_id);
      if (!map.has(key)) {
        map.set(key, `${lg.tracking_id || `Case #${lg.case_id}`} · ${lg.product || 'Complaint'}`);
      }
    });
    return Array.from(map.entries());
  }, [logs]);

  const filteredLogs = useMemo(() => {
    const list = logs.filter((lg) => {
      if (caseFilter && String(lg.case_id) !== caseFilter) return false;
      if (agentFilter && lg.agent !== agentFilter) return false;
      if (statusFilter && (lg.status || '').toLowerCase() !== statusFilter.toLowerCase()) return false;
      if (modeFilter && inferExecutionMode(lg) !== modeFilter) return false;
      return true;
    });

    // Sort in actual 11-stage execution order within each case (newest cases first)
    return [...list].sort((a, b) => {
      if (a.case_id !== b.case_id) return Number(b.case_id) - Number(a.case_id);
      const ia = ORDERED_AGENT_NAMES.indexOf(a.agent);
      const ib = ORDERED_AGENT_NAMES.indexOf(b.agent);
      if (ia !== -1 && ib !== -1 && ia !== ib) return ia - ib;
      return Number(a.id) - Number(b.id);
    });
  }, [logs, caseFilter, agentFilter, statusFilter, modeFilter]);

  const toggleExpand = (id) => setExpandedIds((prev) => ({ ...prev, [id]: !prev[id] }));
  const expandAll = () => setExpandedIds(Object.fromEntries(filteredLogs.map((l) => [l.id, true])));
  const collapseAll = () => setExpandedIds({});

  if (loading) return <SkeletonLoader variant="cards" rows={4} />;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Agent Monitoring"
        description="Real-time background investigation jobs and structured 11-stage agent execution timeline."
        badge={
          <span
            className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-medium border ${
              health?.ollama?.ready
                ? 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border-emerald-500/25'
                : 'bg-amber-500/10 text-amber-700 dark:text-amber-300 border-amber-500/25'
            }`}
          >
            <Cpu className="w-3 h-3" />
            {health?.ollama?.ready ? `AI Online (${health.ollama.model})` : 'AI Offline Fallback'}
          </span>
        }
        actions={
          <>
            {lastUpdated && (
              <span className="text-[11px] text-[var(--fg-muted)] font-mono">
                Updated {lastUpdated}
              </span>
            )}
            <button onClick={load} disabled={refreshing} className="fg-btn-secondary py-1.5 px-3 text-xs">
              <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? 'animate-spin' : ''}`} />
              Refresh
            </button>
          </>
        }
      />

      {/* Summary Metrics */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-4">
        {[
          { label: 'Total Investigations', val: summary.total, icon: Layers, tone: 'text-emerald-600 bg-emerald-500/10' },
          { label: 'Completed', val: summary.completed, icon: CheckCircle2, tone: 'text-teal-600 bg-teal-500/10' },
          { label: 'Running / Queued', val: summary.running, icon: Activity, tone: 'text-indigo-600 bg-indigo-500/10' },
          { label: 'Failed / Cancelled', val: summary.failed, icon: XCircle, tone: 'text-rose-600 bg-rose-500/10' },
          { label: 'Avg Processing Time', val: summary.avgSec, icon: Clock, tone: 'text-slate-600 dark:text-slate-300 bg-slate-500/10' },
        ].map((m) => (
          <div key={m.label} className="fg-card-interactive p-4 flex items-center gap-3">
            <div className={`w-9 h-9 rounded-xl flex items-center justify-center shrink-0 ${m.tone}`}>
              <m.icon className="w-4 h-4" />
            </div>
            <div className="min-w-0">
              <p className="font-display text-xl font-bold leading-none tabular-nums truncate">{m.val}</p>
              <p className="text-[11px] text-[var(--fg-muted)] mt-1 truncate">{m.label}</p>
            </div>
          </div>
        ))}
      </div>

      {/* Investigation Jobs Table */}
      <div className="fg-card overflow-hidden">
        <div className="px-5 py-3.5 border-b border-[var(--fg-border)] flex items-center justify-between gap-2">
          <h2 className="font-semibold text-sm">Investigation Jobs ({jobs.length})</h2>
          <span className="text-[11px] text-[var(--fg-muted)]">
            Worker: {data?.worker?.running ? 'Running' : 'Stopped'}
          </span>
        </div>

        {jobs.length === 0 ? (
          <p className="text-xs text-[var(--fg-muted)] p-8 text-center">No investigation jobs queued yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[var(--fg-elevated)]/60 border-b border-[var(--fg-border)] text-[var(--fg-muted)]">
                <tr>
                  <th className="px-4 py-2.5 font-semibold">Case ID</th>
                  <th className="px-4 py-2.5 font-semibold">Product</th>
                  <th className="px-4 py-2.5 font-semibold">Current Stage</th>
                  <th className="px-4 py-2.5 font-semibold w-40">Progress</th>
                  <th className="px-4 py-2.5 font-semibold">Status</th>
                  <th className="px-4 py-2.5 font-semibold">Duration</th>
                  <th className="px-4 py-2.5 font-semibold text-right">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--fg-border)]">
                {jobs.map((j) => {
                  const durMs = calcJobDurationMs(j);
                  return (
                    <tr key={j.id} className="hover:bg-[var(--fg-elevated)]/40 transition-colors">
                      <td className="px-4 py-3 font-mono font-semibold text-emerald-600 dark:text-emerald-400">
                        {j.tracking_id || `#${j.case_id}`}
                      </td>
                      <td className="px-4 py-3 font-medium max-w-[200px] truncate">{j.product}</td>
                      <td className="px-4 py-3 text-[var(--fg-muted)]">{j.current_stage}</td>
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-2">
                          <div className="flex-1 h-1.5 rounded-full bg-[var(--fg-elevated)] overflow-hidden">
                            <div
                              className="h-full bg-emerald-600 transition-all duration-300"
                              style={{ width: `${j.progress_pct}%` }}
                            />
                          </div>
                          <span className="font-mono text-[11px] tabular-nums w-8 text-right">{j.progress_pct}%</span>
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge status={j.status} />
                      </td>
                      <td className="px-4 py-3 font-mono text-[var(--fg-muted)] tabular-nums">
                        {durMs !== null ? `${(durMs / 1000).toFixed(2)}s` : '—'}
                      </td>
                      <td className="px-4 py-3 text-right">
                        <div className="inline-flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => setCaseFilter(String(j.case_id))}
                            className="px-2 py-1 rounded-lg border border-[var(--fg-border)] hover:bg-[var(--fg-elevated)] text-[11px] font-medium"
                          >
                            Filter Stages
                          </button>
                          <button
                            type="button"
                            onClick={() => setDrawerState({ open: true, log: null, job: j })}
                            className="p-1.5 rounded-lg border border-[var(--fg-border)] hover:bg-[var(--fg-elevated)]"
                            title="Inspect job record"
                          >
                            <Eye className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* 11-Stage Execution Timeline Workspace */}
      <div className="fg-card p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-semibold text-sm flex items-center gap-2">
              <Activity className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
              Agent Execution Timeline ({filteredLogs.length})
            </h2>
            <p className="text-[11px] text-[var(--fg-muted)] mt-0.5">
              Expand individual stages for full findings, evidence references, model provenance, and uncertainty notes.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button type="button" onClick={expandAll} className="fg-btn-secondary py-1 px-2.5 text-xs">
              Expand All
            </button>
            <button type="button" onClick={collapseAll} className="fg-btn-secondary py-1 px-2.5 text-xs">
              Collapse All
            </button>
          </div>
        </div>

        {/* Filter Controls */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 text-xs">
          <select className="fg-input py-1.5 text-xs" value={caseFilter} onChange={(e) => setCaseFilter(e.target.value)} aria-label="Filter by complaint">
            <option value="">All Complaints</option>
            {uniqueCases.map(([cid, label]) => (
              <option key={cid} value={cid}>{label}</option>
            ))}
          </select>

          <select className="fg-input py-1.5 text-xs" value={agentFilter} onChange={(e) => setAgentFilter(e.target.value)} aria-label="Filter by agent">
            <option value="">All 11 Agents</option>
            {ORDERED_AGENT_NAMES.map((name) => (
              <option key={name} value={name}>{name}</option>
            ))}
          </select>

          <select className="fg-input py-1.5 text-xs" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} aria-label="Filter by status">
            <option value="">All Statuses</option>
            <option value="completed">Completed</option>
            <option value="failed">Failed</option>
            <option value="skipped">Skipped</option>
          </select>

          <select className="fg-input py-1.5 text-xs" value={modeFilter} onChange={(e) => setModeFilter(e.target.value)} aria-label="Filter by execution mode">
            <option value="">All Execution Modes</option>
            <option value="live_llm">Live LLM</option>
            <option value="deterministic">Deterministic</option>
            <option value="fallback_offline">Offline Fallback</option>
            <option value="failed">Failed Execution</option>
          </select>
        </div>

        <AgentExecutionTimeline
          logs={filteredLogs}
          expandedIds={expandedIds}
          onToggleExpand={toggleExpand}
          onInspectLog={(lg) => setDrawerState({ open: true, log: lg, job: null })}
          showCaseTag={!caseFilter}
        />
      </div>

      <InvestigationDetailsDrawer
        open={drawerState.open}
        log={drawerState.log}
        job={drawerState.job}
        onClose={() => setDrawerState({ open: false, log: null, job: null })}
      />
    </div>
  );
}
