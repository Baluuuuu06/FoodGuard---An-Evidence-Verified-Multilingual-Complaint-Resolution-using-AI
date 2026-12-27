import React, { useEffect, useState } from 'react';
import { Camera, FileText, Eye, ShieldAlert } from 'lucide-react';
import { apiRequest } from '../../services/api';
import { useToast } from '../../context/ToastContext';

const INDICATORS = [
  'Discoloration',
  'Visible mold-like patterns',
  'Damaged packaging',
  'Leakage',
  'Visible foreign objects',
  'Unusual surface appearance',
];

export default function FoodImageAnalysis() {
  const { addToast } = useToast();
  const [cases, setCases] = useState([]);
  const [caseId, setCaseId] = useState('');
  const [data, setData] = useState(null);
  const [checked, setChecked] = useState({});
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    apiRequest('/api/consumer/cases?per_page=50').then((r) => {
      setCases(r.items || []);
      if (r.items?.length) setCaseId(String(r.items[0].id));
    }).catch(() => {});
  }, []);

  const runAnalysis = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await apiRequest('/api/consumer/image/analyze', {
        method: 'POST',
        body: { case_id: Number(caseId), visual_indicators: checked },
      });
      setData(res);
      if (res.message) addToast(res.message, 'info');
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setLoading(false);
    }
  };

  const toggleIndicator = (eid, label) => {
    const key = String(eid);
    const curr = checked[key] || [];
    const next = curr.includes(label) ? curr.filter((x) => x !== label) : [...curr, label];
    setChecked({ ...checked, [key]: next });
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Food Image & Label Analysis</h1>
        <p className="text-sm text-slate-500">Separates (A) Label OCR Text Extraction from (B) Visual Condition Review. Never treats OCR as spoilage detection.</p>
      </div>

      <form onSubmit={runAnalysis} className="fg-card p-6 flex flex-col sm:flex-row gap-3 items-end">
        <div className="flex-1 w-full">
          <label className="block text-xs font-medium mb-1">Select Complaint with Image Evidence</label>
          <select className="fg-input" value={caseId} onChange={(e) => setCaseId(e.target.value)} required>
            {cases.map((c) => <option key={c.id} value={c.id}>{c.tracking_id || `#${c.id}`} · {c.product}</option>)}
          </select>
        </div>
        <button type="submit" disabled={loading || !caseId} className="fg-btn-primary shrink-0">
          <Camera className="w-4 h-4" /> {loading ? 'Processing...' : 'Analyze Images'}
        </button>
      </form>

      {data?.results?.map((item) => (
        <div key={item.evidence_id} className="fg-card p-6 space-y-5">
          <div className="flex flex-col md:flex-row gap-5">
            <img src={`/api/evidence/${item.evidence_id}/content`} alt={item.name} className="w-full md:w-56 h-48 object-contain rounded-xl bg-slate-100 dark:bg-slate-950 border border-slate-200 dark:border-slate-800" />
            <div className="flex-1 space-y-4">
              {/* Capability A: OCR */}
              <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 space-y-2">
                <h3 className="text-xs font-bold uppercase tracking-wider flex items-center gap-1.5 text-emerald-700 dark:text-emerald-400">
                  <FileText className="w-4 h-4" /> Capability A: Label & Packaging OCR ({item.ocr_capability.status})
                </h3>
                <p className="text-[11px] text-slate-500">{item.ocr_capability.note}</p>
                <pre className="text-xs whitespace-pre-wrap font-mono">{item.ocr_capability.extracted_text || 'No readable text found on image.'}</pre>
              </div>

              {/* Capability B: Visual Review */}
              <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 space-y-2">
                <h3 className="text-xs font-bold uppercase tracking-wider flex items-center gap-1.5 text-teal-700 dark:text-teal-400">
                  <Eye className="w-4 h-4" /> Capability B: Visual Food Condition Review
                </h3>
                <p className="text-xs text-slate-500">Vision Model: {item.visual_capability.vision_model}</p>
                <div className="flex flex-wrap gap-2 pt-1">
                  {INDICATORS.map((ind) => {
                    const active = (checked[String(item.evidence_id)] || []).includes(ind);
                    return (
                      <button
                        key={ind}
                        type="button"
                        onClick={() => toggleIndicator(item.evidence_id, ind)}
                        className={`px-2.5 py-1 rounded-lg text-xs border transition ${
                          active ? 'bg-amber-600 text-white border-amber-600' : 'bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-700'
                        }`}
                      >
                        {ind}
                      </button>
                    );
                  })}
                </div>
                <p className="text-[11px] text-amber-700 dark:text-amber-300 flex items-start gap-1.5 pt-2">
                  <ShieldAlert className="w-4 h-4 shrink-0" /> {item.visual_capability.limitations}
                </p>
              </div>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
