/* PDF viewer modal + "ask about this paper" chat. The model picker is
 * populated from the backend and its selection is sent with each question. */
import { state } from '../state.js?v=20260722-2';
import { renderMarkdownInto } from '../util.js?v=20260722-2';
import * as api from '../api.js?v=20260722-2';

let els = {};
let chatHistory = [];
let isAsking = false;

function clearChat() {
  chatHistory = [];
  els.history.innerHTML =
    `<div class="pdf-chat-status">Ask a question about this paper</div>`;
}

function appendMessage(role, text) {
  const div = document.createElement('div');
  div.className = `pdf-chat-msg ${role}`;
  renderMarkdownInto(div, text);
  els.history.appendChild(div);
  els.history.scrollTop = els.history.scrollHeight;
}

function setStatus(text) {
  const div = document.createElement('div');
  div.className = 'pdf-chat-status';
  div.textContent = text;
  els.history.appendChild(div);
  els.history.scrollTop = els.history.scrollHeight;
  return div;
}

async function loadModels() {
  if (!els.model) return;
  try {
    const { models, default: def, configured } = await api.listModels();
    els.model.replaceChildren(...models.map((item) => {
      const option = document.createElement('option');
      option.value = item.id;
      option.textContent = item.label;
      return option;
    }));
    const saved = localStorage.getItem('explania-chat-model');
    els.model.value = models.some((item) => item.id === saved) ? saved : def;
    els.model.title = configured
      ? 'Choose the model for this conversation'
      : 'Add OPENROUTER_API_KEY to .env to enable chat';
  } catch (err) {
    console.error('Failed to load models:', err);
    const option = document.createElement('option');
    option.textContent = 'Models unavailable';
    els.model.replaceChildren(option);
    els.model.disabled = true;
  }
}

async function fetchPdfBlobUrl(id) {
  try {
    const res = await fetch(api.pdfUrl(id));
    if (!res.ok) throw new Error('No local PDF');
    return URL.createObjectURL(await res.blob());
  } catch (err) {
    console.warn('Local PDF fetch failed, falling back to remote link:', err);
    return null;
  }
}

export async function openPdfModal(paper) {
  state.currentPdfPaperId = paper.id || null;
  clearChat();
  if (els.process) {
    els.process.disabled = !paper.id;
    els.process.textContent = 'Process';
  }
  if (els.processText) {
    els.processText.innerHTML = '<strong>Prepare PDF</strong> for faster grounded chat';
  }
  els.title.textContent = paper.title || 'PDF';
  els.modal.classList.remove('hidden');
  els.iframe.src = '';

  const blobUrl = paper.id ? await fetchPdfBlobUrl(paper.id) : null;
  els.iframe.src = blobUrl || paper.link || '';
}

function closePdfModal() {
  els.modal.classList.add('hidden');
  if (els.iframe.src.startsWith('blob:')) URL.revokeObjectURL(els.iframe.src);
  els.iframe.src = '';
  state.currentPdfPaperId = null;
  clearChat();
}

async function ask() {
  const question = els.input.value.trim();
  if (!question || isAsking) return;

  isAsking = true;
  els.send.disabled = true;
  els.input.value = '';
  appendMessage('user', question);
  const status = setStatus('Thinking…');

  try {
    const data = await api.askPaper({
      question,
      paper_id: state.currentPdfPaperId,
      selected_text: null,
      model: els.model?.value || undefined,
      mode: els.mode?.value || 'balanced',
      history: chatHistory.slice(-10),
    });
    status.remove();
    appendMessage('assistant', data.answer || '(no answer)');
    chatHistory.push(
      { role: 'user', content: question },
      { role: 'assistant', content: data.answer || '(no answer)' },
    );
    chatHistory = chatHistory.slice(-10);
  } catch (err) {
    console.error('LLM ask failed:', err);
    status.textContent = `Error: ${err.message}`;
  } finally {
    isAsking = false;
    els.send.disabled = !els.input.value.trim();
  }
}

async function processCurrentPaper() {
  if (!state.currentPdfPaperId || !els.process) return;
  els.process.disabled = true;
  els.process.textContent = 'Processing…';
  if (els.processText) els.processText.textContent = 'Extracting text from the PDF…';
  try {
    const result = await api.processPaper(state.currentPdfPaperId);
    els.process.textContent = 'Reprocess';
    if (els.processText) {
      els.processText.textContent = `Ready for chat (${result.characters.toLocaleString()} characters indexed)`;
    }
  } catch (err) {
    els.process.textContent = 'Retry';
    if (els.processText) els.processText.textContent = `Could not process PDF: ${err.message}`;
  } finally {
    els.process.disabled = false;
  }
}

export function initPdfModal() {
  els = {
    modal: document.getElementById('pdfModal'),
    iframe: document.getElementById('pdfIframe'),
    title: document.getElementById('pdfModalTitle'),
    close: document.getElementById('closePdfModalBtn'),
    input: document.getElementById('pdfChatInput'),
    send: document.getElementById('pdfChatSendBtn'),
    history: document.getElementById('pdfChatHistory'),
    process: document.getElementById('pdfProcessBtn'),
    processText: document.querySelector('.pdf-chat__rag-text'),
    model: document.getElementById('pdfModelSelect'),
    mode: document.getElementById('pdfModeSelect'),
    newChat: document.getElementById('pdfNewChatBtn'),
  };
  if (!els.modal) return;

  loadModels();

  els.close?.addEventListener('click', closePdfModal);
  els.input?.addEventListener('input', () => {
    els.send.disabled = !els.input.value.trim();
  });
  els.send?.addEventListener('click', ask);
  els.input?.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); ask(); }
  });
  els.process?.addEventListener('click', processCurrentPaper);
  els.newChat?.addEventListener('click', clearChat);
  els.model?.addEventListener('change', () => {
    localStorage.setItem('explania-chat-model', els.model.value);
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !els.modal.classList.contains('hidden')) closePdfModal();
  });
}
