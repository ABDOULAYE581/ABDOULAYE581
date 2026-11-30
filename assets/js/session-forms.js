/* Never replay credentials or bypass CSRF: refresh stale history and prevent duplicates. */
(function () {
  'use strict';
  window.addEventListener('pageshow', function (event) {
    if (event.persisted) window.location.reload();
  });
  document.querySelectorAll('form[method="post"]').forEach(function (form) {
    var submitting = false;
    form.addEventListener('submit', function (event) {
      if (event.defaultPrevented) return;
      if (submitting) {
        event.preventDefault();
        return;
      }
      submitting = true;
      form.setAttribute('aria-busy', 'true');
      form.querySelectorAll('button:not([type]), button[type="submit"], input[type="submit"]').forEach(function (button) {
        button.disabled = true;
      });
    });
  });
})();
