// Neon particle field: drifts, links nearby dots, reacts to the pointer.
// Right-click (or long-press on touch) on empty space sprays out more dots.
(function () {
  'use strict';
  var canvas = document.getElementById('bg-particles');
  if (!canvas || !canvas.getContext) return;
  var ctx = canvas.getContext('2d');
  var reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  var COLORS = [[0, 240, 255], [255, 43, 214], [57, 255, 20], [255, 230, 0], [160, 90, 255]];
  var LINK_DIST = 120;      // px: max distance for a connecting line
  var MOUSE_RADIUS = 140;   // px: pointer influence radius
  var MAX_EXTRA = 300;      // cap on right-click-added dots
  var BURST = 14;           // dots per right-click
  var w = 0, h = 0, dpr = 1, base = [], extra = [];
  var mouse = { x: -9999, y: -9999, active: false };

  function make(x, y, speed, angle) {
    var a = angle === undefined ? Math.random() * Math.PI * 2 : angle;
    var s = 0.15 + Math.random() * 0.35;
    var c = COLORS[(Math.random() * COLORS.length) | 0];
    return {
      x: x, y: y,
      vx: Math.cos(a) * (speed || s), vy: Math.sin(a) * (speed || s),
      bx: Math.cos(a) * s, by: Math.sin(a) * s,   // gentle drift it relaxes back to
      r: 1.2 + Math.random() * 1.8,
      c: c[0] + ',' + c[1] + ',' + c[2],
      born: performance.now()
    };
  }

  function resize() {
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    w = window.innerWidth; h = window.innerHeight;
    canvas.width = w * dpr; canvas.height = h * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    var target = Math.min(130, Math.round(w * h / 10000));
    while (base.length < target) base.push(make(Math.random() * w, Math.random() * h));
    base.length = target;
    if (reduced) draw();
  }

  function burst(x, y) {
    for (var i = 0; i < BURST; i++) {
      var a = (i / BURST) * Math.PI * 2 + Math.random() * 0.4;
      extra.push(make(x, y, 2.5 + Math.random() * 3, a));
    }
    if (extra.length > MAX_EXTRA) extra.splice(0, extra.length - MAX_EXTRA);
    if (reduced) draw();
  }

  function stepList(list) {
    for (var i = 0; i < list.length; i++) {
      var p = list[i];
      if (mouse.active) {
        var dx = p.x - mouse.x, dy = p.y - mouse.y, d2 = dx * dx + dy * dy;
        if (d2 < MOUSE_RADIUS * MOUSE_RADIUS && d2 > 0.01) {
          var d = Math.sqrt(d2), f = (1 - d / MOUSE_RADIUS) * 0.9;
          p.vx += dx / d * f; p.vy += dy / d * f;
        }
      }
      p.vx += (p.bx - p.vx) * 0.03; p.vy += (p.by - p.vy) * 0.03;
      p.x += p.vx; p.y += p.vy;
      if (p.x < -10) p.x = w + 10; else if (p.x > w + 10) p.x = -10;
      if (p.y < -10) p.y = h + 10; else if (p.y > h + 10) p.y = -10;
    }
  }

  function draw() {
    var all = base.concat(extra), n = all.length, now = performance.now();
    var i, j, p, q, dx, dy, d2, max2 = LINK_DIST * LINK_DIST, m2 = MOUSE_RADIUS * MOUSE_RADIUS * 1.6;
    ctx.clearRect(0, 0, w, h);
    ctx.globalCompositeOperation = 'lighter';
    ctx.lineWidth = 1;
    for (i = 0; i < n; i++) {
      p = all[i];
      for (j = i + 1; j < n; j++) {
        q = all[j]; dx = p.x - q.x; dy = p.y - q.y; d2 = dx * dx + dy * dy;
        if (d2 < max2) {
          ctx.strokeStyle = 'rgba(' + p.c + ',' + (0.22 * (1 - d2 / max2)).toFixed(3) + ')';
          ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(q.x, q.y); ctx.stroke();
        }
      }
      if (mouse.active) {
        dx = p.x - mouse.x; dy = p.y - mouse.y; d2 = dx * dx + dy * dy;
        if (d2 < m2) {
          ctx.strokeStyle = 'rgba(' + p.c + ',' + (0.4 * (1 - d2 / m2)).toFixed(3) + ')';
          ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(mouse.x, mouse.y); ctx.stroke();
        }
      }
    }
    for (i = 0; i < n; i++) {
      p = all[i];
      // new dots flash bright, then settle
      var fresh = Math.max(0, 1 - (now - p.born) / 800);
      ctx.fillStyle = 'rgba(' + p.c + ',' + (0.12 + 0.2 * fresh).toFixed(3) + ')';   // glow halo
      ctx.beginPath(); ctx.arc(p.x, p.y, p.r * (3 + 3 * fresh), 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = 'rgba(' + p.c + ',0.95)';
      ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2); ctx.fill();
    }
    ctx.globalCompositeOperation = 'source-over';
  }

  var running = false;
  function loop() {
    if (!running) return;
    stepList(base); stepList(extra); draw();
    requestAnimationFrame(loop);
  }
  function start() { if (!running && !reduced) { running = true; requestAnimationFrame(loop); } }
  function stop() { running = false; }

  function setPointer(x, y) { mouse.x = x; mouse.y = y; mouse.active = true; }
  window.addEventListener('mousemove', function (e) { setPointer(e.clientX, e.clientY); });
  window.addEventListener('mouseout', function (e) { if (!e.relatedTarget) mouse.active = false; });
  window.addEventListener('touchmove', function (e) { var t = e.touches[0]; if (t) setPointer(t.clientX, t.clientY); }, { passive: true });
  window.addEventListener('touchend', function () { mouse.active = false; });
  window.addEventListener('contextmenu', function (e) {
    // keep the normal menu on links, buttons, inputs and the project windows
    if (e.target.closest && e.target.closest('a, button, input, textarea, select, .win95')) return;
    e.preventDefault();
    burst(e.clientX, e.clientY);
  });
  window.addEventListener('resize', resize);
  document.addEventListener('visibilitychange', function () { document.hidden ? stop() : start(); });

  resize();
  if (reduced) draw(); else start();
})();
