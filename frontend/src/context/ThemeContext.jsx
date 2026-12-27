import React, { createContext, useContext, useEffect, useMemo, useState } from 'react';
import { UI_TRANSLATIONS } from '../i18n/translations';

const ThemeContext = createContext(null);

const DEFAULT_PREFS = {
  sidebarMode: 'expanded', // 'expanded' | 'compact'
  sidebarWidth: 260,       // 220..340
  density: 'comfortable',  // 'comfortable' | 'compact'
  pageAnimations: true,
  motionBlur: true,
  reducedMotion: 'system', // 'system' | 'on' | 'off'
};

function loadInitialPrefs() {
  try {
    const raw = localStorage.getItem('fg_ui_prefs');
    if (raw) {
      const parsed = JSON.parse(raw);
      return {
        ...DEFAULT_PREFS,
        ...parsed,
        sidebarWidth: Math.min(340, Math.max(220, Number(parsed.sidebarWidth) || 260)),
      };
    }
  } catch {}
  return DEFAULT_PREFS;
}

export function ThemeProvider({ children }) {
  const [theme, setTheme] = useState(() => localStorage.getItem('fg_theme') || 'light');
  const [systemTheme, setSystemTheme] = useState(() =>
    typeof window !== 'undefined' && window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
  );
  const [osReducedMotion, setOsReducedMotion] = useState(() =>
    typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
  );
  const [lang, setLang] = useState(() => localStorage.getItem('fg_lang') || 'en');
  const [prefs, setPrefs] = useState(loadInitialPrefs);

  useEffect(() => {
    const mqDark = window.matchMedia?.('(prefers-color-scheme: dark)');
    const mqMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)');
    const onDark = (e) => setSystemTheme(e.matches ? 'dark' : 'light');
    const onMotion = (e) => setOsReducedMotion(e.matches);
    mqDark?.addEventListener?.('change', onDark);
    mqMotion?.addEventListener?.('change', onMotion);
    return () => {
      mqDark?.removeEventListener?.('change', onDark);
      mqMotion?.removeEventListener?.('change', onMotion);
    };
  }, []);

  const resolvedTheme = theme === 'system' ? systemTheme : theme;
  const effectiveReducedMotion =
    prefs.reducedMotion === 'on' ? true : prefs.reducedMotion === 'off' ? false : osReducedMotion;

  useEffect(() => {
    const root = document.documentElement;
    if (resolvedTheme === 'dark') {
      root.classList.add('dark');
    } else {
      root.classList.remove('dark');
    }
    localStorage.setItem('fg_theme', theme);
  }, [theme, resolvedTheme]);

  useEffect(() => {
    const root = document.documentElement;
    if (effectiveReducedMotion) {
      root.classList.add('fg-reduced-motion');
    } else {
      root.classList.remove('fg-reduced-motion');
    }
    root.setAttribute('data-density', prefs.density || 'comfortable');
    try {
      localStorage.setItem('fg_ui_prefs', JSON.stringify(prefs));
    } catch {}
  }, [prefs, effectiveReducedMotion]);

  useEffect(() => {
    localStorage.setItem('fg_lang', lang);
  }, [lang]);

  const toggleTheme = () => setTheme((cur) => (cur === 'dark' || (cur === 'system' && systemTheme === 'dark') ? 'light' : 'dark'));

  const updatePrefs = (patch) => {
    setPrefs((prev) => {
      const next = typeof patch === 'function' ? patch(prev) : { ...prev, ...patch };
      if (next.sidebarWidth !== undefined) {
        next.sidebarWidth = Math.min(340, Math.max(220, Number(next.sidebarWidth) || 260));
      }
      return next;
    });
  };

  const resetPrefs = () => setPrefs(DEFAULT_PREFS);

  const t = UI_TRANSLATIONS[lang] || UI_TRANSLATIONS.en;

  const value = useMemo(
    () => ({
      theme,
      resolvedTheme,
      setTheme,
      toggleTheme,
      lang,
      setLang,
      t,
      prefs,
      updatePrefs,
      resetPrefs,
      effectiveReducedMotion,
    }),
    [theme, resolvedTheme, lang, t, prefs, effectiveReducedMotion]
  );

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme() {
  return useContext(ThemeContext);
}
