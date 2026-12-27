import React from 'react';

/**
 * Consistent minimal SaaS page header with concise subtitle, badge, and actions.
 */
export default function PageHeader({ title, description, badge, actions }) {
  return (
    <div className="portal-title flex flex-wrap items-center justify-between gap-4">
      <div className="space-y-1 min-w-0 flex-auto">
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="text-xl sm:text-2xl font-bold tracking-tight text-[var(--fg-text)]">{title}</h1>
          {badge}
        </div>
        {description && (
          <p className="text-xs sm:text-sm text-[var(--fg-muted)] max-w-3xl">{description}</p>
        )}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}
