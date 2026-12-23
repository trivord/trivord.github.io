// Interactive page backgrounds with a toggle.
//   particles: a flowing stream of fine cyan dust; hover parts it, click and hold blasts it outward.
//   gravity:   circles orbiting the largest one; click to drop an asteroid, drag to aim and launch.
(function () {
  'use strict';
  var canvas = document.getElementById('bg-particles');
  if (!canvas || !canvas.getContext) return;
  var ctx = canvas.getContext('2d');
  var reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var COLORS = [[0, 240, 255], [255, 43, 214], [57, 255, 20], [255, 230, 0], [160, 90, 255]];
  var IGNORE = 'a, button, input, textarea, select, .win95, .bg-switch';
  var w = 0, h = 0, dpr = 1;
  var mouse = { x: -9999, y: -9999, active: false };

  function rgb(c) { return c[0] + ',' + c[1] + ',' + c[2]; }
  function pick(arr) { return arr[(Math.random() * arr.length) | 0]; }
  function rand(a, b) { return a + Math.random() * (b - a); }

  // =====================================================================
  // Scene 1: particle stream — thousands of fine cyan specks flowing along a
  // drifting wave, with a few glowing ribbons. Hovering parts the stream;
  // click and hold blasts it outward from the cursor.
  // =====================================================================
  var particles = (function () {
    var TINTS = ['0,214,255', '30,170,255', '110,236,255', '0,255,220', '200,248,255'];
    var TINT_WEIGHTS = [0.42, 0.25, 0.2, 0.09, 0.04];
    var MAX_JETS = 1800;
    var P = null, jets = [], glow = [], hold = null, boost = 0, simT = 0;

    function pickTint() {
      var r = Math.random(), acc = 0;
      for (var i = 0; i < TINTS.length; i++) { acc += TINT_WEIGHTS[i]; if (r < acc) return i; }
      return 0;
    }
    function tintOf(i, n) {
      var r = i / n, acc = 0;
      for (var t = 0; t < TINTS.length; t++) { acc += TINT_WEIGHTS[t]; if (r < acc) return t; }
      return TINTS.length - 1;
    }
    function gauss() { return (Math.random() + Math.random() + Math.random() - 1.5) * 1.15; }

    // soft glow stamp for the slightly larger specks
    function makeGlow() {
      glow = TINTS.map(function (c) {
        var s = document.createElement('canvas'); s.width = s.height = 16;
        var g = s.getContext('2d'), grad = g.createRadialGradient(8, 8, 0, 8, 8, 8);
        grad.addColorStop(0, 'rgba(' + c + ',0.9)'); grad.addColorStop(0.35, 'rgba(' + c + ',0.3)'); grad.addColorStop(1, 'rgba(' + c + ',0)');
        g.fillStyle = grad; g.fillRect(0, 0, 16, 16);
        return s;
      });
    }

    // the river's centre line and thickness at a given x
    function centre(x) { return h * 0.52 + h * 0.13 * Math.sin(x * 0.0038 + simT * 0.45) + h * 0.045 * Math.sin(x * 0.011 - simT * 0.8); }
    function spread(x) { return h * 0.13 * (0.75 + 0.35 * Math.sin(x * 0.0026 - simT * 0.3)); }

    function resize() {
      if (!glow.length) makeGlow();
      var n = Math.round(Math.min(4600, Math.max(1500, w * h / 240)));
      var old = P, keep = old ? Math.min(old.n, n) : 0;
      var q = { n: n, x: new Float32Array(n), y: new Float32Array(n), vx: new Float32Array(n), vy: new Float32Array(n),
                off: new Float32Array(n), spd: new Float32Array(n), a: new Float32Array(n), size: new Float32Array(n), tint: new Uint8Array(n) };
      for (var i = 0; i < n; i++) {
        if (i < keep) {
          q.x[i] = old.x[i]; q.y[i] = old.y[i]; q.vx[i] = old.vx[i]; q.vy[i] = old.vy[i];
          q.off[i] = old.off[i]; q.spd[i] = old.spd[i]; q.a[i] = old.a[i]; q.size[i] = old.size[i]; q.tint[i] = old.tint[i];
        } else {
          var x = Math.random() * w;
          q.off[i] = gauss() * (Math.random() < 0.1 ? 2.2 : 0.85);   // most hug the band, some stray wide
          q.x[i] = x; q.y[i] = centre(x) + q.off[i] * spread(x);
          q.spd[i] = 0.35 + Math.random() * 0.9;
          q.a[i] = 0.45 + Math.random() * 0.55;
          q.size[i] = Math.random() < 0.07 ? 2.6 + Math.random() * 2 : 1 + Math.random() * 1.3;
        }
        q.tint[i] = tintOf(i, n);
      }
      P = q;
    }

    function jet(x, y, a, s) {
      if (jets.length >= MAX_JETS) jets.shift();
      var life = 45 + Math.random() * 45;
      jets.push({ x: x, y: y, vx: Math.cos(a) * s, vy: Math.sin(a) * s, life: life, max: life,
                  size: 1.1 + Math.random() * 1.6, tint: pickTint() });
    }

    function step() {
      simT += 1 / 60;
      var q = P, mx = mouse.x, my = mouse.y, act = mouse.active;
      var held = !!hold;
      boost += ((held ? 1 : 0) - boost) * (held ? 0.12 : 0.03);
      var R = 130 + boost * 120, R2 = R * R, push = 0.9 + boost * 3.2;

      // holding the button keeps blasting jets of dust out of the cursor
      if (held) {
        for (var k = 0; k < 32; k++) jet(mx, my, Math.random() * 6.283, 4 + Math.random() * 13);
      }

      for (var i = 0; i < q.n; i++) {
        var x = q.x[i], y = q.y[i];
        // flow: drift right along the river, settle back onto its lane
        var ty = centre(x) + q.off[i] * spread(x);
        var fx = q.spd[i] * (1 + boost * 1.5), fy = (ty - y) * 0.025;
        if (act) {
          var dx = x - mx, dy = y - my, d2 = dx * dx + dy * dy;
          if (d2 < R2 && d2 > 0.01) {
            var d = Math.sqrt(d2), f = (1 - d / R) * push;
            q.vx[i] += dx / d * f; q.vy[i] += dy / d * f;
          }
        }
        // relax toward the flow, like the original particles easing back to their drift
        q.vx[i] += (fx - q.vx[i]) * 0.04; q.vy[i] += (fy - q.vy[i]) * 0.04;
        x += q.vx[i]; y += q.vy[i];
        if (x > w + 8) { x = -8; y = centre(x) + q.off[i] * spread(x); q.vx[i] = q.spd[i]; q.vy[i] = 0; }
        else if (x < -8) x = w + 8;
        if (y < -40) y = h + 40; else if (y > h + 40) y = -40;
        q.x[i] = x; q.y[i] = y;
      }

      for (var j = jets.length - 1; j >= 0; j--) {
        var p = jets[j];
        p.vx = p.vx * 0.95 + 0.04; p.vy *= 0.95;   // slow down, then get swept along with the stream
        p.x += p.vx; p.y += p.vy;
        if (--p.life <= 0) jets.splice(j, 1);
      }
    }

    function ribbons() {
      // a few luminous strands riding the wave, brightest toward the right
      var g = ctx.createLinearGradient(0, 0, w, 0);
      g.addColorStop(0, 'rgba(0,214,255,0)');
      g.addColorStop(0.4, 'rgba(0,214,255,0.12)');
      g.addColorStop(0.8, 'rgba(90,235,255,0.5)');
      g.addColorStop(1, 'rgba(200,250,255,0.85)');
      for (var k = 0; k < 4; k++) {
        ctx.beginPath();
        for (var x = -10; x <= w + 10; x += 10) {
          var y = centre(x) + h * 0.035 * Math.sin(x * 0.006 + simT * (0.9 + k * 0.25) + k * 1.9) + (k - 1.5) * h * 0.012;
          x < 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
        }
        ctx.strokeStyle = g;
        ctx.lineWidth = k === 1 ? 2 : 1;
        ctx.globalAlpha = 0.25 + 0.15 * boost; ctx.lineWidth += 5; ctx.stroke();   // soft glow pass
        ctx.globalAlpha = 0.8; ctx.lineWidth -= 5; ctx.stroke();
      }
    }

    function draw() {
      var q = P;
      ctx.globalCompositeOperation = 'lighter';
      ribbons();
      var lift = 1 + boost * 0.5;
      for (var t = 0, i = 0; t < TINTS.length; t++) {
        ctx.fillStyle = 'rgb(' + TINTS[t] + ')';
        for (; i < q.n && q.tint[i] === t; i++) {
          var s = q.size[i];
          ctx.globalAlpha = Math.min(1, q.a[i] * lift);
          if (s > 2.2) ctx.drawImage(glow[t], q.x[i] - s * 1.6, q.y[i] - s * 1.6, s * 3.2, s * 3.2);
          else ctx.fillRect(q.x[i] - s / 2, q.y[i] - s / 2, s, s);
        }
      }
      for (var j = 0; j < jets.length; j++) {
        var p = jets[j], k = p.life / p.max;
        ctx.globalAlpha = Math.min(1, k * 1.4);
        ctx.fillStyle = 'rgb(' + TINTS[p.tint] + ')';
        ctx.fillRect(p.x - p.size / 2, p.y - p.size / 2, p.size, p.size);
      }
      ctx.globalAlpha = 1;
      ctx.globalCompositeOperation = 'source-over';
    }

    return {
      hint: 'Hover to part the stream. Click and hold to blast it outward.',
      touchHint: 'Drag to part the stream. Press and hold to blast it outward.',
      start: function () { resize(); },
      resize: resize,
      frame: function () { step(); draw(); },
      down: function (x, y, id) { hold = { id: id }; mouse.x = x; mouse.y = y; mouse.active = true; return true; },
      up: function (id) { if (hold && hold.id === id) hold = null; },
      cancel: function () { hold = null; }
    };
  })();

  // =====================================================================
  // Scene 2: gravity — circles orbiting the largest circle, launchable asteroids
  // =====================================================================
  var gravity = (function () {
    var SOFT2 = 64;            // softening (px^2) so close passes don't explode
    var MAX_ASTEROIDS = 60;
    var bodies = [], flashes = [], star = null, GM = 1, targetPlanets = 6, lastRefill = 0;
    var aim = null;            // { x, y, px, py, id }

    function scaleS() { return Math.max(320, Math.min(w, h)); }
    // park the sun in open space: right side on wide screens, lower down on phones
    function home() { return { x: w >= 900 ? w * 0.68 : w / 2, y: w < 600 ? h * 0.74 : h / 2 }; }

    function orbitVel(x, y, factor) {
      var dx = x - star.x, dy = y - star.y, r = Math.sqrt(dx * dx + dy * dy) || 1;
      var v = Math.sqrt(GM / r) * (factor || 1);
      return { vx: -dy / r * v, vy: dx / r * v };   // counter-clockwise
    }

    function addPlanet(r, fadeIn) {
      var S = scaleS();
      var pr = rand(3, 11) * S / 700 + 2;
      var ang = Math.random() * Math.PI * 2;
      var x = star.x + Math.cos(ang) * r, y = star.y + Math.sin(ang) * r;
      var v = orbitVel(x, y, rand(0.94, 1.06));
      bodies.push({
        kind: 'planet', x: x, y: y, vx: v.vx, vy: v.vy, r: pr,
        m: star.m * 0.00035 * Math.pow(pr / 6, 3),
        c: rgb(pick(COLORS)), trail: [], born: fadeIn ? performance.now() : 0
      });
    }

    function start() {
      var S = scaleS();
      bodies = []; flashes = []; aim = null;
      var c = home();
      star = { kind: 'star', x: c.x, y: c.y, vx: 0, vy: 0, r: Math.min(40, Math.max(18, S * 0.05)), fixed: true, trail: [], c: '255,190,60' };
      GM = 0.77 * S;                      // ~1.6 px/frame orbital speed at 30% of the screen
      star.m = GM;
      bodies.push(star);
      targetPlanets = S < 500 ? 5 : 7;
      for (var i = 0; i < targetPlanets; i++) {
        var t = (i + 0.5) / targetPlanets;
        addPlanet(S * (0.13 + 0.34 * t) * rand(0.92, 1.08), false);
      }
      lastRefill = performance.now();
    }

    function resize() {
      if (!star) return start();
      var c = home(), dx = c.x - star.x, dy = c.y - star.y;
      for (var i = 0; i < bodies.length; i++) { bodies[i].x += dx; bodies[i].y += dy; bodies[i].trail.length = 0; }
    }

    function accel(b, list) {
      var ax = 0, ay = 0;
      for (var j = 0; j < list.length; j++) {
        var o = list[j];
        if (o === b || !o.m) continue;
        var dx = o.x - b.x, dy = o.y - b.y, d2 = dx * dx + dy * dy + SOFT2;
        var inv = o.m / (d2 * Math.sqrt(d2));
        ax += dx * inv; ay += dy * inv;
      }
      return [ax, ay];
    }

    function physics(hstep) {
      var i, b, a;
      var acc = [];
      for (i = 0; i < bodies.length; i++) acc.push(bodies[i].fixed ? null : accel(bodies[i], bodies));
      for (i = 0; i < bodies.length; i++) {
        b = bodies[i]; a = acc[i];
        if (!a) continue;
        b.vx += a[0] * hstep; b.vy += a[1] * hstep;
        b.x += b.vx * hstep; b.y += b.vy * hstep;
      }
      // collisions: smaller body is absorbed by the larger one
      for (i = bodies.length - 1; i >= 0; i--) {
        b = bodies[i];
        if (b.fixed) continue;
        for (var j = 0; j < bodies.length; j++) {
          var o = bodies[j];
          if (o === b || o.r < b.r) continue;
          var dx = o.x - b.x, dy = o.y - b.y;
          if (dx * dx + dy * dy < Math.pow(o.r + b.r * 0.5, 2)) {
            if (!o.fixed && b.m) {
              var M = o.m + b.m;
              o.vx = (o.vx * o.m + b.vx * b.m) / M; o.vy = (o.vy * o.m + b.vy * b.m) / M;
              o.m = M; o.r = Math.min(26, Math.cbrt(o.r * o.r * o.r + b.r * b.r * b.r));
            }
            flashes.push({ x: b.x, y: b.y, t: 0, c: b.c, r: b.r + 4 });
            bodies.splice(i, 1);
            break;
          }
        }
      }
      // drop anything that has flown far away
      var far = Math.max(w, h) * 2.5;
      for (i = bodies.length - 1; i >= 0; i--) {
        b = bodies[i];
        if (Math.abs(b.x - star.x) > far || Math.abs(b.y - star.y) > far) bodies.splice(i, 1);
      }
    }

    var tick = 0;
    function step(now) {
      physics(0.5); physics(0.5);
      tick++;
      if (tick % 2 === 0) {
        for (var i = 0; i < bodies.length; i++) {
          var b = bodies[i];
          if (b.fixed) continue;
          b.trail.push(b.x, b.y);
          var maxLen = b.kind === 'asteroid' ? 90 : 50;
          if (b.trail.length > maxLen) b.trail.splice(0, 2);
        }
      }
      // keep the system lively: replace lost planets now and then
      var planets = bodies.filter(function (b) { return b.kind === 'planet'; }).length;
      if (planets < targetPlanets && now - lastRefill > 4000) {
        addPlanet(scaleS() * rand(0.3, 0.46), true);
        lastRefill = now;
      }
    }

    function predict(x, y, vx, vy) {
      var pts = [], px = x, py = y;
      var ghost = { x: x, y: y };
      for (var k = 0; k < 150; k++) {
        ghost.x = px; ghost.y = py;
        var a = accel(ghost, bodies);
        vx += a[0]; vy += a[1]; px += vx; py += vy;
        if (k % 3 === 0) pts.push(px, py);
        var dx = px - star.x, dy = py - star.y;
        if (dx * dx + dy * dy < star.r * star.r) break;
      }
      return pts;
    }

    function launchVel() {
      var dx = aim.px - aim.x, dy = aim.py - aim.y, len = Math.sqrt(dx * dx + dy * dy);
      if (len < 6) return orbitVel(aim.x, aim.y, 1);           // a plain click: drop into orbit
      var speed = Math.min(len * 0.045, 14);
      return { vx: dx / len * speed, vy: dy / len * speed };
    }

    function drawTrail(b) {
      var t = b.trail, n = t.length / 2;
      if (n < 2) return;
      ctx.lineWidth = b.kind === 'asteroid' ? 1.2 : 1.5;
      for (var i = 1; i < n; i++) {
        ctx.strokeStyle = 'rgba(' + b.c + ',' + (0.35 * i / n).toFixed(3) + ')';
        ctx.beginPath(); ctx.moveTo(t[(i - 1) * 2], t[(i - 1) * 2 + 1]); ctx.lineTo(t[i * 2], t[i * 2 + 1]); ctx.stroke();
      }
      ctx.strokeStyle = 'rgba(' + b.c + ',0.35)';
      ctx.beginPath(); ctx.moveTo(t[t.length - 2], t[t.length - 1]); ctx.lineTo(b.x, b.y); ctx.stroke();
    }

    function draw(now) {
      var i, b;
      ctx.globalCompositeOperation = 'lighter';
      for (i = 0; i < bodies.length; i++) drawTrail(bodies[i]);

      // star glow
      var g = ctx.createRadialGradient(star.x, star.y, star.r * 0.3, star.x, star.y, star.r * 4);
      g.addColorStop(0, 'rgba(255,200,80,0.55)');
      g.addColorStop(0.35, 'rgba(255,120,40,0.18)');
      g.addColorStop(1, 'rgba(255,80,20,0)');
      ctx.fillStyle = g;
      ctx.beginPath(); ctx.arc(star.x, star.y, star.r * 4, 0, Math.PI * 2); ctx.fill();

      for (i = 0; i < bodies.length; i++) {
        b = bodies[i];
        if (b.fixed) continue;
        var fade = b.born ? Math.min(1, (now - b.born) / 1500) : 1;
        if (b.kind === 'planet') {
          ctx.fillStyle = 'rgba(' + b.c + ',' + (0.14 * fade).toFixed(3) + ')';
          ctx.beginPath(); ctx.arc(b.x, b.y, b.r * 2.4, 0, Math.PI * 2); ctx.fill();
        }
        ctx.fillStyle = 'rgba(' + b.c + ',' + (0.95 * fade).toFixed(3) + ')';
        ctx.beginPath(); ctx.arc(b.x, b.y, b.r, 0, Math.PI * 2); ctx.fill();
      }

      // flashes from impacts
      for (i = flashes.length - 1; i >= 0; i--) {
        var f = flashes[i]; f.t += 1;
        var k = f.t / 30;
        if (k >= 1) { flashes.splice(i, 1); continue; }
        ctx.strokeStyle = 'rgba(' + f.c + ',' + (0.8 * (1 - k)).toFixed(3) + ')';
        ctx.lineWidth = 2;
        ctx.beginPath(); ctx.arc(f.x, f.y, f.r + k * 26, 0, Math.PI * 2); ctx.stroke();
      }
      ctx.globalCompositeOperation = 'source-over';

      // star core drawn solid on top
      ctx.fillStyle = '#ffd24a';
      ctx.beginPath(); ctx.arc(star.x, star.y, star.r, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = 'rgba(255,255,230,0.85)';
      ctx.beginPath(); ctx.arc(star.x - star.r * 0.25, star.y - star.r * 0.25, star.r * 0.45, 0, Math.PI * 2); ctx.fill();

      if (aim) drawAim();
    }

    function drawAim() {
      var v = launchVel();
      // predicted path
      var pts = predict(aim.x, aim.y, v.vx, v.vy);
      ctx.fillStyle = 'rgba(230,235,255,0.55)';
      for (var i = 0; i < pts.length; i += 2) {
        ctx.beginPath(); ctx.arc(pts[i], pts[i + 1], 1.3, 0, Math.PI * 2); ctx.fill();
      }
      // arrow
      var dx = aim.px - aim.x, dy = aim.py - aim.y, len = Math.sqrt(dx * dx + dy * dy);
      if (len >= 6) {
        var ux = dx / len, uy = dy / len, power = Math.min(1, len * 0.045 / 14);
        var col = 'rgb(' + Math.round(0 + 255 * power) + ',' + Math.round(240 - 197 * power) + ',' + Math.round(255 - 41 * power) + ')';
        ctx.strokeStyle = col; ctx.fillStyle = col; ctx.lineWidth = 2.5;
        ctx.beginPath(); ctx.moveTo(aim.x, aim.y); ctx.lineTo(aim.px - ux * 10, aim.py - uy * 10); ctx.stroke();
        ctx.beginPath();
        ctx.moveTo(aim.px, aim.py);
        ctx.lineTo(aim.px - ux * 14 - uy * 7, aim.py - uy * 14 + ux * 7);
        ctx.lineTo(aim.px - ux * 14 + uy * 7, aim.py - uy * 14 - ux * 7);
        ctx.closePath(); ctx.fill();
      }
      // the held asteroid
      ctx.fillStyle = '#e6e9ff';
      ctx.beginPath(); ctx.arc(aim.x, aim.y, 3.5, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = 'rgba(230,233,255,0.5)'; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.arc(aim.x, aim.y, 9, 0, Math.PI * 2); ctx.stroke();
    }

    return {
      hint: 'Click to drop an asteroid. Click and drag to aim and launch it.',
      touchHint: 'Tap to drop an asteroid into orbit.',
      start: start,
      resize: resize,
      frame: function (now) { step(now); draw(now); },
      down: function (x, y, id) { aim = { x: x, y: y, px: x, py: y, id: id }; return true; },
      move: function (x, y, id) { if (aim && aim.id === id) { aim.px = x; aim.py = y; } },
      up: function (id) {
        if (!aim || aim.id !== id) return;
        var v = launchVel();
        bodies.push({ kind: 'asteroid', x: aim.x, y: aim.y, vx: v.vx, vy: v.vy, r: rand(2, 3.5), m: 0, c: '220,225,255', trail: [] });
        var count = 0;
        for (var i = bodies.length - 1; i >= 0; i--) {
          if (bodies[i].kind === 'asteroid' && ++count > MAX_ASTEROIDS) bodies.splice(i, 1);
        }
        aim = null;
      },
      cancel: function () { aim = null; }
    };
  })();

  // =====================================================================
  // Shared loop, input and toggle
  // =====================================================================
  var scenes = { particles: particles, gravity: gravity };
  var mode = 'particles';
  try { if (scenes[localStorage.getItem('bg-mode')]) mode = localStorage.getItem('bg-mode'); } catch (e) {}
  var scene = scenes[mode];
  var isTouch = window.matchMedia && window.matchMedia('(hover: none)').matches;

  function resize() {
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    w = window.innerWidth; h = window.innerHeight;
    canvas.width = w * dpr; canvas.height = h * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    scene.resize();
    if (reduced) render(performance.now());
  }

  function render(now) {
    ctx.clearRect(0, 0, w, h);
    scene.frame(now);
  }

  var running = false;
  function loop(now) {
    if (!running) return;
    render(now);
    requestAnimationFrame(loop);
  }
  function start() { if (!running && !reduced) { running = true; requestAnimationFrame(loop); } }
  function stop() { running = false; }

  // ---- toggle UI ----
  var hintEl = document.getElementById('bg-hint'), hintTimer;
  function showHint() {
    if (!hintEl) return;
    hintEl.textContent = isTouch ? scene.touchHint : scene.hint;
    hintEl.classList.add('show');
    clearTimeout(hintTimer);
    hintTimer = setTimeout(function () { hintEl.classList.remove('show'); }, 4500);
  }
  function setMode(m, fromUser) {
    if (!scenes[m]) return;
    if (scene.cancel) scene.cancel();
    mode = m; scene = scenes[m];
    try { localStorage.setItem('bg-mode', m); } catch (e) {}
    var btns = document.querySelectorAll('.bg-switch button');
    for (var i = 0; i < btns.length; i++) btns[i].setAttribute('aria-pressed', btns[i].getAttribute('data-bg') === m ? 'true' : 'false');
    scene.start();
    if (reduced) render(performance.now());
    if (fromUser) showHint();
  }
  var btns = document.querySelectorAll('.bg-switch button');
  for (var i = 0; i < btns.length; i++) {
    btns[i].addEventListener('click', function () { setMode(this.getAttribute('data-bg'), true); });
  }

  // ---- pointer input ----
  function ignored(t) { return t && t.closest && t.closest(IGNORE); }
  window.addEventListener('pointermove', function (e) {
    mouse.x = e.clientX; mouse.y = e.clientY; mouse.active = true;
    if (scene.move) scene.move(e.clientX, e.clientY, e.pointerId);
  });
  window.addEventListener('pointerdown', function (e) {
    if (e.button !== 0 || ignored(e.target) || !scene.down) return;
    if (scene.down(e.clientX, e.clientY, e.pointerId) && e.pointerType === 'mouse') e.preventDefault();  // no text selection while aiming
  });
  window.addEventListener('pointerup', function (e) {
    if (scene.up) scene.up(e.pointerId);
    if (e.pointerType !== 'mouse') mouse.active = false;
    if (reduced) render(performance.now());
  });
  window.addEventListener('pointercancel', function () { if (scene.cancel) scene.cancel(); mouse.active = false; });
  window.addEventListener('mouseout', function (e) { if (!e.relatedTarget) mouse.active = false; });
  window.addEventListener('touchmove', function (e) {
    var t = e.touches[0]; if (t) { mouse.x = t.clientX; mouse.y = t.clientY; mouse.active = true; }
  }, { passive: true });
  window.addEventListener('contextmenu', function (e) {
    if (ignored(e.target) || !scene.contextmenu) return;
    e.preventDefault();
    scene.contextmenu(e.clientX, e.clientY);
    if (reduced) render(performance.now());
  });
  window.addEventListener('resize', resize);
  document.addEventListener('visibilitychange', function () { document.hidden ? stop() : start(); });

  // ---- go ----
  resize();
  setMode(mode);
  start();
})();
