import React from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { ChevronDown } from 'lucide-react';
import { useTheme } from '../context/ThemeContext';

/**
 * Collapsible sidebar navigation category with active item layoutId indicator.
 */
export default function SidebarGroup({
  group,
  items,
  expanded,
  compact,
  forceExpanded,
  activeIndex,
  labels,
  onToggleGroup,
  onSelectItem,
  onHoverTooltip,
  onLeaveTooltip,
}) {
  const { effectiveReducedMotion } = useTheme();
  const isOpen = compact || forceExpanded || expanded;

  return (
    <div className="space-y-0.5">
      {!compact && (
        <button
          type="button"
          onClick={() => onToggleGroup(group.id)}
          aria-expanded={isOpen}
          className="w-full flex items-center justify-between px-2.5 py-1.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--fg-muted)] hover:text-[var(--fg-text)] transition-colors rounded-lg"
        >
          <span className="truncate">{group.title}</span>
          {!forceExpanded && (
            <ChevronDown
              className={`w-3.5 h-3.5 transition-transform duration-150 ${isOpen ? 'rotate-0' : '-rotate-90'}`}
            />
          )}
        </button>
      )}

      <AnimatePresence initial={false}>
        {isOpen && (
          <motion.div
            initial={effectiveReducedMotion || compact ? false : { height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={effectiveReducedMotion || compact ? undefined : { height: 0, opacity: 0 }}
            transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
            className="overflow-hidden space-y-0.5"
          >
            {items.map((item) => {
              const Icon = item.icon;
              const active = item.idx === activeIndex;
              const label = labels[item.idx] || item.label;
              return (
                <button
                  key={item.key}
                  type="button"
                  data-nav-key={item.key}
                  data-nav-index={item.idx}
                  aria-current={active ? 'page' : undefined}
                  aria-label={label}
                  onClick={() => onSelectItem(item.idx)}
                  onMouseEnter={(e) => compact && onHoverTooltip?.(label, e.currentTarget)}
                  onMouseLeave={() => compact && onLeaveTooltip?.()}
                  onFocus={(e) => compact && onHoverTooltip?.(label, e.currentTarget)}
                  onBlur={() => compact && onLeaveTooltip?.()}
                  className={`relative w-full flex items-center ${compact ? 'justify-center px-2' : 'px-2.5 gap-2.5'} py-2 rounded-xl text-[13px] font-medium transition-colors duration-150 group focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500/50 ${
                    active
                      ? 'text-emerald-700 dark:text-emerald-300 font-semibold'
                      : 'text-[var(--fg-muted)] hover:text-[var(--fg-text)] hover:bg-[var(--fg-elevated)]/70'
                  }`}
                >
                  {active && (
                    <motion.span
                      layoutId={effectiveReducedMotion ? undefined : 'fg-sidebar-active-pill'}
                      transition={{ type: 'spring', stiffness: 460, damping: 36 }}
                      className="absolute inset-0 rounded-xl bg-emerald-500/10 dark:bg-emerald-500/15 border border-emerald-500/25"
                    />
                  )}
                  <Icon
                    className={`relative z-10 w-4 h-4 shrink-0 transition-transform duration-150 ${
                      active ? 'text-emerald-600 dark:text-emerald-400' : 'group-hover:scale-105'
                    }`}
                  />
                  {!compact && <span className="relative z-10 truncate text-left">{label}</span>}
                </button>
              );
            })}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
