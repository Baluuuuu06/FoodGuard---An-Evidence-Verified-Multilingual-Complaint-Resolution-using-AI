import React from 'react';
import { motion } from 'framer-motion';
import { useTheme } from '../context/ThemeContext';

/**
 * Animated pill tabs with Framer Motion layoutId indicator.
 */
export default function AnimatedTabs({ items, value, onChange, layoutGroupId = 'fg-tabs', className = '' }) {
  const { effectiveReducedMotion } = useTheme();

  return (
    <div
      role="tablist"
      className={`inline-flex p-1 rounded-xl border border-[var(--fg-border)] bg-[var(--fg-elevated)] gap-1 ${className}`.trim()}
    >
      {items.map((item) => {
        const active = item.value === value;
        return (
          <button
            key={item.value}
            type="button"
            role="tab"
            aria-selected={active}
            onClick={() => onChange(item.value)}
            className={`relative px-3 py-1.5 rounded-lg text-xs font-medium transition-colors duration-150 ${
              active
                ? 'text-[var(--fg-text)] font-semibold'
                : 'text-[var(--fg-muted)] hover:text-[var(--fg-text)]'
            }`}
          >
            {active && (
              <motion.span
                layoutId={effectiveReducedMotion ? undefined : layoutGroupId}
                transition={{ type: 'spring', stiffness: 460, damping: 36 }}
                className="absolute inset-0 rounded-lg bg-[var(--fg-surface)] shadow-sm border border-[var(--fg-border)]"
              />
            )}
            <span className="relative z-10 flex items-center gap-1.5">
              {item.icon && <item.icon className="w-3.5 h-3.5" />}
              {item.label}
            </span>
          </button>
        );
      })}
    </div>
  );
}
