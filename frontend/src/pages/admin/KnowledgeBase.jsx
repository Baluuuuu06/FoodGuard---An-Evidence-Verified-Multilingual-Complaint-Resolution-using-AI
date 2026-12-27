import React, { useEffect, useState } from 'react';
import { Archive, BookPlus, FileUp, Search, Sparkles } from 'lucide-react';
import { apiRequest } from '../../services/api';
import { useToast } from '../../context/ToastContext';

export default function KnowledgeBase() {
  const { addToast } = useToast();
  const [docs, setDocs] = useState([]);
  const [search, setSearch] = useState('');
  const [ragQuery, setRagQuery] = useState('');
  const [ragResults, setRagResults] = useState([]);
  const [form, setForm] = useState({ title: '', source: '', category: 'Food Safety Policy', body: '' });
  const [uploadFile, setUploadFile] = useState(null);

  const load = async () => {
    const res = await apiRequest(`/api/admin/knowledge?search=${encodeURIComponent(search)}`);
    setDocs(res.items || []);
  };

  useEffect(() => { load().catch(() => {}); }, []);

  const addDoc = async (e) => {
    e.preventDefault();
    try {
      const res = await apiRequest('/api/admin/knowledge', { method: 'POST', body: form });
      addToast(res.message, 'success');
      setForm({ title: '', source: '', category: 'Food Safety Policy', body: '' });
      load();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const ingestFile = async (e) => {
    e.preventDefault();
    if (!uploadFile) return;
    try {
      const fd = new FormData();
      fd.append('file', uploadFile);
      fd.append('title', uploadFile.name);
      fd.append('source', 'Uploaded Reference');
      const res = await apiRequest('/api/admin/knowledge/upload', { method: 'POST', body: fd, isFormData: true });
      addToast(res.message, 'success');
      setUploadFile(null);
      load();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  const toggleArchive = async (doc) => {
    const nextStatus = doc.status === 'Active' ? 'Archived' : 'Active';
    await apiRequest(`/api/admin/knowledge/${doc.id}`, { method: 'PATCH', body: { status: nextStatus } });
    addToast(`Document ${nextStatus.toLowerCase()}.`, 'info');
    load();
  };

  const testRag = async (e) => {
    e.preventDefault();
    const res = await apiRequest('/api/admin/knowledge/search', { method: 'POST', body: { query: ragQuery } });
    setRagResults(res.chunks || []);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Knowledge Base & RAG Indexing</h1>
        <p className="text-sm text-slate-500">Add, ingest (TXT/PDF), version, and archive guidance documents used for lightweight RAG citations.</p>
      </div>

      <div className="grid lg:grid-cols-2 gap-6">
        <form onSubmit={addDoc} className="fg-card p-5 space-y-3">
          <h2 className="font-bold text-base flex items-center gap-2"><BookPlus className="w-4 h-4 text-emerald-600" /> Add Guidance Document</h2>
          <input className="fg-input" required placeholder="Title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          <div className="grid grid-cols-2 gap-3">
            <input className="fg-input" required placeholder="Source / Citation" value={form.source} onChange={(e) => setForm({ ...form, source: e.target.value })} />
            <input className="fg-input" placeholder="Category" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} />
          </div>
          <textarea rows={4} className="fg-input" required placeholder="Guidance content..." value={form.body} onChange={(e) => setForm({ ...form, body: e.target.value })} />
          <button type="submit" className="fg-btn-primary text-xs">Save & Chunk Document</button>
        </form>

        <div className="space-y-4">
          <form onSubmit={ingestFile} className="fg-card p-5 space-y-3">
            <h2 className="font-bold text-base flex items-center gap-2"><FileUp className="w-4 h-4 text-emerald-600" /> Ingest TXT or PDF Document</h2>
            <input type="file" accept=".txt,.pdf" className="fg-input text-xs" onChange={(e) => setUploadFile(e.target.files?.[0] || null)} />
            <button type="submit" disabled={!uploadFile} className="fg-btn-secondary text-xs">Ingest & Index File</button>
          </form>

          <form onSubmit={testRag} className="fg-card p-5 space-y-3">
            <h2 className="font-bold text-base flex items-center gap-2"><Sparkles className="w-4 h-4 text-teal-600" /> Test RAG Retrieval</h2>
            <div className="flex gap-2">
              <input className="fg-input flex-1 text-xs" placeholder="Enter query (e.g. expiry before purchase)" value={ragQuery} onChange={(e) => setRagQuery(e.target.value)} />
              <button type="submit" className="fg-btn-primary text-xs">Retrieve</button>
            </div>
            {ragResults.map((r) => (
              <div key={r.chunk_id} className="p-2.5 rounded-xl bg-slate-50 dark:bg-slate-950 text-xs border border-slate-200 dark:border-slate-800">
                <p className="font-semibold">{r.title} (score: {r.score})</p>
                <p className="text-slate-500 mt-0.5">{r.content.slice(0, 180)}...</p>
              </div>
            ))}
          </form>
        </div>
      </div>

      <div className="fg-card p-5 space-y-4">
        <div className="flex flex-wrap justify-between items-center gap-3">
          <h2 className="font-bold text-base">Indexed Documents ({docs.length})</h2>
          <div className="flex gap-2">
            <input className="fg-input py-1.5 text-xs" placeholder="Filter documents..." value={search} onChange={(e) => setSearch(e.target.value)} />
            <button onClick={load} className="fg-btn-secondary py-1.5 px-3 text-xs"><Search className="w-3.5 h-3.5" /></button>
          </div>
        </div>
        <div className="space-y-3">
          {docs.map((d) => (
            <div key={d.id} className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 space-y-1.5 text-xs">
              <div className="flex justify-between items-start gap-2">
                <div>
                  <span className="font-bold text-sm">{d.title}</span>
                  <p className="text-slate-400">v{d.version} · {d.source} · {d.status}</p>
                </div>
                <button onClick={() => toggleArchive(d)} className="fg-btn-secondary py-1 px-2.5 text-xs">
                  <Archive className="w-3.5 h-3.5" /> {d.status === 'Active' ? 'Archive' : 'Restore'}
                </button>
              </div>
              <p className="text-slate-600 dark:text-slate-300 leading-relaxed">{d.body}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
