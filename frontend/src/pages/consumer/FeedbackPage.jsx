import React, { useEffect, useState } from 'react';
import { Star, Send } from 'lucide-react';
import { apiRequest } from '../../services/api';
import { useToast } from '../../context/ToastContext';

export default function FeedbackPage() {
  const { addToast } = useToast();
  const [cases, setCases] = useState([]);
  const [history, setHistory] = useState([]);
  const [caseId, setCaseId] = useState('');
  const [rating, setRating] = useState(5);
  const [satisfaction, setSatisfaction] = useState('Satisfied');
  const [comments, setComments] = useState('');

  const load = async () => {
    const [cRes, fRes] = await Promise.all([
      apiRequest('/api/consumer/cases?per_page=50'),
      apiRequest('/api/consumer/feedback'),
    ]);
    setCases(cRes.items || []);
    setHistory(fRes.items || []);
    if (cRes.items?.length && !caseId) setCaseId(String(cRes.items[0].id));
  };

  useEffect(() => { load().catch(() => {}); }, []);

  const submit = async (e) => {
    e.preventDefault();
    try {
      const res = await apiRequest('/api/consumer/feedback', {
        method: 'POST',
        body: { case_id: Number(caseId), rating, satisfaction, comments },
      });
      addToast(res.message, 'success');
      setComments('');
      load();
    } catch (err) {
      addToast(err.message, 'error');
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Consumer Feedback</h1>
        <p className="text-sm text-slate-500">Rate your complaint resolution experience (one submission per complaint).</p>
      </div>

      <form onSubmit={submit} className="fg-card p-6 space-y-4">
        <div>
          <label className="block text-xs font-medium mb-1">Select Complaint</label>
          <select className="fg-input" value={caseId} onChange={(e) => setCaseId(e.target.value)} required>
            {cases.map((c) => <option key={c.id} value={c.id}>{c.tracking_id || `#${c.id}`} · {c.product}</option>)}
          </select>
        </div>
        <div className="grid sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium mb-1">Rating (1 to 5)</label>
            <div className="flex gap-1.5 pt-1">
              {[1, 2, 3, 4, 5].map((n) => (
                <button
                  key={n}
                  type="button"
                  onClick={() => setRating(n)}
                  className={`p-2 rounded-xl border ${rating >= n ? 'bg-amber-50 border-amber-300 text-amber-500 dark:bg-amber-950/40' : 'border-slate-200 dark:border-slate-800 text-slate-400'}`}
                >
                  <Star className="w-5 h-5 fill-current" />
                </button>
              ))}
            </div>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Resolution Satisfaction</label>
            <select className="fg-input" value={satisfaction} onChange={(e) => setSatisfaction(e.target.value)}>
              <option>Very Satisfied</option>
              <option>Satisfied</option>
              <option>Neutral</option>
              <option>Dissatisfied</option>
              <option>Very Dissatisfied</option>
            </select>
          </div>
        </div>
        <div>
          <label className="block text-xs font-medium mb-1">Comments</label>
          <textarea rows={3} className="fg-input" placeholder="Share your experience..." value={comments} onChange={(e) => setComments(e.target.value)} />
        </div>
        <button type="submit" disabled={!caseId} className="fg-btn-primary"><Send className="w-4 h-4" /> Submit Feedback</button>
      </form>

      <div className="fg-card p-6 space-y-3">
        <h2 className="font-bold text-base">Submitted Feedback History ({history.length})</h2>
        {history.length === 0 ? <p className="text-xs text-slate-500">No feedback submitted yet.</p> : history.map((f) => (
          <div key={f.id} className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-xs space-y-1">
            <div className="flex justify-between font-semibold">
              <span>{f.tracking_id} · {f.product}</span>
              <span className="text-amber-600">{f.rating}/5 ★ · {f.satisfaction}</span>
            </div>
            {f.comments && <p className="text-slate-600 dark:text-slate-400">{f.comments}</p>}
          </div>
        ))}
      </div>
    </div>
  );
}
