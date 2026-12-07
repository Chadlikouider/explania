/* The saved-paper library: home grid, sidebar list, deletion, and the
 * "Search Library" text filter. */
import { state } from '../state.js?v=20260722-2';
import { escapeHTML } from '../util.js?v=20260722-2';
import * as api from '../api.js?v=20260722-2';
import { openPdfModal } from './pdfModal.js?v=20260722-2';

const homeGridEl = () => document.getElementById('homePapers');
const sidebarListEl = () => document.getElementById('sidebarPapersList');

/* Papers matching the current library filter (by title or author). */
function visiblePapers() {
  const q = state.libraryQuery.trim().toLowerCase();
  if (!q) return state.savedPapers;
  return state.savedPapers.filter((p) =>
    `${p.title || ''} ${p.author || ''}`.toLowerCase().includes(q)
  );
}

function renderHomeGrid() {
  const el = homeGridEl();
  if (!el) return;

  const papers = visiblePapers();
  if (papers.length === 0) {
    const msg = state.libraryQuery
      ? `No papers match “${escapeHTML(state.libraryQuery)}”.`
      : 'No saved papers yet. Use “Find Papers” to add some.';
    el.innerHTML = `<div style="color:var(--text-subtle); padding:1rem;">${msg}</div>`;
    return;
  }

  el.innerHTML = papers
    .map(
      (p) => `
      <article class="paper-thumb" data-id="${p.id}" data-link="${p.link}">
        <button class="delete-thumb-btn" data-id="${p.id}" title="Delete">🗑</button>
        <div class="thumb-preview">
          <img class="title-zoom" src="${api.coverUrl(p.id)}" alt="Cover of ${escapeHTML(p.title)}"
               onerror="this.style.display='none'; this.nextElementSibling.classList.remove('hidden');" />
          <div class="thumb-placeholder hidden">PDF</div>
        </div>
        <div class="thumb-bar">
          <div class="thumb-title" title="${escapeHTML(p.title)}">${escapeHTML(p.title)}</div>
          <div class="thumb-meta">
            <span>${escapeHTML(p.author || '')}</span>
            <span class="thumb-pdf-badge">PDF</span>
          </div>
        </div>
      </article>`
    )
    .join('');
}

function renderSidebar() {
  const el = sidebarListEl();
  if (!el) return;
  if (state.savedPapers.length === 0) {
    el.innerHTML = `<li style="color:var(--text-subtle);">No saved papers</li>`;
    return;
  }
  el.innerHTML = state.savedPapers
    .map(
      (p) =>
        `<li class="sidebar-paper-item" tabindex="0" data-id="${p.id}" data-link="${p.link}"
             data-title="${escapeHTML(p.title)}" title="${escapeHTML(p.title)}">${escapeHTML(p.title)}</li>`
    )
    .join('');
}

function render() {
  renderHomeGrid();
  renderSidebar();
}

/* Fetch papers from the backend and re-render. Exported so other modules
 * (e.g. after saving/deleting) can refresh the library. */
export async function loadPapers() {
  try {
    state.savedPapers = await api.listPapers();
  } catch (err) {
    console.error('Failed to load papers:', err);
    state.savedPapers = [];
  }
  render();
}

function paperById(id) {
  return state.savedPapers.find((p) => p.id === id);
}

function openFromEl(el) {
  const paper = paperById(el.dataset.id) || {
    id: el.dataset.id,
    link: el.dataset.link,
    title: el.dataset.title,
  };
  openPdfModal(paper);
}

export function setLibraryQuery(q) {
  state.libraryQuery = q;
  renderHomeGrid();
}

export function initPapers() {
  // Delegated clicks for the grid and sidebar.
  document.addEventListener('click', (e) => {
    const deleteBtn = e.target.closest('.delete-thumb-btn');
    if (deleteBtn) {
      e.stopPropagation();
      api.deletePaper(deleteBtn.dataset.id).then(loadPapers).catch((err) =>
        console.error('Delete failed:', err)
      );
      return;
    }
    const thumb = e.target.closest('.paper-thumb');
    if (thumb) return openFromEl(thumb);

    const sidebarItem = e.target.closest('.sidebar-paper-item');
    if (sidebarItem) return openFromEl(sidebarItem);
  });

  document.addEventListener('keydown', (e) => {
    if ((e.key === 'Enter' || e.key === ' ') &&
        e.target.classList?.contains('sidebar-paper-item')) {
      e.preventDefault();
      openFromEl(e.target);
    }
  });

  loadPapers();
}
