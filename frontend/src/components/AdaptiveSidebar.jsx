import React, { useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import { ChevronLeft, ChevronRight, Pin, PinOff, Search, X } from 'lucide-react';
import { useTheme } from '../context/ThemeContext';
import SidebarGroup from './SidebarGroup';
import SidebarResizeHandle from './SidebarResizeHandle';

/**
 * Adjustable desktop sidebar supporting Expanded, Compact (72px), and Custom Resizable (220–340px) modes,
 * grouped collapsible categories persisted per role, quick navigation search, and floating tooltips.
 */
export default function AdaptiveSidebar({
  navGroups,
  navItems,
  activeIndex,
  labels,
  isAdmin,
  onSelectNav,
}) {
  const { prefs, updatePrefs, effectiveReducedMotion } = useTheme();
  const storageKey = isAdmin ? 'fg_nav_groups_admin' : 'fg_nav_groups_consumer';

  const [groupOpen, setGroupOpen] = useState(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(storageKey) || 'null');
      if (saved && typeof saved === 'object') return saved;
    } catch {}
    return Object.fromEntries(navGroups.map((g) => [g.id, true]));
  });

  const [search, setSearch] = useState('');
  const [pinned, setPinned] = useState(true);
  const [hoverPeek, setHoverPeek] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [tooltip, setTooltip] = useState(null);
  const navRef = useRef(null);

  const isCompact = prefs.sidebarMode === 'compact' && !(hoverPeek && !pinned);
  const sidebarWidth = isCompact ? 72 : prefs.sidebarWidth;

  // Reload group state cleanly when switching between consumer & admin
  useEffect(() => {
    try {
      const saved = JSON.parse(localStorage.getItem(storageKey) || 'null');
      if (saved && typeof saved === 'object') {
        setGroupOpen(saved);
        return;
      }
    } catch {}
    setGroupOpen(Object.fromEntries(navGroups.map((g) => [g.id, true])));
  }, [storageKey, navGroups]);

  // Auto-expand whichever category holds the active route
  useEffect(() => {
    const activeItem = navItems[activeIndex];
    if (!activeItem) return;
    const ownerGroup = navGroups.find((g) => g.keys.includes(activeItem.key));
    if (ownerGroup) {
      setGroupOpen((prev) => {
        if (prev[ownerGroup.id]) return prev;
        const next = { ...prev, [ownerGroup.id]: true };
        try { localStorage.setItem(storageKey, JSON.stringify(next)); } catch {}
        return next;
      });
    }
  }, [activeIndex, navItems, navGroups, storageKey]);

  const toggleGroup = (id) => {
    setGroupOpen((prev) => {
      const next = { ...prev, [id]: !prev[id] };
      try { localStorage.setItem(storageKey, JSON.stringify(next)); } catch {}
      return next;
    });
  };

  const indexedByKey = useMemo(() => {
    const map = {};
    navItems.forEach((item, idx) => {
      map[item.key] = { ...item, idx };
    });
    return map;
  }, [navItems]);

  const q = search.trim().toLowerCase();

  const handleNavKeyDown = (e) => {
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    const buttons = Array.from(navRef.current?.querySelectorAll('button[data-nav-key]') || []);
    const idx = buttons.indexOf(document.activeElement);
    if (idx === -1) return;
    e.preventDefault();
    const nextIdx = e.key === 'ArrowDown' ? (idx + 1) % buttons.length : (idx - 1 + buttons.length) % buttons.length;
    buttons[nextIdx]?.focus();
  };

  const showTooltip = (label, el) => {
    if (!el) return;
    const rect = el.getBoundingClientRect();
    setTooltip({ label, top: rect.top + rect.height / 2, left: rect.right + 10 });
  };

  return (
    <aside
      onMouseEnter={() => !pinned && prefs.sidebarMode === 'compact' && setHoverPeek(true)}
      onMouseLeave={() => {
        setHoverPeek(false);
        setTooltip(null);
      }}
      style={{
        width: `${sidebarWidth}px`,
        transition: dragging || effectiveReducedMotion ? 'none' : 'width 200ms cubic-bezier(0.22, 1, 0.36, 1)',
      }}
      className="hidden lg:flex relative flex-col shrink-0 border-r border-[var(--fg-border)] bg-[var(--fg-sidebar)] select-none h-[calc(100vh-3.5rem)] sticky top-14"
    >
      {/* Sticky Sidebar Header */}
      <div className="p-2.5 border-b border-[var(--fg-border)] space-y-2 shrink-0">
        <div className={`flex items-center ${isCompact ? 'justify-center' : 'justify-between'} gap-1`}>
          {!isCompact && (
            <span className="text-[11px] font-semibold text-[var(--fg-muted)] px-1.5 uppercase tracking-wider">
              Navigation
            </span>
          )}
          <div className="flex items-center gap-1">
            {!isCompact && (
              <button
                type="button"
                onClick={() => setPinned((p) => !p)}
                title={pinned ? 'Unpin sidebar (auto-peek when compact)' : 'Pin sidebar open'}
                aria-label={pinned ? 'Unpin sidebar' : 'Pin sidebar'}
                className={`p-1.5 rounded-lg text-[var(--fg-muted)] hover:text-[var(--fg-text)] hover:bg-[var(--fg-elevated)] transition-colors ${
                  !pinned ? 'text-emerald-600 dark:text-emerald-400' : ''
                }`}
              >
                {pinned ? <Pin className="w-3.5 h-3.5" /> : <PinOff className="w-3.5 h-3.5" />}
              </button>
            )}
            <button
              type="button"
              onClick={() => updatePrefs({ sidebarMode: prefs.sidebarMode === 'compact' ? 'expanded' : 'compact' })}
              aria-label={isCompact ? 'Expand sidebar' : 'Collapse sidebar'}
              title={isCompact ? 'Expand sidebar' : 'Collapse sidebar to icons'}
              className="p-1.5 rounded-lg text-[var(--fg-muted)] hover:text-[var(--fg-text)] hover:bg-[var(--fg-elevated)] transition-colors"
            >
              {isCompact ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
            </button>
          </div>
        </div>

        {!isCompact && (
          <div className="relative">
            <Search className="w-3.5 h-3.5 absolute left-2.5 top-1/2 -translate-y-1/2 text-[var(--fg-muted)]" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Jump to module..."
              aria-label="Filter navigation modules"
              className="w-full pl-8 pr-7 py-1.5 rounded-lg text-xs border border-[var(--fg-border)] bg-[var(--fg-elevated)]/70 text-[var(--fg-text)] placeholder-[var(--fg-muted)] focus:outline-none focus:border-emerald-500 transition"
            />
            {search && (
              <button
                type="button"
                onClick={() => setSearch('')}
                aria-label="Clear navigation filter"
                className="absolute right-2 top-1/2 -translate-y-1/2 text-[var(--fg-muted)] hover:text-[var(--fg-text)]"
              >
                <X className="w-3 h-3" />
              </button>
            )}
          </div>
        )}
      </div>

      {/* Scrollable Navigation Groups */}
      <nav
        ref={navRef}
        onKeyDown={handleNavKeyDown}
        aria-label="Portal Navigation"
        className="flex-1 overflow-y-auto px-2 py-2.5 space-y-3"
      >
        {navGroups.map((group) => {
          const items = group.keys
            .map((k) => indexedByKey[k])
            .filter(Boolean)
            .filter((item) => {
              if (!q) return true;
              const lbl = (labels[item.idx] || item.label).toLowerCase();
              return lbl.includes(q) || item.label.toLowerCase().includes(q) || group.title.toLowerCase().includes(q);
            });
          if (items.length === 0) return null;
          return (
            <SidebarGroup
              key={group.id}
              group={group}
              items={items}
              expanded={groupOpen[group.id] !== false}
              compact={isCompact}
              forceExpanded={Boolean(q)}
              activeIndex={activeIndex}
              labels={labels}
              onToggleGroup={toggleGroup}
              onSelectItem={(idx) => {
                setTooltip(null);
                onSelectNav(idx);
              }}
              onHoverTooltip={showTooltip}
              onLeaveTooltip={() => setTooltip(null)}
            />
          );
        })}
      </nav>

      {/* Sticky Footer */}
      <div className="p-2.5 border-t border-[var(--fg-border)] text-[11px] text-[var(--fg-muted)] shrink-0">
        {isCompact ? (
          <div className="text-center font-semibold text-emerald-600 dark:text-emerald-400">FG</div>
        ) : (
          <div className="px-1 space-y-0.5">
            <p className="font-medium text-[var(--fg-text)] truncate">FoodGuard AI</p>
            <p className="text-[10px] opacity-80 truncate">AI-Powered Food Safety Platform</p>
          </div>
        )}
      </div>

      {/* Resizable Handle when Expanded */}
      {!isCompact && (
        <SidebarResizeHandle
          width={prefs.sidebarWidth}
          onChangeWidth={(w) => updatePrefs({ sidebarWidth: w })}
          onDragStateChange={setDragging}
        />
      )}

      {/* Floating Tooltip for Compact Mode */}
      {tooltip &&
        isCompact &&
        createPortal(
          <div
            role="tooltip"
            style={{ top: `${tooltip.top}px`, left: `${tooltip.left}px`, transform: 'translateY(-50%)' }}
            className="fixed z-50 px-2.5 py-1.5 rounded-lg text-xs font-medium bg-slate-900 text-white dark:bg-[#182231] dark:text-[#E4EAF3] border border-slate-700/80 shadow-lg pointer-events-none whitespace-nowrap"
          >
            {tooltip.label}
          </div>,
          document.body
        )}
    </aside>
  );
}
