import React, { useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import {
  ShieldCheck, FileSearch, Languages, Mic, AlertCircle, CheckCircle2, Lock, UserPlus,
  LogIn, ChevronDown, Moon, Sun, Globe, ArrowRight, Scale, Sparkles, Apple, ScanLine
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import { useToast } from '../context/ToastContext';
import { apiRequest } from '../services/api';
import PasswordInput from '../components/PasswordInput';
import AnimatedTabs from '../components/AnimatedTabs';

const FAQS = [
  {
    q: 'How does FoodGuard AI verify uploaded evidence?',
    a: 'Every uploaded photo, PDF invoice, or voice recording receives a SHA-256 cryptographic digest and passes binary magic-byte validation. RapidOCR, PyPDF, and Faster-Whisper extract visible text or speech without altering or fabricating missing details.',
  },
  {
    q: 'Which languages are supported for complaints?',
    a: 'Consumers can write or speak complaints in English, Telugu (తెలుగు), Hindi (हिन्दी), or Romanized code-switched text. Original text is always preserved alongside any English working translation.',
  },
  {
    q: 'Does FoodGuard AI automatically approve refunds or confirm contamination?',
    a: 'No. FoodGuard AI is an evidence-assisted triage and verification platform. Image OCR cannot detect microscopic pathogens or chemical toxins, and the platform cannot issue payments. Routine cases can close automatically after acceptance.',
  },
  {
    q: 'Does the platform still work if local Ollama AI is offline?',
    a: 'Yes. Registration, complaint filing, evidence upload, SHA-256 integrity checks, deterministic expiry/invoice/risk analysis, and human resolution workflows all operate independently of Ollama.',
  },
];

export default function LandingPage({ onReturnToPortal }) {
  const { user, login, setupAdmin, adminInitialized } = useAuth();
  const { resolvedTheme, toggleTheme, lang, setLang, t, effectiveReducedMotion } = useTheme();
  const { addToast } = useToast();

  const [authTab, setAuthTab] = useState('consumer'); // 'consumer' | 'register' | 'admin'
  const [openFaq, setOpenFaq] = useState(0);
  const [submitting, setSubmitting] = useState(false);

  const [loginForm, setLoginForm] = useState({ uid: '', password: '' });
  const [adminForm, setAdminForm] = useState({ uid: '', password: '' });
  const [setupForm, setSetupForm] = useState({
    uid: 'admin_foodguard',
    name: 'FoodGuard Administrator',
    email: 'admin@foodguard.local',
    password: '',
    confirm: '',
  });
  const [regForm, setRegForm] = useState({
    name: '',
    uid: '',
    email: '',
    phone: '',
    password: '',
    confirm: '',
  });

  const handleConsumerLogin = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await login({ ...loginForm, portal: 'user' });
      addToast('Signed in to Consumer Portal.', 'success');
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setSubmitting(false);
    }
  };

  const handleAdminLogin = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await login({ ...adminForm, portal: 'admin' });
      addToast('Signed in to Administrator Portal.', 'success');
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setSubmitting(false);
    }
  };

  const handleAdminSetup = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await setupAdmin(setupForm);
      addToast('Administrator account initialized and signed in.', 'success');
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setSubmitting(false);
    }
  };

  const handleRegister = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const res = await apiRequest('/api/auth/register', { method: 'POST', body: regForm });
      addToast(res.message, 'success');
      if (res.auto_activated) {
        setLoginForm((prev) => ({ ...prev, uid: regForm.uid }));
      }
      setRegForm({ name: '', uid: '', email: '', phone: '', password: '', confirm: '' });
      setAuthTab('consumer');
    } catch (err) {
      addToast(err.message, 'error');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-[var(--fg-bg)] text-[var(--fg-text)]">
      {/* Header */}
      <header className="sticky top-0 z-30 border-b border-[var(--fg-border)] bg-[var(--fg-surface)]/90 backdrop-blur-md">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}
              title="Return to Home"
              aria-label="Return to Home"
              className="w-9 h-9 rounded-xl bg-gradient-to-br from-emerald-500/15 to-teal-500/15 border border-emerald-500/30 text-emerald-700 dark:text-emerald-300 flex items-center justify-center shrink-0 hover:bg-emerald-500/20 hover:scale-105 active:scale-95 transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500"
            >
              <ShieldCheck className="w-6 h-6" />
            </button>
            <button type="button" className="text-left" onClick={() => window.scrollTo(0,0)}>
              <div className="font-display font-bold text-base text-[var(--fg-text)] leading-tight">{t.brand}</div>
              <div className="text-[11px] text-[var(--fg-muted)]">Evidence &amp; resolution</div>
            </button>
          </div>
          <nav className="hidden xl:flex items-center gap-6 text-sm font-medium text-[var(--fg-muted)]">
            <a href="#features" className="hover:text-[var(--fg-text)] transition-colors">Capabilities</a>
            <a href="#workflow" className="hover:text-[var(--fg-text)] transition-colors">How It Works</a>
            <a href="#awareness" className="hover:text-[var(--fg-text)] transition-colors">Food Safety</a>
            <a href="#faq" className="hover:text-[var(--fg-text)] transition-colors">FAQ</a>
            {user && onReturnToPortal ? (
              <button type="button" onClick={onReturnToPortal} className="fg-btn-primary py-1.5 px-3.5 text-xs">
                Return to {user.role === 'admin' ? 'Admin' : 'Consumer'} Portal <ArrowRight className="w-3.5 h-3.5" />
              </button>
            ) : (
              <a href="#portal-access" className="fg-btn-primary py-1.5 px-3.5 text-xs">Portal Access</a>
            )}
          </nav>
          <div className="flex items-center gap-2">
            <div className="flex items-center gap-1 px-2 py-1 rounded-lg border border-[var(--fg-border)] bg-[var(--fg-elevated)]/70 text-xs">
              <Globe className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />
              <select aria-label="Interface language" value={lang} onChange={(e) => setLang(e.target.value)} className="bg-transparent focus:outline-none cursor-pointer">
                <option value="en" className="bg-[var(--fg-surface)]">EN</option>
                <option value="te" className="bg-[var(--fg-surface)]">తెలుగు</option>
                <option value="hi" className="bg-[var(--fg-surface)]">हिन्दी</option>
              </select>
            </div>
            <button onClick={toggleTheme} aria-label="Toggle theme" className="p-2 rounded-lg border border-[var(--fg-border)] hover:bg-[var(--fg-elevated)] transition-colors">
              {resolvedTheme === 'dark' ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-slate-600" />}
            </button>
          </div>
        </div>
      </header>

      {/* Hero + Auth Split */}
      <section className="premium-hero relative overflow-hidden border-b border-[var(--fg-border)] bg-[var(--fg-surface)]/50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-12 lg:py-16 grid lg:grid-cols-12 gap-10 items-start">
          <div className="lg:col-span-7 space-y-6">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-500/10 border border-emerald-500/20 text-emerald-700 dark:text-emerald-300 text-xs font-semibold">
              <Sparkles className="w-3.5 h-3.5" />
              11-stage AI investigation
            </div>
            <h1 className="text-3xl sm:text-5xl font-extrabold tracking-tight leading-tight">
              <span lang={lang}>{lang === 'en' ? <>Food safety complaints<br/> backed by <em>verifiable evidence.</em></> : t.heroTitle}</span>
            </h1>
            <p className="text-base sm:text-lg text-[var(--fg-muted)] max-w-2xl leading-relaxed">
              {t.heroDesc}
            </p>
            <div className="flex gap-3 flex-wrap">
              {user ? <button className="fg-btn-primary" onClick={onReturnToPortal}>Open dashboard</button> :
              <a href="#portal-access" className="fg-btn-primary" onClick={() => setAuthTab('consumer')}>Report a concern <ArrowRight size={16}/></a>}
              <a className="fg-btn-secondary" href="#workflow">How it works</a>
            </div>
            <div className="scan-strip" aria-hidden="true"><Apple/><i/><ScanLine/><i/><ShieldCheck/></div>
            <div className="grid sm:grid-cols-3 gap-4 pt-2">
              {[
                { icon: Languages, title: 'Multilingual AI', desc: 'English, Telugu & Hindi text + Faster-Whisper voice' },
                { icon: FileSearch, title: 'Evidence Grounded', desc: 'RapidOCR, PyPDF invoice check & SHA-256 integrity' },
                { icon: Scale, title: 'Expert review', desc: 'High-risk and disputed cases go to a reviewer.' },
              ].map((item) => (
                <div key={item.title} className="fg-card-interactive p-4">
                  <item.icon className="w-5 h-5 text-emerald-600 dark:text-emerald-400 mb-2" />
                  <h3 className="font-semibold text-sm">{item.title}</h3>
                  <p className="text-xs text-[var(--fg-muted)] mt-1">{item.desc}</p>
                </div>
              ))}
            </div>
          </div>

          {/* Auth Card */}
          <div id="portal-access" className="lg:col-span-5 fg-card p-6 shadow-lg">
            {user && onReturnToPortal && (
              <div className="mb-4 p-3.5 rounded-xl bg-emerald-500/10 border border-emerald-500/25 flex items-center justify-between gap-3">
                <div className="text-xs">
                  <p className="font-bold text-emerald-800 dark:text-emerald-300">Signed in as {user.name || user.id}</p>
                  <p className="text-[var(--fg-muted)]">Your {user.role === 'admin' ? 'Administrator' : 'Consumer'} session is active.</p>
                </div>
                <button type="button" onClick={onReturnToPortal} className="fg-btn-primary py-1.5 px-3 text-xs shrink-0">
                  Return to Dashboard <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            )}
            {!user && <>
            <AnimatedTabs
              layoutGroupId="landing-auth-tabs"
              value={authTab}
              onChange={setAuthTab}
              className="w-full grid grid-cols-3 mb-5"
              items={[
                { value: 'consumer', label: 'Consumer Login' },
                { value: 'register', label: 'Register' },
                { value: 'admin', label: 'Admin Portal' },
              ]}
            />

            {authTab === 'consumer' && (
              <form onSubmit={handleConsumerLogin} className="space-y-4">
                <div>
                  <h2 className="text-lg font-bold flex items-center gap-2">
                    <LogIn className="w-5 h-5 text-emerald-600" /> Consumer Sign In
                  </h2>
                  <p className="text-xs text-slate-500 mt-0.5">Sign in to report a concern or track a complaint.</p>
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">User ID or Email</label>
                  <input
                    className="fg-input"
                    required
                    placeholder="Enter your user ID or email"
                    value={loginForm.uid}
                    onChange={(e) => setLoginForm({ ...loginForm, uid: e.target.value })}
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Password</label>
                  <PasswordInput
                    required
                    placeholder="Enter your password"
                    value={loginForm.password}
                    onChange={(e) => setLoginForm({ ...loginForm, password: e.target.value })}
                  />
                </div>
                <button type="submit" disabled={submitting} className="fg-btn-primary w-full">
                  {submitting ? 'Signing in...' : 'Sign in to Consumer Portal'} <ArrowRight className="w-4 h-4" />
                </button>
              </form>
            )}

            {authTab === 'register' && (
              <form onSubmit={handleRegister} className="space-y-3">
                <div>
                  <h2 className="text-lg font-bold flex items-center gap-2">
                    <UserPlus className="w-5 h-5 text-emerald-600" /> Consumer Registration
                  </h2>
                  <p className="text-xs text-slate-500 mt-0.5">Any valid email provider is accepted. Activation depends on the current review policy.</p>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-medium mb-1">Full Name</label>
                    <input className="fg-input" required placeholder="Full name" value={regForm.name} onChange={(e) => setRegForm({ ...regForm, name: e.target.value })} />
                  </div>
                  <div>
                    <label className="block text-xs font-medium mb-1">User ID</label>
                    <input className="fg-input" required pattern="[A-Za-z0-9_.\-]{3,40}" placeholder="e.g. ananya_k" value={regForm.uid} onChange={(e) => setRegForm({ ...regForm, uid: e.target.value })} />
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-medium mb-1">Email Address</label>
                    <input type="email" className="fg-input" required placeholder="you@domain.com" value={regForm.email} onChange={(e) => setRegForm({ ...regForm, email: e.target.value })} />
                  </div>
                  <div>
                    <label className="block text-xs font-medium mb-1">Mobile Number</label>
                    <input className="fg-input" required pattern="[0-9]{10,15}" placeholder="10-digit mobile" value={regForm.phone} onChange={(e) => setRegForm({ ...regForm, phone: e.target.value })} />
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-medium mb-1">Password (min 8)</label>
                    <PasswordInput required minLength={8} placeholder="••••••••" value={regForm.password} onChange={(e) => setRegForm({ ...regForm, password: e.target.value })} />
                  </div>
                  <div>
                    <label className="block text-xs font-medium mb-1">Confirm Password</label>
                    <PasswordInput required minLength={8} placeholder="••••••••" value={regForm.confirm} onChange={(e) => setRegForm({ ...regForm, confirm: e.target.value })} />
                  </div>
                </div>
                <button type="submit" disabled={submitting} className="fg-btn-primary w-full">
                  {submitting ? 'Submitting...' : 'Request Account Activation'}
                </button>
              </form>
            )}

            {authTab === 'admin' && (
              adminInitialized ? (
                <form onSubmit={handleAdminLogin} className="space-y-4">
                  <div>
                    <h2 className="text-lg font-bold flex items-center gap-2">
                      <Lock className="w-5 h-5 text-emerald-600" /> Administrator Sign In
                    </h2>
                    <p className="text-xs text-slate-500 mt-0.5">Role-verified access for human reviewers and system administrators.</p>
                  </div>
                  <div>
                    <label className="block text-xs font-medium mb-1">Administrator ID</label>
                    <input className="fg-input" required placeholder="Admin ID" value={adminForm.uid} onChange={(e) => setAdminForm({ ...adminForm, uid: e.target.value })} />
                  </div>
                  <div>
                    <label className="block text-xs font-medium mb-1">Administrator Password</label>
                    <PasswordInput required placeholder="Password" value={adminForm.password} onChange={(e) => setAdminForm({ ...adminForm, password: e.target.value })} />
                  </div>
                  <button type="submit" disabled={submitting} className="fg-btn-primary w-full">
                    {submitting ? 'Authenticating...' : 'Sign in as Administrator'}
                  </button>
                </form>
              ) : (
                <form onSubmit={handleAdminSetup} className="space-y-3">
                  <div className="p-3 rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 text-xs text-amber-800 dark:text-amber-200">
                    No administrator account exists yet. Complete one-time secure initialization below.
                  </div>
                  <input className="fg-input" required placeholder="Admin ID" value={setupForm.uid} onChange={(e) => setSetupForm({ ...setupForm, uid: e.target.value })} />
                  <input className="fg-input" required placeholder="Full Name" value={setupForm.name} onChange={(e) => setSetupForm({ ...setupForm, name: e.target.value })} />
                  <input type="email" className="fg-input" required placeholder="Admin Email" value={setupForm.email} onChange={(e) => setSetupForm({ ...setupForm, email: e.target.value })} />
                  <PasswordInput required minLength={10} placeholder="Strong Password (min 10 chars)" value={setupForm.password} onChange={(e) => setSetupForm({ ...setupForm, password: e.target.value })} />
                  <PasswordInput required minLength={10} placeholder="Confirm Password" value={setupForm.confirm} onChange={(e) => setSetupForm({ ...setupForm, confirm: e.target.value })} />
                  <button type="submit" disabled={submitting} className="fg-btn-primary w-full">
                    Initialize Administrator Account
                  </button>
                </form>
              )
            )}
            </>}
          </div>
        </div>
      </section>

      {/* Capabilities */}
      <section id="features" className="max-w-7xl mx-auto px-4 sm:px-6 py-14 space-y-8">
        <div className="max-w-2xl">
          <h2 className="text-2xl font-bold">Core Capabilities</h2>
          <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
            Built for transparent, non-fabricated, evidence-first food complaint investigation on consumer hardware.
          </p>
        </div>
        <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-5">
          {[
            { icon: Mic, title: 'Voice & Multilingual Intake', body: 'Record microphone audio or upload voice files; transcribe with Faster-Whisper and preserve Telugu, Hindi, and English originals.' },
            { icon: FileSearch, title: 'OCR & Invoice Verification', body: 'Extract label dates, batch numbers, and PDF invoice totals, flagging mismatches against the complaint automatically.' },
            { icon: ShieldCheck, title: 'Cryptographic & Perceptual Checks', body: 'SHA-256 byte integrity verification plus perceptual image hashing and text similarity signals for duplicate triage.' },
            { icon: AlertCircle, title: '11-Stage Agent Workflow', body: 'Asynchronous background agents run intake, extraction, expiry, consistency, risk scoring, RAG, and Critic checks before proposing a resolution or requesting review.' },
          ].map((f) => (
            <div key={f.title} className="fg-card p-5 space-y-2">
              <div className="w-10 h-10 rounded-xl bg-emerald-100 dark:bg-emerald-950 text-emerald-700 dark:text-emerald-300 flex items-center justify-center">
                <f.icon className="w-5 h-5" />
              </div>
              <h3 className="font-bold text-base">{f.title}</h3>
              <p className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed">{f.body}</p>
            </div>
          ))}
        </div>
      </section>

      {/* How It Works */}
      <section id="workflow" className="border-y border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-14 space-y-8">
          <h2 className="text-2xl font-bold">How FoodGuard Works</h2>
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-5">
            {[
              { step: '01', title: 'Submit & Attach Evidence', desc: 'Register a complaint via text or voice in EN/TE/HI with label images and purchase PDFs.' },
              { step: '02', title: 'Extract & Parse', desc: 'Background workers compute SHA-256 hashes, run RapidOCR/PyPDF/Whisper, and parse dates.' },
              { step: '03', title: 'Autonomous 11-Stage AI', desc: '11 agents verify dates, duplicates, risk, KB guidance, and policy escalation rules automatically.' },
              { step: '04', title: 'Resolution & Human Safety Net', desc: 'Routine cases propose resolution automatically; high-risk or disputed cases escalate to admins.' },
            ].map((s) => (
              <div key={s.step} className="p-5 rounded-2xl border border-slate-200 dark:border-slate-800 bg-slate-50/80 dark:bg-slate-950/60">
                <span className="text-xs font-mono font-bold text-emerald-600">STEP {s.step}</span>
                <h3 className="font-bold mt-1">{s.title}</h3>
                <p className="text-xs text-slate-600 dark:text-slate-400 mt-1.5 leading-relaxed">{s.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Awareness Preview */}
      <section id="awareness" className="max-w-7xl mx-auto px-4 sm:px-6 py-14 space-y-6">
        <h2 className="text-2xl font-bold">Food Safety Awareness Highlights</h2>
        <div className="grid md:grid-cols-3 gap-5">
          {[
            { title: 'Best Before vs Expiry Date', badge: 'FSSAI Reference', text: 'Do not consume food past Use-By/Expiry dates. Even un-expired items can be unsafe if seals are broken or cold-chain storage failed.' },
            { title: 'Preserve Packaging & Receipt', badge: 'Consumer Procedure', text: 'Keep original batch codes, date stamps, and purchase invoices intact before filing a complaint or requesting inspection.' },
            { title: 'Visual Limits & Medical Care', badge: 'WHO / Safety Note', text: 'Photos and OCR cannot detect bacteria or chemical toxins. Seek prompt medical attention if severe symptoms occur.' },
          ].map((a) => (
            <div key={a.title} className="fg-card p-5 space-y-2">
              <span className="inline-block text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-teal-100 text-teal-800 dark:bg-teal-950 dark:text-teal-300">
                {a.badge}
              </span>
              <h3 className="font-bold">{a.title}</h3>
              <p className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed">{a.text}</p>
            </div>
          ))}
        </div>
      </section>

      {/* FAQ */}
      <section id="faq" className="border-t border-[var(--fg-border)] bg-[var(--fg-surface)]/40">
        <div className="max-w-4xl mx-auto px-4 sm:px-6 py-14 space-y-4">
          <h2 className="text-2xl font-bold">Frequently Asked Questions</h2>
          {FAQS.map((item, idx) => (
            <div key={item.q} className="fg-card overflow-hidden">
              <button
                type="button"
                aria-expanded={openFaq === idx} onClick={() => setOpenFaq(openFaq === idx ? -1 : idx)}
                className="w-full px-5 py-4 flex items-center justify-between text-left font-semibold text-sm hover:bg-[var(--fg-elevated)]/40 transition-colors"
              >
                <span>{item.q}</span>
                <ChevronDown className={`w-4 h-4 transition-transform duration-150 ${openFaq === idx ? 'rotate-180' : ''}`} />
              </button>
              <AnimatePresence initial={false}>
                {openFaq === idx && (
                  <motion.div
                    initial={effectiveReducedMotion ? false : { height: 0, opacity: 0 }}
                    animate={{ height: 'auto', opacity: 1 }}
                    exit={effectiveReducedMotion ? undefined : { height: 0, opacity: 0 }}
                    transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
                    className="overflow-hidden"
                  >
                    <div className="px-5 pb-4 text-xs text-[var(--fg-muted)] leading-relaxed border-t border-[var(--fg-border)] pt-3">
                      {item.a}
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>
          ))}
        </div>
      </section>

      <footer className="mt-auto border-t border-[var(--fg-border)] py-8 px-4 sm:px-6 text-center text-xs text-[var(--fg-muted)]">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-2">
          <span>FoodGuard AI · AI-Powered Food Safety Platform</span>
          <span className="flex items-center gap-1"><CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" /> 11-stage AI investigation</span>
        </div>
      </footer>
    </div>
  );
}
