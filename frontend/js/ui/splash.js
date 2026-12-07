/* One-time splash screen (shown once per browser session). */
export function initSplash() {
  const splash = document.getElementById('splash');
  if (!splash) return;

  const hide = () => {
    splash.classList.add('hide');
    setTimeout(() => splash.remove(), 550);
  };

  if (sessionStorage.getItem('seenSplash')) {
    hide();
  } else {
    window.addEventListener('load', () => {
      setTimeout(() => {
        sessionStorage.setItem('seenSplash', '1');
        hide();
      }, 900);
    });
  }
}
