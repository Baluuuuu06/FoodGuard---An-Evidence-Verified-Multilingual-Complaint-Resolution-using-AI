import React from 'react';

export function SkeletonLoader({ variant = 'rows', rows = 4 }) {
  if (variant === 'cards') {
    return (
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 animate-pulse" aria-hidden="true">
        {Array.from({ length: rows }).map((_, i) => (
          <div key={i} className="fg-card p-4 space-y-2.5">
            <div className="w-9 h-9 rounded-xl bg-slate-200 dark:bg-slate-800" />
            <div className="h-5 w-14 rounded bg-slate-200 dark:bg-slate-800" />
            <div className="h-3 w-24 rounded bg-slate-200/80 dark:bg-slate-800/70" />
          </div>
        ))}
      </div>
    );
  }

  return (
    <div className="space-y-3 animate-pulse" aria-hidden="true">
      {Array.from({ length: rows }).map((_, i) => (
        <div
          key={i}
          className="h-16 rounded-2xl border border-[var(--fg-border)] bg-slate-200/50 dark:bg-slate-800/50"
        />
      ))}
    </div>
  );
}

export default SkeletonLoader;
