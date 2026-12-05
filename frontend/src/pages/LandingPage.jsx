import React from 'react';
import {
  Activity,
  Sparkles,
  FileSpreadsheet,
  BarChart3,
  ArrowRight,
  ShieldCheck,
  Layers,
  UserPlus,
  FileText,
  CheckCircle2,
} from 'lucide-react';

const ACCENT = '#38bdf8';
const MUTED = '#94a3b8';
const BORDER = 'rgba(148, 163, 184, 0.16)';

const HIGHLIGHTS = [
  { value: '101', label: 'Nursing handover notes' },
  { value: '9', label: 'Standard categories + ISBAR' },
  { value: 'NEWS2', label: 'Live early warning score' },
  { value: 'FHIR R4', label: 'JSON, CSV & Print export' },
];

const WORKFLOW_STEPS = [
  {
    step: 'Step 1',
    icon: UserPlus,
    title: 'Pick Patient & Vitals',
    copy: 'Select or register a ward patient and review bedside vitals with automatic NEWS2 risk scoring.',
    target: 'dashboard',
    cta: 'Open Roster',
  },
  {
    step: 'Step 2',
    icon: FileText,
    title: 'Enter Handover or History',
    copy: 'Paste or load a free-text nursing note (or prior history). PULSE cleans formatting while preserving dosages and negations.',
    target: 'notes',
    cta: 'Open Notes',
  },
  {
    step: 'Step 3',
    icon: Layers,
    title: 'Review ISBAR, Changes & Tasks',
    copy: 'Get structured ISBAR sections, compare shift-to-shift changes, track pending tasks, and export to FHIR or print.',
    target: 'summary',
    cta: 'View ISBAR',
  },
];

const QUICK_MODULES = [
  {
    id: 'dashboard',
    icon: Activity,
    title: 'Patient Ward Workflow',
    copy: 'Complete end-to-end demo: Patients → Vitals → Notes → Prior History → ISBAR → Shift Changes → Tasks & Audit.',
    action: 'Start Ward Demo',
  },
  {
    id: 'analyze',
    icon: Sparkles,
    title: 'Instant NLP Analyzer',
    copy: 'Paste any unstructured clinical note and immediately see highlighted entities, ISBAR, 9 categories, and sentence evidence.',
    action: 'Analyze a Note',
  },
  {
    id: 'reports',
    icon: FileSpreadsheet,
    title: '101 Sample Reports',
    copy: 'Browse the 101 synthetic nursing handover documents, inspect preprocessing, and load any report into the analyzer.',
    action: 'Browse Reports',
  },
  {
    id: 'evaluation',
    icon: BarChart3,
    title: 'Benchmarks & About',
    copy: 'View 5-fold cross-validation scores (60.51% Strict / 74.46% Lenient F1), model details, and clinical scope.',
    action: 'View Benchmarks',
  },
];

export function LandingPage({ onNavigate }) {
  const go = (tab) => () => onNavigate(tab);

  const primaryButton = {
    display: 'inline-flex',
    alignItems: 'center',
    gap: '0.5rem',
    background: 'linear-gradient(135deg, #38bdf8, #06b6d4)',
    color: '#04121f',
    border: '1px solid transparent',
    borderRadius: '10px',
    padding: '0.78rem 1.4rem',
    fontSize: '0.94rem',
    fontWeight: 700,
    cursor: 'pointer',
  };

  const ghostButton = {
    display: 'inline-flex',
    alignItems: 'center',
    gap: '0.5rem',
    background: 'rgba(15, 23, 42, 0.7)',
    color: '#e2e8f0',
    border: '1px solid rgba(148, 163, 184, 0.35)',
    borderRadius: '10px',
    padding: '0.78rem 1.4rem',
    fontSize: '0.94rem',
    fontWeight: 600,
    cursor: 'pointer',
  };

  const card = {
    background: 'rgba(17, 24, 39, 0.68)',
    border: `1px solid ${BORDER}`,
    borderRadius: '14px',
    padding: '1.35rem',
  };

  return (
    <div style={{ minHeight: '100vh', background: '#0a0f1d', color: '#e2e8f0', fontFamily: "'Inter', system-ui, -apple-system, sans-serif" }}>
      <header
        style={{
          position: 'sticky',
          top: 0,
          zIndex: 20,
          borderBottom: `1px solid ${BORDER}`,
          background: 'rgba(10, 15, 29, 0.92)',
          backdropFilter: 'blur(10px)',
        }}
      >
        <div
          style={{
            maxWidth: '1120px',
            margin: '0 auto',
            padding: '0.85rem 1.5rem',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: '1rem',
            flexWrap: 'wrap',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
            <span
              aria-hidden="true"
              style={{
                width: 34,
                height: 34,
                borderRadius: 9,
                background: 'linear-gradient(135deg, #38bdf8, #06b6d4)',
                color: '#04121f',
                fontWeight: 800,
                fontSize: '1rem',
                display: 'grid',
                placeItems: 'center',
              }}
            >
              P
            </span>
            <div>
              <div style={{ fontWeight: 800, letterSpacing: '0.04em', lineHeight: 1.1, color: '#ffffff' }}>PULSE</div>
              <div style={{ fontSize: '0.72rem', color: MUTED, lineHeight: 1.3 }}>Clinical Handover Intelligence</div>
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
            <button type="button" onClick={go('analyze')} style={{ ...ghostButton, padding: '0.58rem 1rem', fontSize: '0.86rem' }}>
              <Sparkles size={15} /> NLP Analyzer
            </button>
            <button type="button" onClick={go('dashboard')} style={{ ...primaryButton, padding: '0.58rem 1.1rem', fontSize: '0.86rem' }}>
              Open Workspace <ArrowRight size={15} />
            </button>
          </div>
        </div>
      </header>

      <main style={{ maxWidth: '1120px', margin: '0 auto', padding: '3.25rem 1.5rem 4rem' }}>
        {/* Hero */}
        <section>
          <div
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '0.45rem',
              border: '1px solid rgba(56, 189, 248, 0.35)',
              background: 'rgba(6, 182, 212, 0.1)',
              color: '#7dd3fc',
              borderRadius: '999px',
              padding: '0.32rem 0.78rem',
              fontSize: '0.74rem',
              fontWeight: 700,
            }}
          >
            <ShieldCheck size={13} />
            Clinical NLP Research Prototype · Patient Update &amp; Log Structuring Engine
          </div>

          <h1
            style={{
              fontSize: 'clamp(2.1rem, 5vw, 3.4rem)',
              fontWeight: 800,
              letterSpacing: '-0.03em',
              lineHeight: 1.08,
              color: '#ffffff',
              margin: '1.1rem 0 0',
              maxWidth: '22ch',
            }}
          >
            Unstructured nursing notes in.{' '}
            <span style={{ color: ACCENT }}>Clear ISBAR handovers out.</span>
          </h1>

          <p style={{ maxWidth: '42rem', fontSize: '1.02rem', lineHeight: 1.7, color: MUTED, marginTop: '1.1rem' }}>
            PULSE converts messy shift handover text into structured ISBAR summaries, extracts conditions, symptoms,
            medications, labs, and pending tasks, tracks changes across shifts, and links every finding back to its
            source sentence.
          </p>

          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.8rem', marginTop: '1.75rem' }}>
            <button type="button" onClick={go('dashboard')} style={primaryButton}>
              Open Patient Workspace
              <ArrowRight size={16} />
            </button>
            <button type="button" onClick={go('analyze')} style={ghostButton}>
              Try Instant NLP Analyzer
              <Sparkles size={15} />
            </button>
          </div>

          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(175px, 1fr))',
              gap: '0.85rem',
              marginTop: '2.25rem',
            }}
          >
            {HIGHLIGHTS.map((item) => (
              <div key={item.label} style={{ ...card, padding: '1rem 1.15rem' }}>
                <div style={{ fontSize: '1.45rem', fontWeight: 800, color: '#ffffff' }}>{item.value}</div>
                <div style={{ fontSize: '0.8rem', color: MUTED, marginTop: '0.2rem' }}>{item.label}</div>
              </div>
            ))}
          </div>
        </section>

        {/* 3-Step Demo Flow */}
        <section style={{ marginTop: '3.25rem' }}>
          <div style={{ marginBottom: '1.15rem' }}>
            <div style={{ fontSize: '0.72rem', fontWeight: 700, letterSpacing: '0.12em', textTransform: 'uppercase', color: ACCENT }}>
              How It Works
            </div>
            <h2 style={{ fontSize: '1.55rem', fontWeight: 800, color: '#ffffff', margin: '0.35rem 0 0' }}>
              3 Simple Steps to Demo PULSE
            </h2>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '1rem' }}>
            {WORKFLOW_STEPS.map((item) => {
              const Icon = item.icon;
              return (
                <div key={item.step} style={{ ...card, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: '1rem' }}>
                  <div>
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.7rem' }}>
                      <span style={{ fontSize: '0.72rem', fontWeight: 800, color: ACCENT, textTransform: 'uppercase', letterSpacing: '0.08em' }}>
                        {item.step}
                      </span>
                      <Icon size={18} color={ACCENT} />
                    </div>
                    <h3 style={{ fontSize: '1.05rem', fontWeight: 700, color: '#ffffff', margin: '0 0 0.4rem' }}>{item.title}</h3>
                    <p style={{ fontSize: '0.86rem', lineHeight: 1.6, color: MUTED, margin: 0 }}>{item.copy}</p>
                  </div>
                  <button
                    type="button"
                    onClick={go(item.target)}
                    style={{
                      background: 'transparent',
                      border: 'none',
                      padding: 0,
                      color: ACCENT,
                      fontSize: '0.84rem',
                      fontWeight: 700,
                      display: 'inline-flex',
                      alignItems: 'center',
                      gap: '0.35rem',
                      cursor: 'pointer',
                    }}
                  >
                    {item.cta} <ArrowRight size={14} />
                  </button>
                </div>
              );
            })}
          </div>
        </section>

        {/* Core Modules */}
        <section style={{ marginTop: '3rem' }}>
          <div style={{ marginBottom: '1.15rem' }}>
            <div style={{ fontSize: '0.72rem', fontWeight: 700, letterSpacing: '0.12em', textTransform: 'uppercase', color: ACCENT }}>
              Inside the Workspace
            </div>
            <h2 style={{ fontSize: '1.55rem', fontWeight: 800, color: '#ffffff', margin: '0.35rem 0 0' }}>
              Everything You Need — Nothing Extra
            </h2>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '1rem' }}>
            {QUICK_MODULES.map((mod) => {
              const Icon = mod.icon;
              return (
                <div
                  key={mod.id}
                  onClick={go(mod.id)}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && onNavigate(mod.id)}
                  style={{ ...card, cursor: 'pointer', display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: '0.9rem' }}
                >
                  <div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.55rem', marginBottom: '0.5rem' }}>
                      <Icon size={18} color={ACCENT} />
                      <h3 style={{ fontSize: '1rem', fontWeight: 700, color: '#ffffff', margin: 0 }}>{mod.title}</h3>
                    </div>
                    <p style={{ fontSize: '0.84rem', lineHeight: 1.55, color: MUTED, margin: 0 }}>{mod.copy}</p>
                  </div>
                  <span style={{ fontSize: '0.82rem', fontWeight: 700, color: '#7dd3fc', display: 'inline-flex', alignItems: 'center', gap: '0.35rem' }}>
                    {mod.action} <ArrowRight size={14} />
                  </span>
                </div>
              );
            })}
          </div>
        </section>

        {/* Clear Safety Notice */}
        <footer style={{ marginTop: '3rem', paddingTop: '1.5rem', borderTop: `1px solid ${BORDER}`, display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: '1rem', fontSize: '0.8rem', color: MUTED }}>
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.45rem' }}>
            <CheckCircle2 size={14} color="#10b981" />
            PULSE is an AI-assisted clinical information-organization prototype — not a diagnostic device.
          </span>
          <button
            type="button"
            onClick={go('about')}
            style={{ background: 'transparent', border: 'none', color: ACCENT, fontWeight: 600, cursor: 'pointer', padding: 0 }}
          >
            Read Project Architecture &amp; Scope →
          </button>
        </footer>
      </main>
    </div>
  );
}

export default LandingPage;
