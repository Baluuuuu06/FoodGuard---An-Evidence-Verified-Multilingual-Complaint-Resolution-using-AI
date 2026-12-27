import React, { Suspense, lazy, useCallback, useEffect, useState } from 'react';
import {
  LayoutDashboard, FilePlus2, Mic, Upload, CalendarCheck2, FileSpreadsheet, Camera,
  ShieldAlert, MapPin, Bot, History, BookOpen, FileDown, Star, UserCog,
  UserCheck, Users, ClipboardList, Cpu, FileCheck2, AlertTriangle, CopyCheck,
  Database, Scale, AlertOctagon, BarChart3, Activity, Settings
} from 'lucide-react';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ThemeProvider } from './context/ThemeContext';
import { ToastProvider } from './context/ToastContext';
import PortalLayout from './layouts/PortalLayout';
import LandingPage from './pages/LandingPage';
import { SkeletonLoader } from './components/SkeletonLoader';

// Lazy-loaded Consumer Modules (code-splitting for fast initial load)
const ConsumerDashboard = lazy(() => import('./pages/consumer/ConsumerDashboard'));
const RegisterComplaint = lazy(() => import('./pages/consumer/RegisterComplaint'));
const VoiceComplaint = lazy(() => import('./pages/consumer/VoiceComplaint'));
const EvidenceUpload = lazy(() => import('./pages/consumer/EvidenceUpload'));
const ExpiryVerification = lazy(() => import('./pages/consumer/ExpiryVerification'));
const InvoiceAnalysis = lazy(() => import('./pages/consumer/InvoiceAnalysis'));
const FoodImageAnalysis = lazy(() => import('./pages/consumer/FoodImageAnalysis'));
const RiskAssessment = lazy(() => import('./pages/consumer/RiskAssessment'));
const TrackComplaint = lazy(() => import('./pages/consumer/TrackComplaint'));
const AiAssistant = lazy(() => import('./pages/consumer/AiAssistant'));
const ComplaintHistory = lazy(() => import('./pages/consumer/ComplaintHistory'));
const FoodSafetyAwareness = lazy(() => import('./pages/consumer/FoodSafetyAwareness'));
const ResolutionReports = lazy(() => import('./pages/consumer/ResolutionReports'));
const FeedbackPage = lazy(() => import('./pages/consumer/FeedbackPage'));
const ProfileManagement = lazy(() => import('./pages/consumer/ProfileManagement'));

// Lazy-loaded Admin Modules
const AdminDashboard = lazy(() => import('./pages/admin/AdminDashboard'));
const UserActivation = lazy(() => import('./pages/admin/UserActivation'));
const UserManagement = lazy(() => import('./pages/admin/UserManagement'));
const ComplaintManagement = lazy(() => import('./pages/admin/ComplaintManagement'));
const AiInvestigation = lazy(() => import('./pages/admin/AiInvestigation'));
const EvidenceVerification = lazy(() => import('./pages/admin/EvidenceVerification'));
const RiskMonitoring = lazy(() => import('./pages/admin/RiskMonitoring'));
const DuplicateDetection = lazy(() => import('./pages/admin/DuplicateDetection'));
const KnowledgeBase = lazy(() => import('./pages/admin/KnowledgeBase'));
const ResolutionManagement = lazy(() => import('./pages/admin/ResolutionManagement'));
const CaseEscalation = lazy(() => import('./pages/admin/CaseEscalation'));
const AnalyticsPage = lazy(() => import('./pages/admin/AnalyticsPage'));
const ReportExport = lazy(() => import('./pages/admin/ReportExport'));
const AgentMonitoring = lazy(() => import('./pages/admin/AgentMonitoring'));
const SystemManagement = lazy(() => import('./pages/admin/SystemManagement'));

const CONSUMER_NAV = [
  { key: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { key: 'register', label: 'Register Complaint', icon: FilePlus2 },
  { key: 'voice', label: 'Voice Complaint', icon: Mic },
  { key: 'upload', label: 'Evidence Upload', icon: Upload },
  { key: 'expiry', label: 'Expiry Verification', icon: CalendarCheck2 },
  { key: 'invoice', label: 'Invoice Analysis', icon: FileSpreadsheet },
  { key: 'image', label: 'Food Image Analysis', icon: Camera },
  { key: 'risk', label: 'Risk Assessment', icon: ShieldAlert },
  { key: 'track', label: 'Track Complaint', icon: MapPin },
  { key: 'assistant', label: 'AI Safety Assistant', icon: Bot },
  { key: 'history', label: 'Complaint History', icon: History },
  { key: 'awareness', label: 'Food Safety Awareness', icon: BookOpen },
  { key: 'reports', label: 'Resolution Reports', icon: FileDown },
  { key: 'feedback', label: 'Feedback', icon: Star },
  { key: 'profile', label: 'Profile Management', icon: UserCog },
];

const CONSUMER_GROUPS = [
  { id: 'overview', title: 'Overview', keys: ['dashboard'] },
  { id: 'complaints', title: 'Complaints', keys: ['register', 'voice', 'track', 'history'] },
  { id: 'evidence', title: 'Evidence & Verification', keys: ['upload', 'expiry', 'invoice', 'image', 'risk'] },
  { id: 'ai', title: 'AI & Resources', keys: ['assistant', 'awareness'] },
  { id: 'account', title: 'Account & Reports', keys: ['reports', 'feedback', 'profile'] },
];

const ADMIN_NAV = [
  { key: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { key: 'activation', label: 'User Activation', icon: UserCheck },
  { key: 'users', label: 'User Management', icon: Users },
  { key: 'complaints', label: 'Complaint Management', icon: ClipboardList },
  { key: 'investigation', label: 'AI Investigation', icon: Cpu },
  { key: 'evidence', label: 'Evidence Verification', icon: FileCheck2 },
  { key: 'risk', label: 'Risk Monitoring', icon: AlertTriangle },
  { key: 'duplicates', label: 'Duplicate Detection', icon: CopyCheck },
  { key: 'knowledge', label: 'Knowledge Base', icon: Database },
  { key: 'resolution', label: 'Resolution Management', icon: Scale },
  { key: 'escalation', label: 'Case Escalation', icon: AlertOctagon },
  { key: 'analytics', label: 'Analytics', icon: BarChart3 },
  { key: 'export', label: 'Report Export', icon: FileDown },
  { key: 'agents', label: 'Agent Monitoring', icon: Activity },
  { key: 'system', label: 'System Management', icon: Settings },
];

const ADMIN_GROUPS = [
  { id: 'overview', title: 'Overview', keys: ['dashboard'] },
  { id: 'users', title: 'User Administration', keys: ['activation', 'users'] },
  { id: 'cases', title: 'Case Management', keys: ['complaints', 'resolution', 'escalation'] },
  { id: 'ai', title: 'AI & Evidence', keys: ['investigation', 'evidence', 'risk', 'duplicates', 'agents'] },
  { id: 'resources', title: 'Resources & Insights', keys: ['knowledge', 'analytics', 'export'] },
  { id: 'system', title: 'System', keys: ['system'] },
];

function parseHashRoute(role, navItems) {
  const prefix = role === 'admin' ? '#/admin/' : '#/consumer/';
  const hash = window.location.hash || '';
  if (!hash.startsWith(prefix)) return 0;
  const key = hash.slice(prefix.length);
  const found = navItems.findIndex((i) => i.key === key);
  return found >= 0 ? found : 0;
}

function AppRouter() {
  const { user, loading } = useAuth();
  const [consumerIdx, setConsumerIdx] = useState(0);
  const [adminIdx, setAdminIdx] = useState(0);
  const [workspaceCaseId, setWorkspaceCaseId] = useState(null);
  const [showHome, setShowHome] = useState(() => window.location.hash === '#/home');

  const isAdmin = user?.role === 'admin';
  const navItems = isAdmin ? ADMIN_NAV : CONSUMER_NAV;

  // Sync URL hash on login / user switch & preserve browser Back/Forward history
  useEffect(() => {
    if (loading) return;
    if (!user) {
      setConsumerIdx(0);
      setAdminIdx(0);
      setWorkspaceCaseId(null);
      setShowHome(false);
      if (window.location.hash) {
        window.history.replaceState(null, '', window.location.pathname + window.location.search);
      }
      return;
    }
    if (window.location.hash === '#/home') {
      setShowHome(true);
      return;
    }
    const idx = parseHashRoute(user.role, isAdmin ? ADMIN_NAV : CONSUMER_NAV);
    if (isAdmin) {
      setAdminIdx(idx);
      const target = `#/admin/${ADMIN_NAV[idx].key}`;
      if (window.location.hash !== target) window.history.replaceState(null, '', target);
    } else {
      setConsumerIdx(idx);
      const target = `#/consumer/${CONSUMER_NAV[idx].key}`;
      if (window.location.hash !== target) window.history.replaceState(null, '', target);
    }
  }, [loading, user?.id, isAdmin]);

  useEffect(() => {
    if (!user) return;
    const onHashChange = () => {
      if (window.location.hash === '#/home' || window.location.hash === '#/') {
        setShowHome(true);
        return;
      }
      setShowHome(false);
      const idx = parseHashRoute(user.role, navItems);
      if (isAdmin) setAdminIdx(idx);
      else setConsumerIdx(idx);
    };
    window.addEventListener('hashchange', onHashChange);
    window.addEventListener('popstate', onHashChange);
    return () => {
      window.removeEventListener('hashchange', onHashChange);
      window.removeEventListener('popstate', onHashChange);
    };
  }, [user, isAdmin, navItems]);

  const navigateConsumer = useCallback((idx) => {
    const safeIdx = Math.max(0, Math.min(CONSUMER_NAV.length - 1, idx));
    setShowHome(false);
    setConsumerIdx(safeIdx);
    const nextHash = `#/consumer/${CONSUMER_NAV[safeIdx].key}`;
    if (window.location.hash !== nextHash) {
      window.history.pushState(null, '', nextHash);
    }
  }, []);

  const navigateAdmin = useCallback((idx) => {
    const safeIdx = Math.max(0, Math.min(ADMIN_NAV.length - 1, idx));
    setShowHome(false);
    setAdminIdx(safeIdx);
    const nextHash = `#/admin/${ADMIN_NAV[safeIdx].key}`;
    if (window.location.hash !== nextHash) {
      window.history.pushState(null, '', nextHash);
    }
  }, []);

  const goHome = useCallback(() => {
    setShowHome(true);
    if (window.location.hash !== '#/home') {
      window.history.pushState(null, '', '#/home');
    }
  }, []);

  const returnToPortal = useCallback(() => {
    if (!user) return;
    setShowHome(false);
    const target = isAdmin
      ? `#/admin/${ADMIN_NAV[adminIdx]?.key || 'dashboard'}`
      : `#/consumer/${CONSUMER_NAV[consumerIdx]?.key || 'dashboard'}`;
    if (window.location.hash !== target) {
      window.history.pushState(null, '', target);
    }
  }, [user, isAdmin, adminIdx, consumerIdx]);

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[var(--fg-bg)] text-emerald-600 dark:text-emerald-400 font-semibold text-sm">
        Loading FoodGuard AI...
      </div>
    );
  }

  if (!user || showHome) {
    return <LandingPage onReturnToPortal={user ? returnToPortal : undefined} />;
  }

  if (isAdmin) {
    const pages = [
      <AdminDashboard key="dashboard" onNavigate={navigateAdmin} />,
      <UserActivation key="activation" />,
      <UserManagement key="users" />,
      <ComplaintManagement key="complaints" onNavigate={navigateAdmin} onSelectCaseForWorkspace={setWorkspaceCaseId} />,
      <AiInvestigation key="investigation" initialCaseId={workspaceCaseId} onNavigate={navigateAdmin} />,
      <EvidenceVerification key="evidence" />,
      <RiskMonitoring key="risk" />,
      <DuplicateDetection key="duplicates" />,
      <KnowledgeBase key="knowledge" />,
      <ResolutionManagement key="resolution" />,
      <CaseEscalation key="escalation" />,
      <AnalyticsPage key="analytics" />,
      <ReportExport key="export" />,
      <AgentMonitoring key="agents" />,
      <SystemManagement key="system" />,
    ];
    return (
      <PortalLayout navItems={ADMIN_NAV} navGroups={ADMIN_GROUPS} activeIndex={adminIdx} onSelectNav={navigateAdmin} onGoHome={goHome}>
        <Suspense fallback={<SkeletonLoader variant="cards" rows={4} />}>{pages[adminIdx]}</Suspense>
      </PortalLayout>
    );
  }

  const consumerPages = [
    <ConsumerDashboard key="dashboard" onNavigate={navigateConsumer} />,
    <RegisterComplaint key="register" onNavigate={navigateConsumer} />,
    <VoiceComplaint key="voice" onNavigate={navigateConsumer} />,
    <EvidenceUpload key="upload" />,
    <ExpiryVerification key="expiry" />,
    <InvoiceAnalysis key="invoice" />,
    <FoodImageAnalysis key="image" />,
    <RiskAssessment key="risk" />,
    <TrackComplaint key="track" />,
    <AiAssistant key="assistant" />,
    <ComplaintHistory key="history" />,
    <FoodSafetyAwareness key="awareness" />,
    <ResolutionReports key="reports" />,
    <FeedbackPage key="feedback" />,
    <ProfileManagement key="profile" />,
  ];

  return (
    <PortalLayout navItems={CONSUMER_NAV} navGroups={CONSUMER_GROUPS} activeIndex={consumerIdx} onSelectNav={navigateConsumer} onGoHome={goHome}>
      <Suspense fallback={<SkeletonLoader variant="cards" rows={4} />}>{consumerPages[consumerIdx]}</Suspense>
    </PortalLayout>
  );
}

export default function App() {
  return (
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <AppRouter />
        </AuthProvider>
      </ToastProvider>
    </ThemeProvider>
  );
}
