import { stageState } from './stageState.mjs';
import React, { useEffect, useRef, useState } from 'react';
import {
  Search, CheckCircle2, Clock, ShieldCheck, AlertTriangle, Upload, Download,
  ChevronDown, ChevronUp, Info, UserCheck, FileText, FileQuestion, FlaskConical,
  Wrench, ClipboardCheck, SkipForward, CircleDot,
} from 'lucide-react';
import { apiRequest } from '../../services/api';
import { useTheme } from '../../context/ThemeContext';
import { useToast } from '../../context/ToastContext';
import { StatusBadge, RiskBadge, EmptyState } from '../../components/Badges';
import PageHeader from '../../components/PageHeader';
import SkeletonLoader from '../../components/SkeletonLoader';

const PRIMARY_STAGES = [
  'Submitted',
  'Evidence Processing',
  'AI Investigation',
  'Human Review',
  'Resolution Proposed',
  'Resolved',
];

const UI_TEXT = {
  en: {
    title: 'Track Complaint & Outcome',
    desc: 'Clear status, verified evidence, administrator decisions, and next steps for your food complaint.',
    outcomeTitle: '1. Complaint Outcome',
    evidenceTitle: '2. Evidence Verification',
    verifiedLabel: 'Verified Facts',
    reportedLabel: 'Consumer-Reported Information',
    missingLabel: 'Missing Evidence',
    demoLabel: 'Fictional Demo Evidence',
    uncertainLabel: 'Uncertain or Unverified Findings',
    adminTitle: '3. Administrator Decision',
    reasonLabel: '4. Reason for Decision',
    nextStepsTitle: '5. What You Should Do Next',
    resolutionDetailsTitle: '6. Resolution Details',
    recommendedAmount: 'Recommended Refund Amount',
    consumerResponseTitle: '7. Your Response',
    acceptBtn: 'Accept Resolution',
    rejectBtn: 'Reject Resolution',
    reinvestigateBtn: 'Request Re-investigation',
    finalOutcomeTitle: '8. Final Outcome',
    internalReviewStatus: 'Internal Review Status',
    consumerAcceptance: 'Your Response Status',
    downloadPdf: 'Download Full PDF Report',
    technicalTitle: '9. Technical Details (Optional)',
    technicalHint: 'View internal investigation steps, timings, and technical risk factors.',
    uploadTitle: 'Upload Additional Evidence',
    uploadHint: 'Attach clear packaging label photos, expiry dates, or purchase bills.',
    uploadBtn: 'Upload Evidence',
    historyTitle: 'Status History',
    pendingAdmin: 'An administrator has not made a decision yet.',
    refundReplace: 'Recommendation',
    completedOn: 'Completed On',
    origText: 'Original Complaint Text',
    translationText: 'English Working Translation',
    noFinancialTx: 'No refund or payment has been transferred automatically through this portal.',
    noneYet: 'None recorded yet.',
  },
  te: {
    title: 'ఫిర్యాదు స్థితి & ఫలితం',
    desc: 'మీ ఆహార ఫిర్యాదుకు సంబంధించిన స్పష్టమైన ఫలితం, ధృవీకరించిన ఆధారాలు, నిర్ణయాలు మరియు తదుపరి దశలు.',
    outcomeTitle: '1. ఫిర్యాదు ఫలితం',
    evidenceTitle: '2. ఆధారాల పరిశీలన',
    verifiedLabel: 'ధృవీకరించిన అంశాలు',
    reportedLabel: 'వినియోగదారు నమోదు చేసిన సమాచారం',
    missingLabel: 'లోపించిన ఆధారాలు',
    demoLabel: 'నమూనా / డెమో ఆధారాలు',
    uncertainLabel: 'అనిశ్చిత లేదా ధృవీకరించని అంశాలు',
    adminTitle: '3. అడ్మినిస్ట్రేటర్ నిర్ణయం',
    reasonLabel: '4. నిర్ణయానికి కారణం',
    nextStepsTitle: '5. మీరు తదుపరి చేయాల్సింది',
    resolutionDetailsTitle: '6. పరిష్కార వివరాలు',
    recommendedAmount: 'సిఫార్సు చేసిన రీఫండ్ మొత్తం',
    consumerResponseTitle: '7. మీ సమాధానం',
    acceptBtn: 'పరిష్కారాన్ని అంగీకరించు',
    rejectBtn: 'పరిష్కారాన్ని తిరస్కరించు',
    reinvestigateBtn: 'పునర్విచారణ కోరు',
    finalOutcomeTitle: '8. తుది ఫలితం',
    internalReviewStatus: 'అంతర్గత సమీక్ష స్థితి',
    consumerAcceptance: 'మీ సమాధానం స్థితి',
    downloadPdf: 'పూర్తి PDF నివేదిక డౌన్‌లోడ్',
    technicalTitle: '9. సాంకేతిక వివరాలు (ఐచ్ఛికం)',
    technicalHint: 'అంతర్గత విచారణ దశలు, సమయం మరియు సాంకేతిక రిస్క్ అంశాలను చూడండి.',
    uploadTitle: 'అదనపు ఆధారాలు అప్‌లోడ్ చేయండి',
    uploadHint: 'స్పష్టమైన గడువు తేదీ లేబుల్ ఫోటో లేదా కొనుగోలు బిల్లును జత చేయండి.',
    uploadBtn: 'ఆధారం అప్‌లోడ్ చేయండి',
    historyTitle: 'స్థితి చరిత్ర',
    pendingAdmin: 'అడ్మినిస్ట్రేటర్ ఇంకా నిర్ణయం తీసుకోలేదు.',
    refundReplace: 'సిఫార్సు',
    completedOn: 'పూర్తయిన తేదీ',
    origText: 'మీ అసలు ఫిర్యాదు',
    translationText: 'ఇంగ్లీష్ అనువాదం',
    noFinancialTx: 'ఈ పోర్టల్ ద్వారా ఎటువంటి చెల్లింపు లేదా రీఫండ్ స్వయంచాలకంగా జరగదు.',
    noneYet: 'ఇంకా ఏదీ నమోదు కాలేదు.',
  },
  hi: {
    title: 'शिकायत स्थिति और परिणाम',
    desc: 'आपकी खाद्य शिकायत का सरल परिणाम, सत्यापित प्रमाण, प्रशासक निर्णय और अगले कदम।',
    outcomeTitle: '1. शिकायत का परिणाम',
    evidenceTitle: '2. प्रमाण सत्यापन',
    verifiedLabel: 'सत्यापित तथ्य',
    reportedLabel: 'उपभोक्ता द्वारा दर्ज जानकारी',
    missingLabel: 'अनुपलब्ध प्रमाण',
    demoLabel: 'नमूना / डेमो प्रमाण',
    uncertainLabel: 'अनिश्चित या असत्यापित निष्कर्ष',
    adminTitle: '3. प्रशासक निर्णय',
    reasonLabel: '4. निर्णय का कारण',
    nextStepsTitle: '5. आपको आगे क्या करना चाहिए',
    resolutionDetailsTitle: '6. समाधान विवरण',
    recommendedAmount: 'अनुशंसित रिफंड राशि',
    consumerResponseTitle: '7. आपकी प्रतिक्रिया',
    acceptBtn: 'समाधान स्वीकार करें',
    rejectBtn: 'समाधान अस्वीकार करें',
    reinvestigateBtn: 'पुनः जांच का अनुरोध करें',
    finalOutcomeTitle: '8. अंतिम परिणाम',
    internalReviewStatus: 'आंतरिक समीक्षा स्थिति',
    consumerAcceptance: 'आपकी प्रतिक्रिया की स्थिति',
    downloadPdf: 'पूरी PDF रिपोर्ट डाउनलोड करें',
    technicalTitle: '9. तकनीकी विवरण (वैकल्पिक)',
    technicalHint: 'आंतरिक जांच चरण, समय और तकनीकी जोखिम कारक देखें।',
    uploadTitle: 'अतिरिक्त प्रमाण अपलोड करें',
    uploadHint: 'स्पष्ट समाप्ति तिथि लेबल फ़ोटो या खरीद रसीद संलग्न करें।',
    uploadBtn: 'प्रमाण अपलोड करें',
    historyTitle: 'स्थिति इतिहास',
    pendingAdmin: 'प्रशासक ने अभी तक कोई निर्णय नहीं लिया है।',
    refundReplace: 'अनुशंसा',
    completedOn: 'पूर्ण होने की तिथि',
    origText: 'मूल शिकायत पाठ',
    translationText: 'अंग्रेज़ी कार्यशील अनुवाद',
    noFinancialTx: 'इस पोर्टल से कोई स्वचालित भुगतान या रिफंड नहीं किया गया है।',
    noneYet: 'अभी कोई रिकॉर्ड नहीं है।',
  },
};

export default function TrackComplaint() {
  const { lang } = useTheme();
  const { addToast } = useToast();
  const t = UI_TEXT[lang] || UI_TEXT.en;
  const uploadSectionRef = useRef(null);
  const responseSectionRef = useRef(null);

  const [cases, setCases] = useState([]);
  const [search, setSearch] = useState('');
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [showTechnical, setShowTechnical] = useState(false);
  const [uploadFiles, setUploadFiles] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [respNotes, setRespNotes] = useState('');
  const [responding, setResponding] = useState(false);

  const revision = useRef(0);
  const selection = useRef();
  selection.current = [selectedId, lang];
  const loadCase = async (cid, activeLang = lang) => {
    if (!cid || selection.current[0] !== cid || selection.current[1] !== activeLang) return;
    const version = ++revision.current;
    const [d, s] = await Promise.all([
      apiRequest(`/api/consumer/cases/${cid}?lang=${activeLang}`),
      apiRequest(`/api/consumer/cases/${cid}/investigation-summary?lang=${activeLang}`),
    ]);
    if (version !== revision.current || selection.current[0] !== cid || selection.current[1] !== activeLang) return;
    setCases(rows => rows.map(row => row.id === cid ? {...row, status:d.case.status} : row));
    setDetail(d);
    setSummary(s);
  };

  useEffect(() => {
    apiRequest('/api/consumer/cases?per_page=50').then((r) => {
      setCases(r.items || []);
      if (r.items?.length) setSelectedId(r.items[0].id);
    }).catch(err => addToast(err.message, 'error')).finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    loadCase(selectedId, lang).catch(err => addToast(err.message, "error"));
  }, [selectedId, lang]);

  // Auto-poll live autonomous investigation/reinvestigation progress without manual refresh
  useEffect(() => {
    const st = detail?.case?.status;
    if (!selectedId || !['Submitted', 'Evidence Processing', 'AI Investigation', 'Reopened', 'Human Review', 'Under Review', 'Escalated', 'Resolution Proposed'].includes(st)) {
      return undefined;
    }
    let cancelled = false;
    let timer;
    const refresh = async () => {
      if (!document.hidden) {
        try { await loadCase(selectedId, lang); }
        catch { /* Retry on the next interval without discarding the last good state. */ }
      }
      if (!cancelled) timer = setTimeout(refresh, delay);
    };
    const delay = ['Human Review','Under Review','Escalated','Resolution Proposed'].includes(st) ? 15000 : 3000;
    timer = setTimeout(refresh, delay);
    return () => { cancelled = true; clearTimeout(timer); };
  }, [selectedId, detail, lang]);

  const handleUploadEvidence = async (e) => {
    e.preventDefault();
    if (!selectedId || uploadFiles.length === 0) {
      addToast('Please select at least one evidence file to upload.', 'warning');
      return;
    }
    setUploading(true);
    try {
      const fd = new FormData();
      uploadFiles.forEach((f) => fd.append('evidence', f));
      fd.append('auto_extract', 'true');
      const res = await apiRequest(`/api/evidence/cases/${selectedId}/upload`, {
        method: 'POST',
        body: fd,
        isFormData: true,
      });
      addToast(res.message || 'Additional evidence uploaded.', 'success');
      if (Array.isArray(res.wrong_document_warnings)) {
        res.wrong_document_warnings.forEach((w) => addToast(w, 'warning'));
      }
      setUploadFiles([]);
      await loadCase(selectedId, lang);
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setUploading(false);
    }
  };

  const handleWithdrawEvidence = async (eid, fileName) => {
    try {
      const res = await apiRequest(`/api/evidence/${eid}/withdraw`, {
        method: 'POST',
        body: { reason: `Withdrawn '${fileName}' by consumer as incorrect attachment.` },
      });
      addToast(res.message || 'Evidence withdrawn.', 'success');
      await loadCase(selectedId, lang);
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const handleReplaceEvidence = async (eid, file) => {
    if (!file) return;
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append('evidence', file);
      const res = await apiRequest(`/api/evidence/${eid}/replace`, {
        method: 'POST',
        body: fd,
        isFormData: true,
      });
      addToast(res.message || 'Evidence replaced and fresh investigation started.', 'success');
      await loadCase(selectedId, lang);
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setUploading(false);
    }
  };

  const handleResolutionResponse = async (action) => {
    if (!selectedId) return;
    if (action !== 'Accept Resolution' && !respNotes.trim()) {
      addToast('Please provide feedback or a reason before submitting.', 'warning');
      return;
    }
    setResponding(true);
    try {
      const res = await apiRequest(`/api/consumer/cases/${selectedId}/resolution-response`, {
        method: 'POST',
        body: { action, notes: respNotes.trim() },
      });
      addToast(res.message || 'Response submitted.', 'success');
      setRespNotes('');
      await loadCase(selectedId, lang);
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setResponding(false);
    }
  };

  const filtered = cases.filter((c) =>
    `${c.id} ${c.tracking_id} ${c.product} ${c.status}`.toLowerCase().includes(search.toLowerCase())
  );

  if (loading) return <SkeletonLoader rows={4} />;
  if (cases.length === 0) {
    return <EmptyState title="No complaints to track" description="Submit a complaint first to view its outcome and resolution timeline." />;
  }

  const activeCase = detail?.case;
  const stageIdxMap = {
    Submitted: 0,
    'Evidence Processing': 1,
    'Needs More Evidence': 1,
    'AI Investigation': 2,
    'Human Review': 3,
    'Under Review': 3,
    Reopened: 3,
    Escalated: 3,
    Failed: 2,
    "Investigation Failed": 2,
    'Resolution Proposed': 4,
    Resolved: 5,
  };
  const stageIdx = activeCase ? (stageIdxMap[activeCase.status] ?? -1) : -1;
  const isSpecialState = activeCase && !PRIMARY_STAGES.includes(activeCase.status);

  const outcome = summary?.complaint_outcome;
  const buckets = summary?.evidence_buckets || {};
  const adminRev = summary?.administrator_review;
  const nextInfo = summary?.what_to_do_next;
  const finalOut = summary?.final_outcome;
  const tech = summary?.technical_details;
  const actionHints = nextInfo?.action_hints || [];
  const showResponseControls = activeCase?.status === 'Resolution Proposed' && !adminRev?.consumer_response?.status;

  return (
    <div className="space-y-6">
      <PageHeader title={t.title} description={t.desc} />

      <div className="grid lg:grid-cols-12 gap-6">
        <div className="lg:col-span-4 space-y-3">
          <div className="relative">
            <Search className="w-4 h-4 absolute left-3 top-3 text-[var(--fg-muted)]" />
            <input className="fg-input pl-9" placeholder="Search tracking ID or product..." value={search} onChange={(e) => setSearch(e.target.value)} />
          </div>
          <div className="space-y-2 max-h-[65vh] overflow-y-auto pr-1">
            {filtered.map((c) => (
              <button
                key={c.id}
                disabled={uploading || responding}
                onClick={() => {
                  if (selectedId === c.id) return;
                  setDetail(null); setSummary(null); setUploadFiles([]); setRespNotes(''); setSelectedId(c.id);
                }}
                className={`w-full text-left p-3.5 rounded-xl border transition ${
                  selectedId === c.id
                    ? 'border-emerald-500 bg-emerald-500/10'
                    : 'fg-card hover:border-emerald-500/40'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs font-bold text-emerald-700 dark:text-emerald-400">{c.tracking_id || `#${c.id}`}</span>
                  <StatusBadge status={c.status} />
                </div>
                <p className="font-semibold text-sm mt-1 truncate">{c.product}</p>
              </button>
            ))}
          </div>
        </div>

        <div className="lg:col-span-8 space-y-5">
          {activeCase && (
            <>
              {/* Overview & Progress Stepper */}
              <div className="fg-card p-6 space-y-5">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <span className="font-mono text-xs text-emerald-600 dark:text-emerald-400 font-bold">{activeCase.tracking_id}</span>
                    <h2 className="text-xl font-bold mt-0.5">{activeCase.product}</h2>
                    {activeCase.category && (
                      <p className="text-[11px] text-[var(--fg-muted)] mt-0.5">{activeCase.brand ? `${activeCase.brand} · ` : ''}{activeCase.category}</p>
                    )}
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusBadge status={activeCase.status} />
                  </div>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-6 gap-2">
                  {PRIMARY_STAGES.map((st, idx) => {
                    const state = stageState(activeCase, detail.latest_job, stageIdx, idx);
                    const Icon = {Complete:CheckCircle2, Current:CircleDot, Skipped:SkipForward, Review:UserCheck, Attention:AlertTriangle, Failed:AlertTriangle}[state] || Clock;
                    return (
                      <div key={st} className="step" data-state={state} aria-current={stageIdx === idx ? 'step' : undefined}>
                        <Icon size={17} aria-hidden="true"/>{st}<small>{state}</small>
                      </div>
                    );
                  })}
                </div>

                <div role="status" className="text-sm font-semibold">
                  {activeCase.status === 'Resolution Proposed' && activeCase.consumer_resolution_status === 'Accepted'
                    ? 'Accepted · Awaiting final administrator closure' : activeCase.status}
                </div>
                {isSpecialState && (
                  <div className="p-3 rounded-xl bg-amber-500/10 border border-amber-500/30 text-xs">
                    Current Status: <strong>{activeCase.status}</strong>
                  </div>
                )}
              </div>

              {summary && (
                <div className="space-y-4">
                  {/* 1. Complaint Outcome */}
                  <div className="fg-card p-5 space-y-2 border-l-4 border-l-emerald-500">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="font-bold text-sm flex items-center gap-2">
                        <ClipboardCheck className="w-4 h-4 text-emerald-600 dark:text-emerald-400" /> {t.outcomeTitle}
                      </h3>
                      <span className="px-2.5 py-0.5 rounded-full bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 text-xs font-semibold">
                        {outcome?.headline}
                      </span>
                    </div>
                    <p className="text-sm leading-relaxed text-[var(--fg-text)]">{outcome?.explanation}</p>
                    <p className="text-xs text-[var(--fg-muted)]">
                      {summary.consumer_reported?.product && `${summary.consumer_reported.product}`}
                      {summary.consumer_reported?.purchase_date && ` · Purchased: ${summary.consumer_reported.purchase_date}`}
                      {summary.consumer_reported?.expiry_date && ` · Expiry entered: ${summary.consumer_reported.expiry_date}`}
                    </p>
                  </div>

                  {/* 5. What You Should Do Next (Prominent Action Callout) */}
                  <div className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/25 space-y-3 text-xs">
                    <div className="flex items-start gap-2.5">
                      <Info className="w-4 h-4 text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5" />
                      <div>
                        <p className="font-bold text-sm text-emerald-800 dark:text-emerald-300">{t.nextStepsTitle}</p>
                        <p className="mt-1 text-[var(--fg-text)] leading-relaxed">{nextInfo?.summary || summary.next_steps}</p>
                      </div>
                    </div>
                    <div className="flex flex-wrap gap-2 pl-6">
                      {actionHints.includes('upload_evidence') && activeCase.status !== 'Resolved' && (
                        <button
                          type="button"
                          onClick={() => uploadSectionRef.current?.scrollIntoView({ behavior: 'smooth' })}
                          className="fg-btn-primary py-1.5 px-3 text-xs"
                        >
                          <Upload className="w-3.5 h-3.5" /> {t.uploadBtn}
                        </button>
                      )}
                      {actionHints.includes('respond_resolution') && showResponseControls && (
                        <button
                          type="button"
                          onClick={() => responseSectionRef.current?.scrollIntoView({ behavior: 'smooth' })}
                          className="fg-btn-primary py-1.5 px-3 text-xs"
                        >
                          <UserCheck className="w-3.5 h-3.5" /> {t.consumerResponseTitle}
                        </button>
                      )}
                      <a href={finalOut?.pdf_report_url || adminRev?.pdf_report_url} className="fg-btn-secondary py-1.5 px-3 text-xs">
                        <Download className="w-3.5 h-3.5" /> {t.downloadPdf}
                      </a>
                    </div>
                  </div>

                  {/* 2. Evidence Verification */}
                  <div className="fg-card p-5 space-y-4">
                    <div className="flex items-center justify-between gap-2">
                      <h3 className="font-bold text-sm flex items-center gap-2">
                        <ShieldCheck className="w-4 h-4 text-teal-600 dark:text-teal-400" /> {t.evidenceTitle}
                      </h3>
                      <span className="text-[11px] text-[var(--fg-muted)]">
                        {summary.evidence_verification?.unique_count ?? 0} unique file(s)
                      </span>
                    </div>

                    <div className="grid sm:grid-cols-2 gap-3 text-xs">
                      <div className="p-3.5 rounded-xl border border-emerald-500/25 bg-emerald-500/5 space-y-1.5">
                        <p className="font-bold text-emerald-700 dark:text-emerald-300 flex items-center gap-1.5">
                          <CheckCircle2 className="w-3.5 h-3.5" /> {t.verifiedLabel}
                        </p>
                        {(buckets.verified || []).length > 0 ? (
                          <ul className="list-disc pl-4 space-y-1">{buckets.verified.map((it, i) => <li key={i}>{it}</li>)}</ul>
                        ) : (
                          <p className="text-[var(--fg-muted)]">{t.noneYet}</p>
                        )}
                      </div>

                      <div className="p-3.5 rounded-xl border border-[var(--fg-border)] bg-[var(--fg-elevated)]/30 space-y-1.5">
                        <p className="font-bold flex items-center gap-1.5">
                          <FileText className="w-3.5 h-3.5 text-sky-600 dark:text-sky-400" /> {t.reportedLabel}
                        </p>
                        <ul className="list-disc pl-4 space-y-1 text-[var(--fg-muted)]">
                          {(buckets.consumer_reported || []).map((it, i) => <li key={i}>{it}</li>)}
                        </ul>
                      </div>

                      {(buckets.missing || []).length > 0 && (
                        <div className="p-3.5 rounded-xl border border-amber-500/30 bg-amber-500/5 space-y-1.5">
                          <p className="font-bold text-amber-800 dark:text-amber-300 flex items-center gap-1.5">
                            <FileQuestion className="w-3.5 h-3.5" /> {t.missingLabel}
                          </p>
                          <ul className="list-disc pl-4 space-y-1">{buckets.missing.map((it, i) => <li key={i}>{it}</li>)}</ul>
                        </div>
                      )}

                      {(buckets.demo_fixtures || []).length > 0 && (
                        <div className="p-3.5 rounded-xl border border-amber-500/30 bg-amber-500/10 space-y-1.5">
                          <p className="font-bold text-amber-800 dark:text-amber-300 flex items-center gap-1.5">
                            <FlaskConical className="w-3.5 h-3.5" /> {t.demoLabel}
                          </p>
                          <ul className="list-disc pl-4 space-y-1">{buckets.demo_fixtures.map((it, i) => <li key={i}>{it}</li>)}</ul>
                        </div>
                      )}
                    </div>

                    {(buckets.uncertain || []).length > 0 && (
                      <div className="p-3 rounded-xl bg-[var(--fg-elevated)]/40 border border-[var(--fg-border)] text-xs space-y-1">
                        <p className="font-bold flex items-center gap-1.5 text-amber-700 dark:text-amber-300">
                          <AlertTriangle className="w-3.5 h-3.5" /> {t.uncertainLabel}
                        </p>
                        <ul className="list-disc pl-4 space-y-0.5 text-[var(--fg-muted)]">
                          {buckets.uncertain.map((it, i) => <li key={i}>{it}</li>)}
                        </ul>
                      </div>
                    )}

                    {/* Attached Evidence Controls (Allow Consumer to Replace or Withdraw Wrong Documents) */}
                    {(summary.evidence_verification?.items || []).length > 0 && (
                      <div className="space-y-1.5 pt-1 text-xs">
                        <p className="font-bold text-[var(--fg-muted)]">Uploaded Attachments</p>
                        <div className="space-y-1.5">
                          {summary.evidence_verification.items.map((item) => {
                            const isWithdrawn = item.verification_status === 'Withdrawn';
                            const isWrongDoc = item.extraction_status === 'Wrong Document Type';
                            return (
                              <div key={item.id} className={`p-2.5 rounded-xl border flex flex-wrap items-center justify-between gap-2 ${isWrongDoc && !isWithdrawn ? 'border-rose-500/40 bg-rose-500/5' : 'border-[var(--fg-border)] bg-[var(--fg-elevated)]/20'} ${isWithdrawn ? 'opacity-60' : ''}`}>
                                <div className="min-w-0">
                                  <span className="font-semibold">{item.name}</span>
                                  <span className="ml-2 text-[11px] font-mono text-[var(--fg-muted)]">
                                    {item.extraction_status} · {item.verification_status}
                                  </span>
                                </div>
                                {!isWithdrawn && activeCase.status !== 'Resolved' && (
                                  <div className="flex items-center gap-2">
                                    <label className="fg-btn-secondary py-1 px-2.5 text-[11px] cursor-pointer">
                                      Replace File
                                      <input
                                        type="file"
                                        accept="image/*,.pdf,audio/*"
                                        className="hidden"
                                        onChange={(e) => handleReplaceEvidence(item.id, e.target.files?.[0])}
                                      />
                                    </label>
                                    <button
                                      type="button"
                                      onClick={() => handleWithdrawEvidence(item.id, item.name)}
                                      className="fg-btn-danger py-1 px-2.5 text-[11px]"
                                    >
                                      Withdraw
                                    </button>
                                  </div>
                                )}
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    )}
                  </div>

                  {/* 3. Administrator Decision, 4. Reason, 6. Resolution Details, 7. Consumer Response */}
                  <div ref={responseSectionRef} className="fg-card p-5 space-y-4 border border-teal-500/30 bg-teal-500/5 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="font-bold text-sm flex items-center gap-2">
                        <UserCheck className="w-4 h-4 text-teal-600 dark:text-teal-400" /> {t.adminTitle}
                      </h3>
                      <span className="px-2.5 py-0.5 rounded-full bg-teal-500/15 text-teal-700 dark:text-teal-300 text-[11px] font-semibold">
                        {adminRev?.review_status}
                      </span>
                    </div>

                    {adminRev?.approved_resolution ? (
                      <div className="space-y-2.5">
                        <p className="text-sm font-semibold">{adminRev.approved_resolution}</p>
                        <div>
                          <p className="font-bold text-[var(--fg-muted)] uppercase text-[10px] tracking-wide">{t.reasonLabel}</p>
                          <p className="mt-0.5 leading-relaxed">{adminRev.administrator_remarks || adminRev.decision_reason}</p>
                        </div>

                        {/* 6. Resolution Details */}
                        <div className="p-3.5 rounded-xl bg-[var(--fg-surface)] border border-[var(--fg-border)] space-y-1.5">
                          <p className="font-bold text-xs">{t.resolutionDetailsTitle}</p>
                          <p><strong>{t.refundReplace}:</strong> {adminRev.refund_or_replacement}</p>
                          {adminRev.recommended_refund_amount && (
                            <p>
                              <strong>{t.recommendedAmount}:</strong> {adminRev.recommended_refund_amount}{' '}
                              <span className="text-[var(--fg-muted)]">({adminRev.refund_amount_source})</span>
                            </p>
                          )}
                          <p className="text-[11px] text-amber-700 dark:text-amber-300 font-medium">
                            {adminRev.refund_disclaimer || t.noFinancialTx}
                          </p>
                        </div>
                      </div>
                    ) : (
                      <p className="text-[var(--fg-muted)]">{t.pendingAdmin}</p>
                    )}

                    {adminRev?.escalation?.escalated && (
                      <div className="p-3 rounded-lg bg-rose-500/10 border border-rose-500/25 text-rose-700 dark:text-rose-300">
                        <strong>Escalated ({adminRev.escalation.priority}):</strong> {adminRev.escalation.follow_up_status} — {adminRev.escalation.reason}
                      </div>
                    )}

                    {/* 7. Consumer Response */}
                    {adminRev?.consumer_response?.status && (
                      <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/25">
                        <strong>{t.consumerResponseTitle}:</strong> {adminRev.consumer_response.status}
                        {adminRev.consumer_response.notes && ` — ${adminRev.consumer_response.notes}`}
                      </div>
                    )}

                    {showResponseControls && (
                      <div className="pt-3 border-t border-teal-500/20 space-y-2.5">
                        <p className="font-bold">{t.consumerResponseTitle}</p>
                        <textarea
                          rows={2}
                          className="fg-input text-xs"
                          placeholder="Optional feedback when accepting, or required reason if rejecting / requesting re-investigation..."
                          value={respNotes}
                          onChange={(e) => setRespNotes(e.target.value)}
                        />
                        <div className="flex flex-wrap gap-2">
                          <button type="button" disabled={responding} onClick={() => handleResolutionResponse('Accept Resolution')} className="fg-btn-primary py-1.5 px-3 text-xs">
                            {t.acceptBtn}
                          </button>
                          <button type="button" disabled={responding} onClick={() => handleResolutionResponse('Reject Resolution')} className="fg-btn-danger py-1.5 px-3 text-xs">
                            {t.rejectBtn}
                          </button>
                          <button type="button" disabled={responding} onClick={() => handleResolutionResponse('Request Re-investigation')} className="fg-btn-secondary py-1.5 px-3 text-xs">
                            {t.reinvestigateBtn}
                          </button>
                        </div>
                      </div>
                    )}
                  </div>

                  {/* 8. Final Outcome */}
                  <div className="fg-card p-5 space-y-3 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="font-bold text-sm">{t.finalOutcomeTitle}</h3>
                      <a href={finalOut?.pdf_report_url || adminRev?.pdf_report_url} className="fg-btn-secondary py-1.5 px-3 text-xs">
                        <Download className="w-3.5 h-3.5" /> {t.downloadPdf}
                      </a>
                    </div>
                    <div className="grid sm:grid-cols-3 gap-2.5">
                      <div className="p-3 rounded-xl bg-[var(--fg-elevated)]/40 border border-[var(--fg-border)]">
                        <p className="text-[10px] uppercase text-[var(--fg-muted)]">{t.adminTitle}</p>
                        <p className="font-semibold mt-0.5">{finalOut?.administrator_decision || '—'}</p>
                      </div>
                      <div className="p-3 rounded-xl bg-[var(--fg-elevated)]/40 border border-[var(--fg-border)]">
                        <p className="text-[10px] uppercase text-[var(--fg-muted)]">{t.consumerAcceptance}</p>
                        <p className="font-semibold mt-0.5">{finalOut?.consumer_response_status || 'Pending'}</p>
                      </div>
                      <div className="p-3 rounded-xl bg-[var(--fg-elevated)]/40 border border-[var(--fg-border)]">
                        <p className="text-[10px] uppercase text-[var(--fg-muted)]">{t.internalReviewStatus}</p>
                        <p className="font-semibold mt-0.5">{finalOut?.final_review_status || activeCase.status}</p>
                      </div>
                    </div>
                    {adminRev?.resolution_completion_date && (
                      <p className="text-[11px] text-[var(--fg-muted)]">{t.completedOn}: {adminRev.resolution_completion_date}</p>
                    )}
                    <p className="text-[11px] text-[var(--fg-muted)] bg-[var(--fg-elevated)]/40 border border-[var(--fg-border)] rounded-lg p-2.5">
                      {finalOut?.internal_closure_note || adminRev?.internal_closure_note}
                    </p>
                  </div>

                  {/* 9. Optional Expandable Technical Details */}
                  <div className="fg-card overflow-hidden">
                    <button
                      type="button"
                      onClick={() => setShowTechnical((v) => !v)}
                      className="w-full p-4 flex items-center justify-between gap-2 text-left text-xs font-semibold hover:bg-[var(--fg-elevated)]/40 transition"
                    >
                      <span className="flex items-center gap-2">
                        <Wrench className="w-4 h-4 text-[var(--fg-muted)]" />
                        <span>{t.technicalTitle}</span>
                        <span className="text-[11px] font-normal text-[var(--fg-muted)] hidden sm:inline">— {t.technicalHint}</span>
                      </span>
                      {showTechnical ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                    </button>

                    {showTechnical && (
                      <div className="p-5 pt-2 border-t border-[var(--fg-border)] space-y-4 text-xs">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="px-2.5 py-1 rounded-lg bg-[var(--fg-elevated)] border border-[var(--fg-border)] font-mono">
                            Stages: {tech?.completed_stages ?? 0}/{tech?.total_stages ?? 11}
                          </span>
                          <span className="px-2.5 py-1 rounded-lg bg-[var(--fg-elevated)] border border-[var(--fg-border)] font-mono">
                            Risk Score: {tech?.risk_score ?? 0}/100 ({tech?.risk_category})
                          </span>
                          <RiskBadge risk={activeCase.risk} />
                        </div>

                        <div className="p-3 rounded-xl border border-[var(--fg-border)] space-y-1.5">
                          <p><strong>{t.origText} ({summary.consumer_reported?.detected_language}):</strong> {summary.consumer_reported?.original_text}</p>
                          {summary.consumer_reported?.english_translation && summary.consumer_reported.english_translation !== summary.consumer_reported.original_text && (
                            <p><strong>{t.translationText} ({summary.consumer_reported.translation_status}):</strong> {summary.consumer_reported.english_translation}</p>
                          )}
                        </div>

                        {(tech?.contributing_factors || []).length > 0 && (
                          <div className="space-y-1">
                            <p className="font-bold">Risk Scoring Factors</p>
                            <ul className="list-disc pl-4 space-y-0.5 text-[var(--fg-muted)]">
                              {tech.contributing_factors.map((rf, i) => (
                                <li key={i}>{rf.factor} (+{rf.points} pts): {rf.reason}</li>
                              ))}
                            </ul>
                          </div>
                        )}

                        {(tech?.agents || []).length > 0 && (
                          <div className="space-y-1.5">
                            <p className="font-bold">Automated Investigation Steps</p>
                            <div className="divide-y divide-[var(--fg-border)] border border-[var(--fg-border)] rounded-xl overflow-hidden">
                              {tech.agents.map((ag, i) => (
                                <div key={i} className="p-2.5 flex flex-col sm:flex-row sm:items-start justify-between gap-2 bg-[var(--fg-elevated)]/20">
                                  <div className="min-w-[170px]">
                                    <p className="font-semibold">{ag.agent}</p>
                                    <p className="text-[10px] font-mono text-[var(--fg-muted)]">{ag.status} · {ag.duration_ms} ms</p>
                                  </div>
                                  <p className="text-[11px] text-[var(--fg-muted)] flex-1 leading-relaxed">{ag.summary}</p>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              )}

              {/* Direct Additional Evidence Upload */}
              {activeCase.status !== 'Resolved' && activeCase.status !== 'Withdrawn' && (
                <form ref={uploadSectionRef} onSubmit={handleUploadEvidence} className="fg-card p-5 space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <div>
                      <h3 className="font-bold text-sm flex items-center gap-1.5">
                        <Upload className="w-4 h-4 text-emerald-600" /> {t.uploadTitle}
                      </h3>
                      <p className="text-xs text-[var(--fg-muted)]">{t.uploadHint}</p>
                    </div>
                    {activeCase.status === 'Needs More Evidence' && (
                      <span className="px-2.5 py-1 rounded-full bg-amber-500/15 text-amber-700 dark:text-amber-300 text-[11px] font-semibold">
                        Action Requested
                      </span>
                    )}
                  </div>
                  <div className="flex flex-wrap items-center gap-3">
                    <input
                      type="file"
                      multiple
                      accept="image/*,.pdf,audio/*"
                      onChange={(e) => setUploadFiles(Array.from(e.target.files || []))}
                      className="fg-input flex-1 text-xs"
                    />
                    <button type="submit" disabled={uploading || uploadFiles.length === 0} className="fg-btn-primary text-xs">
                      <Upload className="w-3.5 h-3.5" /> {uploading ? 'Uploading...' : t.uploadBtn}
                    </button>
                  </div>
                </form>
              )}

              {/* Chronological History */}
              <div className="fg-card p-6 space-y-2">
                <h3 className="text-xs font-bold uppercase text-[var(--fg-muted)]">{t.historyTitle}</h3>
                <div className="space-y-2 border-l-2 border-emerald-500/40 pl-4">
                  {(detail?.timeline || []).map((ev) => (
                    <div key={ev.id} className="text-xs">
                      <div className="flex items-center gap-2">
                        <span className="font-bold">{ev.new_status}</span>
                        <span className="text-[var(--fg-muted)] font-mono">{ev.created_at} UTC</span>
                      </div>
                      <p className="text-[var(--fg-muted)]">{ev.remarks} (by {ev.changed_by})</p>
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
