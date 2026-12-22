/* La Polilla de Darwin · lámina interactiva de Biston betularia y botón de copiar el correo.
   Sin dependencias. Los textos están en el HTML: aquí no hay nada que traducir. */
(function () {
  'use strict';

  /* La lámina se dibuja al llegar a ella, no al cargar la página:
     así nadie paga por un dibujo que no ve y la animación se llega a ver. */
  var canvas = document.getElementById('polilla');
  if (canvas && canvas.getContext && window.Path2D) cuandoSeVea(canvas, lamina);
  copiarCorreo();

  function cuandoSeVea(el, hacer) {
    if (!('IntersectionObserver' in window)) { hacer(); return; }
    var ojo = new IntersectionObserver(function (entradas) {
      if (entradas.some(function (e) { return e.isIntersecting; })) { ojo.disconnect(); hacer(); }
    }, { rootMargin: '0px 0px -12% 0px' });
    ojo.observe(el);
  }

  function copiarCorreo() {
    var boton = document.getElementById('copiar-correo');
    var aviso = document.getElementById('aviso-copia');
    if (!boton || !aviso) return;
    var correo = boton.dataset.correo;
    function fallo() { aviso.textContent = boton.dataset.fallo + ' ' + correo + '.'; }
    boton.addEventListener('click', function () {
      if (!navigator.clipboard) { fallo(); return; }
      navigator.clipboard.writeText(correo).then(function () { aviso.textContent = boton.dataset.ok; }, fallo);
    });
  }

  /* ---------- Grabado de la polilla ---------- */
  function lamina() {
    var ctx = canvas.getContext('2d');
    var probe = document.createElement('canvas').getContext('2d');
    var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    function rng(seed) {
      return function () {
        seed |= 0; seed = seed + 0x6D2B79F5 | 0;
        var t = Math.imul(seed ^ seed >>> 15, 1 | seed);
        t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
        return ((t ^ t >>> 14) >>> 0) / 4294967296;
      };
    }
    var rand = rng(1859);

    var fore = new Path2D('M 6 -34 C 60 -70 160 -110 238 -96 C 236 -60 220 -20 196 8 C 140 16 60 14 8 4 Z');
    var hind = new Path2D('M 8 0 C 70 4 150 10 178 30 C 182 70 150 110 100 124 C 60 130 24 96 6 40 Z');

    function makeSpecks(path, x0, y0, x1, y1, n) {
      var out = [];
      while (out.length < n) {
        var x = x0 + rand() * (x1 - x0), y = y0 + rand() * (y1 - y0);
        if (probe.isPointInPath(path, x, y)) {
          out.push({ x: x, y: y, r: 0.5 + Math.pow(rand(), 2.2) * 2.4, light: rand() < 0.16 });
        }
      }
      return out;
    }
    var foreSpecks = makeSpecks(fore, 0, -110, 240, 20, 1100);
    var hindSpecks = makeSpecks(hind, 0, 0, 185, 130, 700);

    var bark = [];
    for (var i = 0; i < 90; i++) {
      bark.push({ x: rand(), y: rand(), w: 0.02 + rand() * 0.07, h: 0.6 + rand() * 1.6 });
    }

    function mix(a, b, t) { return a + (b - a) * t; }
    function rgb(a, b, t, alpha) {
      return 'rgba(' + Math.round(mix(a[0], b[0], t)) + ',' + Math.round(mix(a[1], b[1], t)) + ',' +
        Math.round(mix(a[2], b[2], t)) + ',' + (alpha == null ? 1 : alpha) + ')';
    }
    var PAPER = [231, 224, 205], SOOT = [70, 66, 58];
    var WING_L = [226, 219, 198], WING_D = [34, 32, 28];
    var INK_L = [43, 39, 33], INK_D = [150, 143, 126];

    function hatch(angle, spacing, extent, fraction, width) {
      var c = Math.cos(angle), s = Math.sin(angle);
      var n = Math.floor(extent / spacing);
      var limit = Math.floor((2 * n + 1) * fraction);
      ctx.lineWidth = width;
      ctx.beginPath();
      for (var k = -n, idx = 0; k <= n && idx < limit; k++, idx++) {
        var ox = -s * k * spacing, oy = c * k * spacing;
        ctx.moveTo(ox - c * extent, oy - s * extent);
        ctx.lineTo(ox + c * extent, oy + s * extent);
      }
      ctx.stroke();
    }

    function zig(points) {
      ctx.beginPath();
      ctx.moveTo(points[0], points[1]);
      for (var j = 2; j < points.length; j += 2) ctx.lineTo(points[j], points[j + 1]);
      ctx.stroke();
    }

    function drawWing(path, specks, m, p, s, isFore) {
      ctx.fillStyle = rgb(WING_L, WING_D, m);
      ctx.fill(path);
      ctx.save();
      ctx.clip(path);
      // sombreado en grabado
      ctx.strokeStyle = rgb(INK_L, INK_D, m, mix(0.28, 0.16, m));
      hatch(isFore ? -0.42 : 0.5, 3.4, 260, p, 0.7);
      ctx.save();
      ctx.beginPath(); ctx.arc(0, 0, 70, 0, Math.PI * 2); ctx.clip();
      ctx.strokeStyle = rgb(INK_L, INK_D, m, mix(0.22, 0.12, m));
      hatch(isFore ? 0.9 : -0.9, 3.2, 120, p, 0.6);
      ctx.restore();
      // motas
      var shown = Math.floor(specks.length * p);
      for (var k = 0; k < shown; k++) {
        var d = specks[k];
        var a = d.light ? m * 0.55 : (1 - m) * 0.9;
        if (a < 0.02) continue;
        ctx.fillStyle = d.light ? 'rgba(200,192,170,' + a + ')' : 'rgba(26,24,20,' + a + ')';
        ctx.beginPath(); ctx.arc(d.x, d.y, d.light ? d.r * 0.8 : d.r, 0, Math.PI * 2); ctx.fill();
      }
      // bandas dentadas de la forma typica
      ctx.strokeStyle = 'rgba(26,24,20,' + ((1 - m) * 0.75 * p) + ')';
      ctx.lineWidth = 1.6;
      ctx.lineJoin = 'round';
      if (isFore) {
        zig([74, -80, 66, -62, 76, -48, 64, -30, 72, -14, 60, 2, 66, 14]);
        zig([168, -104, 158, -84, 170, -66, 154, -48, 164, -30, 148, -12, 156, 4, 146, 16]);
      } else {
        zig([126, 14, 118, 34, 130, 52, 114, 70, 124, 88, 106, 104, 112, 122]);
      }
      // venas
      ctx.strokeStyle = rgb(INK_L, INK_D, m, 0.3 * p);
      ctx.lineWidth = 0.8;
      var ends = isFore ? [[236, -92], [228, -60], [214, -30], [198, 4], [150, 12]] : [[176, 32], [176, 66], [150, 106], [108, 122], [60, 118]];
      for (var e = 0; e < ends.length; e++) {
        ctx.beginPath(); ctx.moveTo(10, isFore ? -10 : 14);
        ctx.quadraticCurveTo(ends[e][0] * 0.5, ends[e][1] * 0.5 + (isFore ? -12 : 10), ends[e][0], ends[e][1]);
        ctx.stroke();
      }
      ctx.restore();
      ctx.strokeStyle = rgb(INK_L, INK_D, m, 0.9);
      ctx.lineWidth = 1.3;
      ctx.stroke(path);
    }

    function drawBody(m, p) {
      var fill = rgb([205, 197, 175], [28, 26, 22], m);
      var ink = rgb(INK_L, INK_D, m, 0.9);
      // antenas bipectinadas
      ctx.strokeStyle = ink; ctx.lineWidth = 1.1;
      for (var side = -1; side <= 1; side += 2) {
        var x0 = side * 4, y0 = -56, cx = side * 26, cy = -112, x1 = side * 72, y1 = -138;
        ctx.beginPath(); ctx.moveTo(x0, y0); ctx.quadraticCurveTo(cx, cy, x1, y1); ctx.stroke();
        ctx.lineWidth = 0.7;
        var steps = Math.floor(22 * p);
        for (var t = 1; t <= steps; t++) {
          var u = t / 24;
          var px = (1 - u) * (1 - u) * x0 + 2 * (1 - u) * u * cx + u * u * x1;
          var py = (1 - u) * (1 - u) * y0 + 2 * (1 - u) * u * cy + u * u * y1;
          var len = 7 * (1 - u * 0.8);
          ctx.beginPath();
          ctx.moveTo(px, py); ctx.lineTo(px + side * len * 0.4, py - len);
          ctx.moveTo(px, py); ctx.lineTo(px - side * len * 0.9, py - len * 0.5);
          ctx.stroke();
        }
        ctx.lineWidth = 1.1;
      }
      var parts = [[0, 40, 9, 52], [0, -24, 13, 21]];
      for (var q = 0; q < parts.length; q++) {
        var b = parts[q];
        ctx.beginPath(); ctx.ellipse(b[0], b[1], b[2], b[3], 0, 0, Math.PI * 2);
        ctx.fillStyle = fill; ctx.fill();
        ctx.save(); ctx.clip();
        ctx.strokeStyle = rgb(INK_L, INK_D, m, 0.35);
        ctx.lineWidth = 0.7;
        if (q === 0) {
          for (var r = -10; r < 95; r += 7) { ctx.beginPath(); ctx.moveTo(-12, r); ctx.quadraticCurveTo(0, r + 4, 12, r); ctx.stroke(); }
        } else {
          hatch(1.2, 2.6, 40, p, 0.6);
        }
        ctx.restore();
        ctx.beginPath(); ctx.ellipse(b[0], b[1], b[2], b[3], 0, 0, Math.PI * 2);
        ctx.strokeStyle = ink; ctx.lineWidth = 1.2; ctx.stroke();
      }
      ctx.beginPath(); ctx.arc(0, -50, 9, 0, Math.PI * 2);
      ctx.fillStyle = fill; ctx.fill(); ctx.strokeStyle = ink; ctx.stroke();
    }

    var state = { m: 0, p: reduceMotion ? 1 : 0 };

    function draw() {
      var dpr = Math.min(window.devicePixelRatio || 1, 2);
      var W = canvas.clientWidth, H = canvas.clientHeight;
      if (!W || !H) return;
      if (canvas.width !== Math.round(W * dpr) || canvas.height !== Math.round(H * dpr)) {
        canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
      }
      var m = state.m, p = state.p;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      // corteza
      ctx.fillStyle = rgb(PAPER, SOOT, m);
      ctx.fillRect(0, 0, W, H);
      for (var i = 0; i < bark.length; i++) {
        var b = bark[i];
        ctx.fillStyle = rgb([120, 112, 96], [30, 28, 24], m, 0.35);
        ctx.fillRect(b.x * W, b.y * H, b.w * W, b.h);
      }
      var grad = ctx.createRadialGradient(W / 2, H / 2, Math.min(W, H) * 0.2, W / 2, H / 2, Math.max(W, H) * 0.75);
      grad.addColorStop(0, 'rgba(0,0,0,0)');
      grad.addColorStop(1, 'rgba(0,0,0,' + mix(0.18, 0.35, m) + ')');
      ctx.fillStyle = grad; ctx.fillRect(0, 0, W, H);

      var s = Math.min(W / 540, H / 320);
      ctx.translate(W / 2, H / 2 + 6 * s);
      ctx.scale(s, s);
      for (var side = -1; side <= 1; side += 2) {
        ctx.save();
        ctx.scale(side, 1);
        drawWing(hind, hindSpecks, m, p, s, false);
        drawWing(fore, foreSpecks, m, p, s, true);
        ctx.restore();
      }
      drawBody(m, p);
    }

    function tween(key, to, ms, done) {
      var from = state[key];
      if (reduceMotion || ms === 0) { state[key] = to; draw(); if (done) done(); return; }
      var t0 = null;
      function step(ts) {
        if (t0 === null) t0 = ts;
        var k = Math.min((ts - t0) / ms, 1);
        var e = k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2;
        state[key] = from + (to - from) * e;
        draw();
        if (k < 1) requestAnimationFrame(step); else if (done) done();
      }
      requestAnimationFrame(step);
    }

    /* Forma clara (1848) u oscura (1895) */
    var botones = document.querySelectorAll('[data-forma]');
    var leyendas = document.querySelectorAll('[data-leyenda]');
    function elegir(forma) {
      botones.forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.forma === forma)); });
      leyendas.forEach(function (p) { p.hidden = p.dataset.leyenda !== forma; });
      canvas.setAttribute('aria-label', canvas.dataset[forma]);
      tween('m', forma === 'carbonaria' ? 1 : 0, 1100);
    }
    botones.forEach(function (b) { b.addEventListener('click', function () { elegir(b.dataset.forma); }); });

    var raf = null;
    window.addEventListener('resize', function () {
      if (raf) cancelAnimationFrame(raf);
      raf = requestAnimationFrame(draw);
    });
    draw();
    if (!reduceMotion) tween('p', 1, 1600);
  }
})();
