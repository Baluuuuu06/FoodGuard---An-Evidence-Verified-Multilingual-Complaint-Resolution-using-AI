import React, { useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { motion } from 'framer-motion';
import { Download, ShieldCheck, X, Maximize2, Minimize2, ZoomIn, ZoomOut, RotateCw, RotateCcw } from 'lucide-react';
import { apiRequest } from '../services/api';

export default function EvidencePreviewModal({ evidence, onClose }) {
  const [integrity, setIntegrity] = useState(null);
  const [checking, setChecking] = useState(false);
  const [zoom, setZoom] = useState(1);
  const [rotation, setRotation] = useState(0);
  const [fullscreen, setFullscreen] = useState(false);

  useEffect(() => {
    if (!evidence) return;
    const onKey = (e) => { if (e.key === 'Escape') onClose?.(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [evidence, onClose]);

  if (!evidence) return null;
  const contentUrl = `/api/evidence/${evidence.id}/content`;
  const downloadUrl = `/api/evidence/${evidence.id}/content?download=1`;

  const verifyIntegrity = async () => {
    setChecking(true);
    try {
      const res = await apiRequest(`/api/evidence/${evidence.id}/verify-integrity`);
      setIntegrity(res);
    } catch (err) {
      setIntegrity({ integrity_verified: false, error: err.message });
    } finally {
      setChecking(false);
    }
  };

  return createPortal(
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.16 }}
      onClick={onClose}
      className="fixed inset-0 z-50 flex items-center justify-center p-2 sm:p-4 bg-slate-950/75 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
    >
      <motion.div
        initial={{ opacity: 0, scale: 0.97, y: 8 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
        onClick={(e) => e.stopPropagation()}
        className={`fg-card flex flex-col overflow-hidden transition-all shadow-2xl ${fullscreen ? 'w-full h-full max-w-none max-h-none rounded-none' : 'max-w-5xl w-full max-h-[92vh]'}`}
      >
        <div className="flex flex-wrap items-center justify-between gap-2 px-5 py-3.5 border-b border-slate-200 dark:border-slate-800">
          <div className="min-w-0">
            <h3 className="font-bold text-base truncate">{evidence.name}</h3>
            <p className="text-xs text-slate-500 font-mono truncate">SHA-256: {evidence.digest}</p>
          </div>
          <div className="flex flex-wrap items-center gap-1.5 shrink-0">
            {evidence.evidence_type === 'image' && (
              <>
                <button onClick={() => setZoom((z) => Math.max(0.5, +(z - 0.25).toFixed(2)))} className="fg-btn-secondary py-1.5 px-2.5 text-xs" title="Zoom Out"><ZoomOut className="w-3.5 h-3.5" /></button>
                <span className="text-xs font-mono px-1">{Math.round(zoom * 100)}%</span>
                <button onClick={() => setZoom((z) => Math.min(3, +(z + 0.25).toFixed(2)))} className="fg-btn-secondary py-1.5 px-2.5 text-xs" title="Zoom In"><ZoomIn className="w-3.5 h-3.5" /></button>
                <button onClick={() => setRotation((r) => (r - 90) % 360)} className="fg-btn-secondary py-1.5 px-2.5 text-xs" title="Rotate Left"><RotateCcw className="w-3.5 h-3.5" /></button>
                <button onClick={() => setRotation((r) => (r + 90) % 360)} className="fg-btn-secondary py-1.5 px-2.5 text-xs" title="Rotate Right"><RotateCw className="w-3.5 h-3.5" /></button>
              </>
            )}
            <button onClick={() => setFullscreen(!fullscreen)} className="fg-btn-secondary py-1.5 px-2.5 text-xs" title="Toggle Fullscreen">
              {fullscreen ? <Minimize2 className="w-3.5 h-3.5" /> : <Maximize2 className="w-3.5 h-3.5" />}
            </button>
            <button onClick={verifyIntegrity} disabled={checking} className="fg-btn-secondary text-xs py-1.5 px-3">
              <ShieldCheck className="w-4 h-4 text-emerald-600" />
              {checking ? 'Checking...' : 'Verify SHA-256'}
            </button>
            <a href={downloadUrl} className="fg-btn-primary text-xs py-1.5 px-3">
              <Download className="w-4 h-4" /> Download
            </a>
            <button onClick={onClose} aria-label="Close preview" className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800">
              <X className="w-5 h-5" />
            </button>
          </div>
        </div>

        <div className="p-5 overflow-y-auto space-y-4 flex-1">
          {integrity && (
            <div className={`p-3 rounded-xl text-xs border ${integrity.integrity_verified ? 'bg-emerald-50 dark:bg-emerald-950/50 border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-200' : 'bg-rose-50 border-rose-200 text-rose-800'}`}>
              <p className="font-semibold">
                {integrity.integrity_verified ? 'File byte integrity verified (matches stored SHA-256).' : `Integrity mismatch: ${integrity.error || 'digest differs'}`}
              </p>
              {integrity.authenticity_note && <p className="mt-1 opacity-80">{integrity.authenticity_note}</p>}
            </div>
          )}

          <div className={`grid gap-4 ${evidence.extracted_text ? 'lg:grid-cols-12' : 'grid-cols-1'}`}>
            <div className={evidence.extracted_text ? 'lg:col-span-7' : ''}>
              {evidence.evidence_type === 'image' && (
                <div className="bg-slate-100 dark:bg-slate-950 rounded-xl p-4 flex flex-col items-center justify-center overflow-auto min-h-[320px] max-h-[60vh]">
                  <img
                    src={contentUrl}
                    alt={evidence.name}
                    style={{ transform: `scale(${zoom}) rotate(${rotation}deg)`, transformOrigin: 'center center' }}
                    className="max-h-[50vh] object-contain rounded-lg transition-transform duration-150"
                  />
                </div>
              )}

              {evidence.evidence_type === 'pdf' && (
                <iframe src={contentUrl} title={evidence.name} className="w-full h-[55vh] rounded-xl border border-slate-200 dark:border-slate-800 bg-white" />
              )}

              {evidence.evidence_type === 'audio' && (
                <div className="p-6 rounded-xl bg-slate-100 dark:bg-slate-950 flex flex-col items-center gap-3">
                  <audio controls src={contentUrl} className="w-full max-w-lg" />
                  <p className="text-xs text-slate-500">Audio evidence streamed securely via authenticated endpoint.</p>
                </div>
              )}
            </div>

            {evidence.extracted_text && (
              <div className="lg:col-span-5 p-4 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 flex flex-col max-h-[60vh]">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-2">
                  Extracted Text ({evidence.extraction_status})
                </h4>
                <pre className="text-xs whitespace-pre-wrap font-mono text-slate-700 dark:text-slate-300 overflow-y-auto flex-1">
                  {evidence.extracted_text}
                </pre>
              </div>
            )}
          </div>
        </div>
      </motion.div>
    </motion.div>,
    document.body
  );
}
