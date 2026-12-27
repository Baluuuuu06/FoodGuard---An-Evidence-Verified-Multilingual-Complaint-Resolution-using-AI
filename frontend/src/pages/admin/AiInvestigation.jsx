import React, { useEffect, useState } from 'react';
import { Play, RotateCcw, StopCircle, Eye, AlertTriangle } from 'lucide-react';
import { apiRequest } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import { RiskBadge, StatusBadge } from '../../components/Badges';
import PageHeader from '../../components/PageHeader';
import EvidencePreviewModal from '../../components/EvidencePreviewModal';
import AgentExecutionTimeline from '../../components/AgentExecutionTimeline';
import InvestigationDetailsDrawer from '../../components/InvestigationDetailsDrawer';

export default function AiInvestigation({ initialCaseId, onNavigate }) {
  const { addToast } = useToast();
  const [cases, setCases] = useState([]);
  const [caseId, setCaseId] = useState(initialCaseId ? String(initialCaseId) : '');
  const [workspace, setWorkspace] = useState(null);
  const [job, setJob] = useState(null);
  const [previewEv, setPreviewEv] = useState(null);
  const [expandedIds, setExpandedIds] = useState({});
  const [inspectLog, setInspectLog] = useState(null);
  const [selectedRunId, setSelectedRunId] = useState('');
  const [humanTrans, setHumanTrans] = useState('');
  const [transNotes, setTransNotes] = useState('');
  const [savingTrans, setSavingTrans] = useState(false);

  useEffect(() => {
    apiRequest('/api/admin/cases?per_page=100').then((r) => {
      setCases(r.items || []);
      if (!caseId && r.items?.length) setCaseId(String(r.items[0].id));
    }).catch(() => {});
  }, []);

  const loadWorkspace = async (cid, runJobId = '') => {
    if (!cid) return;
    const qs = runJobId ? `?job_id=${runJobId}` : '';
    const res = await apiRequest(`/api/admin/cases/${cid}/investigation${qs}`);
    setWorkspace(res);
    setJob(res.latest_job || null);
    setSelectedRunId(res.selected_job_id ? String(res.selected_job_id) : '');
    setHumanTrans(res.case?.human_translated_description || res.case?.translated_description || '');
    setTransNotes(res.case?.translation_review_notes || '');
    setExpandedIds({});
  };

  useEffect(() => {
    if (caseId) loadWorkspace(caseId).catch(() => {});
  }, [caseId]);

  const saveHumanTranslation = async (e) => {
    e.preventDefault();
    if (!caseId || !humanTrans.trim()) return;
    setSavingTrans(true);
    try {
      const res = await apiRequest(`/api/admin/cases/${caseId}/translation`, {
        method: 'POST',
        body: { human_translated_description: humanTrans.trim(), notes: transNotes.trim() },
      });
      addToast(res.message || 'Translation saved.', 'success');
      await loadWorkspace(caseId, selectedRunId);
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setSavingTrans(false);
    }
  };

  useEffect(() => {
    if (!job || !['Queued', 'Running'].includes(job.status)) return;
    const timer = setInterval(async () => {
      try {
        const res = await apiRequest(`/api/admin/jobs/${job.id}`);
        setJob(res.job);
        if (!['Queued', 'Running'].includes(res.job.status)) {
          loadWorkspace(caseId);
        }
      } catch {}
    }, 1200);
    return () => clearInterval(timer);
  }, [job, caseId]);

  const startInvestigation = async () => {
    try {
      const res = await apiRequest(`/api/admin/cases/${caseId}/investigate`, { method: 'POST', body: {} });
      setJob(res.job);
      addToast(res.message, 'info');
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const cancelJob = async () => {
    if (!job) return;
    await apiRequest(`/api/admin/jobs/${job.id}/cancel`, { method: 'POST', body: {} });
    addToast('Cancellation requested.', 'info');
  };

  const retryJob = async () => {
    if (!job) return;
    const res = await apiRequest(`/api/admin/jobs/${job.id}/retry`, { method: 'POST', body: {} });
    setJob(res.job);
    addToast(res.message, 'info');
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Investigation Workspace"
        description="11-stage non-blocking background workflow grounded in uploaded evidence and deterministic rules."
        actions={
          <button onClick={() => onNavigate(9)} className="fg-btn-secondary text-xs">
            Go to Human Review / Resolution
          </button>
        }
      />

      <div className="fg-card p-5 flex flex-wrap items-end gap-3">
        <div className="flex-1 min-w-[240px]">
          <label className="block text-xs font-medium mb-1">Select Complaint Case</label>
          <select className="fg-input" value={caseId} onChange={(e) => setCaseId(e.target.value)}>
            {cases.map((c) => <option key={c.id} value={c.id}>{c.tracking_id || `#${c.id}`} · {c.product} ({c.status})</option>)}
          </select>
        </div>
        <button onClick={startInvestigation} disabled={!caseId || ['Queued', 'Running'].includes(job?.status)} className="fg-btn-primary">
          <Play className="w-4 h-4" /> Queue Investigation Job
        </button>
        {job && ['Queued', 'Running'].includes(job.status) && (
          <button onClick={cancelJob} className="fg-btn-danger"><StopCircle className="w-4 h-4" /> Cancel</button>
        )}
        {job && ['Failed', 'Cancelled'].includes(job.status) && (
          <button onClick={retryJob} className="fg-btn-secondary"><RotateCcw className="w-4 h-4" /> Retry</button>
        )}
      </div>

      {/* Live Job Progress */}
      {job && (
        <div className="fg-card p-5 space-y-2">
          <div className="flex justify-between text-xs font-semibold">
            <span>Job #{job.id} · Stage: {job.current_stage} ({job.status})</span>
            <span className="font-mono tabular-nums">{job.progress_pct}%</span>
          </div>
          <div className="w-full h-2 rounded-full bg-[var(--fg-elevated)] overflow-hidden">
            <div className="h-full bg-emerald-600 transition-all duration-300" style={{ width: `${job.progress_pct}%` }} />
          </div>
          {job.error_message && <p className="text-xs text-rose-600">{job.error_message}</p>}
        </div>
      )}

      {workspace && (
        <div className="space-y-6">
          {/* Consolidated Final AI Investigation Summary */}
          {workspace.final_summary && (
            <div className="fg-card p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--fg-border)] pb-3">
                <div>
                  <h3 className="font-bold text-base">Final AI Investigation Summary</h3>
                  <p className="text-xs text-[var(--fg-muted)]">{workspace.final_summary.overall_outcome}</p>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={workspace.case.status} />
                  <RiskBadge risk={workspace.final_summary.risk_assessment?.level || workspace.case.risk} />
                  <span className="px-2.5 py-1 rounded-lg bg-[var(--fg-elevated)] border border-[var(--fg-border)] text-xs font-semibold tabular-nums">
                    Score: {workspace.final_summary.risk_assessment?.score ?? 0}/100
                  </span>
                </div>
              </div>

              <div className="grid md:grid-cols-2 gap-3 text-xs">
                <div className="p-3 rounded-xl bg-[var(--fg-elevated)]/40 border border-[var(--fg-border)] space-y-1">
                  <p className="font-bold">Evidence Findings</p>
                  <p className="text-[var(--fg-muted)]">{workspace.final_summary.evidence_findings}</p>
                  {workspace.final_summary.missing_evidence?.length > 0 && (
                    <p className="text-amber-700 dark:text-amber-300 pt-1">
                      <strong>Missing Evidence:</strong> {workspace.final_summary.missing_evidence.join('; ')}
                    </p>
                  )}
                </div>
                <div className="p-3 rounded-xl bg-[var(--fg-elevated)]/40 border border-[var(--fg-border)] space-y-1">
                  <p className="font-bold">Recommended Resolution (Advisory)</p>
                  <p className="text-[var(--fg-muted)]">{workspace.final_summary.recommended_resolution}</p>
                </div>
              </div>

              <div className="grid md:grid-cols-2 gap-3 text-xs">
                {workspace.final_summary.critic_warnings?.length > 0 && (
                  <div className="p-3 rounded-xl bg-amber-500/10 border border-amber-500/30 space-y-1">
                    <p className="font-bold flex items-center gap-1.5 text-amber-800 dark:text-amber-300">
                      <AlertTriangle className="w-3.5 h-3.5" /> Critic Warnings
                    </p>
                    <ul className="list-disc pl-4 space-y-0.5">
                      {workspace.final_summary.critic_warnings.map((w, i) => <li key={i}>{w}</li>)}
                    </ul>
                  </div>
                )}
                <div className="p-3 rounded-xl bg-teal-500/5 border border-teal-500/25 space-y-1">
                  <p className="font-bold text-teal-800 dark:text-teal-300">Human Review Requirements</p>
                  <ul className="list-disc pl-4 space-y-0.5 text-[var(--fg-muted)]">
                    {(workspace.final_summary.human_review_requirements || []).map((req, i) => <li key={i}>{req}</li>)}
                  </ul>
                </div>
              </div>
            </div>
          )}

          <div className="grid lg:grid-cols-12 gap-6">
          {/* Left Column: Case, Evidence, Risk, Contradictions */}
          <div className="lg:col-span-5 space-y-4">
            <div className="fg-card p-5 space-y-2.5">
              <div className="flex justify-between items-center">
                <span className="font-mono text-xs font-bold text-emerald-600 dark:text-emerald-400">{workspace.case.tracking_id}</span>
                <div className="flex gap-1.5">
                  <StatusBadge status={workspace.case.status} />
                  <RiskBadge risk={workspace.case.risk} />
                </div>
              </div>
              <h2 className="font-bold">{workspace.case.product}</h2>
              <p className="text-xs text-[var(--fg-muted)] leading-relaxed">{workspace.case.description}</p>
              {workspace.case.translated_description && workspace.case.translated_description !== workspace.case.description && (
                <div className="text-xs p-3 rounded-xl bg-teal-500/10 border border-teal-500/20 space-y-1">
                  <p><strong>AI Working Translation ({workspace.case.translation_status}):</strong> {workspace.case.translated_description}</p>
                  {workspace.case.human_translated_description && (
                    <p className="text-emerald-800 dark:text-emerald-300">
                      <strong>Human-Reviewed Translation ({workspace.case.translation_reviewed_by}):</strong> {workspace.case.human_translated_description}
                    </p>
                  )}
                </div>
              )}

              {workspace.case.detected_language && workspace.case.detected_language !== 'en' && (
                <form onSubmit={saveHumanTranslation} className="pt-2 border-t border-[var(--fg-border)] space-y-2 text-xs">
                  <label className="block font-semibold">Bilingual Translation Review (Optional Override)</label>
                  <textarea
                    rows={2}
                    className="fg-input text-xs"
                    placeholder="Enter verified English translation..."
                    value={humanTrans}
                    onChange={(e) => setHumanTrans(e.target.value)}
                  />
                  <div className="flex gap-2">
                    <input
                      className="fg-input text-xs flex-1"
                      placeholder="Reviewer notes (optional)"
                      value={transNotes}
                      onChange={(e) => setTransNotes(e.target.value)}
                    />
                    <button type="submit" disabled={savingTrans || !humanTrans.trim()} className="fg-btn-secondary py-1 px-2.5 text-xs shrink-0">
                      {savingTrans ? 'Saving...' : 'Save Translation'}
                    </button>
                  </div>
                </form>
              )}
            </div>

            <div className="fg-card p-5 space-y-3">
              <h3 className="font-bold text-sm">Evidence Previews ({workspace.evidence.length})</h3>
              {workspace.evidence.map((ev) => (
                <div key={ev.id} className="p-3 rounded-xl border border-[var(--fg-border)] bg-[var(--fg-elevated)]/40 flex items-center justify-between gap-2 text-xs">
                  <div className="min-w-0">
                    <p className="font-semibold truncate">{ev.name}</p>
                    <p className="text-[var(--fg-muted)]">{ev.extraction_status} · {ev.verification_status}</p>
                  </div>
                  <button onClick={() => setPreviewEv(ev)} className="fg-btn-secondary py-1 px-2.5 text-xs">
                    <Eye className="w-3.5 h-3.5" /> Inspect
                  </button>
                </div>
              ))}
            </div>

            {workspace.duplicates?.total_signals > 0 && (
              <div className="fg-card p-4 border-amber-500/40 bg-amber-500/5 text-xs space-y-1">
                <p className="font-bold flex items-center gap-1.5 text-amber-700 dark:text-amber-300">
                  <AlertTriangle className="w-4 h-4" /> Duplicate Signals ({workspace.duplicates.total_signals})
                </p>
                <p className="text-[var(--fg-muted)]">{workspace.duplicates.disclaimer}</p>
              </div>
            )}
          </div>

          {/* Right Column: Interactive Agent Execution Timeline */}
          <div className="lg:col-span-7 fg-card p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 flex-wrap">
                <h3 className="font-bold text-base">Agent Execution Timeline ({workspace.agent_logs.length})</h3>
                {workspace.investigation_runs?.length > 1 && (
                  <select
                    aria-label="Investigation run history"
                    className="fg-input py-1 px-2 text-xs w-auto"
                    value={selectedRunId}
                    onChange={(e) => {
                      const nextId = e.target.value;
                      setSelectedRunId(nextId);
                      loadWorkspace(caseId, nextId).catch(() => {});
                    }}
                  >
                    {workspace.investigation_runs.map((r, i) => (
                      <option key={r.job_id ?? i} value={r.job_id ?? ''}>
                        {i === 0 ? 'Latest ' : ''}Job #{r.job_id ?? 'Legacy'} · {r.status} ({r.stage_count} stages)
                      </option>
                    ))}
                  </select>
                )}
              </div>
              {workspace.agent_logs.length > 0 && (
                <div className="flex gap-1.5">
                  <button
                    type="button"
                    onClick={() => setExpandedIds(Object.fromEntries(workspace.agent_logs.map((l) => [l.id, true])))}
                    className="fg-btn-secondary py-1 px-2.5 text-[11px]"
                  >
                    Expand All
                  </button>
                  <button
                    type="button"
                    onClick={() => setExpandedIds({})}
                    className="fg-btn-secondary py-1 px-2.5 text-[11px]"
                  >
                    Collapse All
                  </button>
                </div>
              )}
            </div>

            {workspace.agent_logs.length === 0 ? (
              <p className="text-xs text-[var(--fg-muted)] py-8 text-center">
                Click &quot;Queue Investigation Job&quot; to run the 11-stage workflow.
              </p>
            ) : (
              <div className="max-h-[68vh] overflow-y-auto pr-1">
                <AgentExecutionTimeline
                  logs={workspace.agent_logs}
                  expandedIds={expandedIds}
                  onToggleExpand={(id) => setExpandedIds((prev) => ({ ...prev, [id]: !prev[id] }))}
                  onInspectLog={(lg) => setInspectLog(lg)}
                />
              </div>
            )}
          </div>
        </div>
        </div>
      )}

      <EvidencePreviewModal evidence={previewEv} onClose={() => setPreviewEv(null)} />
      <InvestigationDetailsDrawer
        open={Boolean(inspectLog)}
        log={inspectLog}
        onClose={() => setInspectLog(null)}
      />
    </div>
  );
}
