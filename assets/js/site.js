/* IMTC: theme switch and copy buttons. No dependencies. */
(function () {
  'use strict';
  var root = document.documentElement;

  function currentTheme() {
    return root.dataset.theme || (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
  }

  var themeButton = document.querySelector('.theme-btn');
  if (themeButton) {
    themeButton.addEventListener('click', function () {
      var next = currentTheme() === 'dark' ? 'light' : 'dark';
      root.dataset.theme = next;
      try { localStorage.setItem('imtc-theme', next); } catch (e) { /* private mode: the choice lasts for this page only */ }
    });
  }

  document.addEventListener('click', function (event) {
    var button = event.target.closest ? event.target.closest('.copy') : null;
    if (!button) return;
    var label = button.textContent;
    function done(ok) {
      button.textContent = ok ? 'Copied' : 'Not copied';
      setTimeout(function () { button.textContent = label; }, 1400);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(button.getAttribute('data-copy')).then(function () { done(true); }, function () { done(false); });
    } else {
      done(false);
    }
  });
})();
