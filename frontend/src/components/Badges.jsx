import React from 'react';
import { FileQuestion } from 'lucide-react';
import { SkeletonLoader } from './SkeletonLoader';

const STATUS_STYLES = {
  Submitted: 'bg-slate-500/10 text-slate-700 dark:text-slate-300 border-slate-500/20',
  'Evidence Processing': 'bg-sky-500/10 text-sky-700 dark:text-sky-300 border-sky-500/25',
  'AI Investigation': 'bg-indigo-500/10 text-indigo-700 dark:text-indigo-300 border-indigo-500/25',
  'Human Review': 'bg-amber-500/10 text-amber-700 dark:text-amber-300 border-amber-500/25',
  'Under Review': 'bg-amber-500/10 text-amber-700 dark:text-amber-300 border-amber-500/25',
  'Resolution Proposed': 'bg-teal-500/10 text-teal-700 dark:text-teal-300 border-teal-500/25',
  Resolved: 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border-emerald-500/25',
  'Needs More Evidence': 'bg-orange-500/10 text-orange-700 dark:text-orange-300 border-orange-500/25',
  Escalated: 'bg-rose-500/10 text-rose-700 dark:text-rose-300 border-rose-500/25',
  Reopened: 'bg-purple-500/10 text-purple-700 dark:text-purple-300 border-purple-500/25',
  Withdrawn: 'bg-zinc-500/10 text-zinc-700 dark:text-zinc-300 border-zinc-500/25',
  'Investigation Failed': 'bg-red-500/10 text-red-700 dark:text-red-300 border-red-500/25',
  Active: 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border-emerald-500/25',
  Pending: 'bg-amber-500/10 text-amber-700 dark:text-amber-300 border-amber-500/25',
  Rejected: 'bg-rose-500/10 text-rose-700 dark:text-rose-300 border-rose-500/25',
  Suspended: 'bg-red-500/10 text-red-700 dark:text-red-300 border-red-500/25',
};

const RISK_STYLES = {
  Low: 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border-emerald-500/25',
  Moderate: 'bg-amber-500/10 text-amber-700 dark:text-amber-300 border-amber-500/25',
  High: 'bg-orange-500/10 text-orange-700 dark:text-orange-300 border-orange-500/25',
  Critical: 'bg-rose-500/10 text-rose-700 dark:text-rose-300 border-rose-500/25',
  'Insufficient evidence': 'bg-slate-500/10 text-slate-700 dark:text-slate-300 border-slate-500/20',
  Unassessed: 'bg-slate-500/10 text-slate-600 dark:text-slate-400 border-slate-500/20',
};

export function StatusBadge({ status }) {
  const cls = STATUS_STYLES[status] || 'bg-slate-500/10 text-slate-700 dark:text-slate-300 border-slate-500/20';
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-semibold border ${cls}`}>
      {status || 'Unknown'}
    </span>
  );
}

export function RiskBadge({ risk }) {
  const cls = RISK_STYLES[risk] || RISK_STYLES.Unassessed;
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-semibold border ${cls}`}>
      {risk || 'Unassessed'}
    </span>
  );
}

export function SkeletonBlock({ rows = 3 }) {
  return <SkeletonLoader variant="rows" rows={rows} />;
}

export function EmptyState({ title, description, action }) {
  return (
    <div className="fg-card p-10 text-center flex flex-col items-center justify-center gap-3">
      <div className="w-12 h-12 rounded-2xl bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 flex items-center justify-center">
        <FileQuestion className="w-6 h-6" />
      </div>
      <h3 className="text-base font-semibold text-[var(--fg-text)]">{title}</h3>
      <p className="text-sm text-[var(--fg-muted)] max-w-md">{description}</p>
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}
