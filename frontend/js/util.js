/* Small shared helpers: HTML escaping and Markdown/LaTeX rendering. */

export function escapeHTML(str) {
  if (!str) return '';
  return str
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

/* Wrap parenthesised expressions that look like inline math so MathJax picks
 * them up (e.g. "( \theta )" -> "$ \theta $"). */
function wrapLikelyMath(str) {
  return str.replace(/\(\s*([^)]*\\(theta|frac|cdot|ell)[^)]*)\s*\)/g, '$$$1$$');
}

/* Render Markdown (sanitised) into an element and typeset any math. Relies on
 * marked, DOMPurify and MathJax being loaded globally in index.html. */
export function renderMarkdownInto(el, markdownText) {
  const fixed = wrapLikelyMath(markdownText || '');
  el.innerHTML = DOMPurify.sanitize(marked.parse(fixed));
  if (window.MathJax?.typesetPromise) {
    window.MathJax.typesetPromise([el]).catch((err) => console.error(err));
  }
}
