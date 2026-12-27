import React, { useEffect, useState } from 'react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell, LineChart, Line, CartesianGrid } from 'recharts';
import { apiRequest } from '../../services/api';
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

export default function AnalyticsPage() {
  const [data, setData] = useState(null);

  useEffect(() => {
    apiRequest('/api/admin/analytics').then(setData).catch(() => {});
  }, []);

  if (!data) return <SkeletonLoader variant="cards" rows={4} />;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Platform Analytics & Performance"
        description="Aggregated complaint distributions, evidence types, satisfaction ratings, and AI agent latency."
      />

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <div className="fg-card-interactive p-4">
          <p className="text-xs text-[var(--fg-muted)]">Resolution Rate</p>
          <p className="font-display text-2xl font-bold mt-1 tabular-nums">{data.resolution_rate_pct}%</p>
        </div>
        <div className="fg-card-interactive p-4">
          <p className="text-xs text-[var(--fg-muted)]">Avg Consumer Rating</p>
          <p className="font-display text-2xl font-bold mt-1 tabular-nums">{data.avg_rating !== null ? `${data.avg_rating}/5` : 'N/A'}</p>
        </div>
        <div className="fg-card-interactive p-4">
          <p className="text-xs text-[var(--fg-muted)]">Feedback Submissions</p>
          <p className="font-display text-2xl font-bold mt-1 tabular-nums">{data.feedback_count}</p>
        </div>
        <div className="fg-card-interactive p-4">
          <p className="text-xs text-[var(--fg-muted)]">Tracked Agents</p>
          <p className="font-display text-2xl font-bold mt-1 tabular-nums">{data.agent_performance.length}</p>
        </div>
      </div>

      <div className="grid lg:grid-cols-2 gap-6">
        <div className="fg-card p-5">
          <h2 className="font-semibold text-sm mb-3">Complaints by Food Category</h2>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.by_category}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--fg-border)" vertical={false} />
                <XAxis dataKey="name" tick={{ fontSize: 10, fill: 'var(--fg-muted)' }} axisLine={false} tickLine={false} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: 'var(--fg-muted)' }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                <Bar dataKey="value" fill="#10B981" radius={[6, 6, 0, 0]} animationDuration={320} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="fg-card p-5">
          <h2 className="font-semibold text-sm mb-3">Complaints by Language & Evidence Type</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="h-56 min-w-0 flex flex-col">
              <p className="text-[11px] font-semibold text-[var(--fg-muted)] text-center mb-1">By Language</p>
              <div className="flex-1 min-h-0">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={data.by_language} dataKey="value" nameKey="name" outerRadius={62} label animationDuration={320}>
                      {data.by_language.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
                    </Pie>
                    <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>
            <div className="h-56 min-w-0 flex flex-col">
              <p className="text-[11px] font-semibold text-[var(--fg-muted)] text-center mb-1">By Evidence Type</p>
              <div className="flex-1 min-h-0">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={data.evidence_types} dataKey="value" nameKey="name" outerRadius={62} label animationDuration={320}>
                      {data.evidence_types.map((_, i) => <Cell key={i} fill={COLORS[(i + 2) % COLORS.length]} />)}
                    </Pie>
                    <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div className="fg-card p-5">
        <h2 className="font-semibold text-sm mb-3">Monthly Complaint Volume</h2>
        <div className="h-52">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data.monthly_trends}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--fg-border)" vertical={false} />
              <XAxis dataKey="month" tick={{ fontSize: 11, fill: 'var(--fg-muted)' }} axisLine={false} tickLine={false} />
              <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: 'var(--fg-muted)' }} axisLine={false} tickLine={false} />
              <Tooltip contentStyle={CHART_TOOLTIP_STYLE} />
              <Line type="monotone" dataKey="count" stroke="#0d9488" strokeWidth={2.5} dot={{ r: 3.5 }} animationDuration={320} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="fg-card overflow-hidden">
        <div className="px-5 py-3.5 border-b border-[var(--fg-border)]">
          <h2 className="font-semibold text-sm">AI Agent Execution Performance</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[var(--fg-elevated)]/60 border-b border-[var(--fg-border)] text-[var(--fg-muted)]">
              <tr><th className="px-4 py-2.5">Agent</th><th className="px-4 py-2.5">Runs</th><th className="px-4 py-2.5">Avg Duration (ms)</th><th className="px-4 py-2.5">Failures</th></tr>
            </thead>
            <tbody className="divide-y divide-[var(--fg-border)]">
              {data.agent_performance.map((a) => (
                <tr key={a.agent} className="hover:bg-[var(--fg-elevated)]/40 transition-colors">
                  <td className="px-4 py-2.5 font-semibold">{a.agent}</td>
                  <td className="px-4 py-2.5 tabular-nums">{a.runs}</td>
                  <td className="px-4 py-2.5 font-mono tabular-nums">{a.avg_ms}</td>
                  <td className="px-4 py-2.5 tabular-nums">{a.failures}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
