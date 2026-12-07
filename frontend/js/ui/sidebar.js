/* Collapsible sidebar, persisted in localStorage. */
export function initSidebar() {
  const sidebar = document.querySelector('.sidebar');
  const toggle = document.getElementById('sidebarToggle');
  if (!sidebar || !toggle) return;

  const apply = (collapsed) => {
    sidebar.classList.toggle('collapsed', collapsed);
    toggle.textContent = collapsed ? '☰' : '←';
  };

  apply(localStorage.getItem('sidebarState') === 'closed');

  toggle.addEventListener('click', () => {
    const collapsed = !sidebar.classList.contains('collapsed');
    localStorage.setItem('sidebarState', collapsed ? 'closed' : 'open');
    apply(collapsed);
  });
}
