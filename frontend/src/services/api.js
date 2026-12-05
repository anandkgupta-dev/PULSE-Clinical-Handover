/**
 * PULSE API Service
 * Handles communication with the FastAPI backend with seamless, automatic
 * client-side fallback (using bundled dataset and local engine) when deployed on
 * static hosts like Vercel, Netlify, or GitHub Pages.
 */

import { 
  getLocalStats, 
  getLocalReports, 
  getLocalReport, 
  preprocessTextLocal, 
  analyzeLocalEngine,
  getLocalPatients,
  getLocalPatient,
  createLocalPatient,
  getLocalPatientNotes,
  createLocalPatientNote,
  processLocalPatientNote,
  reviewLocalPatientNote,
  getLocalPatientTasks,
  saveLocalPatientTask,
  updateLocalPatientTaskStatus,
  compareLocalPatientHandovers,
  getLocalResearchEvaluation,
  getLocalHistory,
  getLocalModelCard,
  getLocalTrainingStatus,
  logLocalSystemEvent
} from './localEngine';
import { notify } from './toastBus';

const API_BASE = '/api';

// Tracks whether a live FastAPI backend is reachable vs. static SPA hosting.
// Static hosts (e.g. Cloudflare Workers / Vercel with SPA fallback) return
// 200 text/html for GET /api/* and 405 for POST/PATCH /api/*; once detected,
// short-circuiting prevents redundant timeouts and 405/EventSource console errors.
let backendMode = 'unknown'; // 'unknown' | 'live' | 'static'

export function isStaticBackendMode() {
  return backendMode === 'static';
}

function isExpectedContentType(res, expected = 'application/json') {
  const ct = (res.headers.get('content-type') || '').toLowerCase();
  return ct.includes(expected);
}

/**
 * Every request gets a bounded timeout and emits one deduplicated toast when
 * the Python service is unreachable. Callers then fall back to the bundled
 * deterministic engine, so the workstation remains usable offline.
 */
async function request(url, options = {}) {
  if (backendMode === 'static') {
    throw new Error('Static Cloud Client Engine mode active');
  }
  const requestOptions = options.signal ? options : { ...options, signal: AbortSignal.timeout(8000) };
  try {
    const res = await fetch(url, requestOptions);
    if (res.status === 404 || res.status === 405) {
      backendMode = 'static';
      throw new Error(`Static host returned HTTP ${res.status}`);
    }
    const expectedType = options.expectedContentType || 'application/json';
    if (res.ok && !isExpectedContentType(res, expectedType)) {
      // SPA fallback returned text/html for an /api/* route
      backendMode = 'static';
      throw new Error('Static SPA fallback returned non-API response');
    }
    if (res.ok) {
      backendMode = 'live';
    }
    return res;
  } catch (error) {
    if (backendMode !== 'static') {
      if (error?.name === 'TimeoutError' || error?.name === 'AbortError') {
        notify('Clinical backend timed out — using the local deterministic engine.', 'warning');
      } else {
        notify('Clinical backend unreachable — using the local deterministic engine.', 'warning');
      }
      backendMode = 'static';
    }
    throw error;
  }
}

export async function fetchHealth() {
  try {
    const res = await fetch(`${API_BASE}/health`, { signal: AbortSignal.timeout(2000) });
    if (!res.ok || !isExpectedContentType(res, 'application/json')) {
      backendMode = 'static';
      throw new Error("Backend not responding with JSON");
    }
    backendMode = 'live';
    return await res.json();
  } catch (err) {
    backendMode = 'static';
    // Return healthy client-side engine response on static hosts
    const stats = getLocalStats();
    const patientsData = getLocalPatients();
    return {
      status: "healthy (Cloud Client Engine)",
      system: "PULSE (Patient Update & Log Structuring Engine)",
      version: "1.0.0-prototype",
      dataset_loaded: true,
      total_reports: stats.total_reports,
      total_patients: patientsData.total_count,
      model_status: {
        current_engine: "PULSE Hybrid Clinical Engine (Client Cloud)",
        clinical_bert_model: "emilyalsentzer/Bio_ClinicalBERT",
        candidate_backbone: "Bio_ClinicalBERT",
        candidate_status: "Active (Client-side assertion scoping & ISBAR generator)",
        realtime: { warmup_complete: false, last_inference_ms: null, average_inference_ms: null }
      },
      disclaimer: "PULSE is an AI-assisted clinical information-organization prototype. It does not diagnose, prescribe treatment, or replace professional clinical judgment."
    };
  }
}

export async function fetchStats() {
  try {
    const res = await request(`${API_BASE}/stats`, { signal: AbortSignal.timeout(3000) });
    if (!res.ok) throw new Error("Backend stats offline");
    return await res.json();
  } catch (err) {
    // Cloud / Vercel fallback: load dynamic statistics computed from the 101 reports
    return getLocalStats();
  }
}

export async function fetchReports() {
  try {
    const res = await request(`${API_BASE}/reports`, { signal: AbortSignal.timeout(3000) });
    if (!res.ok) throw new Error("Backend reports offline");
    return await res.json();
  } catch (err) {
    // Cloud / Vercel fallback: return all 101 reports from bundled dataset
    return getLocalReports();
  }
}

export async function fetchReport(reportId) {
  try {
    const res = await request(`${API_BASE}/reports/${reportId}`, { signal: AbortSignal.timeout(3000) });
    if (!res.ok) throw new Error("Backend report fetch offline");
    return await res.json();
  } catch (err) {
    // Cloud / Vercel fallback: return exact report by ID
    return getLocalReport(reportId);
  }
}

export async function preprocessText(rawText) {
  try {
    const res = await request(`${API_BASE}/preprocess`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ raw_text: rawText }),
      signal: AbortSignal.timeout(3000)
    });
    if (!res.ok) throw new Error("Backend preprocessor offline");
    return await res.json();
  } catch (err) {
    return preprocessTextLocal(rawText);
  }
}

export async function analyzeHandover({ reportId, rawText, engine, onStep }) {
  const payload = {};
  if (reportId !== undefined && reportId !== null && reportId !== '') {
    payload.report_id = String(reportId);
  }
  if (rawText !== undefined && rawText !== null) {
    payload.raw_text = rawText;
  }
  if (engine) {
    payload.engine = engine;
  }

  try {
    const streamRes = await request(`${API_BASE}/analyze/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      signal: AbortSignal.timeout(60000),
      expectedContentType: 'text/event-stream'
    });
    if (streamRes.ok && streamRes.body) {
      const reader = streamRes.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      let result = null;
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const chunks = buffer.split('\n\n');
        buffer = chunks.pop() || '';
        for (const block of chunks) {
          const eventMatch = block.match(/^event:\s*(\w+)/m);
          const dataMatch = block.match(/^data:\s*(.+)$/m);
          if (!eventMatch || !dataMatch) continue;
          const data = JSON.parse(dataMatch[1]);
          if (eventMatch[1] === 'step' && typeof onStep === 'function') {
            onStep(data.step);
          }
          if (eventMatch[1] === 'result') {
            result = data;
          }
        }
      }
      if (result) return result;
    }
    throw new Error('Streaming analyzer unavailable');
  } catch (streamErr) {
    try {
      const res = await request(`${API_BASE}/analyze`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
        signal: AbortSignal.timeout(30000)
      });
      if (!res.ok) throw new Error("Backend analyzer offline");
      return await res.json();
    } catch (err) {
      return analyzeLocalEngine({ reportId, rawText, engine });
    }
  }
}

export async function analyzeNote(rawText) {
  return await analyzeHandover({ rawText });
}


export async function fetchHistory() {
  try {
    const res = await request(`${API_BASE}/history`, { signal: AbortSignal.timeout(3000) });
    if (!res.ok) throw new Error("Backend history offline");
    return await res.json();
  } catch (err) {
    return getLocalHistory();
  }
}

export async function fetchPatients(search = '') {
  try {
    const url = search ? `${API_BASE}/patients?search=${encodeURIComponent(search)}` : `${API_BASE}/patients`;
    const res = await request(url, { signal: AbortSignal.timeout(3000) });
    if (!res.ok) throw new Error("Failed to fetch patients list");
    return await res.json();
  } catch (err) {
    return getLocalPatients(search);
  }
}

export async function fetchPatient(patientId) {
  try {
    const res = await request(`${API_BASE}/patients/${patientId}`, { signal: AbortSignal.timeout(3000) });
    if (!res.ok) throw new Error(`Patient ${patientId} not found`);
    return await res.json();
  } catch (err) {
    return getLocalPatient(patientId);
  }
}

export async function createPatient(patientData) {
  try {
    const res = await request(`${API_BASE}/patients`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(patientData),
      signal: AbortSignal.timeout(4000)
    });
    if (!res.ok) {
      const errorData = await res.json().catch(() => ({ detail: "Failed to create synthetic demo patient" }));
      throw new Error(errorData.detail || "Failed to create synthetic demo patient");
    }
    return await res.json();
  } catch (err) {
    console.warn("Backend patient creation unavailable, saving to client storage:", err);
    return createLocalPatient(patientData);
  }
}

export async function fetchPatientNotes(patientId) {
  try {
    const res = await request(`${API_BASE}/patients/${patientId}/notes`, { signal: AbortSignal.timeout(3000) });
    if (!res.ok) throw new Error(`Failed to fetch notes for patient ${patientId}`);
    return await res.json();
  } catch (err) {
    return getLocalPatientNotes(patientId);
  }
}

export async function createPatientNote(patientId, rawText, authorIdentifier = "Staff Clinician (Demo)") {
  try {
    const res = await request(`${API_BASE}/patients/${patientId}/notes`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ raw_text: rawText, author_identifier: authorIdentifier }),
      signal: AbortSignal.timeout(4000)
    });
    if (!res.ok) {
      const errorData = await res.json().catch(() => ({ detail: "Failed to save note" }));
      throw new Error(errorData.detail || "Failed to save note");
    }
    return await res.json();
  } catch (err) {
    console.warn("Backend note creation unavailable, saving to client storage:", err);
    return createLocalPatientNote(patientId, rawText, authorIdentifier);
  }
}

export async function processPatientNote(patientId, noteId) {
  try {
    const res = await request(`${API_BASE}/patients/${patientId}/notes/${noteId}/process`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal: AbortSignal.timeout(15000)
    });
    if (!res.ok) {
      const errorData = await res.json().catch(() => ({ detail: "Failed to process note" }));
      throw new Error(errorData.detail || "Failed to process note");
    }
    return await res.json();
  } catch (err) {
    console.warn("Backend note processor unavailable, processing via client clinical NLP engine:", err);
    return processLocalPatientNote(patientId, noteId);
  }
}

export async function fetchPatientNote(patientId, noteId) {
  try {
    const res = await request(`${API_BASE}/patients/${patientId}/notes/${noteId}`, { signal: AbortSignal.timeout(3000) });
    if (!res.ok) throw new Error(`Note ${noteId} not found`);
    return await res.json();
  } catch (err) {
    const { notes } = getLocalPatientNotes(patientId);
    return notes.find(n => String(n.id) === String(noteId)) || null;
  }
}

export async function reviewPatientNote(patientId, noteId, reviewedData, reviewerIdentifier = "Staff Clinician (Demo)", reviewNotes = null) {
  try {
    const res = await request(`${API_BASE}/patients/${patientId}/notes/${noteId}/review`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        reviewed_data: reviewedData,
        reviewer_identifier: reviewerIdentifier,
        review_notes: reviewNotes
      }),
      signal: AbortSignal.timeout(6000)
    });
    if (!res.ok) {
      const errorData = await res.json().catch(() => ({ detail: "Failed to persist clinician review" }));
      throw new Error(errorData.detail || "Failed to persist clinician review");
    }
    return await res.json();
  } catch (err) {
    console.warn("Backend review endpoint unavailable, saving to client storage:", err);
    return reviewLocalPatientNote(patientId, noteId, reviewedData, reviewerIdentifier, reviewNotes);
  }
}

export async function fetchPatientTasks(patientId) {
  try {
    const res = await request(`${API_BASE}/patients/${patientId}/tasks`, { signal: AbortSignal.timeout(3000) });
    if (!res.ok) throw new Error(`Failed to fetch tasks for patient ${patientId}`);
    return await res.json();
  } catch (err) {
    return getLocalPatientTasks(patientId);
  }
}

export async function createPatientTask(patientId, taskData) {
  try {
    const res = await request(`${API_BASE}/patients/${patientId}/tasks`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(taskData),
      signal: AbortSignal.timeout(4000)
    });
    if (!res.ok) throw new Error("Failed to create task");
    return await res.json();
  } catch (err) {
    return saveLocalPatientTask(patientId, taskData);
  }
}

export async function updatePatientTask(patientId, taskId, updateData) {
  try {
    const res = await request(`${API_BASE}/patients/${patientId}/tasks/${taskId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(updateData),
      signal: AbortSignal.timeout(4000)
    });
    if (!res.ok) throw new Error("Failed to update task");
    return await res.json();
  } catch (err) {
    return updateLocalPatientTaskStatus(patientId, taskId, updateData.status, updateData.evidence);
  }
}

export async function comparePatientHandovers(patientId, priorNoteId, currentNoteId) {
  try {
    let url = `${API_BASE}/patients/${patientId}/compare-handovers`;
    if (priorNoteId && currentNoteId) {
      url += `?prior_note_id=${priorNoteId}&current_note_id=${currentNoteId}`;
    }
    const res = await request(url, { signal: AbortSignal.timeout(5000) });
    if (!res.ok) throw new Error("Failed to compare handovers");
    return await res.json();
  } catch (err) {
    const { notes } = getLocalPatientNotes(patientId);
    const chrono = [...notes].sort((a, b) => new Date(a.created_at) - new Date(b.created_at));
    let priorNote = null;
    let currentNote = null;
    if (priorNoteId && currentNoteId) {
      priorNote = chrono.find(n => String(n.id) === String(priorNoteId));
      currentNote = chrono.find(n => String(n.id) === String(currentNoteId));
    } else if (chrono.length >= 2) {
      priorNote = chrono[chrono.length - 2];
      currentNote = chrono[chrono.length - 1];
    }
    if (!priorNote || !currentNote) {
      return {
        comparison_available: false,
        message: "Need at least two clinical notes to compare consecutive handovers."
      };
    }
    const comp = compareLocalPatientHandovers(priorNote, currentNote);
    return { comparison_available: true, ...comp };
  }
}

export async function fetchResearchEvaluation() {
  try {
    const res = await request(`${API_BASE}/research/evaluation`, { signal: AbortSignal.timeout(3000) });
    if (!res.ok) throw new Error("Failed to fetch research evaluation");
    return await res.json();
  } catch (err) {
    return getLocalResearchEvaluation();
  }
}

// ---------------------------------------------------------------------------
// Bio_ClinicalBERT Training & Real-Time Model Analytics API
// ---------------------------------------------------------------------------

export async function fetchTrainingStatus() {
  try {
    const res = await request(`${API_BASE}/training/status`, { signal: AbortSignal.timeout(3000) });
    if (!res.ok) throw new Error("Training status unavailable");
    return await res.json();
  } catch (err) {
    return getLocalTrainingStatus();
  }
}

export async function startBioBertTraining(config = {}) {
  if (backendMode === 'static') {
    logLocalSystemEvent('Training Request (Static Mode)', 'PyTorch fine-tuning requires the Python FastAPI backend; static host runs client inference only.', 'Info');
    return {
      status: 'static_mode',
      message: 'Cloud Client Engine active: live PyTorch fine-tuning requires the local Python FastAPI backend (uvicorn backend.main:app).'
    };
  }
  const res = await request(`${API_BASE}/training/train`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(config)
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Failed to start training' }));
    throw new Error(err.detail || 'Training failed to initiate');
  }
  return await res.json();
}

export async function fetchModelCard() {
  try {
    const res = await request(`${API_BASE}/training/card`, { signal: AbortSignal.timeout(3000) });
    if (!res.ok) throw new Error("Model card not yet available");
    return await res.json();
  } catch (err) {
    return getLocalModelCard();
  }
}

export async function hotReloadModel() {
  if (backendMode === 'static') {
    logLocalSystemEvent('Client Engine Refreshed', 'Reloaded bundled Bio_ClinicalBERT & Hybrid CRF static evaluation weights and clinical lexicons.');
    return {
      status: 'reloaded',
      static_mode: true,
      message: 'Cloud Client Engine & static benchmark card refreshed.'
    };
  }
  const res = await request(`${API_BASE}/training/hot-reload`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' }
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Hot reload failed' }));
    throw new Error(err.detail || 'Hot reload failed');
  }
  return await res.json();
}

export function subscribeTrainingSSE(onEvent, onError) {
  if (backendMode === 'static') {
    return () => {};
  }
  const sse = new EventSource(`${API_BASE}/training/stream`);
  sse.onmessage = (e) => {
    try {
      const data = JSON.parse(e.data);
      if (onEvent) onEvent(data);
    } catch (err) {
      console.warn("SSE parse error:", err);
    }
  };
  sse.onerror = (e) => {
    sse.close();
    if (backendMode !== 'static') {
      notify('Live training telemetry unavailable — using static model telemetry.', 'warning');
    }
    if (onError) onError(e);
  };
  return () => {
    sse.close();
  };
}

