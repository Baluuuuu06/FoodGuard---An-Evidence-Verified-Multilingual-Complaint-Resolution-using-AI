import React, { useEffect, useRef, useState } from 'react';
import { Bot, Send, Trash2, BookOpen, Cpu, Square, RotateCcw } from 'lucide-react';
import { apiRequest, getCsrfToken } from '../../services/api';
import { useToast } from '../../context/ToastContext';

function SafeMarkdown({ text }) {
  const lines = String(text || '').split('\n');
  return (
    <div className="space-y-1.5 leading-relaxed">
      {lines.map((line, i) => {
        const trimmed = line.trim();
        if (!trimmed) return <div key={i} className="h-1" />;
        if (trimmed === '---') return <hr key={i} className="border-slate-300 dark:border-slate-700 my-1" />;
        if (trimmed.startsWith('### ')) {
          return <h4 key={i} className="font-bold text-sm pt-1">{trimmed.slice(4)}</h4>;
        }
        const renderInline = (str) =>
          str.split(/(\*\*[^*]+\*\*)/g).map((part, j) =>
            part.startsWith('**') && part.endsWith('**') ? (
              <strong key={j}>{part.slice(2, -2)}</strong>
            ) : (
              <React.Fragment key={j}>{part}</React.Fragment>
            )
          );
        if (trimmed.startsWith('- ') || trimmed.startsWith('• ')) {
          return <p key={i} className="pl-3">• {renderInline(trimmed.slice(2))}</p>;
        }
        return <p key={i}>{renderInline(line)}</p>;
      })}
    </div>
  );
}

export default function AiAssistant() {
  const { addToast } = useToast();
  const [messages, setMessages] = useState([]);
  const [suggestions, setSuggestions] = useState([]);
  const [cases, setCases] = useState([]);
  const [caseId, setCaseId] = useState('');
  const [ollama, setOllama] = useState(null);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [lastQuestion, setLastQuestion] = useState('');
  const abortRef = useRef(null);

  const load = async () => {
    try {
      const [chatData, caseData] = await Promise.all([
        apiRequest('/api/assistant/messages'),
        apiRequest('/api/consumer/cases?per_page=30'),
      ]);
      setMessages(chatData.messages || []);
      setSuggestions(chatData.suggested_questions || []);
      setOllama(chatData.ollama || null);
      setCases(caseData.items || []);
    } catch {}
  };

  useEffect(() => { load(); }, []);

  const stopGeneration = () => {
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
      setSending(false);
      addToast('Response generation stopped.', 'info');
    }
  };

  const sendMessage = async (textOverride, isRetry = false) => {
    const text = (textOverride ?? input).trim();
    if (!text) return;
    setSending(true);
    setLastQuestion(text);
    if (!isRetry) {
      setInput('');
      setMessages((prev) => [...prev, { id: `u-${Date.now()}`, role: 'user', content: text, citations: [] }]);
    }

    const ansId = `a-${Date.now()}`;
    setMessages((prev) => [...prev, { id: ansId, role: 'assistant', content: '', citations: [], streaming: true }]);

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      const resp = await fetch('/api/assistant/chat/stream', {
        method: 'POST',
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRF-Token': getCsrfToken(),
        },
        body: JSON.stringify({ message: text, case_id: caseId ? Number(caseId) : null, retry: isRetry }),
        signal: controller.signal,
      });

      if (!resp.ok || !resp.body) {
        throw new Error(`Request failed (${resp.status})`);
      }

      const reader = resp.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const events = buffer.split('\n\n');
        buffer = events.pop() || '';
        for (const ev of events) {
          const line = ev.trim();
          if (!line.startsWith('data:')) continue;
          const payload = JSON.parse(line.slice(5).trim());
          if (payload.type === 'meta') {
            setMessages((prev) =>
              prev.map((m) => (m.id === ansId ? { ...m, citations: payload.citations || [], model_used: payload.model_used } : m))
            );
          } else if (payload.type === 'token') {
            setMessages((prev) =>
              prev.map((m) => (m.id === ansId ? { ...m, content: m.content + payload.token } : m))
            );
          } else if (payload.type === 'done') {
            setMessages((prev) =>
              prev.map((m) => (m.id === ansId ? { ...m, streaming: false, model_used: payload.model_used } : m))
            );
          }
        }
      }
    } catch (err) {
      if (err.name !== 'AbortError') {
        addToast(err.message, 'error');
        setMessages((prev) => prev.map((m) => (m.id === ansId && !m.content ? { ...m, content: `Error: ${err.message}`, streaming: false } : { ...m, streaming: false })));
      }
    } finally {
      abortRef.current = null;
      setSending(false);
    }
  };

  const clearChat = async () => {
    await apiRequest('/api/assistant/messages', { method: 'DELETE' });
    setMessages([]);
    addToast('Conversation cleared.', 'info');
  };

  return (
    <div className="max-w-4xl mx-auto space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">AI Food Safety Assistant</h1>
          <p className="text-sm text-slate-500">Multilingual streaming assistant grounded in FSSAI/WHO & verified KB citations. Cannot approve refunds or edit cases.</p>
        </div>
        <div className="flex items-center gap-2">
          <span className={`text-xs px-2.5 py-1 rounded-full border flex items-center gap-1 whitespace-nowrap ${ollama?.ready ? 'bg-emerald-50 border-emerald-200 text-emerald-700' : 'bg-amber-50 border-amber-200 text-amber-700'}`}>
            <Cpu className="w-3.5 h-3.5" /> {ollama?.ready ? `AI Online (${ollama.model})` : 'KB Retrieval Fallback'}
          </span>
          {lastQuestion && !sending && (
            <button onClick={() => sendMessage(lastQuestion, true)} className="fg-btn-secondary py-1.5 px-3 text-xs">
              <RotateCcw className="w-3.5 h-3.5" /> Retry
            </button>
          )}
          <button onClick={clearChat} className="fg-btn-secondary py-1.5 px-3 text-xs">
            <Trash2 className="w-3.5 h-3.5" /> Clear
          </button>
        </div>
      </div>

      <div className="fg-card p-4 space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-semibold text-slate-500">Link complaint context (optional):</span>
          <select className="fg-input max-w-xs py-1.5 text-xs" value={caseId} onChange={(e) => setCaseId(e.target.value)}>
            <option value="">General Food Safety Inquiry</option>
            {cases.map((c) => <option key={c.id} value={c.id}>{c.tracking_id} · {c.product}</option>)}
          </select>
        </div>
        <div className="flex flex-wrap gap-2">
          {suggestions.map((q) => (
            <button key={q} onClick={() => sendMessage(q)} disabled={sending} className="text-xs px-3 py-1.5 rounded-full bg-slate-100 dark:bg-slate-800 hover:bg-emerald-100 dark:hover:bg-emerald-950 transition text-left">
              {q}
            </button>
          ))}
        </div>
      </div>

      <div className="fg-card p-5 space-y-4 min-h-[360px] max-h-[52vh] overflow-y-auto">
        {messages.length === 0 ? (
          <div className="text-center py-12 text-slate-500 text-sm space-y-2">
            <Bot className="w-8 h-8 mx-auto text-emerald-600" />
            <p>Ask a food safety question in English, Telugu (తెలుగు), or Hindi (हिन्दी).</p>
          </div>
        ) : (
          messages.map((m) => (
            <div key={m.id} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm space-y-2 ${
                m.role === 'user'
                  ? 'bg-emerald-600 text-white'
                  : 'bg-slate-100 dark:bg-slate-800 text-slate-900 dark:text-slate-100'
              }`}>
                {m.role === 'user' ? (
                  <div className="whitespace-pre-wrap leading-relaxed">{m.content}</div>
                ) : (
                  <SafeMarkdown text={m.content || (m.streaming ? 'Thinking...' : '')} />
                )}
                {m.citations?.length > 0 && (
                  <div className="pt-2 border-t border-slate-200/70 dark:border-slate-700 text-[11px] space-y-1">
                    <p className="font-semibold flex items-center gap-1"><BookOpen className="w-3 h-3" /> Knowledge Base Citations ({m.model_used}):</p>
                    {m.citations.map((c, idx) => (
                      <p key={idx} className="opacity-85">• {c.title} ({c.source})</p>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ))
        )}
      </div>

      <form onSubmit={(e) => { e.preventDefault(); sendMessage(); }} className="flex gap-2">
        <input
          className="fg-input flex-1"
          placeholder="Ask about expiry rules, packaging damage, or complaint steps..."
          value={input}
          onChange={(e) => setInput(e.target.value)}
        />
        {sending ? (
          <button type="button" onClick={stopGeneration} className="fg-btn-danger">
            <Square className="w-4 h-4" /> Stop
          </button>
        ) : (
          <button type="submit" disabled={!input.trim()} className="fg-btn-primary">
            <Send className="w-4 h-4" /> Send
          </button>
        )}
      </form>
    </div>
  );
}
