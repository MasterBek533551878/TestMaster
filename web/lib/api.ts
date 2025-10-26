type Locale = 'ru' | 'uz';

export type MCQ = {
  id: string;
  question: string;
  options: string[];
  correct_index: number;
  topic_tag: string;
  difficulty: number;
  explanation: string;
};

export type AttemptCreated = { attempt_id: string; questions: MCQ[] };
export type TopicStat = { tag: string; correct: number; total: number };
export type AttemptResult = {
  attempt_id: string;
  correct: number;
  total: number;
  passed: boolean;
  next_level_unlocked?: number | null;
  topics?: TopicStat[] | null;
};

export type NextDrill = { count: number; mix: Record<string, number> };
export type ImproveNowItem = { topic: string; accuracy: number; next_drill?: NextDrill };
export type StrengthenItem = { topic: string; accuracy: number };
export type MaintainItem = { topic: string; accuracy: number };
export type ResourceItem = {
  topic: string; title: string; url: string; minutes: number; level: number; what_to_read?: string;
};
export type Advice = {
  summary?: string;
  improve_now: ImproveNowItem[];
  strengthen: StrengthenItem[];
  maintain: MaintainItem[];
  resources: ResourceItem[];
};

export type Answer = { question_id: string; choice_index: number };

export type AuthUser = { id: string; email: string; name: string };
export type TokenResponse = { access_token: string; token_type: 'bearer'; user: AuthUser };
export type MeResponse = { id: string; email: string; name: string; progress: Record<string, number> };

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || 'http://127.0.0.1:8000';
const TOKEN_KEY = 'tm:token';

/* ───────────── auth utils ───────────── */
export function getToken(): string | null {
  try { return localStorage.getItem(TOKEN_KEY); } catch { return null; }
}
export function setToken(tok: string) {
  try { localStorage.setItem(TOKEN_KEY, tok); } catch {}
}
export function clearToken() {
  try { localStorage.removeItem(TOKEN_KEY); } catch {}
}
async function authHeaders(extra?: Record<string, string>) {
  const t = getToken();
  return {
    'Content-Type': 'application/json',
    ...(t ? { Authorization: `Bearer ${t}` } : {}),
    ...(extra || {}),
  };
}

/* ───────────── auth API ───────────── */
export async function authRegister(body: { name?: string; email: string; password: string }) {
  const r = await fetch(`${API_BASE}/auth/register`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error(`register failed: ${r.status}`);
  const data = (await r.json()) as TokenResponse;
  setToken(data.access_token);
  return data;
}

export async function authLogin(body: { email: string; password: string }) {
  const r = await fetch(`${API_BASE}/auth/login`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error(`login failed: ${r.status}`);
  const data = (await r.json()) as TokenResponse;
  setToken(data.access_token);
  return data;
}

export async function me() {
  const r = await fetch(`${API_BASE}/me`, { headers: await authHeaders() });
  if (!r.ok) throw new Error(`me failed: ${r.status}`);
  return (await r.json()) as MeResponse;
}

/* ───────────── attempts API (все с Authorization) ───────────── */
export async function createAttempt(body: { subject: string; level: number; locale: Locale }) {
  const r = await fetch(`${API_BASE}/attempts`, {
    method: 'POST', headers: await authHeaders(), body: JSON.stringify(body),
  });
  if (!r.ok) {
    const text = await r.text().catch(() => '');
    throw new Error(`createAttempt failed: ${r.status}${text ? ` ${text}` : ''}`);
  }
  return (await r.json()) as AttemptCreated;
}

export async function getAttempt(attemptId: string) {
  const r = await fetch(`${API_BASE}/attempts/${attemptId}`, { headers: await authHeaders() });
  if (!r.ok) throw new Error(`getAttempt failed: ${r.status}`);
  return (await r.json()) as AttemptCreated;
}

export async function submitAttempt(attemptId: string, answers: Answer[]) {
  const r = await fetch(`${API_BASE}/attempts/${attemptId}/submit`, {
    method: 'POST', headers: await authHeaders(), body: JSON.stringify({ answers }),
  });
  if (!r.ok) throw new Error(`submitAttempt failed: ${r.status}`);
  return (await r.json()) as AttemptResult;
}

export async function adviseAttempt(attemptId: string) {
  const r = await fetch(`${API_BASE}/attempts/${attemptId}/advise`, {
    method: 'POST', headers: await authHeaders(), body: JSON.stringify({ attempt_id: attemptId }),
  });
  if (!r.ok) throw new Error(`adviseAttempt failed: ${r.status}`);
  return (await r.json()) as Advice;
}
