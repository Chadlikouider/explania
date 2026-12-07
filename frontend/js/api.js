/* Every call to the backend lives here. UI modules import these functions and
 * never build URLs or call fetch() themselves. */
import { DB_BASE } from './config.js?v=20260722-2';

async function requestJSON(url, options = undefined) {
  let res;
  try {
    res = await fetch(url, options);
  } catch (err) {
    throw new Error('Could not reach Explania. Check that the server is running.');
  }

  const contentType = res.headers.get('content-type') || '';
  const body = contentType.includes('application/json')
    ? await res.json()
    : await res.text();
  if (!res.ok) {
    const detail = typeof body === 'object' && body !== null ? body.detail : body;
    throw new Error(detail || `Request failed (${res.status})`);
  }
  return body;
}

/* ---------- Search ---------- */
export function searchArxiv(query, mode = 'keyword', maxResults = 10) {
  const params = new URLSearchParams({ query, mode, max_results: maxResults });
  return requestJSON(`/arxiv/search?${params}`);
}

/* ---------- Models ---------- */
export function listModels() {
  return requestJSON(`${DB_BASE}/models`);
}

/* ---------- Saved papers ---------- */
export function listPapers() {
  return requestJSON(`${DB_BASE}/papers`);
}

export function addPaper(data) {
  return requestJSON(`${DB_BASE}/papers`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });
}

export function deletePaper(id) {
  return requestJSON(`${DB_BASE}/papers/${encodeURIComponent(id)}`, { method: 'DELETE' });
}

export function processPaper(id) {
  return requestJSON(`${DB_BASE}/papers/${encodeURIComponent(id)}/process`, { method: 'POST' });
}

export function askPaper(body) {
  return requestJSON(`${DB_BASE}/papers/ask`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

/* URL helpers for <img>/<iframe> sources. */
export const coverUrl = (id) => `${DB_BASE}/papers/${encodeURIComponent(id)}/cover`;
export const pdfUrl = (id) => `${DB_BASE}/papers/${encodeURIComponent(id)}/pdf`;
