import React from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import {
  AlertTriangle, BookOpen, CheckCircle2, ChevronDown, Clock, CopyCheck,
  Cpu, FileSearch, GitCompare, Inbox, Languages, Maximize2, Scale, ShieldAlert,
  Sparkles, UserCheck, XCircle
} from 'lucide-react';
import { useTheme } from '../context/ThemeContext';

export const ORDERED_AGENT_NAMES = [
  'Intake Agent',
  'Language Agent',
  'Evidence Extraction Agent',
  'Expiry Verification Agent',
  'Consistency Agent',
  'Duplicate Detection Agent',
  'Risk Assessment Agent',
  'Knowledge Retrieval Agent',
  'Resolution Recommendation Agent',
  'Critic Agent',
  'Autonomous Decision and Human Escalation Gateway',
  'Human Review Gateway',
];

const AGENT_ICONS = {
  'Intake Agent': Inbox,
  'Language Agent': Languages,
  'Evidence Extraction Agent': FileSearch,
  'Expiry Verification Agent': Clock,
  'Consistency Agent': GitCompare,
  'Duplicate Detection Agent': CopyCheck,
  'Risk Assessment Agent': ShieldAlert,
  'Knowledge Retrieval Agent': BookOpen,
  'Resolution Recommendation Agent': Sparkles,
  'Critic Agent': Scale,
  'Autonomous Decision and Human Escalation Gateway': UserCheck,
  'Human Review Gateway': UserCheck,
};

export function inferExecutionMode(lg) {
  const rawMode = (lg?.structured?.execution_mode || '').toLowerCase();
  if (rawMode) return rawMode;
  const st = (lg?.status || '').toLowerCase();
  if (st.includes('fail') || lg?.error_message) return 'failed';
  if (st.includes('pending')) return 'pending';
  const model = (lg?.model_used || '').toLowerCase();
  if (model.includes('offline') || model.includes('fallback')) return 'fallback_offline';
  if (model.includes('deterministic') || model.includes('rule')) return 'deterministic';
  if (model) return 'live_llm';
  return 'deterministic';
}

export function ModeBadge({ mode }) {
  const cfg = {
    live_llm: { label: 'Live LLM', cls: 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border-emerald-500/25' },
    deterministic: { label: 'Deterministic', cls: 'bg-sky-500/10 text-sky-700 dark:text-sky-300 border-sky-500/25' },
    fallback_offline: { label: 'Offline Fallback', cls: 'bg-amber-500/10 text-amber-700 dark:text-amber-300 border-amber-500/25' },
    fallback_error: { label: 'Fallback (Error)', cls: 'bg-orange-500/10 text-orange-700 dark:text-orange-300 border-orange-500/25' },
    failed: { label: 'Failed', cls: 'bg-rose-500/10 text-rose-700 dark:text-rose-300 border-rose-500/25' },
    pending: { label: 'Pending', cls: 'bg-slate-500/10 text-slate-600 dark:text-slate-300 border-slate-500/25' },
  }[mode] || { label: mode || 'Unknown', cls: 'bg-slate-500/10 text-slate-600 dark:text-slate-300 border-slate-500/25' };

  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-medium border ${cfg.cls}`}>
      {cfg.label}
    </span>
  );
}

/**
 * Interactive collapsible vertical 11-stage timeline for AI investigations & Agent Monitoring.
 */
export default function AgentExecutionTimeline({
  logs = [],
  expandedIds = {},
  onToggleExpand,
  onInspectLog,
  showCaseTag = false,
}) {
  const { effectiveReducedMotion } = useTheme();

  if (!logs.length) {
    return (
      <div className="py-10 text-center text-xs text-[var(--fg-muted)] border border-dashed border-[var(--fg-border)] rounded-xl">
        No agent execution records match the active filter.
      </div>
    );
  }

  return (
    <div className="relative pl-5 space-y-3">
      {/* Vertical timeline spine */}
      <div className="absolute left-[11px] top-3 bottom-3 w-px bg-[var(--fg-border)]" aria-hidden="true" />

      {logs.map((lg) => {
        const Icon = AGENT_ICONS[lg.agent] || Cpu;
        const mode = inferExecutionMode(lg);
        const isExpanded = Boolean(expandedIds[lg.id]);
        const isFailed = mode === 'failed' || Boolean(lg.error_message);
        const isCriticWarn =
          lg.agent === 'Critic Agent' &&
          (/fail|warning|mismatch|contradict|unsupported/i.test(lg.result || '') ||
            lg.structured?.critic_status === 'Fail');
        const refs = lg.structured?.evidence_references || [];
        const missing = lg.structured?.missing_information || [];
        const uncertainty = lg.structured?.uncertainty;

        const summary = (lg.result || '').split('\n')[0]?.trim() || 'Stage executed.';

        return (
          <div key={lg.id} className="relative">
            {/* Timeline node dot */}
            <div
              className={`absolute -left-5 top-3.5 w-[22px] h-[22px] rounded-full border flex items-center justify-center bg-[var(--fg-surface)] ${
                isFailed
                  ? 'border-rose-500 text-rose-500'
                  : isCriticWarn
                  ? 'border-amber-500 text-amber-500'
                  : 'border-emerald-500/60 text-emerald-600 dark:text-emerald-400'
              }`}
            >
              {isFailed ? (
                <XCircle className="w-3 h-3" />
              ) : isCriticWarn ? (
                <AlertTriangle className="w-3 h-3" />
              ) : (
                <Icon className="w-3 h-3" />
              )}
            </div>

            <div
              className={`rounded-xl border transition-colors ${
                isFailed
                  ? 'border-rose-500/40 bg-rose-500/5'
                  : isCriticWarn
                  ? 'border-amber-500/40 bg-amber-500/5'
                  : 'border-[var(--fg-border)] bg-[var(--fg-surface)] hover:border-emerald-500/35'
              }`}
            >
              {/* Summary Header Row (Always visible, technical metadata collapsed by default) */}
              <div className="p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <button
                  type="button"
                  onClick={() => onToggleExpand?.(lg.id)}
                  aria-expanded={isExpanded}
                  className="flex-1 min-w-0 text-left space-y-1 focus:outline-none"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    {showCaseTag && (
                      <span className="font-mono text-[11px] font-semibold text-emerald-600 dark:text-emerald-400">
                        {lg.tracking_id || `#${lg.case_id}`}
                      </span>
                    )}
                    <span className="font-semibold text-xs sm:text-[13px] text-[var(--fg-text)]">{lg.agent}</span>
                    <span className="inline-flex items-center gap-1 text-[11px] font-medium text-[var(--fg-muted)]">
                      <CheckCircle2 className={`w-3 h-3 ${isFailed ? 'text-rose-500' : 'text-emerald-500'}`} />
                      {lg.status}
                    </span>
                    <ModeBadge mode={mode} />
                    {isCriticWarn && (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold bg-amber-500/15 text-amber-700 dark:text-amber-300 border border-amber-500/30">
                        <AlertTriangle className="w-2.5 h-2.5" /> Verification Warning
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-[var(--fg-muted)] line-clamp-1">{summary}</p>
                </button>

                <div className="flex items-center gap-2 shrink-0 self-end sm:self-center">
                  <span className="font-mono text-[11px] text-[var(--fg-muted)] tabular-nums">
                    {lg.duration_ms ?? 0} ms
                  </span>
                  {onInspectLog && (
                    <button
                      type="button"
                      onClick={() => onInspectLog(lg)}
                      title="Inspect full record in drawer"
                      className="p-1.5 rounded-lg border border-[var(--fg-border)] hover:bg-[var(--fg-elevated)] text-[var(--fg-muted)] hover:text-[var(--fg-text)] transition-colors"
                    >
                      <Maximize2 className="w-3.5 h-3.5" />
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => onToggleExpand?.(lg.id)}
                    aria-label={isExpanded ? 'Collapse stage details' : 'Expand stage details'}
                    className="p-1.5 rounded-lg hover:bg-[var(--fg-elevated)] text-[var(--fg-muted)] transition-colors"
                  >
                    <ChevronDown className={`w-4 h-4 transition-transform duration-150 ${isExpanded ? 'rotate-180' : ''}`} />
                  </button>
                </div>
              </div>

              {/* Expanded Technical Metadata & Full Findings */}
              <AnimatePresence initial={false}>
                {isExpanded && (
                  <motion.div
                    initial={effectiveReducedMotion ? false : { height: 0, opacity: 0 }}
                    animate={{ height: 'auto', opacity: 1 }}
                    exit={effectiveReducedMotion ? undefined : { height: 0, opacity: 0 }}
                    transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
                    className="overflow-hidden border-t border-[var(--fg-border)]"
                  >
                    <div className="p-3.5 bg-[var(--fg-elevated)]/40 text-xs space-y-2.5">
                      <div>
                        <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--fg-muted)] mb-1">
                          Full Findings
                        </p>
                        <p className="whitespace-pre-wrap text-[var(--fg-text)] leading-relaxed">{lg.result}</p>
                      </div>

                      {refs.length > 0 && (
                        <div>
                          <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--fg-muted)] mb-1">
                            Evidence References ({refs.length})
                          </p>
                          <div className="flex flex-wrap gap-1.5">
                            {refs.map((r, idx) => (
                              <span
                                key={idx}
                                className="px-2 py-0.5 rounded-md border border-[var(--fg-border)] bg-[var(--fg-surface)] font-mono text-[11px]"
                              >
                                {typeof r === 'string' ? r : JSON.stringify(r)}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}

                      {missing.length > 0 && (
                        <div className="p-2.5 rounded-lg bg-amber-500/10 border border-amber-500/25 text-amber-800 dark:text-amber-200">
                          <strong>Missing Information:</strong> {missing.join('; ')}
                        </div>
                      )}

                      {uncertainty && (
                        <div className="p-2.5 rounded-lg bg-slate-500/10 border border-[var(--fg-border)] text-[var(--fg-muted)] italic">
                          <strong>Uncertainty &amp; Limitations:</strong> {uncertainty}
                        </div>
                      )}

                      {lg.error_message && (
                        <div className="p-2.5 rounded-lg bg-rose-500/10 border border-rose-500/30 text-rose-700 dark:text-rose-300 font-mono">
                          <strong>Error:</strong> {lg.error_message}
                        </div>
                      )}

                      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 pt-1 text-[11px] font-mono text-[var(--fg-muted)]">
                        <span>Model: {lg.model_used || 'deterministic'}</span>
                        <span>Retries: {lg.retry_count ?? 0}</span>
                        <span>Timestamp: {lg.created}</span>
                      </div>
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          </div>
        );
      })}
    </div>
  );
}
