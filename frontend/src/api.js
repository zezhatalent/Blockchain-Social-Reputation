// Thin fetch wrapper around the FastAPI backend (Module 5).
const BASE = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';

async function get(path) {
  const res = await fetch(`${BASE}${path}`);
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}: ${await res.text()}`);
  }
  return res.json();
}

async function post(path) {
  const res = await fetch(`${BASE}${path}`, { method: 'POST' });
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}: ${await res.text()}`);
  }
  return res.json();
}

export const api = {
  info: () => get('/'),
  graph: () => get('/graph'),
  reputation: () => get('/reputation'),
  bots: () => get('/bots'),
  attacks: () => get('/attacks'),
  onchain: (id) => get(`/onchain/${id}`),
  anchor: (id) => post(`/anchor/${id}`),
  verify: (id) => get(`/verify/${id}`),
};
