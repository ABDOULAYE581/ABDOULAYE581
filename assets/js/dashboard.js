(function () {
  'use strict';
  var search = document.getElementById('ticket-search');
  var filter = document.getElementById('ticket-filter');
  if (!search || !filter) return;
  var cards = document.querySelectorAll('[data-ticket-search]');
  function normalize(value) { return value.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, ''); }
  function update() {
    var count = 0;
    cards.forEach(function (card) {
      var visible = normalize(card.dataset.ticketSearch).includes(normalize(search.value.trim())) && (!filter.value || card.dataset.ticketStatus === filter.value);
      card.hidden = !visible;
      if (visible) count++;
    });
    document.getElementById('ticket-no-results').hidden = count !== 0;
  }
  search.addEventListener('input', update);
  filter.addEventListener('change', update);
})();
