(function () {
  'use strict';
  var input = document.getElementById('account-password');
  var button = document.getElementById('password-toggle');
  if (!input || !button) return;
  button.hidden = false;
  button.addEventListener('click', function () {
    var show = input.type === 'password';
    input.type = show ? 'text' : 'password';
    button.textContent = show ? 'Masquer' : 'Afficher';
    button.setAttribute('aria-pressed', String(show));
  });
})();
