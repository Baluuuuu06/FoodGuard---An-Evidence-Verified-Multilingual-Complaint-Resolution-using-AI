import React from 'react';
import { Monitor, Moon, Sun, Sliders, Sparkles, RotateCcw } from 'lucide-react';
import { useTheme } from '../context/ThemeContext';
import AnimatedTabs from './AnimatedTabs';

/**
 * Lightweight Appearance & Motion Preferences persisted cleanly in localStorage.
 */
export default function AppearanceSettings({ showHeading = true }) {
  const { theme, setTheme, prefs, updatePrefs, resetPrefs } = useTheme();

  return (
    <div className="fg-card p-6 space-y-5">
      {showHeading && (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-bold text-base flex items-center gap-2">
              <Sliders className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
              Appearance, Layout & Motion Preferences
            </h2>
            <p className="text-xs text-[var(--fg-muted)] mt-0.5">
              Saved locally in your browser without altering backend settings.
            </p>
          </div>
          <button type="button" onClick={resetPrefs} className="fg-btn-secondary py-1.5 px-3 text-xs">
            <RotateCcw className="w-3.5 h-3.5" /> Reset Defaults
          </button>
        </div>
      )}

      <div className="grid sm:grid-cols-2 gap-5 text-xs">
        {/* Theme Mode */}
        <div className="space-y-2">
          <label className="block font-semibold text-[var(--fg-text)]">Color Theme</label>
          <AnimatedTabs
            layoutGroupId="pref-theme"
            value={theme}
            onChange={setTheme}
            items={[
              { value: 'light', label: 'Light', icon: Sun },
              { value: 'dark', label: 'Dark', icon: Moon },
              { value: 'system', label: 'System', icon: Monitor },
            ]}
          />
        </div>

        {/* Sidebar Mode */}
        <div className="space-y-2">
          <label className="block font-semibold text-[var(--fg-text)]">Desktop Sidebar Mode</label>
          <AnimatedTabs
            layoutGroupId="pref-sidebar"
            value={prefs.sidebarMode}
            onChange={(val) => updatePrefs({ sidebarMode: val })}
            items={[
              { value: 'expanded', label: 'Expanded' },
              { value: 'compact', label: 'Compact (72px)' },
            ]}
          />
        </div>

        {/* Content Density */}
        <div className="space-y-2">
          <label className="block font-semibold text-[var(--fg-text)]">Content & Table Density</label>
          <AnimatedTabs
            layoutGroupId="pref-density"
            value={prefs.density}
            onChange={(val) => updatePrefs({ density: val })}
            items={[
              { value: 'comfortable', label: 'Comfortable' },
              { value: 'compact', label: 'Compact' },
            ]}
          />
        </div>

        {/* Reduced Motion */}
        <div className="space-y-2">
          <label className="block font-semibold text-[var(--fg-text)]">Reduced Motion Mode</label>
          <AnimatedTabs
            layoutGroupId="pref-reduced"
            value={prefs.reducedMotion}
            onChange={(val) => updatePrefs({ reducedMotion: val })}
            items={[
              { value: 'system', label: 'System' },
              { value: 'off', label: 'Full Motion' },
              { value: 'on', label: 'Reduced' },
            ]}
          />
        </div>
      </div>

      {/* Adjustable Sidebar Width Slider */}
      <div className="space-y-2 pt-2 border-t border-[var(--fg-border)] text-xs">
        <div className="flex items-center justify-between">
          <label htmlFor="fg-sidebar-width-slider" className="font-semibold">
            Expanded Sidebar Width
          </label>
          <span className="font-mono text-[var(--fg-muted)] tabular-nums">{prefs.sidebarWidth}px</span>
        </div>
        <input
          id="fg-sidebar-width-slider"
          type="range"
          min={220}
          max={340}
          step={4}
          value={prefs.sidebarWidth}
          onChange={(e) => updatePrefs({ sidebarWidth: Number(e.target.value), sidebarMode: 'expanded' })}
          className="w-full accent-emerald-600 cursor-pointer"
        />
        <div className="flex justify-between text-[11px] text-[var(--fg-muted)]">
          <span>220px</span>
          <span>Default 260px</span>
          <span>340px</span>
        </div>
      </div>

      {/* Motion Toggles */}
      <div className="flex flex-wrap gap-6 pt-2 border-t border-[var(--fg-border)] text-xs">
        <label className="flex items-center gap-2 cursor-pointer">
          <input
            type="checkbox"
            checked={prefs.pageAnimations}
            onChange={(e) => updatePrefs({ pageAnimations: e.target.checked })}
            className="accent-emerald-600"
          />
          <Sparkles className="w-3.5 h-3.5 text-emerald-600" />
          <span>Enable smooth page transitions</span>
        </label>
        <label className="flex items-center gap-2 cursor-pointer">
          <input
            type="checkbox"
            checked={prefs.motionBlur}
            onChange={(e) => updatePrefs({ motionBlur: e.target.checked })}
            className="accent-emerald-600"
            disabled={!prefs.pageAnimations}
          />
          <span>Temporary transition motion blur (2–3px)</span>
        </label>
      </div>
    </div>
  );
}
