/* IMTC: interactive sky map with Aladin Lite (CDS, Strasbourg). The library and the images are loaded from the CDS
   servers only on this page; if they cannot be reached, the static maps below remain. Usage logging is switched off. */
(function () {
  'use strict';
  var holder = document.getElementById('aladin');
  var dataNode = document.getElementById('atlas-data');
  if (!holder || !dataNode) return;
  var objects = JSON.parse(dataNode.textContent);
  var message = document.getElementById('aladin-msg');
  var list = document.getElementById('atlas-list');
  var STYLE = {
    candidate: {color: '#4da3ff', shape: 'circle', name: 'Candidates'},
    nuclear: {color: '#ff8a3d', shape: 'rhomb', name: 'Candidates, possibly nuclear'},
    confirmed: {color: '#22d3a6', shape: 'square', name: 'Confirmed'}
  };
  var HOME = {ra: 60, dec: -25, fov: 360};
  var DEEP = holder.getAttribute('data-survey'), WIDE = holder.getAttribute('data-survey-wide') || DEEP;
  var aladin = null, layer = WIDE;

  function setLayer(id) {
    if (id === layer) return;
    layer = id;
    aladin.setBaseImageLayer(id);
  }

  function escapeHtml(text) {
    return String(text).replace(/[&<>"']/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]; });
  }

  function fail() {
    if (message) message.textContent = 'The interactive map could not be loaded (the CDS servers may be unreachable). The static maps below show the same positions.';
  }

  function start() {
    if (!window.A || !window.A.init) { fail(); return; }
    window.A.init.then(function () {
      if (message) message.remove();
      aladin = window.A.aladin(holder, {
        survey: WIDE, target: HOME.ra + ' ' + HOME.dec, fov: HOME.fov, projection: 'AIT', cooFrame: 'ICRS',
        showReticle: false, showCooGrid: false, gridOptions: {color: 'rgb(120, 140, 180)', opacity: 0.45, thickness: 1, labelSize: 12},
        showCooGridControl: true, showProjectionControl: false, showSimbadPointerControl: false, showShareControl: false,
        showContextMenu: false, showSettingsControl: false, showLayersControl: true, showFullscreenControl: true, showZoomControl: true,
        showStatusBar: false, log: false, samp: false
      });
      Object.keys(STYLE).forEach(function (cls) {
        var members = objects.filter(function (o) { return o.cls === cls; });
        if (!members.length) return;
        var catalog = window.A.catalog({name: STYLE[cls].name, color: STYLE[cls].color, shape: STYLE[cls].shape, sourceSize: 16, onClick: 'showPopup'});
        aladin.addCatalog(catalog);
        catalog.addSources(members.map(function (o) {
          return window.A.marker(o.ra, o.dec, {
            popupTitle: escapeHtml(o.designation),
            popupDesc: escapeHtml(o.kind) + ' · ' + escapeHtml(o.field) + '<br><a href="' + escapeHtml(o.url) + '">Open the object page</a>',
            useMarkerDefaultIcon: false
          });
        }));
      });
    }).catch(fail);
  }

  function goTo(name) {
    if (!aladin) return;
    var buttons = list.querySelectorAll('button');
    for (var i = 0; i < buttons.length; i++) buttons[i].removeAttribute('aria-current');
    if (name === null) { setLayer(WIDE); aladin.gotoRaDec(HOME.ra, HOME.dec); aladin.setFoV(HOME.fov); return; }
    for (var k = 0; k < objects.length; k++) {
      if (objects[k].name === name) {
        setLayer(DEEP);
        aladin.gotoRaDec(objects[k].ra, objects[k].dec);
        aladin.setFoV(0.05);
        var button = list.querySelector('button[data-name="' + name + '"]');
        if (button) button.setAttribute('aria-current', 'true');
        return;
      }
    }
  }

  list.addEventListener('click', function (event) {
    var button = event.target.closest('button');
    if (button) goTo(button.hasAttribute('data-home') ? null : button.getAttribute('data-name'));
  });

  var script = document.createElement('script');
  script.src = holder.getAttribute('data-script');
  script.charset = 'utf-8';
  script.onload = start;
  script.onerror = fail;
  document.head.appendChild(script);
})();
