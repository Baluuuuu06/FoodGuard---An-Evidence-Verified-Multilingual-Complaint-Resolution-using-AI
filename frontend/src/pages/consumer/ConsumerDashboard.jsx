import React, { useEffect, useState } from 'react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell, CartesianGrid } from 'recharts';
import { FilePlus2, Mic, Upload, ShieldAlert, CheckCircle2, Clock, AlertOctagon, Bell, Cpu } from 'lucide-react';
import { apiRequest } from '../../services/api';
import { StatusBadge, RiskBadge, EmptyState } from '../../components/Badges';
import PageHeader from '../../components/PageHeader';
import { SkeletonLoader } from '../../components/SkeletonLoader';

const COLORS = ['#059669', '#0d9488', '#d97706', '#e11d48', '#6366f1', '#64748b'];

const CHART_TOOLTIP_STYLE = {
  backgroundColor: 'var(--fg-surface)',
  borderColor: 'var(--fg-border)',
  borderRadius: '10px',
  color: 'var(--fg-text)',
  fontSize: '12px',
};

export default function ConsumerDashboard({ onNavigate }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest('/api/consumer/dashboard')
      .then(setData)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <SkeletonLoader variant="cards" rows={5} />;
  if (!data) return <EmptyState title="Unable to load dashboard" description="Please refresh or sign in again." />;

  const { kpis, status_distribution, recent_cases, notifications, ai_status } = data;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Consumer Dashboard"
        description="Start a report, add evidence or check what needs your attention."
        actions={
          <>
            <button onClick={() => onNavigate(1)} className="fg-btn-primary text-xs">
              <FilePlus2 className="w-3.5 h-3.5" /> Register Complaint
            </button>
            <button onClick={() => onNavigate(2)} className="fg-btn-secondary text-xs">
              <Mic className="w-3.5 h-3.5" /> Voice Complaint
            </button>
            <button onClick={() => onNavigate(3)} className="fg-btn-secondary text-xs">
              <Upload className="w-3.5 h-3.5" /> Upload Evidence
            </button>
          </>
        }
      />

      <button type="button" className="case-next" onClick={() => onNavigate(8)}>
        <span><strong>Track a complaint</strong><small>Check evidence requests, findings and proposed resolutions.</small></span>
        <span aria-hidden="true">→</span>
      </button>
      <div className="metrics grid grid-cols-2 lg:grid-cols-5 gap-4">
        {[
          { label: 'Total Complaints', val: kpis.total, icon: FilePlus2, color: 'text-emerald-600 dark:text-emerald-400 bg-emerald-500/10' },
          { label: 'Pending / Action', val: kpis.pending, icon: Clock, color: 'text-amber-600 dark:text-amber-400 bg-amber-500/10' },
          { label: 'Under Investigation', val: kpis.investigating, icon: ShieldAlert, color: 'text-indigo-600 dark:text-indigo-400 bg-indigo-500/10' },
          { label: 'Resolved', val: kpis.resolved, icon: CheckCircle2, color: 'text-teal-600 dark:text-teal-400 bg-teal-500/10' },
          { label: 'Escalated', val: kpis.escalated, icon: AlertOctagon, color: 'text-rose-600 dark:text-rose-400 bg-rose-500/10' },
        ].map((card) => (
          <div key={card.label} className="fg-card-interactive p-4 flex items-center gap-3">
            <div className={`w-10 h-10 rounded-xl flex items-center justify-center shrink-0 ${card.color}`}>
              <card.icon className="w-4 h-4" />
            </div>
            <div className="min-w-0">
              <p className="font-display text-xl font-bold leading-none tabular-nums">{card.val}</p>
              <p className="text-[11px] text-[var(--fg-muted)] mt-1 truncate">{card.label}</p>
            </div>
          </div>
        ))}
      </div>

      {/* AI Service Status Banner */}
      <div
        className={`px-4 py-3 rounded-xl border flex flex-wrap items-center justify-between gap-3 text-xs ${
          ai_status?.ready
            ? 'bg-emerald-500/8 border-emerald-500/25 text-emerald-800 dark:text-emerald-200'
            : 'bg-amber-500/8 border-amber-500/25 text-amber-800 dark:text-amber-200'
        }`}
      >
        <div className="flex items-center gap-2">
          <Cpu className="w-4 h-4 shrink-0" />
          <span><strong>Local AI Engine ({ai_status?.model || 'qwen2.5:1.5b'}):</strong> {ai_status?.status}</span>
        </div>
        <button onClick={() => onNavigate(9)} className="font-semibold hover:underline shrink-0">
          Open AI Assistant →
        </button>
      </div>

      <div className="grid lg:grid-cols-12 gap-6">
        {/* Status Chart */}
        <div className="lg:col-span-6 fg-card p-5">
          <h2 className="font-semibold text-sm mb-4">Complaint Status Breakdown</h2>
          {status_distribution.length === 0 ? (
            <p className="text-xs text-[var(--fg-muted)] py-10 text-center">No complaints submitted yet.</p>
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={status_distribution}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--fg-border)" vertical={false} />
                  <XAxis dataKey="name" tick={{ fontSize: 11, fill: 'var(--fg-muted)' }} axisLine={false} tickLine={false} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: 'var(--fg-muted)' }} axisLine={false} tickLine={false} />
                  <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                  <Bar dataKey="value" radius={[6, 6, 0, 0]} animationDuration={320}>
                    {status_distribution.map((_, idx) => (
                      <Cell key={idx} fill={COLORS[idx % COLORS.length]} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* Notifications & Recent Activity */}
        <div className="lg:col-span-6 fg-card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-sm flex items-center gap-2">
              <Bell className="w-4 h-4 text-emerald-600 dark:text-emerald-400" /> Recent Notifications
            </h2>
            <button onClick={() => onNavigate(8)} className="text-xs text-emerald-600 dark:text-emerald-400 font-semibold hover:underline">
              Track Cases
            </button>
          </div>
          <div className="space-y-2.5 max-h-60 overflow-y-auto">
            {notifications.length === 0 ? (
              <p className="text-xs text-[var(--fg-muted)] py-6 text-center">No notifications yet.</p>
            ) : (
              notifications.map((n) => (
                <div key={n.id} className="p-3 rounded-xl bg-[var(--fg-elevated)]/50 border border-[var(--fg-border)] text-xs">
                  <div className="flex justify-between gap-2">
                    <span className="font-semibold">{n.title}</span>
                    <span className="text-[11px] font-mono text-[var(--fg-muted)] shrink-0">{n.created_at}</span>
                  </div>
                  <p className="text-[var(--fg-muted)] mt-1">{n.message}</p>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Recent Complaints */}
      <div className="fg-card p-5">
        <div className="flex items-center justify-between mb-4">
          <h2 className="font-semibold text-sm">Recent Complaints</h2>
          <button onClick={() => onNavigate(10)} className="text-xs text-emerald-600 dark:text-emerald-400 font-semibold hover:underline">
            View All History
          </button>
        </div>
        {recent_cases.length === 0 ? (
          <EmptyState
            title="No complaints yet"
            description="Submit your first food complaint to begin evidence verification."
            action={<button onClick={() => onNavigate(1)} className="fg-btn-primary text-xs">Register Complaint</button>}
          />
        ) : (
          <div className="divide-y divide-[var(--fg-border)]">
            {recent_cases.map((c) => (
              <div key={c.id} className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-bold text-emerald-600 dark:text-emerald-400">{c.tracking_id || `#${c.id}`}</span>
                    <span className="font-semibold text-sm">{c.product}</span>
                  </div>
                  <p className="text-xs text-[var(--fg-muted)] line-clamp-1 mt-0.5">{c.description}</p>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <StatusBadge status={c.status} />
                  <RiskBadge risk={c.risk} />
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
