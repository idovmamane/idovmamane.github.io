/* IMTC: search, filters and sorting of the catalogue table. The table is complete without this script. */
(function () {
  'use strict';
  var table = document.getElementById('catalog');
  if (!table) return;
  var body = table.tBodies[0];
  var rows = Array.prototype.slice.call(body.rows);
  var search = document.getElementById('q');
  var field = document.getElementById('field');
  var count = document.getElementById('count');
  var empty = document.getElementById('empty');
  var chips = Array.prototype.slice.call(document.querySelectorAll('.chip[data-filter]'));
  var state = {q: '', filter: 'all', field: ''};

  function matches(row) {
    if (state.filter === 'confirmed' && row.dataset.status !== 'confirmed') return false;
    if (state.filter === 'candidate' && row.dataset.status !== 'candidate') return false;
    if (state.filter === 'nuclear' && row.dataset.nuclear !== '1') return false;
    if (state.filter === 'hyp' && row.dataset.hyp !== '1') return false;
    if (state.field && row.dataset.field !== state.field) return false;
    if (state.q) {
      var words = state.q.toLowerCase().split(/\s+/);
      for (var i = 0; i < words.length; i++) if (words[i] && row.dataset.search.indexOf(words[i]) < 0) return false;
    }
    return true;
  }

  function apply() {
    var shown = 0;
    rows.forEach(function (row) {
      var ok = matches(row);
      row.hidden = !ok;
      if (ok) shown++;
    });
    count.textContent = shown === rows.length ? rows.length + ' objects' : shown + ' of ' + rows.length + ' objects';
    empty.hidden = shown !== 0;
    table.hidden = shown === 0;
  }

  search.addEventListener('input', function () { state.q = search.value.trim(); apply(); });
  field.addEventListener('change', function () { state.field = field.value; apply(); });
  chips.forEach(function (chip) {
    chip.addEventListener('click', function () {
      state.filter = chip.dataset.filter;
      chips.forEach(function (other) { other.setAttribute('aria-pressed', other === chip ? 'true' : 'false'); });
      apply();
    });
  });

  // sorting: numbers as numbers, text as text, empty cells always last
  Array.prototype.forEach.call(table.querySelectorAll('button.sort'), function (button) {
    button.addEventListener('click', function () {
      var th = button.closest('th');
      var col = Number(button.dataset.col);
      var dir = th.getAttribute('aria-sort') === 'ascending' ? -1 : 1;
      Array.prototype.forEach.call(table.querySelectorAll('th[aria-sort]'), function (other) { other.setAttribute('aria-sort', 'none'); });
      th.setAttribute('aria-sort', dir === 1 ? 'ascending' : 'descending');
      rows.sort(function (a, b) {
        var x = a.cells[col].dataset.v, y = b.cells[col].dataset.v;
        if (x === '' || y === '') return x === y ? 0 : (x === '' ? 1 : -1);
        var nx = Number(x), ny = Number(y);
        if (!isNaN(nx) && !isNaN(ny)) return (nx - ny) * dir;
        return x.localeCompare(y) * dir;
      });
      rows.forEach(function (row) { body.appendChild(row); });
    });
  });

  // links such as discoveries/?status=nuclear or ?q=cosmos open the table already filtered
  try {
    var params = new URLSearchParams(window.location.search);
    if (params.get('q')) { search.value = params.get('q'); state.q = search.value.trim(); }
    if (params.get('field')) { field.value = params.get('field'); state.field = field.value; }
    var wanted = params.get('status');
    chips.forEach(function (chip) {
      if (wanted && chip.dataset.filter === wanted) { state.filter = wanted; }
    });
    chips.forEach(function (chip) { chip.setAttribute('aria-pressed', chip.dataset.filter === state.filter ? 'true' : 'false'); });
    apply();
  } catch (e) { /* old browser: the unfiltered table stays */ }
})();
