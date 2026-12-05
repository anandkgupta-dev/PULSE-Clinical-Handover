import React, { lazy, Suspense, useEffect, useRef, useState } from 'react';
import {
  Users,
  Activity,
  Layers,
  FileText,
  History,
  HeartPulse,
  CheckCircle2,
  ShieldAlert,
  GitCompare,
  ListTodo,
  BarChart3,
  BrainCircuit,
  Moon,
  Sun,
  Search,
  Sparkles,
  Info,
  Menu,
  FolderOpen,
  Home,
} from 'lucide-react';

import { CommandPalette } from './components/CommandPalette';
import { Logo } from './components/Logo';
import { AppErrorBoundary } from './components/AppErrorBoundary';
import { MobileNav } from './components/MobileNav';
import { PageLoader } from './components/PageLoader';
import { fetchHealth, fetchPatients } from './services/api';
import {
  TAB_TITLES,
  ensureInitialHash,
  navigateToTab,
  parseRoute,
  replaceQuery,
} from './router';

// Route-level code splitting keeps the initial clinical shell small and loads
// the heavy research/telemetry views only when they are opened.
const PatientDashboardPage = lazy(() => import('./pages/PatientDashboardPage').then((m) => ({ default: m.PatientDashboardPage })));
const VitalsPage = lazy(() => import('./pages/VitalsPage').then((m) => ({ default: m.VitalsPage })));
const ClinicalNotesPage = lazy(() => import('./pages/ClinicalNotesPage').then((m) => ({ default: m.ClinicalNotesPage })));
const HandoverSummaryPage = lazy(() => import('./pages/HandoverSummaryPage').then((m) => ({ default: m.HandoverSummaryPage })));
const WhatChangedPage = lazy(() => import('./pages/WhatChangedPage').then((m) => ({ default: m.WhatChangedPage })));
const PendingActionsPage = lazy(() => import('./pages/PendingActionsPage').then((m) => ({ default: m.PendingActionsPage })));
const HistoryPage = lazy(() => import('./pages/HistoryPage').then((m) => ({ default: m.HistoryPage })));
const PriorHistoryPage = lazy(() => import('./pages/PriorHistoryPage').then((m) => ({ default: m.PriorHistoryPage })));
const AnalyzePage = lazy(() => import('./pages/AnalyzePage').then((m) => ({ default: m.AnalyzePage })));
const DashboardPage = lazy(() => import('./pages/DashboardPage').then((m) => ({ default: m.DashboardPage })));
const SampleReportsPage = lazy(() => import('./pages/SampleReportsPage').then((m) => ({ default: m.SampleReportsPage })));
const DatasetPage = lazy(() => import('./pages/DatasetPage').then((m) => ({ default: m.DatasetPage })));
const ModelTrainingDashboardPage = lazy(() => import('./pages/ModelTrainingDashboardPage').then((m) => ({ default: m.ModelTrainingDashboardPage })));
const ResearchEvaluationPage = lazy(() => import('./pages/ResearchEvaluationPage').then((m) => ({ default: m.ResearchEvaluationPage })));
const AboutPage = lazy(() => import('./pages/AboutPage').then((m) => ({ default: m.AboutPage })));
const LandingPage = lazy(() => import('./pages/LandingPage').then((m) => ({ default: m.LandingPage })));

const WARD_NAV = [
  { id: 'dashboard', label: '1. Patients', icon: Users, sub: 'Select or add a ward patient' },
  { id: 'vitals', label: '2. Vitals & NEWS2', icon: Activity, sub: 'Bedside vitals and early warning score' },
  { id: 'notes', label: '3. Handover Notes', icon: FileText, sub: 'Enter or load shift handover notes' },
  { id: 'prior', label: '4. Prior History', icon: FolderOpen, sub: 'Upload prior history and extract entities' },
  { id: 'summary', label: '5. ISBAR Summary', icon: Layers, sub: 'Standardized ISBAR handover and export' },
  { id: 'changes', label: '6. Shift Changes', icon: GitCompare, sub: 'Compare consecutive shift notes' },
  { id: 'tasks', label: '7. Pending Tasks', icon: ListTodo, sub: 'Track and verify pending duties' },
  { id: 'history', label: '8. Audit History', icon: History, sub: 'Patient notes and system ledger' },
];

const STUDIO_NAV = [
  { id: 'analyze', label: 'NLP Analyzer', icon: Sparkles, sub: 'Paste any note for instant ISBAR & entity extraction' },
  { id: 'evaluation', label: 'Benchmarks & About', icon: BarChart3, sub: 'Model scores, dataset overview and project guide' },
];

const STUDIO_SUB_TABS = [
  { id: 'analyze', label: 'Analyze Note' },
  { id: 'reports', label: '101 Reports' },
  { id: 'overview', label: 'EDA & Pipeline' },
  { id: 'dataset', label: 'Dataset' },
  { id: 'training', label: 'Model Sandbox' },
  { id: 'evaluation', label: 'Benchmarks' },
  { id: 'about', label: 'About' },
];

const NLP_RESEARCH_TABS = STUDIO_SUB_TABS.map((item) => item.id);

const MOBILE_NAV_GROUPS = [
  { label: 'Patient Handover Flow', items: WARD_NAV },
  { label: 'NLP Analyzer & Guide', items: STUDIO_NAV },
];

function getInitials(name = '') {
  const initials = name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0])
    .join('')
    .toUpperCase();
  return initials || 'PT';
}

function SidebarGroup({ label, items, activeTab, onNavigate }) {
  return (
    <div className="sidebar-group">
      <div className="sidebar-group-label">{label}</div>
      {items.map((item) => {
        const Icon = item.icon;
        const isActive = activeTab === item.id;
        return (
          <button
            key={item.id}
            type="button"
            className={`sidebar-item ${isActive ? 'active' : ''}`}
            onClick={() => onNavigate(item.id)}
            aria-current={isActive ? 'page' : undefined}
            title={item.sub}
          >
            <span className="sidebar-item-icon">
              <Icon size={15} />
            </span>
            <span className="sidebar-item-copy">
              <strong>{item.label}</strong>
            </span>
            <span className="sidebar-item-marker" aria-hidden="true" />
          </button>
        );
      })}
    </div>
  );
}

function RouteNotFound({ onNavigate }) {
  return (
    <div className="route-not-found hospital-card">
      <div className="route-not-found-icon">
        <Info size={28} />
      </div>
      <h2>This workspace route does not exist</h2>
      <p>The address you opened is not part of the PULSE clinical workspace. The roster is the safest place to resume.</p>
      <div className="route-not-found-actions">
        <button type="button" className="btn btn-primary" onClick={() => onNavigate('dashboard')}>
          <Users size={15} /> Open patient roster
        </button>
        <button type="button" className="btn btn-outline" onClick={() => onNavigate('analyze')}>
          <Sparkles size={15} /> Open NLP studio
        </button>
      </div>
    </div>
  );
}

export function App() {
  const [route, setRoute] = useState(() => parseRoute());
  const activeTab = route.tab;
  const isNlpSuite = NLP_RESEARCH_TABS.includes(activeTab);

  const [selectedPatient, setSelectedPatient] = useState(null);
  const [allPatients, setAllPatients] = useState([]);
  const [systemHealth, setSystemHealth] = useState(null);
  const [totalPatients, setTotalPatients] = useState(null);
  const [selectedReportId, setSelectedReportId] = useState(() => parseRoute().report || '0');

  const [isCommandPaletteOpen, setIsCommandPaletteOpen] = useState(false);
  const [isMobileNavOpen, setIsMobileNavOpen] = useState(false);

  const [theme, setTheme] = useState(() => localStorage.getItem('pulse_theme') || 'dark');

  const mainRef = useRef(null);
  const bootstrappedRef = useRef(false);
  const lastTabRef = useRef(activeTab);
  const selectedReportRef = useRef(selectedReportId);

  // Keep React state in sync with browser history (back/forward/deep links).
  useEffect(() => {
    ensureInitialHash();
    function syncFromLocation() {
      setRoute(parseRoute());
    }
    window.addEventListener('hashchange', syncFromLocation);
    window.addEventListener('popstate', syncFromLocation);
    return () => {
      window.removeEventListener('hashchange', syncFromLocation);
      window.removeEventListener('popstate', syncFromLocation);
    };
  }, []);

  useEffect(() => {
    localStorage.setItem('pulse_theme', theme);
    document.documentElement.setAttribute('data-theme', theme);
  }, [theme]);

  useEffect(() => {
    function handleKeyDown(event) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        setIsCommandPaletteOpen((prev) => !prev);
      }
    }
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  // Route change: title, scroll position, and keyboard focus.
  useEffect(() => {
    if (lastTabRef.current !== activeTab) {
      lastTabRef.current = activeTab;
      window.scrollTo({ top: 0, behavior: 'auto' });
      mainRef.current?.focus({ preventScroll: true });
    }
    document.title = `${TAB_TITLES[activeTab] || 'PULSE'} · PULSE Clinical Handover`;
  }, [activeTab]);

  useEffect(() => {
    if (route.report) {
      const next = String(route.report);
      selectedReportRef.current = next;
      setSelectedReportId(next);
    }
  }, [route.report]);

  // A deep link or history entry can point at a different patient.
  useEffect(() => {
    if (!route.patient || allPatients.length === 0) return;
    const match = allPatients.find(
      (patient) => String(patient.display_id) === route.patient || String(patient.id) === route.patient
    );
    if (match && String(match.id) !== String(selectedPatient?.id)) {
      setSelectedPatient(match);
    }
  }, [route.patient, allPatients, selectedPatient]);

  useEffect(() => {
    if (bootstrappedRef.current) return;
    bootstrappedRef.current = true;

    async function initApp() {
      try {
        const [healthData, patientsData] = await Promise.all([
          fetchHealth(),
          fetchPatients(),
        ]);
        setSystemHealth(healthData);

        const list = patientsData?.patients || [];
        setAllPatients(list);
        const count = patientsData?.total_patients ?? list.length ?? healthData?.total_patients ?? 0;
        setTotalPatients(count);

        const requested = parseRoute().patient;
        const preferred = requested
          ? list.find((patient) => String(patient.display_id) === requested || String(patient.id) === requested)
          : null;
        const chosen = preferred || list[0] || null;

        if (chosen) {
          setSelectedPatient(chosen);
          replaceQuery({ patient: chosen.display_id });
        }
      } catch (err) {
        console.warn('Backend initialization check:', err);
      }
    }

    initApp();
  }, []);

  function toggleTheme() {
    setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'));
  }

  function handleSelectPatient(patient) {
    setSelectedPatient(patient);
    // A newly registered patient may not be in the bootstrap roster yet, so add
    // it here to keep the "Change Patient" switcher and command palette current.
    setAllPatients((prev) => {
      if (!patient) return prev;
      const alreadyListed = prev.some(
        (item) => String(item.id) === String(patient.id) || String(item.display_id) === String(patient.display_id)
      );
      return alreadyListed ? prev : [...prev, patient];
    });
    replaceQuery({ patient: patient?.display_id || null });
    // replaceState does not fire hashchange, so refresh the route snapshot here.
    // Otherwise the deep-link effect below reverts the selection to the previous patient.
    setRoute(parseRoute());
  }

  function handleSwitchPatient() {
    handleNavigate('dashboard');
  }

  function handleSelectReport(reportId) {
    const nextId = String(reportId);
    selectedReportRef.current = nextId;
    setSelectedReportId(nextId);
    navigateToTab('analyze', { patient: selectedPatient?.display_id, report: nextId });
  }

  function handleNavigate(tab) {
    setIsMobileNavOpen(false);
    const activeReportId = selectedReportRef.current || selectedReportId || '0';
    if (tab === 'analyze' && !selectedReportRef.current) {
      selectedReportRef.current = activeReportId;
      setSelectedReportId(activeReportId);
    }
    navigateToTab(tab, {
      patient: selectedPatient?.display_id,
      report: tab === 'analyze' ? activeReportId : undefined,
    });
  }

  function focusMain() {
    mainRef.current?.focus();
  }

  if (activeTab === 'landing') {
    return <LandingPage onNavigate={handleNavigate} />;
  }

  function renderActivePage() {
    const patientProps = {
      selectedPatient,
      onSwitchPatient: handleSwitchPatient,
      onNavigate: handleNavigate,
      allPatients,
      onSelectPatient: handleSelectPatient,
    };

    switch (activeTab) {
      case 'dashboard':
        return (
          <PatientDashboardPage
            selectedPatient={selectedPatient}
            onSelectPatient={handleSelectPatient}
            onNavigate={handleNavigate}
            onPatientCountChange={(count) => setTotalPatients(count)}
          />
        );
      case 'vitals':
        return <VitalsPage {...patientProps} />;
      case 'notes':
        return <ClinicalNotesPage {...patientProps} />;
      case 'summary':
        return <HandoverSummaryPage {...patientProps} />;
      case 'changes':
        return <WhatChangedPage {...patientProps} />;
      case 'tasks':
        return <PendingActionsPage {...patientProps} />;
      case 'prior':
        return <PriorHistoryPage {...patientProps} />;
      case 'history':
        return <HistoryPage {...patientProps} />;
      case 'analyze':
        return (
          <AnalyzePage
            selectedReportId={selectedReportId}
            onSelectReport={setSelectedReportId}
            onNavigate={handleNavigate}
          />
        );
      case 'overview':
        return <DashboardPage onNavigate={handleNavigate} onSelectReport={handleSelectReport} />;
      case 'reports':
        return <SampleReportsPage onNavigate={handleNavigate} onSelectReport={handleSelectReport} />;
      case 'dataset':
        return <DatasetPage onNavigate={handleNavigate} onSelectReport={handleSelectReport} />;
      case 'training':
        return <ModelTrainingDashboardPage onNavigate={handleNavigate} />;
      case 'evaluation':
        return <ResearchEvaluationPage onNavigate={handleNavigate} onSelectReport={handleSelectReport} />;
      case 'about':
        return <AboutPage onNavigate={handleNavigate} />;
      default:
        return <RouteNotFound onNavigate={handleNavigate} />;
    }
  }

  return (
    <div className={`app-container hospital-theme theme-${theme}`}>
      <button type="button" className="skip-link" onClick={focusMain}>
        Skip to main clinical content
      </button>

      {/* Header */}
      <header className="hospital-header">
        <div className="header-inner">
          <div className="hospital-brand" onClick={() => handleNavigate('dashboard')} style={{ cursor: 'pointer' }}>
            <Logo size={38} />
            <div className="brand-text">
              <div className="brand-title">
                PULSE
                <span className="prototype-tag">Clinical NLP</span>
              </div>
              <div className="brand-sub">Shift Handover Workspace</div>
            </div>
          </div>

          <div className="topbar-context" aria-hidden="true">
            <span>Step</span>
            <strong>{TAB_TITLES[activeTab] || 'Clinical Handover'}</strong>
          </div>

          <div className="workstation-controls">
            <button
              type="button"
              className="btn btn-outline btn-xs"
              onClick={() => handleNavigate('landing')}
              title="Back to Project Overview"
            >
              <Home size={14} />
              <span>Overview</span>
            </button>

            <button
              type="button"
              className="command-bar-trigger"
              onClick={() => setIsCommandPaletteOpen(true)}
              title="Quick Search (Ctrl+K)"
            >
              <Search size={13} />
              <span className="command-trigger-text">Quick search...</span>
              <kbd className="command-kbd">Ctrl K</kbd>
            </button>

            <button
              type="button"
              className="theme-toggle-btn"
              onClick={toggleTheme}
              title={`Switch to ${theme === 'dark' ? 'Light' : 'Dark'} Mode`}
              aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
            >
              {theme === 'dark' ? <Sun size={15} /> : <Moon size={15} />}
            </button>

            <button
              type="button"
              className="mobile-nav-toggle"
              onClick={() => setIsMobileNavOpen(true)}
              aria-label="Open navigation menu"
              aria-expanded={isMobileNavOpen}
              aria-controls="mobile-navigation"
            >
              <Menu size={18} />
            </button>
          </div>
        </div>
      </header>

      {/* Left-hand clinical section rail */}
      <aside className="workspace-sidebar" aria-label="Workspace sections">
        <div className="sidebar-suite-switcher">
          <button
            type="button"
            className={`suite-tab-btn ${!isNlpSuite ? 'active' : ''}`}
            onClick={() => handleNavigate('dashboard')}
            title="Guided 8-step patient handover workflow"
          >
            <HeartPulse size={13} />
            <span>Patient Flow</span>
          </button>
          <button
            type="button"
            className={`suite-tab-btn ${isNlpSuite ? 'active' : ''}`}
            onClick={() => handleNavigate('analyze')}
            title="Instant handover text analyzer, 101 reports, and benchmarks"
          >
            <BrainCircuit size={13} />
            <span>NLP Analyzer</span>
          </button>
        </div>

        <nav className="sidebar-nav" aria-label="Workspace navigation">
          <SidebarGroup label="Patient Handover Flow" items={WARD_NAV} activeTab={activeTab} onNavigate={handleNavigate} />
          <SidebarGroup
            label="NLP Tools & Project Info"
            items={STUDIO_NAV}
            activeTab={['reports', 'overview', 'dataset', 'training'].includes(activeTab) ? 'analyze' : (activeTab === 'about' ? 'evaluation' : activeTab)}
            onNavigate={handleNavigate}
          />
        </nav>

        {selectedPatient && (
          <button type="button" className="sidebar-patient" onClick={() => handleNavigate('summary')} title="Open ISBAR handover for the active patient">
            <span className="sidebar-patient-avatar">{getInitials(selectedPatient.name)}</span>
            <span className="sidebar-patient-copy">
              <span className="sidebar-patient-label">Active patient</span>
              <strong>{selectedPatient.name}</strong>
              <small>{selectedPatient.display_id} · {selectedPatient.bed_number || 'Unassigned bed'}</small>
            </span>
          </button>
        )}

        <div className="sidebar-footer">
          <span className="sidebar-status">
            <span className="sidebar-status-dot" />
            {systemHealth?.status?.includes('Cloud')
              ? 'Cloud Client Engine'
              : (systemHealth ? 'Backend online' : 'Connecting to backend')}
          </span>
          <span className="sidebar-scope">
            <ShieldAlert size={12} />
            Research prototype — not a diagnostic device.
          </span>
        </div>
      </aside>

      {/* Active Workstation Body */}
      <main className="main-viewport" id="main-content" ref={mainRef} tabIndex={-1}>
        {isNlpSuite && (
          <nav className="studio-subnav" aria-label="NLP Studio sections">
            {STUDIO_SUB_TABS.map((tab) => (
              <button
                key={tab.id}
                type="button"
                className={`studio-subnav-btn ${activeTab === tab.id ? 'active' : ''}`}
                onClick={() => handleNavigate(tab.id)}
              >
                {tab.label}
              </button>
            ))}
          </nav>
        )}
        <AppErrorBoundary resetKey={`${activeTab}:${route.patient || ''}`}>
          <Suspense
            fallback={<PageLoader label={`Loading ${(TAB_TITLES[activeTab] || 'clinical workspace').toLowerCase()}`} />}
          >
            {route.known ? renderActivePage() : <RouteNotFound onNavigate={handleNavigate} />}
          </Suspense>
        </AppErrorBoundary>
      </main>

      {/* Command Palette Modal */}
      <CommandPalette
        isOpen={isCommandPaletteOpen}
        onClose={() => setIsCommandPaletteOpen(false)}
        patients={allPatients}
        onSelectPatient={(patient) => {
          handleSelectPatient(patient);
          handleNavigate('dashboard');
        }}
        onNavigate={handleNavigate}
        theme={theme}
        toggleTheme={toggleTheme}
      />

      {/* Mobile Navigation Drawer */}
      <MobileNav
        open={isMobileNavOpen}
        onClose={() => setIsMobileNavOpen(false)}
        groups={MOBILE_NAV_GROUPS}
        activeTab={activeTab}
        onNavigate={handleNavigate}
        theme={theme}
        onToggleTheme={toggleTheme}
      />

      {/* Restrained Hospital Workstation Footer */}
      <footer className="hospital-footer">
        <div className="footer-inner">
          <div className="footer-info">
            <strong>PULSE Prototype</strong> • Hospital Handover Intelligence Engine
            <span className="footer-muted"> (Synthetic demonstration corpus • {totalPatients != null ? `${totalPatients} registered demo patients` : 'registered demo patients'})</span>
          </div>

          <div className="footer-status">
            <span className="status-indicator">
              <CheckCircle2 size={13} color="#059669" />
              <span>
                {systemHealth?.status?.includes('Cloud')
                  ? 'Cloud Client Engine (Vercel Ready)'
                  : (systemHealth ? 'FastAPI Backend Ready' : 'Backend Connecting')}
              </span>
            </span>
            <span className="status-separator">•</span>
            <span className="status-engine">
              {systemHealth?.model_status?.clinical_bert_loaded
                ? `Live Bio_ClinicalBERT${systemHealth?.model_status?.realtime?.average_inference_ms ? ` • ${systemHealth.model_status.realtime.average_inference_ms} ms avg` : ''}${systemHealth?.model_status?.hybrid_ner_loaded && systemHealth?.model_status?.hybrid_ner_metrics?.strict_f1 != null ? ` • CRF opt-in ${systemHealth.model_status.hybrid_ner_metrics.strict_f1}%` : ''}`
                : (systemHealth?.model_status?.hybrid_ner_loaded
                  ? `Hybrid CRF NER${systemHealth?.model_status?.hybrid_ner_metrics?.strict_f1 != null ? ` • strict F1 ${systemHealth.model_status.hybrid_ner_metrics.strict_f1}% (5-fold)` : ''}`
                  : (systemHealth?.status?.includes('Cloud')
                    ? 'Model: Bio_ClinicalBERT client fallback'
                    : 'Model: hybrid rules (neural checkpoint pending)'))}
            </span>
          </div>
        </div>
      </footer>
    </div>
  );
}

export default App;
