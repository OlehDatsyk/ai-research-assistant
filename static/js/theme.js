/**
 * theme.js
 * ========
 * Handles dark/light theme persistence and the topbar toggle switch.
 * Applies the theme before first paint (called early in each template)
 * to avoid a flash of the wrong theme.
 */

(function () {
  const STORAGE_KEY = 'ara-theme';

  function getPreferredTheme() {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored === 'light' || stored === 'dark') return stored;
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem(STORAGE_KEY, theme);
    const toggle = document.getElementById('theme-toggle');
    if (toggle) toggle.setAttribute('aria-checked', theme === 'dark' ? 'true' : 'false');
  }

  // Apply immediately on script load (script tag is placed in <head>).
  applyTheme(getPreferredTheme());

  window.ThemeManager = {
    toggle() {
      const current = document.documentElement.getAttribute('data-theme') || 'light';
      applyTheme(current === 'dark' ? 'light' : 'dark');
    },
    init() {
      const toggle = document.getElementById('theme-toggle');
      if (toggle) {
        toggle.addEventListener('click', () => window.ThemeManager.toggle());
      }
    },
  };

  document.addEventListener('DOMContentLoaded', () => window.ThemeManager.init());
})();
