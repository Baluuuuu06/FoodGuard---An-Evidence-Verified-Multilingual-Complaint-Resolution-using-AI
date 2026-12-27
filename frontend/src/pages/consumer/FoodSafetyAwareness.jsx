import React, { useEffect, useState } from 'react';
import { BookOpen, ExternalLink, ShieldCheck } from 'lucide-react';
import { apiRequest } from '../../services/api';
import { SkeletonBlock } from '../../components/Badges';

export default function FoodSafetyAwareness() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest('/api/consumer/awareness').then(setData).finally(() => setLoading(false));
  }, []);

  if (loading) return <SkeletonBlock rows={3} />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Food Safety Awareness & Regulatory Guidance</h1>
        <p className="text-sm text-slate-500">Clearly distinguishes general educational food-handling practices from official FSSAI and WHO references.</p>
      </div>

      <div className="grid md:grid-cols-2 gap-5">
        {(data?.verified_topics || []).map((topic) => (
          <div key={topic.id} className="fg-card p-6 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <span className={`text-[11px] font-semibold px-2.5 py-0.5 rounded-full ${topic.is_regulatory ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300' : 'bg-teal-100 text-teal-800 dark:bg-teal-950 dark:text-teal-300'}`}>
                {topic.is_regulatory ? 'Official Regulatory Reference' : 'Educational Guidance'}
              </span>
              <span className="text-xs text-slate-400">{topic.category}</span>
            </div>
            <h2 className="text-lg font-bold">{topic.title}</h2>
            <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">{topic.summary}</p>
            <ul className="space-y-1 text-xs text-slate-600 dark:text-slate-400">
              {topic.tips.map((tip) => (
                <li key={tip} className="flex items-start gap-2">
                  <ShieldCheck className="w-3.5 h-3.5 text-emerald-600 shrink-0 mt-0.5" />
                  <span>{tip}</span>
                </li>
              ))}
            </ul>
            <a href={topic.source_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-600 hover:underline pt-1">
              Source: {topic.source_name} <ExternalLink className="w-3 h-3" />
            </a>
          </div>
        ))}
      </div>

      <div className="fg-card p-6 space-y-3">
        <h2 className="font-bold text-base flex items-center gap-2"><BookOpen className="w-4 h-4 text-emerald-600" /> Knowledge Base References</h2>
        <div className="space-y-3">
          {(data?.knowledge_articles || []).map((k) => (
            <div key={k.id} className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-xs space-y-1">
              <div className="flex justify-between font-semibold">
                <span>{k.title}</span>
                <span className="text-slate-400">{k.source}</span>
              </div>
              <p className="text-slate-600 dark:text-slate-400 leading-relaxed">{k.body}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
