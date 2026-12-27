import React, { useEffect, useState } from 'react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, LineChart, Line, Cell, CartesianGrid } from 'recharts';
import {
  Users, FileText, Cpu, ShieldAlert, CheckCircle2, AlertOctagon, Clock,
  Play, Pause, Activity, Bot, FileQuestion, RefreshCw, AlertTriangle,
} from 'lucide-react';
import { apiRequest } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import { StatusBadge, RiskBadge } from '../../components/Badges';
import PageHeader from '../../components/PageHeader';
import { SkeletonLoader } from '../../components/SkeletonLoader';

const COLORS = ['#059669', '#0d9488', '#d97706', '#e11d48', '#6366f1', '#64748b'];

const CHART_TOOLTIP_STYLE = {
  backgroundColor: 'var(--fg-surface)',
  borderColor: 'var(--fg-border)',
  borderRadius: '10px',
  color: 'var(--fg-text)',
  fontSize: '12px',
  boxShadow: '0 8px 24px rgba(0, 0, 0, 0.14)',
};

export default function AdminDashboard({ onNavigate }) {
  const { addToast } = useToast();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [toggling, setToggling] = useState(false);

  const request = React.useRef(0);
  const loadDashboard = async (background = false) => {
    const id = ++request.current;
    try {
      const res = await apiRequest('/api/admin/dashboard');
      if (id !== request.current) return;
      setData(res);
    } catch {
      if (!background) addToast('Dashboard refresh failed.', 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboard();
    const timer = setInterval(() => {
      if (!document.hidden) loadDashboard(true);
    }, 30000);
    return () => clearInterval(timer);
  }, []);

  const handleToggleAutomation = async () => {
    if (!data) return;
    setToggling(true);
    try {
      const nextState = !data.automation?.enabled;
      const res = await apiRequest('/api/admin/automation/toggle', {
        method: 'POST',
        body: { enabled: nextState },
      });
      addToast(res.message, 'success');
      await loadDashboard();
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setToggling(false);
    }
  };

  if (loading) return <SkeletonLoader variant="cards" rows={8} />;
  if (!data) return null;
  const { kpis, risk_distribution, monthly_trends, recent_cases, recent_activity, ai_status, worker, automation } = data;
  const autoEnabled = Boolean(automation?.enabled);
  const interventionQueue = automation?.human_intervention_queue || [];
  const workflowEvents = automation?.recent_events || [];

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Operations Centre"
        description="Administrator Dashboard · Monitor automation and intervene when cases need review."
        actions={
          <>
            <button onClick={() => loadDashboard(true)} className="fg-btn-secondary text-xs">
              <RefreshCw className="w-3.5 h-3.5" /> Refresh
            </button>
            <button
              onClick={handleToggleAutomation}
              disabled={toggling}
              className={`text-xs ${autoEnabled ? 'fg-btn-secondary' : 'fg-btn-primary'}`}
            >
              {autoEnabled ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
              {autoEnabled ? 'Pause Automation' : 'Resume Automation'}
            </button>
            <button onClick={() => onNavigate(4)} className="fg-btn-primary text-xs">
              AI Investigation Workspace
            </button>
          </>
        }
      />

      {/* System Health & Automation Banner */}
      <div className="fg-card px-4 py-3 flex flex-wrap items-center justify-between gap-3 text-xs">
        <div className="flex flex-wrap items-center gap-4">
          <div className="flex items-center gap-2">
            <span className={`w-2 h-2 rounded-full ${autoEnabled ? 'bg-emerald-500' : 'bg-amber-500'}`} />
            <strong>Autonomous Mode:</strong>
            <span className={autoEnabled ? 'text-emerald-600 dark:text-emerald-400 font-semibold' : 'text-amber-600 font-semibold'}>
              {autoEnabled ? 'Active (Event-Driven)' : 'Paused (Manual Mode)'}
            </span>
          </div>
          <div className="flex items-center gap-2">
            <span className={`w-2 h-2 rounded-full ${ai_status?.ready ? 'bg-emerald-500' : 'bg-amber-500'}`} />
            <strong>Ollama AI:</strong>
            <span className="text-[var(--fg-muted)]">{ai_status?.status}</span>
          </div>
        </div>
        <div>
          <strong>Background Worker:</strong>{' '}
          <span className="text-[var(--fg-muted)]">
            {worker?.running ? 'Running' : 'Stopped'} (Active job: {worker?.active_job_id || 'Idle'})
          </span>
        </div>
      </div>

      {/* Autonomous Operations KPI Grid */}
      <div className="metrics operations grid grid-cols-2 lg:grid-cols-5 gap-3.5">
        {[
          { label: 'Total Complaints', val: kpis.total_complaints, icon: FileText },
          { label: 'Auto Investigated', val: kpis.automatically_investigated ?? 0, icon: Bot },
          { label: 'Auto Proposed', val: kpis.auto_proposed_resolutions ?? 0, icon: Activity },
          { label: 'Auto Closed Reviews', val: kpis.auto_closed_reviews ?? 0, icon: CheckCircle2 },
          { label: 'Pending Consumer Evidence', val: kpis.pending_consumer_evidence ?? 0, icon: FileQuestion },
          { label: 'Human Intervention Queue', val: kpis.human_intervention_count ?? 0, icon: ShieldAlert },
          { label: 'Failed Investigations', val: kpis.failed_investigations ?? 0, icon: AlertOctagon },
          { label: 'Automation Success Rate', val: `${kpis.automation_success_rate_pct ?? "—"}%`, icon: Cpu },
          { label: 'Avg Processing (sec)', val: kpis.avg_processing_seconds ?? 'N/A', icon: Clock },
          { label: 'Manual Intervention Rate', val: `${kpis.manual_intervention_rate_pct ?? 0}%`, icon: Users },
        ].map((k) => (
          <div key={k.label} className="fg-card-interactive p-3.5 flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 flex items-center justify-center shrink-0">
              <k.icon className="w-4 h-4" />
            </div>
            <div className="min-w-0">
              <p className="font-display text-lg font-bold leading-none tabular-nums">{k.val}</p>
              <p className="text-[11px] text-[var(--fg-muted)] mt-1 truncate">{k.label}</p>
            </div>
          </div>
        ))}
      </div>

      {/* Human Intervention Queue + Live Autonomous Workflow Events */}
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="fg-card p-5 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h2 className="font-semibold text-sm flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-amber-500" /> Human Intervention Queue ({interventionQueue.length})
            </h2>
            <button onClick={() => onNavigate(9)} className="text-xs text-emerald-600 hover:underline font-medium">
              Open Resolution Management
            </button>
          </div>
          {interventionQueue.length === 0 ? (
            <p className="text-xs text-[var(--fg-muted)] py-6 text-center">
              All complaints are progressing smoothly with zero pending human escalations.
            </p>
          ) : (
            <div className="space-y-2.5 max-h-72 overflow-y-auto pr-1">
              {interventionQueue.map((c) => (
                <div key={c.id} className="p-3 rounded-xl bg-[var(--fg-elevated)]/50 border border-[var(--fg-border)] space-y-1.5 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono font-bold text-emerald-600 dark:text-emerald-400">{c.tracking_id} · {c.product}</span>
                    <div className="flex gap-1.5">
                      <StatusBadge status={c.status} />
                      <RiskBadge risk={c.risk} />
                    </div>
                  </div>
                  <p className="text-[11px] text-[var(--fg-muted)]">
                    {c.auto_decision_reason || 'Routed for administrator inspection.'}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="fg-card p-5 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h2 className="font-semibold text-sm flex items-center gap-2">
              <Activity className="w-4 h-4 text-emerald-600" /> Live Autonomous Workflow Feed
            </h2>
            <button onClick={() => onNavigate(13)} className="text-xs text-emerald-600 hover:underline font-medium">
              Agent Monitoring
            </button>
          </div>
          {workflowEvents.length === 0 ? (
            <p className="text-xs text-[var(--fg-muted)] py-6 text-center">No workflow events recorded yet.</p>
          ) : (
            <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
              {workflowEvents.map((ev) => (
                <div key={ev.id} className="p-2.5 rounded-xl bg-[var(--fg-elevated)]/40 border border-[var(--fg-border)] text-xs flex justify-between gap-2">
                  <div className="min-w-0">
                    <span className="font-semibold text-emerald-700 dark:text-emerald-300">{ev.event_type}</span>
                    {ev.case_id && <span className="font-mono text-[11px] text-[var(--fg-muted)]"> · Case #{ev.case_id}</span>}
                    {ev.decision_code && <span className="ml-1.5 px-1.5 py-0.5 rounded bg-[var(--fg-surface)] border border-[var(--fg-border)] text-[10px] font-mono">{ev.decision_code}</span>}
                    <p className="text-[11px] text-[var(--fg-muted)] truncate mt-0.5">{ev.reason || ev.actor}</p>
                  </div>
                  <span className="text-[10px] font-mono text-[var(--fg-muted)] shrink-0">{ev.created_at}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Charts */}
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="fg-card p-5">
          <h2 className="font-semibold text-sm mb-4">Complaint Trends (Monthly)</h2>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={monthly_trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--fg-border)" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 11, fill: 'var(--fg-muted)' }} axisLine={false} tickLine={false} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: 'var(--fg-muted)' }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                <Line type="monotone" dataKey="count" stroke="#10B981" strokeWidth={2.5} dot={{ r: 3.5, fill: '#10B981' }} animationDuration={320} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="fg-card p-5">
          <h2 className="font-semibold text-sm mb-4">Risk Distribution</h2>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={risk_distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--fg-border)" vertical={false} />
                <XAxis dataKey="name" tick={{ fontSize: 11, fill: 'var(--fg-muted)' }} axisLine={false} tickLine={false} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: 'var(--fg-muted)' }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                <Bar dataKey="value" radius={[6, 6, 0, 0]} animationDuration={320}>
                  {risk_distribution.map((_, idx) => <Cell key={idx} fill={COLORS[idx % COLORS.length]} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Recent Complaints & Audit Activity */}
      <div className="grid lg:grid-cols-2 gap-6">
        <div className="fg-card p-5 space-y-3">
          <h2 className="font-semibold text-sm">Recent Complaints</h2>
          {recent_cases.map((c) => (
            <div key={c.id} className="p-3 rounded-xl bg-[var(--fg-elevated)]/50 border border-[var(--fg-border)] flex items-center justify-between gap-2 text-xs">
              <div className="min-w-0">
                <span className="font-mono font-bold text-emerald-600 dark:text-emerald-400">{c.tracking_id}</span> ·{' '}
                <span className="font-semibold">{c.product}</span>
                <p className="text-[var(--fg-muted)] truncate mt-0.5">{c.owner} — {c.description}</p>
              </div>
              <div className="flex gap-1.5 shrink-0">
                <StatusBadge status={c.status} />
                <RiskBadge risk={c.risk} />
              </div>
            </div>
          ))}
        </div>

        <div className="fg-card p-5 space-y-3">
          <h2 className="font-semibold text-sm">Recent Audit Activity</h2>
          {recent_activity.length === 0 ? (
            <p className="text-xs text-[var(--fg-muted)] py-6 text-center">No audit entries recorded yet.</p>
          ) : (
            recent_activity.map((a) => (
              <div key={a.id} className="p-3 rounded-xl bg-[var(--fg-elevated)]/50 border border-[var(--fg-border)] text-xs flex justify-between gap-2">
                <div>
                  <span className="font-semibold">{a.action}</span> by <span className="font-mono">{a.actor_id}</span>
                  <p className="text-[11px] text-[var(--fg-muted)]">{a.target_type}:{a.target_id}</p>
                </div>
                <span className="text-[11px] font-mono text-[var(--fg-muted)] shrink-0">{a.created_at}</span>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
