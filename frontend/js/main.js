/* Entry point: initialise each UI module. Each module owns its own DOM and
 * event wiring; this file just kicks them off. */
import { initSplash } from './ui/splash.js?v=20260722-2';
import { initTheme } from './ui/theme.js?v=20260722-2';
import { initSidebar } from './ui/sidebar.js?v=20260722-2';
import { initPapers, setLibraryQuery } from './ui/papers.js?v=20260722-2';
import { initFindModal } from './ui/findModal.js?v=20260722-2';
import { initPdfModal } from './ui/pdfModal.js?v=20260722-2';

initSplash();
initTheme();
initSidebar();
initPdfModal();
initFindModal();
initPapers();

/* "Search Library" — filter the saved-paper grid. The sidebar button focuses
 * the header input; typing filters live. */
const libraryInput = document.getElementById('librarySearchInput');
libraryInput?.addEventListener('input', () => setLibraryQuery(libraryInput.value));
document.getElementById('searchLibraryBtn')?.addEventListener('click', () => {
  libraryInput?.focus();
});
