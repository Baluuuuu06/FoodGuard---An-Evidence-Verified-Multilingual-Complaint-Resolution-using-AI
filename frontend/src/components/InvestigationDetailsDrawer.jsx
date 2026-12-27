import React, { useEffect } from 'react';
import { createPortal } from 'react-dom';
import { AnimatePresence, motion } from 'framer-motion';
import { AlertTriangle, X } from 'lucide-react';
import { ModeBadge, inferExecutionMode } from './AgentExecutionTimeline';
import { useTheme } from '../context/ThemeContext';

/**
 * Slide-over detail drawer for inspecting complete agent execution records or job metadata.
 */
export default function InvestigationDetailsDrawer({ open, log, job, onClose }) {
  const { effectiveReducedMotion } = useTheme();

  useEffect(() => {
    if (!open) return;
    const onKey = (e) => { if (e.key === 'Escape') onClose?.(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  const mode = log ? inferExecutionMode(log) : null;

  return createPortal(
    <AnimatePresence>
      {open && (log || job) && (
        <div className="fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true" aria-label="Execution Record Details">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: effectiveReducedMotion ? 0.01 : 0.16 }}
            onClick={onClose}
            className="fixed inset-0 bg-slate-950/55 backdrop-blur-[2px]"
          />

          <motion.aside
            initial={{ x: '100%' }}
            animate={{ x: 0 }}
            exit={{ x: '100%' }}
            transition={{ duration: effectiveReducedMotion ? 0.01 : 0.22, ease: [0.22, 1, 0.36, 1] }}
            className="relative z-10 w-full max-w-xl bg-[var(--fg-surface)] border-l border-[var(--fg-border)] h-full flex flex-col shadow-2xl"
          >
            <div className="px-5 py-4 border-b border-[var(--fg-border)] flex items-center justify-between gap-3">
              <div className="min-w-0">
                <h2 className="text-base font-bold truncate">
                  {log ? log.agent : `Investigation Job #${job.id}`}
                </h2>
                <p className="text-xs text-[var(--fg-muted)] font-mono truncate">
                  {log ? `${log.tracking_id || `Case #${log.case_id}`} · ${log.created}` : `${job.tracking_id || `Case #${job.case_id}`} · ${job.product}`}
                </p>
              </div>
              <button
                type="button"
                onClick={onClose}
                aria-label="Close drawer"
                className="p-1.5 rounded-lg border border-[var(--fg-border)] hover:bg-[var(--fg-elevated)]"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto p-5 space-y-4 text-xs">
              {log && (
                <>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="px-2.5 py-0.5 rounded-full font-semibold bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border border-emerald-500/25">
                      {log.status}
                    </span>
                    <ModeBadge mode={mode} />
                    <span className="font-mono text-[var(--fg-muted)]">{log.duration_ms} ms</span>
                    <span className="font-mono text-[var(--fg-muted)]">Model: {log.model_used}</span>
                    <span className="font-mono text-[var(--fg-muted)]">Retries: {log.retry_count ?? 0}</span>
                  </div>

                  {log.error_message && (
                    <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-700 dark:text-rose-300 flex gap-2">
                      <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                      <div>
                        <p className="font-semibold">Execution Error</p>
                        <p className="mt-0.5 font-mono">{log.error_message}</p>
                      </div>
                    </div>
                  )}

                  <div className="space-y-1.5">
                    <h3 className="text-[11px] font-semibold uppercase tracking-wider text-[var(--fg-muted)]">Complete Findings</h3>
                    <div className="p-3.5 rounded-xl bg-[var(--fg-elevated)] border border-[var(--fg-border)] whitespace-pre-wrap leading-relaxed">
                      {log.result}
                    </div>
                  </div>

                  {log.structured?.uncertainty && (
                    <div className="space-y-1.5">
                      <h3 className="text-[11px] font-semibold uppercase tracking-wider text-[var(--fg-muted)]">Uncertainty &amp; Limitations</h3>
                      <div className="p-3 rounded-xl bg-amber-500/10 border border-amber-500/25 text-amber-800 dark:text-amber-200">
                        {log.structured.uncertainty}
                      </div>
                    </div>
                  )}

                  <div className="space-y-1.5">
                    <h3 className="text-[11px] font-semibold uppercase tracking-wider text-[var(--fg-muted)]">Structured Technical Payload</h3>
                    <pre className="p-3.5 rounded-xl bg-slate-950 text-emerald-300 text-[11px] overflow-x-auto border border-slate-800">
                      {JSON.stringify(log.structured || {}, null, 2)}
                    </pre>
                  </div>
                </>
              )}

              {job && !log && (
                <>
                  <div className="grid grid-cols-2 gap-3">
                    <div className="p-3 rounded-xl bg-[var(--fg-elevated)] border border-[var(--fg-border)]">
                      <p className="text-[11px] text-[var(--fg-muted)]">Status</p>
                      <p className="font-semibold mt-0.5">{job.status}</p>
                    </div>
                    <div className="p-3 rounded-xl bg-[var(--fg-elevated)] border border-[var(--fg-border)]">
                      <p className="text-[11px] text-[var(--fg-muted)]">Progress</p>
                      <p className="font-semibold mt-0.5 tabular-nums">{job.progress_pct}%</p>
                    </div>
                    <div className="p-3 rounded-xl bg-[var(--fg-elevated)] border border-[var(--fg-border)]">
                      <p className="text-[11px] text-[var(--fg-muted)]">Current Stage</p>
                      <p className="font-semibold mt-0.5">{job.current_stage}</p>
                    </div>
                    <div className="p-3 rounded-xl bg-[var(--fg-elevated)] border border-[var(--fg-border)]">
                      <p className="text-[11px] text-[var(--fg-muted)]">Started / Completed</p>
                      <p className="font-mono text-[11px] mt-0.5">{job.started_at || '—'}</p>
                    </div>
                  </div>
                  {job.error_message && (
                    <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-700 dark:text-rose-300">
                      {job.error_message}
                    </div>
                  )}
                  <pre className="p-3.5 rounded-xl bg-slate-950 text-emerald-300 text-[11px] overflow-x-auto border border-slate-800">
                    {JSON.stringify(job, null, 2)}
                  </pre>
                </>
              )}
            </div>
          </motion.aside>
        </div>
      )}
    </AnimatePresence>,
    document.body
  );
}
