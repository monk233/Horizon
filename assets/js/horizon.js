(function () {
  'use strict';

  function getPosts() {
    var el = document.getElementById('horizon-posts-data');
    if (!el) return [];
    try {
      return JSON.parse(el.textContent || '[]');
    } catch (e) {
      return [];
    }
  }

  /* --- Theme Switcher (warm / notion / dark / auto) --- */
  function setupThemeSwitcher() {
    var btn = document.getElementById('hz-theme-btn');
    var menu = document.getElementById('hz-theme-menu');
    if (!btn || !menu) return;

    function getCurrent() {
      return document.documentElement.getAttribute('data-theme') || 'warm';
    }

    function applyTheme(value) {
      document.documentElement.setAttribute('data-theme', value);
      try { localStorage.setItem('horizon-theme', value); } catch (e) {}
      menu.querySelectorAll('button[data-theme-value]').forEach(function (item) {
        var selected = item.getAttribute('data-theme-value') === value;
        item.classList.toggle('is-selected', selected);
        item.setAttribute('aria-checked', selected ? 'true' : 'false');
      });
    }

    applyTheme(getCurrent());

    btn.addEventListener('click', function (ev) {
      ev.stopPropagation();
      var open = menu.hidden;
      menu.hidden = !open;
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    });

    menu.addEventListener('click', function (ev) {
      var target = ev.target.closest('button[data-theme-value]');
      if (!target) return;
      applyTheme(target.getAttribute('data-theme-value'));
      menu.hidden = true;
      btn.setAttribute('aria-expanded', 'false');
    });

    document.addEventListener('click', function (ev) {
      if (!menu.hidden && !menu.contains(ev.target) && ev.target !== btn) {
        menu.hidden = true;
        btn.setAttribute('aria-expanded', 'false');
      }
    });
  }

  /* --- Sidebar Collapse & Mobile Drawer --- */
  function setupSidebar() {
    var collapseBtn = document.getElementById('hz-collapse');
    var mobileBtn = document.getElementById('hz-mobile-menu');
    var backdrop = document.getElementById('hz-backdrop');

    try {
      if (localStorage.getItem('horizon-sidebar-collapsed') === '1') {
        document.body.classList.add('sidebar-collapsed');
      }
    } catch (e) {}

    if (collapseBtn) {
      collapseBtn.addEventListener('click', function () {
        var collapsed = document.body.classList.toggle('sidebar-collapsed');
        try { localStorage.setItem('horizon-sidebar-collapsed', collapsed ? '1' : '0'); } catch (e) {}
      });
    }

    function closeMobile() {
      document.body.classList.remove('sidebar-open');
      document.body.classList.remove('toc-drawer-open');
      if (mobileBtn) mobileBtn.setAttribute('aria-expanded', 'false');
    }

    if (mobileBtn) {
      mobileBtn.addEventListener('click', function () {
        var open = document.body.classList.toggle('sidebar-open');
        mobileBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
      });
    }

    if (backdrop) {
      backdrop.addEventListener('click', closeMobile);
    }
  }

  /* --- Inline Monthly Calendar --- */
  function setupCalendar() {
    var container = document.getElementById('hz-calendar');
    if (!container) return;

    var posts = getPosts();
    var postMap = {};
    posts.forEach(function (p) {
      if (p.date && !postMap[p.date]) postMap[p.date] = p.url;
    });

    var currentDate = document.body.getAttribute('data-current-date') || '';
    var seedDate = currentDate || (posts[0] && posts[0].date) || new Date().toISOString().slice(0, 10);
    var parts = seedDate.split('-').map(Number);
    var viewYear = parts[0];
    var viewMonth = (parts[1] || 1) - 1;

    function pad(n) { return n < 10 ? '0' + n : '' + n; }

    function render() {
      var firstDay = new Date(viewYear, viewMonth, 1);
      var startOffset = (firstDay.getDay() + 6) % 7; // Monday start
      var daysInMonth = new Date(viewYear, viewMonth + 1, 0).getDate();

      var html = '' +
        '<div class="cal-header">' +
          '<button type="button" class="cal-nav" data-dir="-1" aria-label="上一月">‹</button>' +
          '<span class="cal-title">' + viewYear + ' 年 ' + (viewMonth + 1) + ' 月</span>' +
          '<button type="button" class="cal-nav" data-dir="1" aria-label="下一月">›</button>' +
        '</div>' +
        '<div class="cal-weekdays"><span>一</span><span>二</span><span>三</span><span>四</span><span>五</span><span>六</span><span>日</span></div>' +
        '<div class="cal-grid">';

      for (var i = 0; i < startOffset; i++) {
        html += '<span class="cal-day empty"></span>';
      }
      for (var d = 1; d <= daysInMonth; d++) {
        var key = viewYear + '-' + pad(viewMonth + 1) + '-' + pad(d);
        var url = postMap[key];
        var isCurrent = key === currentDate;
        if (url) {
          html += '<a class="cal-day has-post' + (isCurrent ? ' is-current' : '') + '" href="' + url + '">' + d + '</a>';
        } else {
          html += '<span class="cal-day">' + d + '</span>';
        }
      }
      html += '</div>';
      container.innerHTML = html;

      container.querySelectorAll('.cal-nav').forEach(function (nav) {
        nav.addEventListener('click', function () {
          var dir = parseInt(nav.getAttribute('data-dir'), 10);
          viewMonth += dir;
          if (viewMonth < 0) { viewMonth = 11; viewYear -= 1; }
          if (viewMonth > 11) { viewMonth = 0; viewYear += 1; }
          render();
        });
      });
    }

    render();
  }

  /* --- Transform Horizon Markdown Issue DOM into Editorial Briefing --- */
  function enhanceIssuePage() {
    var root = document.querySelector('.issue-content');
    if (!root) return;

    var scoreRe = /\s*⭐️\s*(\d+(?:\.\d+)?)\/10/g;

    // 1. Style intro summary blockquote
    var firstQuote = root.querySelector(':scope > blockquote');
    if (firstQuote) {
      firstQuote.classList.add('issue-meta-note');
    }

    // 2. Transform Horizon's initial TOC (<p><strong>Category</strong></p> + <ol>...</ol>) into "概览"
    var globalIndex = 0;
    var anchorToNum = {};
    var firstH2 = root.querySelector(':scope > h2');
    var overviewNodes = [];
    var walker = root.firstElementChild;
    while (walker && walker !== firstH2) {
      overviewNodes.push(walker);
      walker = walker.nextElementSibling;
    }

    var overviewGroups = [];
    for (var i = 0; i < overviewNodes.length; i++) {
      var node = overviewNodes[i];
      if (node.tagName === 'OL' && node.previousElementSibling) {
        var labelEl = node.previousElementSibling;
        var labelStrong = labelEl.querySelector('strong');
        var groupTitle = labelStrong ? labelStrong.textContent.trim() : '';
        var items = [];
        node.querySelectorAll(':scope > li').forEach(function (li) {
          var a = li.querySelector('a[href^="#"]');
          if (!a) return;
          globalIndex += 1;
          var href = a.getAttribute('href');
          var anchor = href.replace(/^#/, '');
          anchorToNum[anchor] = globalIndex;
          items.push({
            num: globalIndex,
            anchor: anchor,
            title: a.textContent.trim()
          });
        });
        if (items.length) {
          overviewGroups.push({
            title: groupTitle,
            items: items,
            labelEl: labelStrong ? labelEl : null,
            listEl: node
          });
        }
      }
    }

    // 3. Wrap each h3 news item into <section class="news-item">
    var itemUrlByNum = {};
    var h2List = Array.from(root.querySelectorAll(':scope > h2'));
    var tocSections = [];

    if (overviewGroups.length) {
      tocSections.push({ id: 'overview-top', title: '概览', isSection: true });
    }

    h2List.forEach(function (h2, sIdx) {
      if (!h2.id) h2.id = 'section-' + (sIdx + 1);
      var secTitle = h2.textContent.trim();
      tocSections.push({ id: h2.id, title: secTitle, isSection: true });

      var cursor = h2.nextElementSibling;
      while (cursor && cursor.tagName !== 'H2') {
        if (cursor.tagName === 'A' && cursor.id && cursor.nextElementSibling && cursor.nextElementSibling.tagName === 'H3') {
          var anchorEl = cursor;
          var h3 = cursor.nextElementSibling;
          var section = document.createElement('section');
          section.className = 'news-item';
          section.id = anchorEl.id;

          var headLink = h3.querySelector('a');
          var itemUrl = headLink ? headLink.getAttribute('href') : '';
          var rawScore = null;
          var scoreMatch = h3.innerHTML.match(/⭐️\s*(\d+(?:\.\d+)?)\/10/);
          if (scoreMatch) rawScore = scoreMatch[1];
          h3.innerHTML = h3.innerHTML.replace(scoreRe, '');
          h3.className = 'news-item__title';

          var num = anchorToNum[anchorEl.id];
          if (num) {
            itemUrlByNum[num] = itemUrl;
            var badge = document.createElement('a');
            badge.className = 'article-ref';
            badge.href = '#overview-' + num;
            badge.textContent = '#' + num;
            badge.title = '返回概览';
            h3.appendChild(badge);
          }
          if (rawScore) {
            var sp = document.createElement('span');
            sp.className = 'score-pill';
            sp.textContent = rawScore;
            h3.appendChild(sp);
          }

          var titleText = headLink ? headLink.textContent.trim() : h3.textContent.trim();
          tocSections.push({ id: section.id, title: titleText, isSection: false, num: num });

          // Collect siblings belonging to this item until next anchor/h2/h3/hr
          var children = [];
          var next = h3.nextElementSibling;
          while (next && next.tagName !== 'H2' && next.tagName !== 'H3' && next.tagName !== 'HR' && !(next.tagName === 'A' && next.id && next.nextElementSibling && next.nextElementSibling.tagName === 'H3')) {
            children.push(next);
            next = next.nextElementSibling;
          }

          section.appendChild(h3);

          var leadPromoted = false;
          var bodyWrap = document.createElement('div');
          bodyWrap.className = 'news-body';

          children.forEach(function (el) {
            var text = el.textContent.trim();
            if (el.tagName === 'P' && !leadPromoted && !/^(Tags|标签|rss|reddit|github|hackernews|hn|telegram|twitter|openbb|gdelt|google_news|bluesky)\s*·/i.test(text) && !/^「/.test(text)) {
              var bq = document.createElement('blockquote');
              bq.className = 'lead-callout';
              bq.appendChild(el);
              section.appendChild(bq);
              leadPromoted = true;
              return;
            }
            if (el.tagName === 'P' && /^(Tags|标签|Теги|الوسوم|Étiquettes)\s*:/.test(text)) {
              el.classList.add('tag-line');
              bodyWrap.appendChild(el);
              return;
            }
            if (el.tagName === 'P' && /^(rss|reddit|github|hackernews|hn|telegram|twitter|openbb|ossinsight|gdelt|google_news|bluesky)\s*·/i.test(text)) {
              el.classList.add('source-line');
              section.appendChild(el);
              return;
            }
            if (el.tagName === 'DETAILS') {
              el.open = true;
              bodyWrap.appendChild(el);
              return;
            }
            bodyWrap.appendChild(el);
          });

          if (bodyWrap.children.length) {
            section.appendChild(bodyWrap);
          }

          h2.parentNode.insertBefore(section, anchorEl);
          anchorEl.remove();

          if (next && next.tagName === 'HR') {
            next.classList.add('item-divider');
            cursor = next.nextElementSibling;
          } else {
            cursor = next;
          }
          continue;
        }
        cursor = cursor.nextElementSibling;
      }
    });

    // 4. Render clean Overview card at top
    if (overviewGroups.length) {
      var overviewSection = document.createElement('section');
      overviewSection.className = 'overview-section';
      overviewSection.id = 'overview-top';

      var oh = document.createElement('h2');
      oh.className = 'overview-heading';
      oh.textContent = '概览';
      overviewSection.appendChild(oh);

      overviewGroups.forEach(function (g) {
        var wrap = document.createElement('div');
        wrap.className = 'overview-group';
        if (g.title) {
          var gt = document.createElement('h3');
          gt.className = 'overview-group-title';
          gt.textContent = g.title;
          wrap.appendChild(gt);
        }
        var ul = document.createElement('ul');
        ul.className = 'overview-list';
        g.items.forEach(function (item) {
          var li = document.createElement('li');
          li.id = 'overview-' + item.num;

          var titleLink = document.createElement('a');
          titleLink.className = 'overview-link';
          titleLink.href = '#' + item.anchor;
          titleLink.textContent = item.title;
          li.appendChild(titleLink);

          if (itemUrlByNum[item.num]) {
            var ext = document.createElement('a');
            ext.className = 'overview-ext';
            ext.href = itemUrlByNum[item.num];
            ext.target = '_blank';
            ext.rel = 'noopener noreferrer';
            ext.title = '打开原文';
            ext.textContent = '↗';
            li.appendChild(ext);
          }

          var ref = document.createElement('a');
          ref.className = 'article-ref';
          ref.href = '#' + item.anchor;
          ref.textContent = '#' + item.num;
          li.appendChild(ref);

          ul.appendChild(li);
        });
        wrap.appendChild(ul);
        overviewSection.appendChild(wrap);

        if (g.labelEl && g.labelEl.parentNode) g.labelEl.remove();
        if (g.listEl && g.listEl.parentNode) g.listEl.remove();
      });

      var insertBefore = firstH2 || root.firstChild;
      // Remove extra leading HR before firstH2 if present
      var firstHr = root.querySelector(':scope > hr');
      if (firstHr && firstH2 && (firstHr.compareDocumentPosition(firstH2) & Node.DOCUMENT_POSITION_FOLLOWING)) {
        root.insertBefore(overviewSection, firstHr);
      } else {
        root.insertBefore(overviewSection, insertBefore);
      }
    }

    // 5. Build Sticky Right-Hand TOC
    var tocNav = document.getElementById('hz-toc-list');
    if (tocNav && tocSections.length) {
      tocSections.forEach(function (entry) {
        var link = document.createElement('a');
        link.className = 'toc-link ' + (entry.isSection ? 'is-section' : 'is-item');
        link.href = '#' + entry.id;
        link.textContent = (entry.num ? '#' + entry.num + ' ' : '') + entry.title;
        link.addEventListener('click', function () {
          document.body.classList.remove('toc-drawer-open');
        });
        tocNav.appendChild(link);
      });

      if ('IntersectionObserver' in window) {
        var linkMap = {};
        tocNav.querySelectorAll('a').forEach(function (a) {
          linkMap[a.getAttribute('href').slice(1)] = a;
        });
        var observer = new IntersectionObserver(function (entries) {
          entries.forEach(function (entry) {
            if (entry.isIntersecting) {
              Object.keys(linkMap).forEach(function (k) {
                linkMap[k].classList.remove('is-active');
              });
              var active = linkMap[entry.target.id];
              if (active) active.classList.add('is-active');
            }
          });
        }, { rootMargin: '-15% 0px -70% 0px' });

        tocSections.forEach(function (entry) {
          var target = document.getElementById(entry.id);
          if (target) observer.observe(target);
        });
      }
    }
  }

  /* --- Top-right Reading Actions (TOC & Concise Mode) --- */
  function setupReadingActions() {
    var tocBtn = document.getElementById('hz-toc-toggle');
    var mobileTocBtn = document.getElementById('hz-mobile-toc');
    var tocClose = document.getElementById('hz-toc-close');
    var layout = document.getElementById('hz-layout');
    var conciseBtn = document.getElementById('hz-concise-toggle');

    function toggleToc() {
      if (window.innerWidth <= 900) {
        document.body.classList.toggle('toc-drawer-open');
      } else if (layout) {
        layout.classList.toggle('toc-hidden');
      }
    }

    if (tocBtn) tocBtn.addEventListener('click', toggleToc);
    if (mobileTocBtn) mobileTocBtn.addEventListener('click', toggleToc);
    if (tocClose) {
      tocClose.addEventListener('click', function () {
        document.body.classList.remove('toc-drawer-open');
      });
    }

    if (conciseBtn) {
      try {
        if (localStorage.getItem('horizon-concise') === '1') {
          document.body.classList.add('concise-mode');
          conciseBtn.setAttribute('aria-pressed', 'true');
        }
      } catch (e) {}

      conciseBtn.addEventListener('click', function () {
        var active = document.body.classList.toggle('concise-mode');
        conciseBtn.setAttribute('aria-pressed', active ? 'true' : 'false');
        try { localStorage.setItem('horizon-concise', active ? '1' : '0'); } catch (e) {}
      });
    }
  }

  /* --- Reading Progress Bar --- */
  function setupProgressBar() {
    var bar = document.getElementById('hz-progress');
    if (!bar) return;

    function update() {
      var scrollTop = window.scrollY || document.documentElement.scrollTop;
      var docHeight = document.documentElement.scrollHeight - document.documentElement.clientHeight;
      var ratio = docHeight > 0 ? Math.min(1, Math.max(0, scrollTop / docHeight)) : 0;
      bar.style.transform = 'scaleX(' + ratio + ')';
    }

    window.addEventListener('scroll', update, { passive: true });
    update();
  }

  document.addEventListener('DOMContentLoaded', function () {
    setupThemeSwitcher();
    setupSidebar();
    setupCalendar();
    enhanceIssuePage();
    setupReadingActions();
    setupProgressBar();
  });
})();
