/* (EM)² Lab: shared behaviour for every page. No dependencies. */
(function () {
  'use strict';
  function each(sel, fn, root) { Array.prototype.forEach.call((root || document).querySelectorAll(sel), fn); }

  /* figures that fail to load (for example an old externally hosted image) are removed, not left broken */
  function dropBroken(img) {
    if (img.closest('.cover-art')) { img.remove(); return; }   /* the styled cover tile underneath shows instead */
    var holder = img.closest('.pub-fig, .news-fig, .plate');
    if (!holder) return;
    var pub = holder.closest('.pub');
    if (pub) pub.classList.remove('has-fig');
    var figs = holder.parentElement;
    holder.remove();
    if (figs && figs.classList.contains('news-figs') && !figs.children.length) figs.remove();
  }

  /* ---- bound once, on the document ---- */
  document.addEventListener('error', function (e) {
    if (e.target && e.target.tagName === 'IMG') dropBroken(e.target);
  }, true);

  var box = document.getElementById('lightbox');
  if (box && typeof box.showModal === 'function') {
    var boxImg = box.querySelector('img');
    var boxCap = box.querySelector('figcaption');
    document.addEventListener('click', function (e) {
      var t = e.target.closest('[data-zoom]');
      if (!t || box.open) return;
      boxImg.src = t.getAttribute('data-zoom');
      boxImg.alt = (t.querySelector('img') || {}).alt || '';
      boxCap.textContent = t.getAttribute('data-caption') || '';
      box.showModal();
    });
    box.addEventListener('click', function (e) {
      if (e.target === box || e.target.closest('.lightbox-close')) box.close();
    });
  }

  document.addEventListener('click', function (e) {          /* long author lists: click to expand */
    var a = e.target.closest('.pub-authors');
    if (a) a.classList.toggle('open');
  });

  /* ---- bound to the elements of the current page ---- */
  function init() {
    var toggle = document.querySelector('.nav-toggle');
    var links = document.getElementById('nav-links');
    if (toggle && links) {
      toggle.addEventListener('click', function () {
        var open = links.classList.toggle('open');
        toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      });
    }

    each('img', function (img) {
      if (img.complete && img.naturalWidth === 0 && img.getAttribute('src')) dropBroken(img);
    });

    each('.fig[data-hover]', function (fig) {                /* research figures with an animation */
      var img = fig.querySelector('img');
      var still = img.getAttribute('src');
      fig.addEventListener('pointerenter', function (e) {
        if (e.pointerType === 'mouse') img.src = fig.getAttribute('data-hover');
      });
      fig.addEventListener('pointerleave', function () { img.src = still; });
    });

    each('.portrait[data-alt]', function (p) {               /* team portraits: second photo on hover, focus or tap */
      p.tabIndex = 0;
      function ensure() {
        if (p.querySelector('.alt')) return;
        var alt = new Image();
        alt.className = 'alt';
        alt.alt = '';
        alt.src = p.getAttribute('data-alt');
        p.appendChild(alt);
      }
      p.addEventListener('pointerenter', ensure);
      p.addEventListener('focus', ensure);
      p.addEventListener('click', function () { ensure(); p.classList.toggle('flip'); });
    });

    var sw = document.getElementById('news-switch');          /* news page: lab news or press coverage */
    if (sw) {
      var panels = { lab: document.getElementById('panel-lab'), press: document.getElementById('press') };
      var show = function (name) {
        panels.lab.hidden = name !== 'lab';
        panels.press.hidden = name !== 'press';
        each('button', function (b) { b.setAttribute('aria-pressed', b.getAttribute('data-panel') === name ? 'true' : 'false'); }, sw);
      };
      sw.addEventListener('click', function (e) {
        var b = e.target.closest('button[data-panel]');
        if (b) show(b.getAttribute('data-panel'));
      });
      show(location.hash === '#press' ? 'press' : 'lab');
    }

    var filters = document.getElementById('news-filters');   /* news filter */
    if (filters) {
      filters.addEventListener('click', function (e) {
        var btn = e.target.closest('[data-cat]');
        if (!btn) return;
        var cat = btn.getAttribute('data-cat');
        each('[data-cat]', function (b) { b.setAttribute('aria-pressed', b === btn ? 'true' : 'false'); }, filters);
        each('.news-year', function (year) {
          var shown = 0;
          each('.news-item', function (item) {
            var on = cat === 'all' || item.getAttribute('data-cat') === cat;
            item.hidden = !on;
            if (on) shown++;
          }, year);
          year.hidden = shown === 0;
        });
      });
    }
  }

  // The home-page film link carries the viewer's explicit request to play.
  function playFilm(stage, autoplay) {
    if (!stage || stage.querySelector('iframe')) return;
    var id = stage.getAttribute('data-youtube');
    if (!/^[A-Za-z0-9_-]{11}$/.test(id || '')) return;
    var player = document.createElement('iframe');
    player.title = '(EM)² Lab — From campus to atom';
    player.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
    player.allowFullscreen = true;
    player.referrerPolicy = 'strict-origin-when-cross-origin';
    player.src = 'https://www.youtube-nocookie.com/embed/' + id + '?autoplay=' + (autoplay === false ? '0' : '1') + '&playsinline=1&rel=0';
    stage.replaceChildren(player);
    stage.classList.add('is-playing');
    if (autoplay !== false) player.focus();
  }
  document.addEventListener('click', function (e) {
    var btn = e.target.closest ? e.target.closest('.film-play') : null;
    if (btn) playFilm(btn.closest('.film-stage'));
  });
  if (document.body.classList.contains('page-facilities')) {
    playFilm(document.querySelector('.film-stage'), false);
  }
  if (new URLSearchParams(location.search).get('play') === '1') {
    playFilm(document.querySelector('.film-stage'));
  }

  window.EM2 = { init: init };
  init();
})();
