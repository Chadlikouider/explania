/* "Find Papers" modal: search arXiv (keyword / semantic / research) and save
 * results to the library. */
import { state } from '../state.js?v=20260722-2';
import { escapeHTML } from '../util.js?v=20260722-2';
import * as api from '../api.js?v=20260722-2';
import { loadPapers } from './papers.js?v=20260722-2';

let els = {};

const MODES = ['keyword', 'semantic', 'research'];

function resultCardHTML(paper) {
  const authors = (paper.authors || []).join(', ');
  const id = paper.arxiv_id || '';
  const citations = `${paper.citations ?? 0} citations`;
  return `
    <div class="paper-card"
         data-title="${escapeHTML(paper.title)}"
         data-author="${escapeHTML(authors)}"
         data-link="${paper.url || ''}"
         data-citations="${paper.citations ?? 0}"
         data-abstract="${escapeHTML(paper.abstract || '')}"
         data-category="${escapeHTML(paper.category || 'PAPER')}"
         data-paperid="${escapeHTML(id)}">
      <div class="paper-content">
        <a href="${paper.url || '#'}" target="_blank" class="paper-title">${escapeHTML(paper.title)}</a>
        <span style="color: var(--text-subtle); font-size: 0.85rem;">by ${escapeHTML(authors)}</span>
        <div class="paper-abstract">${escapeHTML(paper.abstract || '') || 'No abstract available.'}</div>
      </div>
      <div class="card-footer">
        <div class="meta-badges">
          <span class="badge badge-id">${escapeHTML(id)}</span>
          <span class="badge badge-category">${escapeHTML(paper.category || 'PAPER')}</span>
          <span class="badge-citations">${citations}</span>
        </div>
        <button class="check-btn" title="Save to library">+</button>
      </div>
    </div>`;
}

async function runSearch() {
  const query = els.input.value.trim();
  if (!query || state.isSearching) return;

  state.isSearching = true;
  els.send.disabled = true;
  els.results.textContent = 'Searching…';
  els.wrapper.innerHTML = `<div class="loading-state">Searching for “${escapeHTML(query)}”…</div>`;

  try {
    const papers = await api.searchArxiv(query, state.activeMode, 10);
    if (papers.length === 0) {
      els.wrapper.innerHTML = `<div style="padding:1rem; color:var(--text-secondary);">No papers found for “${escapeHTML(query)}”.</div>`;
      els.results.textContent = '0 results';
    } else {
      els.wrapper.innerHTML = papers.map(resultCardHTML).join('');
      els.results.textContent = `${papers.length} results (${state.activeMode})`;
      if (window.MathJax?.typesetPromise) window.MathJax.typesetPromise([els.wrapper]);
    }
    els.container.scrollTop = 0;
  } catch (err) {
    console.error('Search failed:', err);
    els.wrapper.innerHTML = `<div style="padding:1rem; color:red;">Search error: ${escapeHTML(err.message)}</div>`;
    els.results.textContent = 'Error';
  } finally {
    state.isSearching = false;
    els.send.disabled = !els.input.value.trim();
  }
}

async function saveCard(card) {
  if (state.savedPapers.some((p) => p.link === card.dataset.link)) return;
  const btn = card.querySelector('.check-btn');
  if (btn) { btn.disabled = true; btn.textContent = '…'; }
  try {
    await api.addPaper({
      title: card.dataset.title,
      author: card.dataset.author,
      link: card.dataset.link,
      citations: parseInt(card.dataset.citations, 10) || 0,
      abstract: card.dataset.abstract,
      category: card.dataset.category,
      paperId: card.dataset.paperid,
    });
    await loadPapers();
    if (btn) btn.textContent = '✓';
  } catch (err) {
    console.error('Save failed:', err);
    if (btn) { btn.disabled = false; btn.textContent = '+'; }
  }
}

export function initFindModal() {
  const root = document.getElementById('findModalRoot');
  els = {
    root,
    open: document.getElementById('openFindModalBtn'),
    close: document.getElementById('closeFindModalBtn'),
    input: document.getElementById('chatInput'),
    send: document.getElementById('sendButton'),
    results: document.getElementById('resultsCount'),
    wrapper: document.getElementById('chatWrapper'),
    container: document.getElementById('chatContainer'),
    clear: document.getElementById('clearConversation'),
  };
  if (!root) return;

  const openModal = () => { root.classList.remove('hidden'); els.input.focus(); };
  const closeModal = () => root.classList.add('hidden');

  els.open?.addEventListener('click', openModal);
  document.getElementById('newPaperBtn')?.addEventListener('click', openModal);
  els.close?.addEventListener('click', closeModal);

  // Mode tabs (keyword / semantic / research).
  MODES.forEach((mode) => {
    document.getElementById(`filter-${mode}`)?.addEventListener('click', (e) => {
      document.querySelectorAll('.filter-tag').forEach((t) => t.classList.remove('active'));
      e.target.classList.add('active');
      state.activeMode = mode;
    });
  });

  els.input?.addEventListener('input', () => {
    els.send.disabled = !els.input.value.trim() || state.isSearching;
  });
  els.input?.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); runSearch(); }
  });
  els.send?.addEventListener('click', runSearch);

  els.clear?.addEventListener('click', () => {
    els.wrapper.innerHTML = '';
    els.input.value = '';
    els.results.textContent = 'Results';
    els.send.disabled = true;
    els.input.focus();
  });

  // Save (+) on a result card.
  els.wrapper?.addEventListener('click', (e) => {
    const btn = e.target.closest('.check-btn');
    if (btn) {
      const card = btn.closest('.paper-card');
      if (card) saveCard(card);
    }
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !root.classList.contains('hidden')) closeModal();
  });
}
