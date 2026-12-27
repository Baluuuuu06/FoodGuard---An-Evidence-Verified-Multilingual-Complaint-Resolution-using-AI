import React, { useEffect, useState } from 'react';
import { Sliders } from 'lucide-react';
import { apiRequest } from '../../services/api';
import { useToast } from '../../context/ToastContext';

// Editing these fields must never change the global pause or hidden policies.
const fields = ['auto_activate_consumers', 'auto_queue_investigation', 'auto_request_evidence', 'auto_reinvestigate_on_upload', 'auto_propose_resolution', 'auto_close_on_accept', 'escalate_on_symptoms', 'escalate_on_contradictions', 'escalate_on_rejected_resolution', 'escalation_risk_threshold', 'max_auto_evidence_requests', 'max_auto_reinvestigations'];
const pickFields = values => Object.fromEntries(fields.map(key => [key, values[key]]));

export default function AutomationSettings() {
  const { addToast } = useToast();
  const [policyDraft, setPolicyDraft] = useState(null);
  const [savingPolicies, setSavingPolicies] = useState(false);
  const [error, setError] = useState('');
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let active = true;
    setError('');
    apiRequest('/api/admin/automation/policies')
      .then(({ policies }) => { if (active) setPolicyDraft(pickFields(policies)); })
      .catch(err => { if (active) setError(err.message || 'Could not load settings'); });
    return () => { active = false; };
  }, [attempt]);

  const handleSavePolicies = async (e) => {
    e.preventDefault();
    if (!policyDraft || savingPolicies) return;
    setSavingPolicies(true);
    try {
      const res = await apiRequest('/api/admin/automation/policies', {
        method: 'PUT',
        body: { policies: policyDraft },
      });
      addToast(res.message || 'Policies saved.', 'success');
      setPolicyDraft(pickFields(res.policies));
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setSavingPolicies(false);
    }
  };

  if (error) return <div role="alert">{error} <button className="fg-btn-secondary" onClick={() => setAttempt(n => n+1)}>Retry</button></div>;
  if (!policyDraft) return <p role="status">Loading automation settings...</p>;
  return (
        <form onSubmit={handleSavePolicies} className="fg-card policy-panel p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-semibold text-sm flex items-center gap-2">
                <Sliders className="w-4 h-4 text-teal-600" /> Automation Policy &amp; Escalation Thresholds
              </h2>
              <p className="text-[11px] text-[var(--fg-muted)]">Configure autonomous rules, retry caps, and exception triggers.</p>
            </div>
            <button type="submit" disabled={savingPolicies} className="fg-btn-primary text-xs py-1.5 px-3">
              {savingPolicies ? 'Saving...' : 'Save Policy Changes'}
            </button>
          </div>

          <fieldset disabled={savingPolicies} className="space-y-5 min-w-0">
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3 text-xs">
            {[
              ['auto_activate_consumers', 'Auto-activate validated consumers'],
              ['auto_queue_investigation', 'Auto-queue investigation on submit'],
              ['auto_request_evidence', 'Auto-request missing evidence'],
              ['auto_reinvestigate_on_upload', 'Auto-reinvestigate on evidence upload'],
              ['auto_propose_resolution', 'Auto-propose routine resolutions'],
              ['auto_close_on_accept', 'Auto-close internal review on accept'],
              ['escalate_on_symptoms', 'Escalate serious reported symptoms'],
              ['escalate_on_contradictions', 'Escalate major evidence contradictions'],
              ['escalate_on_rejected_resolution', 'Escalate consumer-rejected proposals'],
            ].map(([key, label]) => (
              <label key={key} className="flex items-center gap-2 p-2.5 rounded-xl border border-[var(--fg-border)] bg-[var(--fg-elevated)]/30 cursor-pointer">
                <input
                  type="checkbox"
                  checked={Boolean(policyDraft[key])}
                  onChange={(e) => setPolicyDraft({ ...policyDraft, [key]: e.target.checked })}
                  className="rounded border-[var(--fg-border)] text-emerald-600"
                />
                <span>{label}</span>
              </label>
            ))}
          </div>

          <div className="grid sm:grid-cols-3 gap-3 text-xs">
            <div>
              <label htmlFor="escalation_risk_threshold" className="block text-[11px] font-medium mb-1">Escalation Risk Score Threshold</label>
              <input
                id="escalation_risk_threshold" required type="number"
                min={25}
                max={100}
                className="fg-input text-xs"
                value={policyDraft.escalation_risk_threshold ?? 70}
                onChange={(e) => setPolicyDraft({ ...policyDraft, escalation_risk_threshold: Number(e.target.value) })}
              />
            </div>
            <div>
              <label htmlFor="max_auto_evidence_requests" className="block text-[11px] font-medium mb-1">Max Auto Evidence Requests</label>
              <input
                id="max_auto_evidence_requests" required type="number"
                min={0}
                max={10}
                className="fg-input text-xs"
                value={policyDraft.max_auto_evidence_requests ?? 2}
                onChange={(e) => setPolicyDraft({ ...policyDraft, max_auto_evidence_requests: Number(e.target.value) })}
              />
            </div>
            <div>
              <label htmlFor="max_auto_reinvestigations" className="block text-[11px] font-medium mb-1">Max Auto Reinvestigations</label>
              <input
                id="max_auto_reinvestigations" required type="number"
                min={0}
                max={10}
                className="fg-input text-xs"
                value={policyDraft.max_auto_reinvestigations ?? 2}
                onChange={(e) => setPolicyDraft({ ...policyDraft, max_auto_reinvestigations: Number(e.target.value) })}
              />
            </div>
          </div>
          </fieldset>
        </form>
  );
}
