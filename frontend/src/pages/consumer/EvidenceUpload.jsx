import React, { useEffect, useState } from 'react';
import { Eye, FileUp, Trash2, UploadCloud } from 'lucide-react';
import { apiRequest, getCsrfToken } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import EvidencePreviewModal from '../../components/EvidencePreviewModal';
import { EmptyState, SkeletonBlock } from '../../components/Badges';

export default function EvidenceUpload() {
  const { addToast } = useToast();
  const [cases, setCases] = useState([]);
  const [selectedCase, setSelectedCase] = useState('');
  const [evidences, setEvidences] = useState([]);
  const [pendingFiles, setPendingFiles] = useState([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [uploadPct, setUploadPct] = useState(0);
  const [previewItem, setPreviewItem] = useState(null);

  const loadCases = async () => {
    try {
      const res = await apiRequest('/api/consumer/cases?per_page=50');
      setCases(res.items || []);
      if (res.items?.length && !selectedCase) {
        setSelectedCase(String(res.items[0].id));
      }
    } finally {
      setLoading(false);
    }
  };

  const loadCaseEvidence = async (cid) => {
    if (!cid) return;
    try {
      const res = await apiRequest(`/api/consumer/cases/${cid}`);
      setEvidences(res.evidence || []);
    } catch {}
  };

  useEffect(() => { loadCases(); }, []);
  useEffect(() => { if (selectedCase) loadCaseEvidence(selectedCase); }, [selectedCase]);

  const addFiles = (list) => {
    const incoming = Array.from(list || []).map((file) => ({
      file,
      previewUrl: file.type.startsWith('image/') || file.type.startsWith('audio/') ? URL.createObjectURL(file) : null,
    }));
    setPendingFiles((prev) => [...prev, ...incoming]);
  };

  const uploadNow = () => {
    if (!selectedCase || pendingFiles.length === 0) return;
    setUploading(true);
    setUploadPct(0);

    const fd = new FormData();
    pendingFiles.forEach((p) => fd.append('evidence', p.file));

    const xhr = new XMLHttpRequest();
    xhr.open('POST', `/api/evidence/cases/${selectedCase}/upload`, true);
    xhr.withCredentials = true;
    xhr.setRequestHeader('X-CSRF-Token', getCsrfToken());

    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) {
        setUploadPct(Math.round((e.loaded / e.total) * 100));
      }
    };
    xhr.onload = async () => {
      setUploading(false);
      try {
        const data = JSON.parse(xhr.responseText || '{}');
        if (xhr.status >= 200 && xhr.status < 300) {
          addToast(data.message || 'Evidence uploaded.', 'success');
          setPendingFiles([]);
          setUploadPct(0);
          await loadCaseEvidence(selectedCase);
        } else {
          addToast(data.error || `Upload failed (${xhr.status})`, 'error');
        }
      } catch {
        addToast('Upload failed.', 'error');
      }
    };
    xhr.onerror = () => {
      setUploading(false);
      addToast('Network error during upload.', 'error');
    };
    xhr.send(fd);
  };

  const removeUploaded = async (eid) => {
    try {
      await apiRequest(`/api/evidence/${eid}`, { method: 'DELETE' });
      addToast('Attachment removed.', 'info');
      loadCaseEvidence(selectedCase);
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  if (loading) return <SkeletonBlock rows={3} />;
  if (cases.length === 0) return <EmptyState title="No complaints found" description="Create a complaint first before uploading evidence." />;

  const imageGallery = evidences.filter((e) => e.evidence_type === 'image');

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Evidence Upload & Verification</h1>
        <p className="text-sm text-slate-500">Drag-and-drop images, PDFs, or audio. Files are validated by binary signature, hashed with SHA-256, and previewed with zoom/rotation.</p>
      </div>

      <div className="fg-card p-6 space-y-4">
        <div>
          <label className="block text-xs font-medium mb-1">Select Complaint</label>
          <select className="fg-input max-w-md" value={selectedCase} onChange={(e) => setSelectedCase(e.target.value)}>
            {cases.map((c) => <option key={c.id} value={c.id}>{c.tracking_id || `#${c.id}`} · {c.product}</option>)}
          </select>
        </div>

        <div
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => { e.preventDefault(); addFiles(e.dataTransfer.files); }}
          className="border-2 border-dashed border-emerald-400/60 dark:border-emerald-700 rounded-2xl p-8 text-center bg-emerald-50/30 dark:bg-emerald-950/20"
        >
          <UploadCloud className="w-8 h-8 text-emerald-600 mx-auto mb-2" />
          <p className="text-sm font-medium">Drag & drop evidence files here</p>
          <p className="text-xs text-slate-500 mt-1">JPG, JPEG, PNG, WebP, PDF, WAV, MP3, M4A, OGG</p>
          <label className="fg-btn-secondary mt-3 cursor-pointer">
            <FileUp className="w-4 h-4" /> Choose Files
            <input type="file" multiple className="hidden" onChange={(e) => addFiles(e.target.files)} accept=".jpg,.jpeg,.png,.webp,.pdf,.wav,.mp3,.m4a,.ogg" />
          </label>
        </div>

        {pendingFiles.length > 0 && (
          <div className="space-y-3">
            <h3 className="text-xs font-bold uppercase text-slate-500">Staged Attachments ({pendingFiles.length})</h3>
            <div className="grid sm:grid-cols-2 gap-3">
              {pendingFiles.map((item, idx) => (
                <div key={idx} className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 flex items-center gap-3">
                  {item.previewUrl && item.file.type.startsWith('image/') && (
                    <img src={item.previewUrl} alt="" className="w-14 h-14 object-cover rounded-lg" />
                  )}
                  <div className="flex-1 min-w-0">
                    <p className="text-xs font-semibold truncate">{item.file.name}</p>
                    <p className="text-[11px] text-slate-500">{(item.file.size / 1024).toFixed(1)} KB</p>
                  </div>
                  <button onClick={() => setPendingFiles((p) => p.filter((_, i) => i !== idx))} className="text-rose-600 p-1" title="Remove file">
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              ))}
            </div>
            {uploading && (
              <div className="space-y-1">
                <div className="flex justify-between text-xs font-semibold">
                  <span>Uploading & extracting text...</span>
                  <span>{uploadPct}%</span>
                </div>
                <div className="w-full h-2 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
                  <div className="h-full bg-emerald-600 transition-all" style={{ width: `${uploadPct}%` }} />
                </div>
              </div>
            )}
            <button onClick={uploadNow} disabled={uploading} className="fg-btn-primary">
              {uploading ? 'Validating & Extracting...' : `Upload ${pendingFiles.length} File(s)`}
            </button>
          </div>
        )}
      </div>

      {/* Image Gallery Preview */}
      {imageGallery.length > 0 && (
        <div className="fg-card p-6 space-y-3">
          <h2 className="font-bold text-base">Uploaded Image Gallery ({imageGallery.length})</h2>
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-3">
            {imageGallery.map((img) => (
              <button
                key={img.id}
                onClick={() => setPreviewItem(img)}
                className="group relative rounded-xl overflow-hidden border border-slate-200 dark:border-slate-800 bg-slate-100 dark:bg-slate-950 aspect-video text-left"
              >
                <img src={`/api/evidence/${img.id}/content`} alt={img.name} className="w-full h-full object-cover group-hover:scale-105 transition" />
                <div className="absolute inset-x-0 bottom-0 p-2 bg-gradient-to-t from-slate-950/80 to-transparent text-white text-[11px] truncate">
                  {img.name}
                </div>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Existing Evidence List */}
      <div className="fg-card p-6 space-y-3">
        <h2 className="font-bold text-base">All Uploaded Evidence ({evidences.length})</h2>
        {evidences.length === 0 ? (
          <p className="text-xs text-slate-500">No evidence uploaded for this complaint yet.</p>
        ) : (
          <div className="grid md:grid-cols-2 gap-3">
            {evidences.map((ev) => (
              <div key={ev.id} className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 space-y-2">
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="font-semibold text-sm truncate">{ev.name}</p>
                    <p className="text-[11px] text-slate-500">{ev.evidence_type.toUpperCase()} · {(ev.file_size / 1024).toFixed(1)} KB · {ev.extraction_status}</p>
                  </div>
                  <div className="flex gap-1.5 shrink-0">
                    <button onClick={() => setPreviewItem(ev)} className="fg-btn-secondary py-1 px-2.5 text-xs">
                      <Eye className="w-3.5 h-3.5" /> Preview
                    </button>
                    <button onClick={() => removeUploaded(ev.id)} className="p-1.5 rounded-lg text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950">
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
                <p className="text-[11px] font-mono text-slate-400 truncate">SHA-256: {ev.digest}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      <EvidencePreviewModal evidence={previewItem} onClose={() => setPreviewItem(null)} />
    </div>
  );
}
