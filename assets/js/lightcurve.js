/* IMTC: reading a light curve point by point, with the mouse, a finger or the arrow keys.
   The figure itself is static SVG and is complete without this script. */
(function () {
  'use strict';

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  }

  function setup(plot) {
    var points;
    try { points = JSON.parse(plot.getAttribute('data-points') || '[]'); } catch (e) { return; }
    if (!points.length) return;
    var svg = plot.querySelector('svg');
    var ring = plot.querySelector('.lc-focus');
    var tip = plot.querySelector('.tip');
    var width = Number(plot.getAttribute('data-w')), height = Number(plot.getAttribute('data-h'));
    var figure = plot.closest('figure');
    var live = el('div', 'visually-hidden');
    live.setAttribute('aria-live', 'polite');
    plot.appendChild(live);
    var index = -1;

    function keyFor(band) {
      // reuse the legend marker of that band, so that the tooltip shows the same shape and colour
      var keys = figure ? figure.querySelectorAll('.legend .key') : [];
      for (var k = 0; k < keys.length; k++) {
        if (keys[k].textContent.trim() === band) return keys[k].querySelector('svg').cloneNode(true);
      }
      return null;
    }

    function describe(p) {
      var value = p.limit ? p.band + ' ' + p.mag + ' (3σ upper limit)' : p.band + ' = ' + p.mag + ' ± ' + p.err;
      var more = (p.n > 1 ? 'mean of ' + p.n + ' visits' : '1 visit') + ' · S/N ' + p.snr;
      return {date: p.utc + ' UT', value: value, more: more};
    }

    function show(i, announce) {
      index = i;
      var p = points[i], d = describe(p);
      ring.setAttribute('cx', p.x);
      ring.setAttribute('cy', p.y);
      ring.classList.add('on');
      tip.textContent = '';
      tip.appendChild(el('div', 't-date', d.date));
      var line = el('div', 't-val');
      var key = keyFor(p.band);
      if (key) line.appendChild(key);
      line.appendChild(document.createTextNode(d.value));
      tip.appendChild(line);
      tip.appendChild(el('div', 't-more', d.more));
      tip.hidden = false;
      var box = svg.getBoundingClientRect(), host = plot.getBoundingClientRect();
      var sx = box.width / width, sy = box.height / height;
      var px = p.x * sx + (box.left - host.left), py = p.y * sy + (box.top - host.top);
      var tw = tip.offsetWidth, th = tip.offsetHeight;
      var left = px + 14;
      if (left + tw > host.width) left = px - tw - 14;
      if (left < 0) left = Math.max(0, Math.min(host.width - tw, px - tw / 2));
      var top = py - th - 12;
      if (top < 0) top = py + 14;
      tip.style.left = left + 'px';
      tip.style.top = top + 'px';
      tip.classList.add('on');
      if (announce) live.textContent = d.date + ', ' + d.value + ', ' + d.more;
    }

    function hide() {
      index = -1;
      tip.classList.remove('on');
      tip.hidden = true;
      ring.classList.remove('on');
    }

    function nearest(event) {
      var box = svg.getBoundingClientRect();
      var x = (event.clientX - box.left) * width / box.width, y = (event.clientY - box.top) * height / box.height;
      var best = -1, bestDistance = Infinity;
      for (var i = 0; i < points.length; i++) {
        var dx = points[i].x - x, dy = points[i].y - y, distance = dx * dx + dy * dy;
        if (distance < bestDistance) { bestDistance = distance; best = i; }
      }
      return bestDistance <= 60 * 60 ? best : -1;
    }

    function onPointer(event) {
      var i = nearest(event);
      if (i < 0) hide(); else if (i !== index) show(i, false);
    }

    plot.addEventListener('pointermove', onPointer);
    plot.addEventListener('pointerdown', onPointer);
    plot.addEventListener('pointerleave', function (event) { if (event.pointerType !== 'touch') hide(); });
    plot.addEventListener('blur', hide);
    plot.addEventListener('keydown', function (event) {
      var next = index;
      if (event.key === 'ArrowRight' || event.key === 'ArrowDown') next = Math.min(points.length - 1, index + 1);
      else if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') next = index < 0 ? points.length - 1 : Math.max(0, index - 1);
      else if (event.key === 'Home') next = 0;
      else if (event.key === 'End') next = points.length - 1;
      else if (event.key === 'Escape') { hide(); return; }
      else return;
      event.preventDefault();
      show(next, true);
    });
  }

  var plots = document.querySelectorAll('.lc-plot');
  for (var i = 0; i < plots.length; i++) setup(plots[i]);
})();
