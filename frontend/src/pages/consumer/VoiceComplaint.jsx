import React, { useEffect, useRef, useState } from 'react';
import { Mic, Square, Upload, Sparkles, CheckCircle2, AlertTriangle } from 'lucide-react';
import { apiRequest } from '../../services/api';
import { useToast } from '../../context/ToastContext';

export default function VoiceComplaint({ onNavigate }) {
  const { addToast } = useToast();
  const [recording, setRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [audioBlob, setAudioBlob] = useState(null);
  const [audioUrl, setAudioUrl] = useState('');
  const [audioName, setAudioName] = useState('');
  const [language, setLanguage] = useState('auto');
  const [transcribing, setTranscribing] = useState(false);
  const [transcription, setTranscription] = useState('');
  const [translation, setTranslation] = useState('');
  const [transMeta, setTransMeta] = useState(null);
  const [product, setProduct] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const mediaRecorderRef = useRef(null);
  const chunksRef = useRef([]);
  const timerRef = useRef(null);

  useEffect(() => () => {
    clearInterval(timerRef.current);
    if (audioUrl) URL.revokeObjectURL(audioUrl);
  }, [audioUrl]);

  const startRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mr = new MediaRecorder(stream);
      chunksRef.current = [];
      mr.ondataavailable = (e) => { if (e.data.size > 0) chunksRef.current.push(e.data); };
      mr.onstop = () => {
        const blob = new Blob(chunksRef.current, { type: mr.mimeType || 'audio/webm' });
        setAudioBlob(blob);
        setAudioName(`voice_recording_${Date.now()}.webm`);
        setAudioUrl(URL.createObjectURL(blob));
        stream.getTracks().forEach((t) => t.stop());
      };
      mr.start();
      mediaRecorderRef.current = mr;
      setSeconds(0);
      setRecording(true);
      timerRef.current = setInterval(() => setSeconds((s) => s + 1), 1000);
    } catch (err) {
      addToast(`Microphone permission error: ${err.message}`, 'error');
    }
  };

  const stopRecording = () => {
    clearInterval(timerRef.current);
    if (mediaRecorderRef.current && recording) {
      mediaRecorderRef.current.stop();
      setRecording(false);
    }
  };

  const handleFileUpload = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setAudioBlob(file);
    setAudioName(file.name);
    setAudioUrl(URL.createObjectURL(file));
    setTranscription('');
    setTranslation('');
  };

  const runTranscription = async () => {
    if (!audioBlob) return addToast('Record or upload an audio file first.', 'error');
    setTranscribing(true);
    try {
      const fd = new FormData();
      fd.append('audio', audioBlob, audioName);
      fd.append('language', language);
      const res = await apiRequest('/api/consumer/voice/transcribe', { method: 'POST', body: fd, isFormData: true });
      if (res.warning) addToast(res.warning, 'info');
      setTranscription(res.transcription || '');
      setTranslation(res.translation?.translated_text || '');
      setTransMeta(res.metadata || null);
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setTranscribing(false);
    }
  };

  const submitVoiceCase = async (e) => {
    e.preventDefault();
    if (!product.trim()) return addToast('Product name is required.', 'error');
    if (!audioBlob) return addToast('Please attach or record voice evidence.', 'error');
    setSubmitting(true);
    try {
      const fd = new FormData();
      fd.append('product', product);
      fd.append('description', transcription.trim() || 'Voice complaint submitted (review attached audio).');
      fd.append('language', language);
      fd.append('evidence', audioBlob, audioName);
      const res = await apiRequest('/api/consumer/cases', { method: 'POST', body: fd, isFormData: true });
      addToast(`Voice complaint ${res.case.tracking_id} submitted!`, 'success');
      onNavigate(8);
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Voice Complaint (Multilingual Speech)</h1>
        <p className="text-sm text-slate-500">Record via microphone or upload WAV/MP3/M4A/OGG. Powered by Faster-Whisper (no fabricated transcriptions).</p>
      </div>

      <div className="fg-card p-6 space-y-5">
        <div className="grid sm:grid-cols-2 gap-4 items-center">
          <div className="p-4 rounded-2xl border border-slate-200 dark:border-slate-800 space-y-3">
            <h2 className="font-semibold text-sm">Option A: Browser Microphone</h2>
            <div className="flex items-center gap-3">
              {!recording ? (
                <button type="button" onClick={startRecording} className="fg-btn-primary">
                  <Mic className="w-4 h-4" /> Start Recording
                </button>
              ) : (
                <button type="button" onClick={stopRecording} className="fg-btn-danger">
                  <Square className="w-4 h-4" /> Stop ({seconds}s)
                </button>
              )}
            </div>
          </div>

          <div className="p-4 rounded-2xl border border-slate-200 dark:border-slate-800 space-y-3">
            <h2 className="font-semibold text-sm">Option B: Upload Audio File</h2>
            <label className="fg-btn-secondary cursor-pointer">
              <Upload className="w-4 h-4" /> Select WAV / MP3 / M4A / OGG
              <input type="file" accept=".wav,.mp3,.m4a,.ogg,.webm,audio/*" className="hidden" onChange={handleFileUpload} />
            </label>
          </div>
        </div>

        {audioUrl && (
          <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 space-y-3">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold">{audioName}</span>
              {transMeta?.duration_seconds && <span className="text-slate-500">Duration: {transMeta.duration_seconds}s</span>}
            </div>
            <audio controls src={audioUrl} className="w-full" />
            <div className="flex flex-wrap items-center gap-3">
              <select className="fg-input max-w-xs" value={language} onChange={(e) => setLanguage(e.target.value)}>
                <option value="auto">Auto-detect language</option>
                <option value="en">English</option>
                <option value="te">Telugu (తెలుగు)</option>
                <option value="hi">Hindi (हिन्दी)</option>
              </select>
              <button type="button" onClick={runTranscription} disabled={transcribing} className="fg-btn-primary">
                <Sparkles className="w-4 h-4" /> {transcribing ? 'Transcribing audio...' : 'Transcribe with Faster-Whisper'}
              </button>
            </div>
          </div>
        )}

        <form onSubmit={submitVoiceCase} className="space-y-4 pt-2 border-t border-slate-200 dark:border-slate-800">
          <div>
            <label className="block text-xs font-medium mb-1">Product Name *</label>
            <input className="fg-input" required placeholder="e.g. Sample Fresh Bread - 400g" value={product} onChange={(e) => setProduct(e.target.value)} />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Editable Transcription Preview (Confirm before submission)</label>
            <textarea rows={4} className="fg-input" placeholder="Transcribed speech will appear here, or type additional notes..." value={transcription} onChange={(e) => setTranscription(e.target.value)} />
          </div>
          {translation && translation !== transcription && (
            <div className="p-3 rounded-xl bg-teal-50 dark:bg-teal-950/40 border border-teal-200 dark:border-teal-800 text-xs">
              <strong>English Working Translation:</strong> {translation}
            </div>
          )}
          <div className="flex items-center justify-between">
            <span className="text-xs text-slate-500 flex items-center gap-1"><AlertTriangle className="w-3.5 h-3.5 text-amber-500" /> Original audio is attached securely with SHA-256 hash.</span>
            <button type="submit" disabled={submitting} className="fg-btn-primary">
              <CheckCircle2 className="w-4 h-4" /> {submitting ? 'Submitting...' : 'Confirm & Submit Voice Complaint'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
