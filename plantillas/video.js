/* Reproductor bajo demanda: YouTube no recibe nada hasta que alguien pulsa.
   Sin JavaScript, la miniatura y los capítulos siguen siendo enlaces a YouTube. */
(function () {
  'use strict';
  var caja = document.querySelector('.reproductor');
  if (!caja) return;
  function poner(segundo) {
    var f = document.createElement('iframe');
    f.src = 'https://www.youtube-nocookie.com/embed/' + caja.dataset.video + '?autoplay=1&rel=0&start=' + (segundo || 0);
    f.title = caja.dataset.titulo;
    f.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
    f.allowFullscreen = true;
    f.referrerPolicy = 'strict-origin-when-cross-origin';
    var marco = document.createElement('div');
    marco.className = 'reproductor';
    marco.dataset.video = caja.dataset.video;
    marco.dataset.titulo = caja.dataset.titulo;
    marco.appendChild(f);
    caja.replaceWith(marco);
    caja = marco;
    f.focus();
  }
  document.addEventListener('click', function (e) {
    if (e.ctrlKey || e.metaKey || e.shiftKey || e.button) return;
    var a = e.target.closest('a.reproductor, a[data-t]');
    if (!a) return;
    e.preventDefault();
    poner(a.dataset.t);
    if (a.dataset.t) caja.scrollIntoView({ block: 'center' });
  });
})();
