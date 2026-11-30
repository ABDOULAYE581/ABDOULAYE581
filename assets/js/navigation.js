(function () {
  'use strict';
  var toggle = document.getElementById('menu-toggle');
  var menu = document.getElementById('main-navigation');
  if (!toggle || !menu) return;
  document.body.classList.add('navigation-ready');
  toggle.hidden = false;
  function close(focus) {
    toggle.setAttribute('aria-expanded', 'false');
    toggle.setAttribute('aria-label', 'Ouvrir le menu de navigation');
    menu.classList.remove('nav-open');
    if (focus) toggle.focus();
  }
  toggle.addEventListener('click', function () {
    var open = toggle.getAttribute('aria-expanded') !== 'true';
    toggle.setAttribute('aria-expanded', String(open));
    toggle.setAttribute('aria-label', open ? 'Fermer le menu de navigation' : 'Ouvrir le menu de navigation');
    menu.classList.toggle('nav-open', open);
  });
  document.addEventListener('keydown', function (event) {
    if (event.key === 'Escape' && menu.classList.contains('nav-open')) close(true);
  });
  document.addEventListener('click', function (event) {
    if (!event.target.closest('.top')) close(false);
  });
  menu.addEventListener('click', function (event) {
    var link = event.target.closest('a');
    if (!link) return;
    close(false);
    if (link.hash) {
      var destination = document.getElementById(link.hash.slice(1));
      if (destination) {
        destination.setAttribute('tabindex', '-1');
        destination.focus({ preventScroll: true });
      }
    }
  });
  var desktop = window.matchMedia('(min-width:1100px)');
  if (desktop.addEventListener) desktop.addEventListener('change', function () { close(false); });
})();
