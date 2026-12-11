// ============================================================================
// site.js — ported from sbryngelson/academic-website-template + a custom
// navbar toggle (replaces Bootstrap's collapse). Vanilla, no dependencies.
// ============================================================================

(function () {
  'use strict';

  // Prefix back to the site root; pages in team/ set data-root="../" on <body>.
  var ROOT = document.body.getAttribute('data-root') || '';

  // ----- Dark mode toggle -----
  var toggle = document.getElementById('darkModeToggle');
  var icon = document.getElementById('themeIcon');

  function updateIcon() {
    if (!icon) return;
    var theme = document.documentElement.getAttribute('data-bs-theme');
    icon.className = theme === 'dark' ? 'fa-solid fa-moon' : 'fa-solid fa-sun';
  }

  function currentTheme() {
    return document.documentElement.getAttribute('data-bs-theme') === 'dark' ? 'dark' : 'light';
  }

  function applyTheme(t) {
    document.documentElement.setAttribute('data-bs-theme', t === 'dark' ? 'dark' : 'light');
    updateIcon();
  }

  function storedTheme() {
    try { return localStorage.getItem('theme'); } catch (e) { return null; }
  }

  if (toggle) {
    updateIcon();
    toggle.addEventListener('click', function () {
      var next = currentTheme() === 'dark' ? 'light' : 'dark';
      applyTheme(next);
      try { localStorage.setItem('theme', next); } catch (e) {}
    });
  }

  // Pages restored by Back/Forward (bfcache) or open in other tabs keep their
  // old theme unless we re-sync from storage.
  window.addEventListener('pageshow', function () {
    var t = storedTheme();
    if (t && t !== currentTheme()) applyTheme(t);
  });
  window.addEventListener('storage', function (e) {
    if (e.key === 'theme' && e.newValue) applyTheme(e.newValue);
  });

  // Opened from disk (file://), browsers such as Safari and Firefox keep a
  // separate localStorage per file, so carry the choice in ?theme= on links
  // to other local pages.
  if (location.protocol === 'file:') {
    document.addEventListener('click', function (e) {
      var a = e.target.closest && e.target.closest('a[href]');
      if (!a || a.protocol !== 'file:' || !/\.html?$/i.test(a.pathname)) return;
      var url = new URL(a.href);
      url.searchParams.set('theme', currentTheme());
      a.href = url.href;
    }, true);
  }

  // ----- Mobile navbar toggle (replaces Bootstrap collapse) -----
  var navToggler = document.querySelector('.navbar-toggler');
  var navCollapse = document.getElementById('navbarNav');

  function closeNav() {
    if (!navCollapse) return;
    navCollapse.classList.remove('show');
    if (navToggler) navToggler.setAttribute('aria-expanded', 'false');
  }

  if (navToggler && navCollapse) {
    navToggler.addEventListener('click', function (e) {
      e.stopPropagation();
      var open = navCollapse.classList.toggle('show');
      navToggler.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
    navCollapse.addEventListener('click', function (e) {
      if (e.target.closest('.nav-link')) closeNav();
    });
    document.addEventListener('click', function (e) {
      if (navCollapse.classList.contains('show') &&
          !e.target.closest('.navbar')) closeNav();
    });
    window.addEventListener('resize', function () {
      if (window.innerWidth >= 768) closeNav();
    });
  }

  // ----- Publication BIB / abstract expand-collapse -----
  document.addEventListener('click', function (e) {
    var button = e.target.closest('[data-toggle-target]');
    if (!button) return;
    var target = document.getElementById(button.getAttribute('data-toggle-target'));
    if (target) target.classList.toggle('show');
  });

  // ----- Member page publication filter (search + year) -----
  (function () {
    var bar = document.querySelector('[data-member-pub-controls]');
    var list = document.querySelector('[data-member-pub-list]');
    if (!bar || !list) return;
    var input = bar.querySelector('input');
    var select = bar.querySelector('select');
    var counter = document.querySelector('[data-member-pub-count]');
    var kindBtns = document.querySelectorAll('.pub-kind-toggle[data-member-kind]');
    var kindsOn = { publication: true, abstract: true, other: true };  // all shown by default
    kindBtns.forEach(function (btn) {
      btn.addEventListener('click', function () {
        var k = btn.getAttribute('data-member-kind');
        kindsOn[k] = !kindsOn[k];
        btn.classList.toggle('active', kindsOn[k]);
        btn.setAttribute('aria-pressed', kindsOn[k] ? 'true' : 'false');
        apply();
      });
    });
    function apply() {
      var q = input.value.toLowerCase().trim();
      var yr = select.value;
      var entries = list.querySelectorAll('.pub-entry');
      var shown = 0, nPub = 0, nAbs = 0;
      var year = null;
      // entries follow their year header; track the current header's year
      Array.prototype.forEach.call(list.children, function (el) {
        if (el.classList.contains('pub-year')) {
          year = el.getAttribute('data-year') || 'none';
          return;
        }
        if (!el.classList.contains('pub-entry')) return;
        var kind = el.getAttribute('data-kind') || 'publication';
        var hit = !!kindsOn[kind] && (!yr || yr === year) &&
                  (!q || el.textContent.toLowerCase().indexOf(q) !== -1);
        el.style.display = hit ? '' : 'none';
        if (hit) { shown++; if (kind === 'abstract') nAbs++; else nPub++; }
      });
      list.querySelectorAll('.pub-year').forEach(function (h) {
        var any = false, el = h.nextElementSibling;
        while (el && !el.classList.contains('pub-year')) {
          if (el.classList.contains('pub-entry') && el.style.display !== 'none') { any = true; break; }
          el = el.nextElementSibling;
        }
        h.style.display = any ? '' : 'none';
      });
      if (counter) {
        var filtered = q || yr || Array.prototype.some.call(kindBtns, function (b) {
          return !kindsOn[b.getAttribute('data-member-kind')];
        });
        var parts = [];
        if (nPub) parts.push(nPub + (nPub === 1 ? ' publication' : ' publications'));
        if (nAbs) parts.push(nAbs + (nAbs === 1 ? ' abstract' : ' abstracts'));
        counter.textContent = filtered
          ? shown + ' of ' + entries.length + ' shown'
          : parts.join(' · ');
      }
    }
    input.addEventListener('input', apply);
    select.addEventListener('change', apply);
    apply();
  })();

  // ----- Publication filter (type toggles + text search) -----
  var searchInput = document.getElementById('pubSearch');
  var kindToggles = document.querySelectorAll('.pub-kind-toggle[data-kind]');
  var activeKinds = { publication: true };  // Abstracts / Other hidden by default

  function applyPubFilter() {
    var entries = document.querySelectorAll('.pub-entry[data-pub-searchable]');
    if (!entries.length) return;
    var query = searchInput ? searchInput.value.toLowerCase().trim() : '';
    var shown = 0, total = 0;
    entries.forEach(function (entry) {
      var kind = entry.getAttribute('data-kind') || 'publication';
      var kindOn = !!activeKinds[kind];
      if (kindOn) total++;
      var hit = kindOn && (!query || entry.textContent.toLowerCase().indexOf(query) !== -1);
      entry.style.display = hit ? '' : 'none';
      if (hit) shown++;
    });
    // hide year headers whose whole group is now empty
    document.querySelectorAll('.pub-year').forEach(function (h) {
      var any = false, el = h.nextElementSibling;
      while (el && !el.classList.contains('pub-year')) {
        if (el.classList.contains('pub-entry') && el.style.display !== 'none') { any = true; break; }
        el = el.nextElementSibling;
      }
      h.style.display = any ? '' : 'none';
    });
    var counter = document.getElementById('pubCount');
    if (counter) {
      counter.textContent = query
        ? shown + ' of ' + total + ' shown'
        : total + ' publications';
    }
  }

  if (searchInput) searchInput.addEventListener('input', applyPubFilter);
  kindToggles.forEach(function (btn) {
    btn.addEventListener('click', function () {
      var kind = btn.getAttribute('data-kind');
      if (activeKinds[kind]) { delete activeKinds[kind]; } else { activeKinds[kind] = true; }
      btn.classList.toggle('active');
      btn.setAttribute('aria-pressed', activeKinds[kind] ? 'true' : 'false');
      applyPubFilter();
    });
  });
  if (kindToggles.length) applyPubFilter();

  // ----- Copy BibTeX buttons -----
  document.querySelectorAll('.pub-collapse').forEach(function (collapse) {
    if (!collapse.id || collapse.id.indexOf('bib-') !== 0) return;
    var pre = collapse.querySelector('pre');
    if (!pre) return;
    var wrapper = document.createElement('div');
    wrapper.className = 'copy-wrapper';
    var btn = document.createElement('button');
    btn.className = 'copy-btn';
    btn.innerHTML = '<i class="fa-regular fa-copy"></i>';
    btn.title = 'Copy to clipboard';
    btn.addEventListener('click', function () {
      navigator.clipboard.writeText(pre.textContent.trim()).then(function () {
        btn.innerHTML = '<i class="fa-solid fa-check"></i>';
        btn.classList.add('copied');
        setTimeout(function () {
          btn.innerHTML = '<i class="fa-regular fa-copy"></i>';
          btn.classList.remove('copied');
        }, 2000);
      });
    });
    pre.parentNode.insertBefore(wrapper, pre);
    wrapper.appendChild(pre);
    wrapper.appendChild(btn);
  });

  // ----- Back to top -----
  var topBtn = document.createElement('button');
  topBtn.className = 'back-to-top';
  topBtn.innerHTML = '<i class="fa-solid fa-arrow-up"></i>';
  topBtn.setAttribute('aria-label', 'Back to top');
  document.body.appendChild(topBtn);
  topBtn.addEventListener('click', function () {
    window.scrollTo({ top: 0, behavior: 'smooth' });
  });

  // ----- Navbar scroll shadow -----
  var navbar = document.querySelector('.navbar');
  window.addEventListener('scroll', function () {
    if (navbar) navbar.classList.toggle('scrolled', window.scrollY > 10);
    topBtn.classList.toggle('visible', window.scrollY > 400);
  }, { passive: true });

  // ----- Fade-in on scroll -----
  var fadeElements = document.querySelectorAll('.fade-in-section');
  if (fadeElements.length && 'IntersectionObserver' in window) {
    // threshold 0: any sliver visible reveals it — a percentage threshold
    // never fires for elements taller than (100 / pct)% of the viewport.
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add('visible');
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0, rootMargin: '0px 0px -40px 0px' });
    fadeElements.forEach(function (el) { observer.observe(el); });
    // Safety net: anything still hidden after load (observer never fired,
    // e.g. layout quirks) gets revealed so content is never stuck invisible.
    window.addEventListener('load', function () {
      setTimeout(function () {
        fadeElements.forEach(function (el) {
          var r = el.getBoundingClientRect();
          if (r.top < window.innerHeight) el.classList.add('visible');
        });
      }, 200);
    });
  } else {
    fadeElements.forEach(function (el) { el.classList.add('visible'); });
  }

  // ----- Site search overlay (Cmd/Ctrl+K) -----
  var searchToggleBtn = document.getElementById('searchToggle');
  var searchOverlay = document.getElementById('searchOverlay');
  var searchInputEl = document.getElementById('searchInput');
  var searchResultsEl = document.getElementById('searchResults');
  var searchData = null;

  function openSearch() {
    if (!searchOverlay) return;
    searchOverlay.classList.add('open');
    setTimeout(function () { if (searchInputEl) searchInputEl.focus(); }, 80);
  }
  function closeSearch() {
    if (!searchOverlay) return;
    searchOverlay.classList.remove('open');
    if (searchInputEl) searchInputEl.value = '';
    if (searchResultsEl) searchResultsEl.innerHTML = '';
  }
  if (searchToggleBtn) searchToggleBtn.addEventListener('click', openSearch);
  if (searchOverlay) {
    searchOverlay.addEventListener('click', function (e) {
      if (e.target === searchOverlay) closeSearch();
    });
  }
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && searchOverlay && searchOverlay.classList.contains('open')) closeSearch();
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      if (searchOverlay && searchOverlay.classList.contains('open')) closeSearch();
      else openSearch();
    }
  });

  function loadSearchData(cb) {
    if (searchData) { cb(searchData); return; }
    fetch(ROOT + 'assets/search.json')
      .then(function (r) { return r.json(); })
      .then(function (d) { searchData = d; cb(d); })
      .catch(function () {
        if (searchResultsEl) searchResultsEl.innerHTML =
          '<div class="search-no-results">Could not load search index.</div>';
      });
  }
  function esc(s) {
    return s.replace(/[&<>"]/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c];
    });
  }
  function renderResults(query, data) {
    if (!query) { searchResultsEl.innerHTML = ''; return; }
    var q = query.toLowerCase();
    var matches = data.filter(function (item) {
      return item.title.toLowerCase().indexOf(q) !== -1 ||
             item.content.toLowerCase().indexOf(q) !== -1;
    });
    if (!matches.length) {
      searchResultsEl.innerHTML = '<div class="search-no-results">No results for &ldquo;' + esc(query) + '&rdquo;</div>';
      return;
    }
    searchResultsEl.innerHTML = matches.map(function (item) {
      return '<a href="' + ROOT + item.url + '" class="search-result-item">' +
        '<div class="search-result-title">' + esc(item.title) + '</div>' +
        '<div class="search-result-snippet">' + esc(item.content.substring(0, 150).trim()) + '&hellip;</div>' +
        '</a>';
    }).join('');
  }
  if (searchInputEl) {
    var debounceTimer;
    searchInputEl.addEventListener('input', function () {
      var query = this.value.trim();
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(function () {
        loadSearchData(function (data) { renderResults(query, data); });
      }, 150);
    });
  }

  // ----- News photo carousels (scroll-snap track + arrows + dots) -----
  document.querySelectorAll('[data-carousel]').forEach(function (box) {
    var track = box.querySelector('.carousel-track');
    var slides = track ? track.children : [];
    if (!track || slides.length < 2) return;
    var n = slides.length, cur = 0;
    function mk(tag, cls, label, text) {
      var el = document.createElement(tag);
      el.className = cls; el.setAttribute('aria-label', label);
      if (tag === 'button') el.type = 'button';
      if (text) el.textContent = text;
      return el;
    }
    var prev = mk('button', 'carousel-btn prev', 'Previous photo', '\u2039');
    var next = mk('button', 'carousel-btn next', 'Next photo', '\u203A');
    var dots = document.createElement('div'); dots.className = 'carousel-dots';
    var dotEls = [];
    for (var k = 0; k < n; k++) {
      (function (idx) {
        var d = mk('button', 'carousel-dot', 'Go to photo ' + (idx + 1));
        d.addEventListener('click', function () { go(idx); });
        dots.appendChild(d); dotEls.push(d);
      })(k);
    }
    function go(i) {
      cur = (i + n) % n;
      track.scrollTo({ left: cur * track.clientWidth, behavior: 'smooth' });
    }
    function sync() {
      cur = Math.round(track.scrollLeft / track.clientWidth);
      dotEls.forEach(function (d, i) { d.classList.toggle('active', i === cur); });
    }
    prev.addEventListener('click', function () { go(cur - 1); });
    next.addEventListener('click', function () { go(cur + 1); });
    track.addEventListener('scroll', function () { window.requestAnimationFrame(sync); });
    box.appendChild(prev); box.appendChild(next); box.appendChild(dots);
    sync();
  });

  // ----- News year tabs: filter the page to one year (#year-2022), "All" shows everything -----
  (function () {
    var nav = document.querySelector('[data-news-tabs]');
    if (!nav) return;
    var tabs = nav.querySelectorAll('.news-tab');
    var sections = document.querySelectorAll('.news-section');
    function show(year, updateUrl) {
      tabs.forEach(function (t) {
        var on = t.getAttribute('data-year') === year;
        t.classList.toggle('active', on);
        if (on) t.setAttribute('aria-current', 'true'); else t.removeAttribute('aria-current');
      });
      sections.forEach(function (s) {
        s.hidden = !(year === 'all' || s.getAttribute('data-year') === year);
      });
      if (updateUrl) {
        try { history.replaceState(null, '', year === 'all' ? location.pathname : '#year-' + year); } catch (e) {}
      }
    }
    tabs.forEach(function (t) {
      t.addEventListener('click', function (e) { e.preventDefault(); show(t.getAttribute('data-year'), true); });
    });
    var m = location.hash.match(/^#year-(\d{4})$/);
    if (m && document.querySelector('.news-section[data-year="' + m[1] + '"]')) show(m[1], false);

    // arrows: shown only while some years are scrolled out of view
    var wrap = nav.parentNode;
    var prev = wrap.querySelector('.news-tabs-arrow.prev');
    var next = wrap.querySelector('.news-tabs-arrow.next');
    function arrows() {
      if (!prev || !next) return;
      prev.hidden = nav.scrollLeft <= 2;
      next.hidden = nav.scrollLeft + nav.clientWidth >= nav.scrollWidth - 2;
    }
    function step(dir) { nav.scrollBy({ left: dir * Math.max(120, nav.clientWidth * 0.7), behavior: 'smooth' }); }
    if (prev && next) {
      prev.addEventListener('click', function () { step(-1); });
      next.addEventListener('click', function () { step(1); });
      nav.addEventListener('scroll', arrows, { passive: true });
      window.addEventListener('resize', arrows);
      window.addEventListener('load', arrows);
      if (window.ResizeObserver) new ResizeObserver(arrows).observe(nav);
      if (document.fonts && document.fonts.ready) document.fonts.ready.then(arrows);
      var active = nav.querySelector('.news-tab.active');
      if (active && active.offsetLeft + active.offsetWidth > nav.clientWidth) nav.scrollLeft = active.offsetLeft - 40;
      arrows();
    }
  })();

  // Alumni groups start collapsed on phones (tap a heading to expand).
  if (window.matchMedia && window.matchMedia('(max-width: 640px)').matches) {
    document.querySelectorAll('.alumni-section[open]').forEach(function (d) { d.removeAttribute('open'); });
  }
})();
