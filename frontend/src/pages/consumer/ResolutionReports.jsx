import React, { useEffect, useState } from 'react';
import { FileDown, FileSpreadsheet } from 'lucide-react';
import { apiDownload, apiRequest } from '../../services/api';
import { useTheme } from '../../context/ThemeContext';
import { EmptyState, SkeletonBlock, StatusBadge } from '../../components/Badges';

const LABELS = {
  en: {
    title: 'Resolution Reports',
    desc: 'Download clear complaint outcome reports or export your complaint summaries.',
    exportCsv: 'Export All (CSV)',
    decision: 'Administrator Decision',
    response: 'Your Response',
    closureNote: 'Internal review closure confirms our review is complete — it does not confirm a real-world refund payment or seller compliance.',
    downloadPdf: 'Download Full PDF Resolution Report',
  },
  te: {
    title: 'పరిష్కార నివేదికలు',
    desc: 'స్పష్టమైన ఫిర్యాదు ఫలిత PDF నివేదికలు లేదా CSV సారాంశాలను డౌన్‌లోడ్ చేయండి.',
    exportCsv: 'అన్నీ ఎగుమతి (CSV)',
    decision: 'అడ్మినిస్ట్రేటర్ నిర్ణయం',
    response: 'మీ సమాధానం',
    closureNote: 'అంతర్గత సమీక్ష ముగింపు అనేది మా విచారణ పూర్తయిందని మాత్రమే సూచిస్తుంది — విక్రేత రీఫండ్ ఇచ్చాడని అర్థం కాదు.',
    downloadPdf: 'పూర్తి PDF పరిష్కార నివేదిక డౌన్‌లోడ్',
  },
  hi: {
    title: 'समाधान रिपोर्ट',
    desc: 'स्पष्ट शिकायत परिणाम PDF रिपोर्ट या CSV सारांश डाउनलोड करें।',
    exportCsv: 'सभी निर्यात करें (CSV)',
    decision: 'प्रशासक निर्णय',
    response: 'आपकी प्रतिक्रिया',
    closureNote: 'आंतरिक समीक्षा बंद होने का अर्थ केवल जांच पूरी होना है — इसका अर्थ वास्तविक रिफंड भुगतान या विक्रेता अनुपालन नहीं है।',
    downloadPdf: 'पूरी PDF समाधान रिपोर्ट डाउनलोड करें',
  },
};

export default function ResolutionReports() {
  const { lang } = useTheme();
  const t = LABELS[lang] || LABELS.en;
  const [cases, setCases] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest('/api/consumer/cases?per_page=50').then((r) => setCases(r.items || [])).finally(() => setLoading(false));
  }, []);

  if (loading) return <SkeletonBlock rows={3} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">{t.title}</h1>
          <p className="text-sm text-[var(--fg-muted)]">{t.desc}</p>
        </div>
        <button onClick={() => apiDownload('/api/consumer/export.csv', 'foodguard_my_complaints.csv')} className="fg-btn-secondary text-xs">
          <FileSpreadsheet className="w-4 h-4" /> {t.exportCsv}
        </button>
      </div>

      {cases.length === 0 ? (
        <EmptyState title="No complaints yet" description="Reports will appear once you submit complaints." />
      ) : (
        <div className="grid md:grid-cols-2 gap-4">
          {cases.map((c) => (
            <div key={c.id} className="fg-card p-5 space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className="font-mono text-xs text-emerald-600 dark:text-emerald-400 font-bold">{c.tracking_id || `#${c.id}`}</span>
                  <h2 className="font-bold text-base">{c.product}</h2>
                  {c.category && <p className="text-[11px] text-[var(--fg-muted)]">{c.brand ? `${c.brand} · ` : ''}{c.category}</p>}
                </div>
                <StatusBadge status={c.status} />
              </div>

              {c.resolution_decision && (
                <p className="text-xs text-teal-700 dark:text-teal-300 font-medium">
                  {t.decision}: {c.resolution_decision}
                </p>
              )}
              {c.consumer_resolution_status && (
                <p className="text-xs text-[var(--fg-muted)]">
                  {t.response}: <strong>{c.consumer_resolution_status}</strong>
                </p>
              )}
              {c.status === 'Resolved' && (
                <p className="text-[11px] text-[var(--fg-muted)] bg-[var(--fg-elevated)]/40 border border-[var(--fg-border)] rounded-lg p-2">
                  {t.closureNote}
                </p>
              )}
              <button
                onClick={() => apiDownload(`/api/consumer/cases/${c.id}/report.pdf`, `${c.tracking_id || c.id}_report.pdf`)}
                className="fg-btn-primary w-full text-xs"
              >
                <FileDown className="w-4 h-4" /> {t.downloadPdf}
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
