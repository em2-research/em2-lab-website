/* Home hero: a simulated 4D-STEM scan.
   A polycrystal is drawn as atomic columns. A probe rasters across it (or follows the pointer);
   the detector shows the diffraction pattern for the grain under the probe, and the probe leaves
   an orientation map behind it. Everything here is a simulation for illustration, not data. */
(function () {
  'use strict';
  var cv = document.getElementById('scan');
  var det = document.getElementById('nbed');
  if (!cv || !det || !cv.getContext) return;
  var hero = document.getElementById('hero');
  var ctx = cv.getContext('2d');
  var dctx = det.getContext('2d');
  var out = {
    pos: document.getElementById('r-pos'), grain: document.getElementById('r-grain'),
    rot: document.getElementById('r-rot'), strain: document.getElementById('r-strain'),
    bar: document.getElementById('scalebar')
  };
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  /* grains: seed position (fractions of the canvas), lattice rotation in degrees, map colour */
  var GRAINS = [
    { x: 0.50, y: 0.20, rot: 4.0,  hue: [245, 165, 36] },
    { x: 0.74, y: 0.62, rot: 21.5, hue: [70, 186, 198] },
    { x: 0.93, y: 0.18, rot: 38.0, hue: [224, 118, 150] },
    { x: 0.38, y: 0.78, rot: 13.0, hue: [128, 140, 232] },
    { x: 0.12, y: 0.34, rot: 47.5, hue: [138, 188, 110] },
    { x: 0.62, y: 0.98, rot: 30.5, hue: [226, 110, 84] }
  ];
  var NM_PER_SPACING = 0.25;         /* one atomic spacing drawn = 0.25 nm */
  var W = 0, H = 0, dpr = 1, a = 20; /* a: atomic spacing in CSS px */
  var lattice = document.createElement('canvas');
  var map = document.createElement('canvas');
  var mctx = map.getContext('2d');
  var probe = { x: 0, y: 0, tx: 0, ty: 0 };
  var lastPointer = -1e9, running = false, visible = true, scanY = 0;
  var panelEl = document.querySelector('.detector');
  var panel = { l: 1e9, t: 1e9, r: -1e9, b: -1e9 };   /* the detector card: the raster steers around it */

  function rowSpan(y) {               /* x range the raster covers on a given row */
    var x0 = W < 700 ? a : W * 0.5, x1 = W + a;
    if (y > panel.t - a * 1.6 && y < panel.b + a * 1.6) x1 = panel.l - a * 1.6;
    return x1 - x0 > a * 4 ? [x0, x1] : null;
  }
  function nextRow() {
    for (var i = 0; i < 60; i++) {
      scanY += a * 2.1;
      if (scanY > H - a * 1.5) scanY = a * 2.5;
      if (rowSpan(scanY)) return;
    }
  }

  function strainAt(x, y) {           /* smooth dilatation field, about ±2.5% */
    return 0.025 * Math.sin(x / 190 + 0.8) * Math.cos(y / 140 - 0.4);
  }
  function displace(x, y) {           /* displacement whose gradient is the field above */
    return [x - 0.025 * 190 * Math.cos(x / 190 + 0.8) * Math.cos(y / 140 - 0.4),
            y + 0.025 * 140 * Math.sin(x / 190 + 0.8) * Math.sin(y / 140 - 0.4)];
  }
  function nearest(x, y) {            /* nearest two grains, with gently curved boundaries */
    var wx = x + 14 * Math.sin(y / 70), wy = y + 14 * Math.sin(x / 90);
    var b = -1, d1 = 1e18, s = -1, d2 = 1e18;
    for (var i = 0; i < GRAINS.length; i++) {
      var dx = wx - GRAINS[i].x * W, dy = wy - GRAINS[i].y * H, d = dx * dx + dy * dy;
      if (d < d1) { s = b; d2 = d1; b = i; d1 = d; } else if (d < d2) { s = i; d2 = d; }
    }
    return { g: b, g2: s, edge: Math.sqrt(d2) - Math.sqrt(d1) };
  }
  function hash(i, j, k) {
    var n = Math.sin(i * 127.1 + j * 311.7 + k * 74.7) * 43758.5453;
    return n - Math.floor(n);
  }

  function sprite(r, alpha) {
    var s = document.createElement('canvas');
    var size = Math.ceil(r * 2 * dpr) + 2;
    s.width = s.height = size;
    var c = s.getContext('2d');
    var g = c.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
    g.addColorStop(0, 'rgba(255,246,228,' + alpha + ')');
    g.addColorStop(0.35, 'rgba(255,236,205,' + alpha * 0.55 + ')');
    g.addColorStop(1, 'rgba(255,230,190,0)');
    c.fillStyle = g;
    c.fillRect(0, 0, size, size);
    return s;
  }

  function build() {
    var rect = cv.getBoundingClientRect();
    W = Math.max(320, Math.round(rect.width));
    H = Math.max(240, Math.round(rect.height));
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    a = W < 700 ? 16 : 20;
    [cv, lattice, map].forEach(function (c) { c.width = W * dpr; c.height = H * dpr; });
    var lc = lattice.getContext('2d');
    var sprites = [sprite(a * 0.46, 0.5), sprite(a * 0.46, 0.72), sprite(a * 0.46, 0.98)];
    var half = sprites[0].width / 2;
    var reach = Math.ceil(Math.sqrt(W * W + H * H) / a) + 2;
    GRAINS.forEach(function (gr, gi) {
      var t = gr.rot * Math.PI / 180;
      var ax = a * Math.cos(t), ay = a * Math.sin(t);
      var bx = a * Math.cos(t + Math.PI / 3), by = a * Math.sin(t + Math.PI / 3);
      var ox = gr.x * W, oy = gr.y * H;
      for (var i = -reach; i <= reach; i++) {
        for (var j = -reach; j <= reach; j++) {
          var x = ox + i * ax + j * bx, y = oy + i * ay + j * by;
          if (x < -a || y < -a || x > W + a || y > H + a) continue;
          var n = nearest(x, y);
          if (n.g !== gi || n.edge < a * 0.32) continue;
          var p = displace(x, y);
          var s = sprites[Math.floor(hash(i, j, gi) * 3)];
          lc.drawImage(s, p[0] * dpr - half, p[1] * dpr - half);
        }
      }
    });
    mctx.clearRect(0, 0, map.width, map.height);
    if (out.bar) out.bar.style.setProperty('--bar', (2 / NM_PER_SPACING) * a + 'px');
    var cr = cv.getBoundingClientRect(), pr = panelEl ? panelEl.getBoundingClientRect() : null;
    if (pr) panel = { l: pr.left - cr.left, t: pr.top - cr.top, r: pr.right - cr.left, b: pr.bottom - cr.top };
    scanY = a * 2.5 - a * 2.1;
    nextRow();
    var span = rowSpan(scanY) || [W * 0.5, W];
    probe.x = probe.tx = span[0] + (span[1] - span[0]) * 0.3;
    probe.y = probe.ty = scanY;
    for (var px = span[0]; px <= probe.x; px += a * 0.5) paint(px, scanY);
    draw();
  }

  function paint(x, y) {              /* the orientation map the scan leaves behind */
    var n = nearest(x, y), c = GRAINS[n.g].hue, r = a * 1.9;
    var g = mctx.createRadialGradient(x * dpr, y * dpr, 0, x * dpr, y * dpr, r * dpr);
    g.addColorStop(0, 'rgba(' + c[0] + ',' + c[1] + ',' + c[2] + ',0.11)');
    g.addColorStop(1, 'rgba(' + c[0] + ',' + c[1] + ',' + c[2] + ',0)');
    mctx.fillStyle = g;
    mctx.fillRect((x - r) * dpr, (y - r) * dpr, 2 * r * dpr, 2 * r * dpr);
  }

  function spots(grain, weight, eps) { /* hexagonal diffraction pattern for one grain */
    var c = 110, g0 = 46 / (1 + eps), t0 = GRAINS[grain].rot * Math.PI / 180;
    var orders = [[g0, 0, 0.95], [g0 * Math.sqrt(3), Math.PI / 6, 0.5], [g0 * 2, 0, 0.3]];
    orders.forEach(function (o) {
      for (var k = 0; k < 6; k++) {
        var t = t0 + o[1] + k * Math.PI / 3;
        var x = c + o[0] * Math.cos(t), y = c + o[0] * Math.sin(t);
        if (Math.hypot(x - c, y - c) > 100) continue;
        var g = dctx.createRadialGradient(x, y, 0, x, y, 8.5);
        g.addColorStop(0, 'rgba(255,240,214,' + o[2] * weight + ')');
        g.addColorStop(0.7, 'rgba(245,165,36,' + o[2] * weight * 0.55 + ')');
        g.addColorStop(1, 'rgba(245,165,36,0)');
        dctx.fillStyle = g;
        dctx.beginPath(); dctx.arc(x, y, 8.5, 0, 6.3); dctx.fill();
      }
    });
  }

  function draw() {
    ctx.clearRect(0, 0, cv.width, cv.height);
    ctx.globalAlpha = 0.9;
    ctx.drawImage(map, 0, 0);
    ctx.globalAlpha = 1;
    ctx.drawImage(lattice, 0, 0);
    /* probe */
    var x = probe.x * dpr, y = probe.y * dpr, r = a * 1.25 * dpr;
    var glow = ctx.createRadialGradient(x, y, 0, x, y, r * 2.4);
    glow.addColorStop(0, 'rgba(255,214,140,0.30)');
    glow.addColorStop(1, 'rgba(255,214,140,0)');
    ctx.fillStyle = glow;
    ctx.fillRect(x - r * 2.4, y - r * 2.4, r * 4.8, r * 4.8);
    ctx.lineWidth = 2 * dpr;
    ctx.strokeStyle = 'rgba(255,196,92,1)';
    ctx.beginPath(); ctx.arc(x, y, r, 0, 6.3); ctx.stroke();
    ctx.lineWidth = 1.25 * dpr;
    ctx.strokeStyle = 'rgba(255,196,92,0.6)';
    ctx.beginPath();
    ctx.moveTo(x - r * 1.9, y); ctx.lineTo(x - r * 1.15, y);
    ctx.moveTo(x + r * 1.15, y); ctx.lineTo(x + r * 1.9, y);
    ctx.moveTo(x, y - r * 1.9); ctx.lineTo(x, y - r * 1.15);
    ctx.moveTo(x, y + r * 1.15); ctx.lineTo(x, y + r * 1.9);
    ctx.stroke();

    /* detector */
    var n = nearest(probe.x, probe.y), eps = strainAt(probe.x, probe.y);
    var mix = Math.max(0, Math.min(1, n.edge / (a * 1.6)));
    dctx.clearRect(0, 0, 220, 220);
    dctx.fillStyle = '#000';
    dctx.fillRect(0, 0, 220, 220);
    var halo = dctx.createRadialGradient(110, 110, 0, 110, 110, 105);
    halo.addColorStop(0, 'rgba(255,225,170,0.20)');
    halo.addColorStop(0.5, 'rgba(245,165,36,0.05)');
    halo.addColorStop(1, 'rgba(0,0,0,0)');
    dctx.fillStyle = halo;
    dctx.fillRect(0, 0, 220, 220);
    spots(n.g, 0.45 + 0.55 * mix, eps);
    if (mix < 1 && n.g2 >= 0) spots(n.g2, 0.55 * (1 - mix), eps);
    var core = dctx.createRadialGradient(110, 110, 0, 110, 110, 11);
    core.addColorStop(0, 'rgba(255,255,255,1)');
    core.addColorStop(0.6, 'rgba(255,236,200,0.9)');
    core.addColorStop(1, 'rgba(255,220,160,0)');
    dctx.fillStyle = core;
    dctx.beginPath(); dctx.arc(110, 110, 11, 0, 6.3); dctx.fill();

    if (out.pos) {
      out.pos.textContent = (probe.x / a * NM_PER_SPACING).toFixed(1) + ', ' + (probe.y / a * NM_PER_SPACING).toFixed(1) + ' nm';
      out.grain.textContent = mix < 0.35 && n.g2 >= 0 ? 'G' + (n.g + 1) + ' | G' + (n.g2 + 1) : 'G' + (n.g + 1);
      out.rot.textContent = GRAINS[n.g].rot.toFixed(1) + '°';
      out.strain.textContent = (eps >= 0 ? '+' : '−') + Math.abs(eps * 100).toFixed(2) + '%';
    }
  }

  var prev = 0;
  function frame(now) {
    if (!running) return;
    if (!cv.isConnected) { running = false; return; }
    var dt = Math.min(50, now - prev || 16); prev = now;
    if (now - lastPointer > 2600 && !reduce) {       /* idle: raster like a STEM scan */
      var span = rowSpan(scanY);
      if (!span) { nextRow(); span = rowSpan(scanY) || [0, W]; }
      probe.tx = Math.max(probe.tx, span[0]) + W / 7000 * dt;
      probe.ty = scanY;
      if (probe.tx > span[1]) {        /* fly back to the start of the next row without painting */
        nextRow();
        span = rowSpan(scanY) || [0, W];
        probe.x = probe.tx = span[0];
        probe.y = probe.ty = scanY;
      }
    }
    var k = 1 - Math.pow(0.001, dt / 260);
    var ox = probe.x, oy = probe.y;
    probe.x += (probe.tx - probe.x) * k;
    probe.y += (probe.ty - probe.y) * k;
    var steps = Math.max(1, Math.ceil(Math.hypot(probe.x - ox, probe.y - oy) / (a * 0.5)));
    for (var i = 1; i <= steps; i++) paint(ox + (probe.x - ox) * i / steps, oy + (probe.y - oy) * i / steps);
    draw();
    requestAnimationFrame(frame);
  }
  function start() {
    if (running || !visible || document.hidden) return;
    running = true; prev = 0;
    requestAnimationFrame(frame);
  }
  function stop() { running = false; }

  hero.addEventListener('pointermove', function (e) {
    var r = cv.getBoundingClientRect();
    if (e.clientY - r.top > r.height) return;
    probe.tx = e.clientX - r.left;
    probe.ty = Math.min(r.height, e.clientY - r.top);
    scanY = probe.ty;
    lastPointer = performance.now();
    start();
  });
  hero.addEventListener('pointerleave', function () { lastPointer = performance.now() - 1800; });

  var timer;
  window.addEventListener('resize', function () {
    clearTimeout(timer);
    timer = setTimeout(function () {
      if (!cv.isConnected) return;
      var r = cv.getBoundingClientRect();
      if (Math.round(r.width) !== W || Math.round(r.height) !== H) build();
    }, 180);
  });
  document.addEventListener('visibilitychange', function () { if (document.hidden) stop(); else start(); });
  if ('IntersectionObserver' in window) {
    new IntersectionObserver(function (entries) {
      visible = entries[0].isIntersecting;
      if (visible) start(); else stop();
    }).observe(hero);
  }

  build();
  if (!reduce) start();
})();
