/* Publications page: regroup, filter and search the server-rendered list. */
(function () {
  'use strict';
  var root = document.getElementById('pub-groups');
  if (!root) return;

  var meta = JSON.parse(document.getElementById('pub-meta').textContent);
  var topics = meta.topics;
  var topicLabel = {};
  topics.forEach(function (t) { topicLabel[t.id] = t.label; });

  var pubs = Array.prototype.map.call(root.querySelectorAll('.pub'), function (el) {
    return {
      el: el,
      id: +el.getAttribute('data-id'),
      year: +el.getAttribute('data-year'),
      topics: el.getAttribute('data-topics').split(' '),
      journal: el.getAttribute('data-journal'),
      flags: el.getAttribute('data-flags'),
      text: el.getAttribute('data-search')
    };
  });
  var topicColor = {};
  Array.prototype.forEach.call(document.querySelectorAll('.tool-filters [data-topic]'), function (b) {
    topicColor[b.getAttribute('data-topic')] = b.style.getPropertyValue('--c');
  });

  var state = { group: 'year', layout: 'list', topic: null, featured: false, q: '' };
  var tools = document.getElementById('pub-tools');
  var count = document.getElementById('pub-count');
  var empty = document.getElementById('pub-empty');
  var search = document.getElementById('pub-search');

  function matches(p) {
    if (state.topic && p.topics.indexOf(state.topic) < 0) return false;
    if (state.featured && !/cover|press|highlight/.test(p.flags)) return false;
    if (state.q) {
      var words = state.q.split(/\s+/);
      for (var i = 0; i < words.length; i++) if (p.text.indexOf(words[i]) < 0) return false;
    }
    return true;
  }

  function groupsFor(list) {
    var out = [], map = {};
    function add(key, label, p, color) {
      if (!map[key]) { map[key] = { label: label, items: [], color: color }; out.push(map[key]); }
      map[key].items.push(p);
    }
    if (state.group === 'year') {
      list.forEach(function (p) {
        if (/preprint/.test(p.flags)) add('pre', 'Preprints', p); else add('y' + p.year, String(p.year), p);
      });
    } else if (state.group === 'topic') {
      // as in the CV's research summary, a paper is listed under every area it belongs to
      topics.forEach(function (t) {
        if (state.topic && t.id !== state.topic) return;
        list.forEach(function (p) {
          if (p.topics.indexOf(t.id) >= 0) add(t.id, t.label, p, topicColor[t.id]);
        });
      });
    } else {
      /* High-impact journals first, in the order of meta.journal_priority (each gets its own
         section even with one paper); then other journals with several papers; then the rest. */
      var n = {};
      pubs.forEach(function (p) { n[p.journal] = (n[p.journal] || 0) + 1; });
      var rank = {};
      (meta.journal_priority || []).forEach(function (name, i) { rank[name] = i; });
      var tier = function (p) { return rank[p.journal] !== undefined ? 0 : (n[p.journal] > 1 ? 1 : 2); };
      var sorted = list.slice().sort(function (a, b) {
        var ta = tier(a), tb = tier(b);
        if (ta !== tb) return ta - tb;
        if (ta === 0) return (rank[a.journal] - rank[b.journal]) || (b.id - a.id);
        if (ta === 1) return (n[b.journal] - n[a.journal]) || a.journal.localeCompare(b.journal) || (b.id - a.id);
        return b.id - a.id;
      });
      sorted.forEach(function (p) {
        if (tier(p) < 2) add(p.journal, p.journal, p); else add('~other', 'Other journals and books', p);
      });
    }
    return out;
  }

  function render() {
    var list = pubs.filter(matches);
    var frag = document.createDocumentFragment();
    var placed = {};
    groupsFor(list).forEach(function (g) {
      var sec = document.createElement('section');
      sec.className = 'pub-group';
      var h = document.createElement('h2');
      h.className = 'pub-group-title';
      if (g.color) {
        var dot = document.createElement('i');
        dot.className = 'dot';
        dot.style.setProperty('--c', g.color);
        h.appendChild(dot);
      }
      h.appendChild(document.createTextNode(g.label + ' '));
      var c = document.createElement('span');
      c.textContent = g.items.length;
      h.appendChild(c);
      var box = document.createElement('div');
      box.className = 'pub-list';
      g.items.forEach(function (p) {
        if (!placed[p.id]) { placed[p.id] = true; box.appendChild(p.el); return; }
        var copy = p.el.cloneNode(true);      /* second and later listings of the same paper */
        copy.removeAttribute('id');
        box.appendChild(copy);
      });
      sec.appendChild(h);
      sec.appendChild(box);
      frag.appendChild(sec);
    });
    root.textContent = '';
    root.appendChild(frag);
    root.setAttribute('data-layout', state.layout);
    empty.hidden = list.length > 0;
    count.textContent = list.length === pubs.length
      ? pubs.length + ' publications'
      : list.length + ' of ' + pubs.length + ' publications';
    press('[data-group]', 'data-group', state.group);
    press('[data-layout]', 'data-layout', state.layout);
    Array.prototype.forEach.call(tools.querySelectorAll('[data-topic]'), function (b) {
      b.setAttribute('aria-pressed', b.getAttribute('data-topic') === state.topic ? 'true' : 'false');
    });
    tools.querySelector('[data-flag]').setAttribute('aria-pressed', state.featured ? 'true' : 'false');
  }

  function press(sel, attr, value) {
    Array.prototype.forEach.call(tools.querySelectorAll('button' + sel), function (b) {
      b.setAttribute('aria-pressed', b.getAttribute(attr) === value ? 'true' : 'false');
    });
  }

  tools.addEventListener('click', function (e) {
    var b = e.target.closest('button');
    if (!b) return;
    if (b.hasAttribute('data-group')) state.group = b.getAttribute('data-group');
    else if (b.hasAttribute('data-layout')) state.layout = b.getAttribute('data-layout');
    else if (b.hasAttribute('data-topic')) {
      var t = b.getAttribute('data-topic');
      state.topic = state.topic === t ? null : t;
    } else if (b.hasAttribute('data-flag')) state.featured = !state.featured;
    else return;
    render();
    try { history.replaceState(null, '', state.topic ? '#topic-' + state.topic : '#by-' + state.group); } catch (err) { /* sandboxed */ }
  });

  search.addEventListener('input', function () {
    state.q = search.value.trim().toLowerCase();
    render();
  });

  document.getElementById('pub-reset').addEventListener('click', function () {
    state.topic = null; state.featured = false; state.q = ''; search.value = '';
    render();
  });

  /* topic chips inside a paper filter by that topic */
  root.addEventListener('click', function (e) {
    var chip = e.target.closest('.pub .chip[data-topic]');
    if (!chip) return;
    state.topic = chip.getAttribute('data-topic');
    render();
    tools.scrollIntoView({ block: 'start' });
  });

  /* deep links: #by-topic, #by-journal, #topic-alloys, #pub-55 */
  function fromHash() {
    if (!root.isConnected) return;
    var h = (location.hash || '').slice(1);
    var m;
    if ((m = /^by-(year|topic|journal)$/.exec(h))) { state.group = m[1]; render(); }
    else if ((m = /^topic-([a-z]+)$/.exec(h)) && topicLabel[m[1]]) {
      state.topic = m[1]; state.group = 'year'; state.featured = false; state.q = ''; search.value = ''; render();
      tools.scrollIntoView({ block: 'start' });
    } else if (/^pub-\d+$/.test(h)) {
      var el = document.getElementById(h);
      if (el) el.scrollIntoView({ block: 'center' });
    }
  }
  window.addEventListener('hashchange', fromHash);
  render();
  fromHash();
})();
