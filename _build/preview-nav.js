/* Preview builds only (python3 _build/build.py --preview DIR).
   A hosted preview is a single page, so links between pages are handled here:
   the target page is fetched and its nav, main and footer are swapped in. The live site does not load this file. */
(function () {
  'use strict';
  if (window.__em2Preview) return;
  window.__em2Preview = true;
  var PAGE = /^(index|research|facilities|film|publications|team|news|join|teaching)\.html(#[\w-]+)?$/;
  var current = 'index';

  function show(file, anchor) {
    return fetch(file).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.text();
    }).then(function (html) {
      var doc = new DOMParser().parseFromString(html, 'text/html');
      document.title = doc.title;
      document.body.className = doc.body.className;
      ['.nav', 'main', '.footer'].forEach(function (sel) {
        var now = document.querySelector(sel), next = doc.querySelector(sel);
        if (now && next) now.replaceWith(document.importNode(next, true));
      });
      current = file.replace('.html', '');
      try { history.replaceState(null, '', anchor || '#' + current); } catch (e) { /* sandboxed */ }
      Array.prototype.forEach.call(doc.querySelectorAll('script[src]'), function (s) {
        var src = s.getAttribute('src');
        if (/site\.js|preview-nav\.js/.test(src)) return;
        var el = document.createElement('script');
        el.src = src;
        document.body.appendChild(el);
      });
      if (window.EM2) window.EM2.init();
      var target = anchor && document.getElementById(anchor.slice(1));
      if (target) target.scrollIntoView(); else window.scrollTo(0, 0);
    }).catch(function () { /* leave the current page in place */ });
  }

  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a[href]');
    if (!a) return;
    var m = PAGE.exec(a.getAttribute('href'));
    if (!m) return;
    e.preventDefault();
    show(m[1] + '.html', m[2]);
  });

  function fromHash() {
    var name = (location.hash || '').slice(1);
    if (name !== current && PAGE.test(name + '.html')) show(name + '.html');
  }
  window.addEventListener('hashchange', fromHash);
  fromHash();
})();
