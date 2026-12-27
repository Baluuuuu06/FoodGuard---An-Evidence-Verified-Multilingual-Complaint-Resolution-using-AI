import React, { useEffect, useState } from 'react';
import { CopyCheck, AlertTriangle } from 'lucide-react';
import { apiRequest } from '../../services/api';

export default function DuplicateDetection() {
  const [textThresh, setTextThresh] = useState(0.65);
  const [imgDist, setImgDist] = useState(8);
  const [report, setReport] = useState(null);

  const load = async () => {
    const res = await apiRequest(`/api/admin/duplicates?text_threshold=${textThresh}&image_distance=${imgDist}`);
    setReport(res);
  };

  useEffect(() => { load().catch(() => {}); }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Duplicate & Near-Duplicate Detection</h1>
        <p className="text-sm text-slate-500">Multi-signal analysis across SHA-256 digests, perceptual image hashes (dHash), complaint vocabulary, and invoice references.</p>
      </div>

      <div className="fg-card p-5 grid sm:grid-cols-3 gap-4 items-end">
        <div>
          <label className="block text-xs font-medium mb-1">Text Similarity Threshold ({Math.round(textThresh * 100)}%)</label>
          <input type="range" min="0.3" max="0.95" step="0.05" value={textThresh} onChange={(e) => setTextThresh(parseFloat(e.target.value))} className="w-full" />
        </div>
        <div>
          <label className="block text-xs font-medium mb-1">Image dHash Max Hamming Distance ({imgDist})</label>
          <input type="range" min="0" max="20" step="1" value={imgDist} onChange={(e) => setImgDist(parseInt(e.target.value, 10))} className="w-full" />
        </div>
        <button onClick={load} className="fg-btn-primary"><CopyCheck className="w-4 h-4" /> Re-scan Duplicates</button>
      </div>

      {report && (
        <div className="space-y-4">
          <div className="p-3.5 rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 text-xs flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" />
            <span><strong>Review Signal Notice:</strong> {report.disclaimer} (Total signals: {report.total_signals})</span>
          </div>

          {[
            ['Exact SHA-256 File Matches', report.exact_matches],
            ['Perceptual Image Near-Duplicates (dHash)', report.perceptual_matches],
            ['Complaint Text Similarity', report.text_matches],
            ['Repeated Invoice References', report.invoice_matches],
          ].map(([title, list]) => (
            <div key={title} className="fg-card p-5 space-y-3">
              <h2 className="font-bold text-base">{title} ({list.length})</h2>
              {list.length === 0 ? <p className="text-xs text-slate-500">No matches found under current threshold.</p> : list.map((item, idx) => (
                <div key={idx} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-xs space-y-1">
                  <p className="font-semibold">Cases Involved: {item.case_ids.map((id) => `#${id}`).join(', ')}</p>
                  <p className="text-slate-600 dark:text-slate-400">{item.note}</p>
                </div>
              ))}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
