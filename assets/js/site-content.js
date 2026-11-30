(function () {
  'use strict';
  document.querySelectorAll('[data-footer-year]').forEach(function (element) { element.textContent = new Date().getFullYear(); });
  document.querySelectorAll('[data-footer-tab]').forEach(function (button) {
    button.addEventListener('click', function (event) {
      event.preventDefault();
      var tab = document.getElementById(button.dataset.footerTab);
      tab.click();
      document.getElementById('services').scrollIntoView({ behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start' });
      tab.focus({ preventScroll: true });
    });
  });
  fetch('/api/site' , { headers: { Accept: 'application/json' } }).then(function (response) {
    if (!response.ok) throw new Error('Site statique');
    return response.json();
  }).then(function (data) {
    window.CalySite = data.settings;
    document.querySelector('h1').textContent = data.settings.headline;
    document.querySelector('.hero .lead').textContent = data.settings.intro;
    var phone = data.settings.phone;
    document.querySelectorAll('a[href^="tel:"]').forEach(function (link) {
      link.href = 'tel:' + phone;
      link.setAttribute('aria-label', 'Appeler le ' + phone);
      var label = link.querySelector('.lbl, [data-contact-phone]');
      if (label) label.textContent = phone.replace(/^(\+223)(\d{2})(\d{2})(\d{2})(\d{2})$/, '$1 $2 $3 $4 $5');
      Array.from(link.childNodes).forEach(function (node) {
        if (node.nodeType === 3 && /[0-9]/.test(node.textContent)) node.textContent = ' Appeler le ' + phone;
      });
    });
    document.querySelectorAll('[data-contact-whatsapp]').forEach(function (link) { link.href = 'https://wa.me/' + phone.replace(/\D/g, ''); });
    data.services.forEach(function (service) {
      var card = document.getElementById(service.id);
      if (!card) return;
      card.querySelector('h3').textContent = service.title;
      card.querySelector('.svc-tag + p').textContent = service.description;
      card.querySelector('[data-svc]').dataset.svc = service.title;
      if (service.price) {
        var price = document.createElement('p');
        price.className = 'svc-price'; price.textContent = 'Prix indicatif : ' + service.price;
        card.querySelector('.svc-body').insertBefore(price,card.querySelector('.svc .btn'));
      }
    });
  }).catch(function () { /* Static previews retain the original content. */ });
})();
