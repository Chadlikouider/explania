/* Light/dark theme toggle, persisted in localStorage. */
export function initTheme() {
  const body = document.body;
  const toggle = document.getElementById('themeToggle');
  if (!toggle) return;

  const apply = (theme) => {
    body.classList.toggle('dark-mode', theme === 'dark');
    toggle.textContent = theme === 'dark' ? '☀️' : '🌙';
  };

  apply(localStorage.getItem('theme') || 'light');

  toggle.addEventListener('click', () => {
    const next = body.classList.contains('dark-mode') ? 'light' : 'dark';
    localStorage.setItem('theme', next);
    apply(next);
  });
}
