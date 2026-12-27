import React, { useEffect, useMemo, useRef, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import {
  Bell, CheckCheck, ChevronDown, ChevronRight, Cpu, Globe, Home, LogOut, Menu, Moon,
  PanelLeftClose, PanelLeftOpen, Shield, Sliders, Sun, UserCog, X
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import { apiRequest } from '../services/api';
import AdaptiveSidebar from '../components/AdaptiveSidebar';
import PageTransition from '../components/PageTransition';

export default function PortalLayout({ navItems, navGroups, activeIndex, onSelectNav, onGoHome, children }) {
  const { user, logout } = useAuth();
  const { resolvedTheme, toggleTheme, lang, setLang, t, prefs, updatePrefs, effectiveReducedMotion } = useTheme();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [notifs, setNotifs] = useState([]);
  const [unread, setUnread] = useState(0);
  const [health, setHealth] = useState(null);

  const notifRef = useRef(null);
  const profileRef = useRef(null);

  const isAdmin = user?.role === 'admin';
  const labels = isAdmin ? t.adminNav : t.consumerNav;
  const activeItem = navItems[activeIndex] || navItems[0];
  const activeLabel = labels[activeIndex] || activeItem?.label || '';

  const activeGroupTitle = useMemo(() => {
    const grp = navGroups.find((g) => g.keys.includes(activeItem?.key));
    return grp?.title || '';
  }, [navGroups, activeItem]);

  useEffect(() => {
    let active = true;
    apiRequest('/api/health').then((d) => active && setHealth(d)).catch(() => {});
    if (!isAdmin) {
      apiRequest('/api/consumer/notifications')
        .then((d) => {
          if (active) {
            setNotifs(d.items || []);
            setUnread(d.unread || 0);
          }
        })
        .catch(() => {});
    }
    return () => {
      active = false;
    };
  }, [isAdmin, activeIndex]);

  // Prevent background scrolling when mobile drawer is open & close overlays on Escape
  useEffect(() => {
    if (mobileOpen) {
      document.body.style.overflow = 'hidden';
    } else {
      document.body.style.overflow = '';
    }
    return () => {
      document.body.style.overflow = '';
    };
  }, [mobileOpen]);

  useEffect(() => {
    const onKey = (e) => {
      if (e.key === 'Escape') {
        setMobileOpen(false);
        setNotifOpen(false);
        setProfileOpen(false);
      }
    };
    const onPointerDown = (e) => {
      if (notifOpen && notifRef.current && !notifRef.current.contains(e.target)) {
        setNotifOpen(false);
      }
      if (profileOpen && profileRef.current && !profileRef.current.contains(e.target)) {
        setProfileOpen(false);
      }
    };
    window.addEventListener('keydown', onKey);
    window.addEventListener('pointerdown', onPointerDown);
    return () => {
      window.removeEventListener('keydown', onKey);
      window.removeEventListener('pointerdown', onPointerDown);
    };
  }, [notifOpen, profileOpen]);

  const markAllRead = async () => {
    try {
      await apiRequest('/api/consumer/notifications/read', { method: 'POST', body: {} });
      setUnread(0);
      setNotifs((prev) => prev.map((n) => ({ ...n, is_read: 1 })));
    } catch {}
  };

  const indexedByKey = useMemo(() => {
    const map = {};
    navItems.forEach((item, idx) => {
      map[item.key] = { ...item, idx };
    });
    return map;
  }, [navItems]);

  const aiState = health?.ai_state || (health?.ollama?.ready ? 'online' : 'offline');
  const aiBadge = {
    online: {
      cls: 'bg-emerald-500/10 border-emerald-500/25 text-emerald-700 dark:text-emerald-300',
      dot: 'bg-emerald-500',
      label: `AI Online · ${health?.ollama?.model || 'qwen2.5:1.5b'}`,
    },
    processing: {
      cls: 'bg-indigo-500/10 border-indigo-500/25 text-indigo-700 dark:text-indigo-300',
      dot: 'bg-indigo-500',
      label: 'AI Processing...',
    },
    degraded: {
      cls: 'bg-orange-500/10 border-orange-500/25 text-orange-700 dark:text-orange-300',
      dot: 'bg-orange-500',
      label: 'AI Degraded',
    },
    offline: {
      cls: 'bg-amber-500/10 border-amber-500/25 text-amber-700 dark:text-amber-300',
      dot: 'bg-amber-500',
      label: 'AI Offline (Core Active)',
    },
  }[aiState] || {
    cls: 'bg-amber-500/10 border-amber-500/25 text-amber-700 dark:text-amber-300',
    dot: 'bg-amber-500',
    label: 'AI Offline',
  };

  const initials = (user?.name || user?.id || 'FG')
    .split(/\s+/)
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  return (
    <div className="min-h-screen flex flex-col bg-[var(--fg-bg)] text-[var(--fg-text)]">
      {/* Minimal Clean Top Header */}
      <header className="sticky top-0 z-30 h-14 px-3 sm:px-5 flex items-center justify-between gap-3 border-b border-[var(--fg-border)] bg-[var(--fg-surface)]/90 backdrop-blur-md">
        <div className="flex items-center gap-2.5 min-w-0">
          <button
            type="button"
            onClick={() => setMobileOpen((v) => !v)}
            className="lg:hidden p-1.5 rounded-lg border border-[var(--fg-border)] hover:bg-[var(--fg-elevated)] transition-colors"
            aria-label="Toggle navigation menu"
          >
            {mobileOpen ? <X className="w-4 h-4" /> : <Menu className="w-4 h-4" />}
          </button>

          <button
            type="button"
            onClick={onGoHome}
            title="Return to Home"
            aria-label="Return to Home"
            className="w-8 h-8 rounded-xl bg-gradient-to-br from-emerald-500/15 to-teal-500/15 border border-emerald-500/30 text-emerald-700 dark:text-emerald-300 flex items-center justify-center shrink-0 hover:bg-emerald-500/20 hover:scale-105 active:scale-95 transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500"
          >
            <Home className="w-4 h-4" />
          </button>

          <div className="flex items-center gap-2 min-w-0 text-xs sm:text-sm">
            <button
              type="button"
              onClick={onGoHome}
              title="Return to Home"
              className="hidden sm:block font-display font-bold tracking-tight text-[var(--fg-text)] hover:text-emerald-600 dark:hover:text-emerald-400 transition-colors truncate focus-visible:outline-none focus-visible:underline"
            >
              {t.brand}
            </button>
            <span className="hidden sm:inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border border-emerald-500/20 shrink-0">
              {isAdmin ? t.adminPortal : t.consumerPortal}
            </span>
            <nav aria-label="Breadcrumb" className="hidden md:flex items-center gap-1 text-xs text-[var(--fg-muted)] min-w-0">
              <ChevronRight className="w-3.5 h-3.5 shrink-0 opacity-60" />
              {activeGroupTitle && (
                <>
                  <span className="truncate max-w-[140px]">{activeGroupTitle}</span>
                  <ChevronRight className="w-3.5 h-3.5 shrink-0 opacity-60" />
                </>
              )}
              <span className="font-medium text-[var(--fg-text)] truncate max-w-[200px]">{activeLabel}</span>
            </nav>
          </div>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          {/* AI Service Status Pill */}
          <div
            title={health?.ollama?.status || 'Checking AI service'}
            className={`hidden xl:inline-flex items-center gap-1.5 whitespace-nowrap px-2.5 py-1 rounded-full text-[11px] font-medium border ${aiBadge.cls}`}
          >
            {aiState === 'processing' ? (
              <Cpu className="w-3 h-3 animate-spin shrink-0" />
            ) : (
              <span className={`w-1.5 h-1.5 rounded-full ${aiBadge.dot}`} />
            )}
            <span>{aiBadge.label}</span>
          </div>

          {/* Language Selector */}
          <div className="flex items-center gap-1 px-2 py-1 rounded-lg border border-[var(--fg-border)] bg-[var(--fg-elevated)]/70 text-xs">
            <Globe className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400 shrink-0" />
            <select
              value={lang}
              onChange={(e) => setLang(e.target.value)}
              aria-label="Interface language"
              className="bg-transparent focus:outline-none font-medium cursor-pointer text-[var(--fg-text)]"
            >
              <option value="en" className="bg-[var(--fg-surface)]">EN</option>
              <option value="te" className="bg-[var(--fg-surface)]">తెలుగు</option>
              <option value="hi" className="bg-[var(--fg-surface)]">हिन्दी</option>
            </select>
          </div>

          {/* Theme Switch */}
          <button
            type="button"
            onClick={toggleTheme}
            aria-label="Toggle theme"
            title={resolvedTheme === 'dark' ? t.lightMode : t.darkMode}
            className="p-1.5 rounded-lg border border-[var(--fg-border)] hover:bg-[var(--fg-elevated)] transition-colors"
          >
            {resolvedTheme === 'dark' ? (
              <Sun className="w-4 h-4 text-amber-400" />
            ) : (
              <Moon className="w-4 h-4 text-slate-600" />
            )}
          </button>

          {/* Notifications (Consumer) */}
          {!isAdmin && (
            <div className="relative" ref={notifRef}>
              <button
                type="button"
                onClick={() => {
                  setProfileOpen(false);
                  setNotifOpen((v) => !v);
                }}
                aria-label="Notifications"
                aria-expanded={notifOpen}
                className="relative p-1.5 rounded-lg border border-[var(--fg-border)] hover:bg-[var(--fg-elevated)] transition-colors"
              >
                <Bell className={`w-4 h-4 ${unread > 0 ? 'text-emerald-600 dark:text-emerald-400' : ''}`} />
                {unread > 0 && (
                  <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-rose-600 text-white text-[10px] font-bold flex items-center justify-center tabular-nums">
                    {unread > 9 ? '9+' : unread}
                  </span>
                )}
              </button>

              <AnimatePresence>
                {notifOpen && (
                  <motion.div
                    initial={{ opacity: 0, y: 6, scale: 0.97 }}
                    animate={{ opacity: 1, y: 0, scale: 1 }}
                    exit={{ opacity: 0, y: 4, scale: 0.97 }}
                    transition={{ duration: effectiveReducedMotion ? 0.01 : 0.15 }}
                    className="absolute right-0 mt-2 w-80 max-w-[calc(100vw-2rem)] fg-card p-3 shadow-xl z-40"
                  >
                    <div className="flex items-center justify-between pb-2 mb-2 border-b border-[var(--fg-border)]">
                      <span className="font-semibold text-xs">{t.notifications}</span>
                      {unread > 0 && (
                        <button onClick={markAllRead} className="text-xs text-emerald-600 dark:text-emerald-400 hover:underline flex items-center gap-1">
                          <CheckCheck className="w-3.5 h-3.5" /> {t.markAllRead}
                        </button>
                      )}
                    </div>
                    <div className="max-h-72 overflow-y-auto space-y-2">
                      {notifs.length === 0 ? (
                        <p className="text-xs text-[var(--fg-muted)] py-4 text-center">{t.noNotifications}</p>
                      ) : (
                        notifs.map((n) => (
                          <div
                            key={n.id}
                            className={`p-2.5 rounded-xl text-xs border ${
                              n.is_read
                                ? 'border-[var(--fg-border)] opacity-75'
                                : 'border-emerald-500/30 bg-emerald-500/5'
                            }`}
                          >
                            <p className="font-semibold">{n.title}</p>
                            <p className="text-[var(--fg-muted)] mt-0.5">{n.message}</p>
                          </div>
                        ))
                      )}
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          )}

          {/* Profile Avatar & Dropdown */}
          <div className="relative" ref={profileRef}>
            <button
              type="button"
              onClick={() => {
                setNotifOpen(false);
                setProfileOpen((v) => !v);
              }}
              aria-label="Account menu"
              aria-expanded={profileOpen}
              className="flex items-center gap-2 pl-1 pr-2 py-1 rounded-xl border border-[var(--fg-border)] hover:bg-[var(--fg-elevated)] transition-colors"
            >
              {user?.avatar_url ? (
                <img src={user.avatar_url} alt={user.name} className="w-6 h-6 rounded-full object-cover" />
              ) : (
                <span className="w-6 h-6 rounded-full bg-emerald-600 text-white text-[10px] font-bold flex items-center justify-center">
                  {initials}
                </span>
              )}
              <span className="hidden sm:inline text-xs font-medium max-w-[110px] truncate">{user?.name || user?.id}</span>
              <ChevronDown className={`w-3.5 h-3.5 text-[var(--fg-muted)] transition-transform duration-150 ${profileOpen ? 'rotate-180' : ''}`} />
            </button>

            <AnimatePresence>
              {profileOpen && (
                <motion.div
                  initial={{ opacity: 0, y: 6, scale: 0.97 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: 4, scale: 0.97 }}
                  transition={{ duration: effectiveReducedMotion ? 0.01 : 0.15 }}
                  className="absolute right-0 mt-2 w-60 fg-card p-2 shadow-xl z-40 text-xs space-y-1"
                >
                  <div className="px-2.5 py-2 border-b border-[var(--fg-border)]">
                    <p className="font-semibold truncate">{user?.name}</p>
                    <p className="text-[11px] text-[var(--fg-muted)] font-mono truncate">@{user?.id} · {isAdmin ? 'Admin' : 'Consumer'}</p>
                  </div>

                  <button
                    type="button"
                    onClick={() => {
                      updatePrefs({ sidebarMode: prefs.sidebarMode === 'compact' ? 'expanded' : 'compact' });
                      setProfileOpen(false);
                    }}
                    className="w-full flex items-center gap-2 px-2.5 py-2 rounded-lg hover:bg-[var(--fg-elevated)] transition-colors text-left"
                  >
                    {prefs.sidebarMode === 'compact' ? <PanelLeftOpen className="w-3.5 h-3.5 text-[var(--fg-muted)]" /> : <PanelLeftClose className="w-3.5 h-3.5 text-[var(--fg-muted)]" />}
                    <span>{prefs.sidebarMode === 'compact' ? 'Expand Sidebar' : 'Compact Sidebar'}</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => {
                      onSelectNav(14);
                      setProfileOpen(false);
                    }}
                    className="w-full flex items-center gap-2 px-2.5 py-2 rounded-lg hover:bg-[var(--fg-elevated)] transition-colors text-left"
                  >
                    {isAdmin ? <Sliders className="w-3.5 h-3.5 text-[var(--fg-muted)]" /> : <UserCog className="w-3.5 h-3.5 text-[var(--fg-muted)]" />}
                    <span>{isAdmin ? 'System & Appearance' : 'Profile & Appearance'}</span>
                  </button>

                  <div className="pt-1 border-t border-[var(--fg-border)]">
                    <button
                      type="button"
                      onClick={() => {
                        setProfileOpen(false);
                        logout();
                      }}
                      title={t.signOut}
                      className="w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-rose-600 dark:text-rose-400 hover:bg-rose-500/10 transition-colors font-medium text-left"
                    >
                      <LogOut className="w-3.5 h-3.5" />
                      <span>{t.signOut}</span>
                    </button>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </div>
      </header>

      <div className="flex flex-1 min-h-0">
        {/* Adjustable Desktop Sidebar */}
        <AdaptiveSidebar
          navGroups={navGroups}
          navItems={navItems}
          activeIndex={activeIndex}
          labels={labels}
          isAdmin={isAdmin}
          onSelectNav={onSelectNav}
        />

        {/* Animated Mobile / Tablet Drawer */}
        <AnimatePresence>
          {mobileOpen && (
            <div className="fixed inset-0 z-40 lg:hidden flex">
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                transition={{ duration: effectiveReducedMotion ? 0.01 : 0.18 }}
                className="fixed inset-0 bg-slate-950/60 backdrop-blur-[2px]"
                onClick={() => setMobileOpen(false)}
              />
              <motion.div
                initial={{ x: '-100%' }}
                animate={{ x: 0 }}
                exit={{ x: '-100%' }}
                transition={{ duration: effectiveReducedMotion ? 0.01 : 0.22, ease: [0.22, 1, 0.36, 1] }}
                className="relative w-72 max-w-[85vw] bg-[var(--fg-sidebar)] border-r border-[var(--fg-border)] h-full flex flex-col p-3 overflow-y-auto z-50 shadow-2xl"
              >
                <div className="flex items-center justify-between pb-3 mb-2 border-b border-[var(--fg-border)]">
                  <span className="font-display font-bold text-emerald-700 dark:text-emerald-300 flex items-center gap-2">
                    <Shield className="w-4 h-4" /> {t.brand}
                  </span>
                  <button
                    type="button"
                    onClick={() => setMobileOpen(false)}
                    aria-label="Close navigation menu"
                    className="p-1.5 rounded-lg hover:bg-[var(--fg-elevated)]"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>

                <nav className="space-y-4 flex-1 overflow-y-auto py-1">
                  {navGroups.map((group) => {
                    const items = group.keys.map((k) => indexedByKey[k]).filter(Boolean);
                    return (
                      <div key={group.id} className="space-y-1">
                        <p className="px-2.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--fg-muted)]">
                          {group.title}
                        </p>
                        {items.map((item) => {
                          const Icon = item.icon;
                          const active = item.idx === activeIndex;
                          return (
                            <button
                              key={item.key}
                              aria-current={active ? "page" : undefined}
                              data-mobile-index={item.idx}
                              type="button"
                              onClick={() => {
                                onSelectNav(item.idx);
                                setMobileOpen(false);
                              }}
                              className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-colors ${
                                active
                                  ? 'bg-emerald-500/12 text-emerald-700 dark:text-emerald-300 font-semibold border border-emerald-500/25'
                                  : 'text-[var(--fg-muted)] hover:text-[var(--fg-text)] hover:bg-[var(--fg-elevated)]'
                              }`}
                            >
                              <Icon className="w-4 h-4 shrink-0" />
                              <span className="truncate">{labels[item.idx] || item.label}</span>
                            </button>
                          );
                        })}
                      </div>
                    );
                  })}
                </nav>

                <div className="pt-3 mt-3 border-t border-[var(--fg-border)] space-y-2">
                  <div className="px-1">
                    <p className="text-[11px] font-semibold text-[var(--fg-text)]">FoodGuard AI</p>
                    <p className="text-[10px] text-[var(--fg-muted)]">AI-Powered Food Safety Platform</p>
                  </div>
                  <button type="button" onClick={logout} className="fg-btn-secondary w-full text-rose-600 dark:text-rose-400">
                    <LogOut className="w-4 h-4" /> {t.signOut}
                  </button>
                </div>
              </motion.div>
            </div>
          )}
        </AnimatePresence>

        {/* Main Animated Content Area */}
        <main className="flex-1 min-w-0 p-4 sm:p-6 lg:p-8">
          <div className="max-w-[1440px] w-full mx-auto">
            <PageTransition routeKey={`${isAdmin ? 'admin' : 'consumer'}-${activeItem?.key || activeIndex}`}>
              {children}
            </PageTransition>
          </div>
        </main>
      </div>
    </div>
  );
}
