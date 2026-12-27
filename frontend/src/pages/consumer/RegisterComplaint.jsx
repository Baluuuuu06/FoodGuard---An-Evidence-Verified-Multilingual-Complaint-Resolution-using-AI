import React, { useState } from 'react';
import { ArrowLeft, ArrowRight, CheckCircle2, FileUp, Languages, Trash2 } from 'lucide-react';
import { apiRequest } from '../../services/api';
import { useToast } from '../../context/ToastContext';

const CATEGORIES = ['Bakery & Bread', 'Dairy & Milk', 'Beverages & Juice', 'Packaged Snacks & Biscuits', 'Prepared Meal', 'Grains & Spices', 'Other'];

function suggestCategory(product = '', brand = '') {
  const txt = `${product} ${brand}`.toLowerCase();
  if (/(milk|dairy|curd|yogurt|yoghurt|paneer|ghee|butter|cheese|cream|పాలు|పాల|డైరీ|दूध|दही|पनीर)/.test(txt)) return 'Dairy & Milk';
  if (/(juice|beverage|drink|soda|cola|water|tea|coffee|జ్యూస్|जूस)/.test(txt)) return 'Beverages & Juice';
  if (/(biscuit|cookie|chips|snack|namkeen|wafer|chocolate|బిస్కెట్|बिस्कुट)/.test(txt)) return 'Packaged Snacks & Biscuits';
  if (/(bread|bun|cake|pastry|rusk|bakery|loaf|toast|బ్రెడ్|ब्रेड)/.test(txt)) return 'Bakery & Bread';
  if (/(meal|biryani|curry|rice|noodle|pasta|pizza|burger|sandwich|భోజనం|भोजन)/.test(txt)) return 'Prepared Meal';
  if (/(flour|atta|dal|lentil|spice|masala|wheat|sugar|salt|oil|పిండి|आटा)/.test(txt)) return 'Grains & Spices';
  return '';
}

function detectClientLang(text) {
  if (/[\u0C00-\u0C7F]/.test(text)) return 'Telugu (తెలుగు)';
  if (/[\u0900-\u097F]/.test(text)) return 'Hindi (हिन्दी)';
  return 'English / Latin';
}

export default function RegisterComplaint({ onNavigate }) {
  const { addToast } = useToast();
  const [step, setStep] = useState(1);
  const [submitting, setSubmitting] = useState(false);
  const [createdCase, setCreatedCase] = useState(null);
  const [files, setFiles] = useState([]);
  const [categoryTouched, setCategoryTouched] = useState(false);
  const [form, setForm] = useState({
    product: '',
    brand: '',
    category: '',
    batch_number: '',
    purchase_date: '',
    mfg_date: '',
    expiry_date: '',
    seller_name: '',
    purchase_location: '',
    language: 'auto',
    description: '',
    symptoms: '',
  });

  const handleFileChange = (e) => {
    const incoming = Array.from(e.target.files || []);
    setFiles((prev) => [...prev, ...incoming]);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    const dropped = Array.from(e.dataTransfer.files || []);
    setFiles((prev) => [...prev, ...dropped]);
  };

  const removeFile = (idx) => setFiles((prev) => prev.filter((_, i) => i !== idx));

  const submitComplaint = async () => {
    setSubmitting(true);
    try {
      const fd = new FormData();
      Object.entries(form).forEach(([k, v]) => fd.append(k, v));
      fd.append('idempotency_key', `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`);
      files.forEach((f) => fd.append('evidence', f));

      const res = await apiRequest('/api/consumer/cases', { method: 'POST', body: fd, isFormData: true });
      setCreatedCase(res.case);
      addToast(`Complaint ${res.case.tracking_id} submitted successfully!`, 'success');
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setSubmitting(false);
    }
  };

  if (createdCase) {
    return (
      <div className="fg-card p-8 max-w-2xl mx-auto text-center space-y-4">
        <div className="w-14 h-14 rounded-2xl bg-emerald-100 dark:bg-emerald-950 text-emerald-600 flex items-center justify-center mx-auto">
          <CheckCircle2 className="w-8 h-8" />
        </div>
        <h2 className="text-2xl font-bold">Complaint Registered &amp; Investigation Started</h2>
        <p className="text-sm text-[var(--fg-muted)]">
          Your unique tracking ID is <span className="font-mono font-bold text-emerald-600">{createdCase.tracking_id}</span>.
          Automated verification and 11-stage investigation have started automatically — click Track Complaint to watch live progress.
          {createdCase.translation_status === 'pending_ai_unavailable' && ' Original text was preserved safely while local AI translation is offline.'}
        </p>
        <div className="flex justify-center gap-3 pt-2">
          <button onClick={() => onNavigate(8)} className="fg-btn-primary">Track Complaint</button>
          <button onClick={() => { setCreatedCase(null); setStep(1); setFiles([]); setForm({ ...form, product: '', description: '', symptoms: '' }); }} className="fg-btn-secondary">
            Submit Another
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Register Food Safety Complaint</h1>
        <p className="text-sm text-slate-500">Multi-step intake supporting English, Telugu, and Hindi. Works even when Ollama AI is offline.</p>
      </div>

      {/* Stepper */}
      <div className="grid grid-cols-4 gap-2">
        {['1. Product', '2. Complaint', '3. Evidence', '4. Review'].map((lbl, idx) => (
          <button
            key={lbl}
            type="button"
            onClick={() => idx + 1 < step && setStep(idx + 1)}
            className={`p-2.5 rounded-xl text-xs font-semibold border transition ${
              step === idx + 1
                ? 'bg-emerald-600 text-white border-emerald-600'
                : step > idx + 1
                ? 'bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300'
                : 'bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-800 text-slate-400'
            }`}
          >
            {lbl}
          </button>
        ))}
      </div>

      <div className="fg-card p-6 space-y-4">
        {step === 1 && (
          <>
            <h2 className="font-bold text-base">Product & Purchase Metadata</h2>
            <div className="grid sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-medium mb-1">Product Name *</label>
                <input
                  className="fg-input"
                  required
                  placeholder="e.g. Full Cream Milk - 500ml"
                  value={form.product}
                  onChange={(e) => {
                    const product = e.target.value;
                    const suggested = !categoryTouched ? suggestCategory(product, form.brand) : form.category;
                    setForm({ ...form, product, category: suggested || form.category });
                  }}
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Brand Name</label>
                <input
                  className="fg-input"
                  placeholder="e.g. DemoFresh Dairy"
                  value={form.brand}
                  onChange={(e) => {
                    const brand = e.target.value;
                    const suggested = !categoryTouched ? suggestCategory(form.product, brand) : form.category;
                    setForm({ ...form, brand, category: suggested || form.category });
                  }}
                />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Food Category</label>
                <select
                  className="fg-input"
                  value={form.category}
                  onChange={(e) => {
                    setCategoryTouched(Boolean(e.target.value));
                    setForm({ ...form, category: e.target.value });
                  }}
                >
                  <option value="">Auto-detect from product</option>
                  {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Batch / Lot Number</label>
                <input className="fg-input" placeholder="e.g. BREAD001" value={form.batch_number} onChange={(e) => setForm({ ...form, batch_number: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Purchase Date</label>
                <input type="date" className="fg-input" value={form.purchase_date} onChange={(e) => setForm({ ...form, purchase_date: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Manufacturing Date</label>
                <input type="date" className="fg-input" value={form.mfg_date} onChange={(e) => setForm({ ...form, mfg_date: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Printed Expiry / Best Before</label>
                <input type="date" className="fg-input" value={form.expiry_date} onChange={(e) => setForm({ ...form, expiry_date: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Seller / Store Name</label>
                <input className="fg-input" placeholder="Shop or merchant name" value={form.seller_name} onChange={(e) => setForm({ ...form, seller_name: e.target.value })} />
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Purchase Location / City</label>
              <input className="fg-input" placeholder="City, area, or online marketplace" value={form.purchase_location} onChange={(e) => setForm({ ...form, purchase_location: e.target.value })} />
            </div>
            <div className="flex justify-end pt-2">
              <button type="button" onClick={() => form.product.trim() ? setStep(2) : addToast('Product name is required', 'error')} className="fg-btn-primary">
                Next: Complaint Details <ArrowRight className="w-4 h-4" />
              </button>
            </div>
          </>
        )}

        {step === 2 && (
          <>
            <div className="flex items-center justify-between gap-2">
              <h2 className="font-bold text-base">Complaint Description & Symptoms</h2>
              <span className="inline-flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-full bg-teal-50 dark:bg-teal-950 text-teal-700 dark:text-teal-300">
                <Languages className="w-3.5 h-3.5" /> Detected: {detectClientLang(form.description)}
              </span>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Complaint Language</label>
              <select className="fg-input" value={form.language} onChange={(e) => setForm({ ...form, language: e.target.value })}>
                <option value="auto">Auto-detect (English / Telugu / Hindi / Code-Switched)</option>
                <option value="en">English</option>
                <option value="te">Telugu (తెలుగు)</option>
                <option value="hi">Hindi (हिन्दी)</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Describe the Issue (in English, Telugu, or Hindi) *</label>
              <textarea
                rows={4}
                className="fg-input"
                placeholder="Describe spoilage, expired sale, packaging damage, foul odor, or foreign material..."
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Reported Health Symptoms (if any)</label>
              <input className="fg-input" placeholder="e.g. nausea, stomach pain, vomiting, or None" value={form.symptoms} onChange={(e) => setForm({ ...form, symptoms: e.target.value })} />
            </div>
            <div className="flex justify-between pt-2">
              <button type="button" onClick={() => setStep(1)} className="fg-btn-secondary"><ArrowLeft className="w-4 h-4" /> Back</button>
              <button type="button" onClick={() => form.description.trim() ? setStep(3) : addToast('Complaint description is required', 'error')} className="fg-btn-primary">
                Next: Attach Evidence <ArrowRight className="w-4 h-4" />
              </button>
            </div>
          </>
        )}

        {step === 3 && (
          <>
            <h2 className="font-bold text-base">Attach Supporting Evidence (Optional)</h2>
            <div
              onDragOver={(e) => e.preventDefault()}
              onDrop={handleDrop}
              className="border-2 border-dashed border-emerald-400/60 dark:border-emerald-700 rounded-2xl p-8 text-center bg-emerald-50/40 dark:bg-emerald-950/20"
            >
              <FileUp className="w-8 h-8 text-emerald-600 mx-auto mb-2" />
              <p className="text-sm font-medium">Drag & drop label photos, PDF invoices, or audio files here</p>
              <p className="text-xs text-slate-500 mt-1">Allowed: JPG, PNG, WebP, PDF, WAV, MP3, M4A, OGG (max 25 MB)</p>
              <label className="fg-btn-secondary mt-4 cursor-pointer">
                Browse Files
                <input type="file" multiple className="hidden" onChange={handleFileChange} accept=".jpg,.jpeg,.png,.webp,.pdf,.wav,.mp3,.m4a,.ogg" />
              </label>
            </div>
            {files.length > 0 && (
              <div className="space-y-2">
                {files.map((f, idx) => (
                  <div key={idx} className="flex items-center justify-between p-2.5 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 text-xs">
                    <span className="font-medium truncate">{f.name} ({(f.size / 1024).toFixed(1)} KB)</span>
                    <button type="button" onClick={() => removeFile(idx)} className="text-rose-600 hover:underline flex items-center gap-1">
                      <Trash2 className="w-3.5 h-3.5" /> Remove
                    </button>
                  </div>
                ))}
              </div>
            )}
            <div className="flex justify-between pt-2">
              <button type="button" onClick={() => setStep(2)} className="fg-btn-secondary"><ArrowLeft className="w-4 h-4" /> Back</button>
              <button type="button" onClick={() => setStep(4)} className="fg-btn-primary">Preview Complaint <ArrowRight className="w-4 h-4" /></button>
            </div>
          </>
        )}

        {step === 4 && (
          <>
            <h2 className="font-bold text-base">Review & Confirm Submission</h2>
            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 space-y-2 text-xs">
              <p><strong>Product:</strong> {form.product} {form.brand && `(${form.brand})`} · {form.category}</p>
              <p><strong>Batch / Seller:</strong> {form.batch_number || 'N/A'} · {form.seller_name || 'N/A'}</p>
              <p><strong>Dates (Purchase / Expiry):</strong> {form.purchase_date || 'N/A'} / {form.expiry_date || 'N/A'}</p>
              <p><strong>Description:</strong> {form.description}</p>
              <p><strong>Symptoms:</strong> {form.symptoms || 'None reported'}</p>
              <p><strong>Attachments:</strong> {files.length} file(s)</p>
            </div>
            <div className="flex justify-between pt-2">
              <button type="button" onClick={() => setStep(3)} className="fg-btn-secondary"><ArrowLeft className="w-4 h-4" /> Back</button>
              <button type="button" disabled={submitting} onClick={submitComplaint} className="fg-btn-primary">
                {submitting ? 'Submitting...' : 'Submit Complaint'}
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
