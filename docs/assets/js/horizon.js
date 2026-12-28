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

  function githubOgCard(url) {
    if (!url) return null;
    var m = url.match(/^https?:\/\/(?:www\.)?github\.com\/([^\/?#]+)\/([^\/?#]+)/i);
    if (!m) return null;
    var reserved = /^(trending|topics|explore|search|settings|orgs|users|features|marketplace|collections|events|sponsors|notifications|pulls|issues|about|pricing|enterprise|login|join)$/i;
    if (reserved.test(m[1])) return null;
    var repo = m[2].replace(/\.git$/i, '');
    return 'https://opengraph.githubassets.com/1/' + encodeURIComponent(m[1]) + '/' + encodeURIComponent(repo);
  }

  function openLightbox(images, startIndex) {
    var existing = document.querySelector('.hz-lightbox');
    if (existing) existing.remove();
    if (!images.length) return;

    var idx = Math.max(0, Math.min(images.length - 1, startIndex || 0));
    var overlay = document.createElement('div');
    overlay.className = 'hz-lightbox';
    overlay.setAttribute('role', 'dialog');
    overlay.setAttribute('aria-modal', 'true');

    var img = document.createElement('img');
    img.referrerPolicy = 'no-referrer';
    overlay.appendChild(img);

    var controls = document.createElement('div');
    controls.className = 'hz-lightbox__controls';
    var prevBtn = document.createElement('button');
    prevBtn.type = 'button';
    prevBtn.className = 'hz-lightbox__nav';
    prevBtn.textContent = '←';
    prevBtn.setAttribute('aria-label', '上一张');
    var counter = document.createElement('span');
    counter.className = 'hz-lightbox__counter';
    var nextBtn = document.createElement('button');
    nextBtn.type = 'button';
    nextBtn.className = 'hz-lightbox__nav';
    nextBtn.textContent = '→';
    nextBtn.setAttribute('aria-label', '下一张');
    controls.appendChild(prevBtn);
    controls.appendChild(counter);
    controls.appendChild(nextBtn);
    if (images.length > 1) {
      overlay.appendChild(controls);
    }

    function render() {
      var cur = images[idx];
      img.src = cur.src;
      img.alt = cur.alt || '';
      counter.textContent = (idx + 1) + ' / ' + images.length;
      prevBtn.disabled = idx <= 0;
      nextBtn.disabled = idx >= images.length - 1;
    }

    function close() {
      overlay.remove();
      document.removeEventListener('keydown', onKey);
    }

    function step(delta) {
      var next = idx + delta;
      if (next >= 0 && next < images.length) {
        idx = next;
        render();
      }
    }

    function onKey(ev) {
      if (ev.key === 'Escape') close();
      else if (ev.key === 'ArrowLeft') step(-1);
      else if (ev.key === 'ArrowRight') step(1);
    }

    prevBtn.addEventListener('click', function (ev) { ev.stopPropagation(); step(-1); });
    nextBtn.addEventListener('click', function (ev) { ev.stopPropagation(); step(1); });
    controls.addEventListener('click', function (ev) { ev.stopPropagation(); });
    img.addEventListener('click', function (ev) { ev.stopPropagation(); });
    overlay.addEventListener('click', close);
    document.addEventListener('keydown', onKey);

    render();
    document.body.appendChild(overlay);
  }

  function makeImageGallery(imageList, altFallback) {
    if (!imageList || !imageList.length) return null;

    var gallery = document.createElement('div');
    gallery.className = 'image-gallery';

    var row = document.createElement('div');
    row.className = 'img-row';
    gallery.appendChild(row);

    var controls = document.createElement('div');
    controls.className = 'gallery-controls';
    var prevBtn = document.createElement('button');
    prevBtn.type = 'button';
    prevBtn.className = 'gallery-btn gallery-prev';
    prevBtn.textContent = '←';
    prevBtn.setAttribute('aria-label', '上一张图片');
    var counter = document.createElement('span');
    counter.className = 'gallery-counter';
    var nextBtn = document.createElement('button');
    nextBtn.type = 'button';
    nextBtn.className = 'gallery-btn gallery-next';
    nextBtn.textContent = '→';
    nextBtn.setAttribute('aria-label', '下一张图片');
    controls.appendChild(prevBtn);
    controls.appendChild(counter);
    controls.appendChild(nextBtn);
    gallery.appendChild(controls);

    var currentIndex = 0;
    var isProgrammatic = false;
    var progTimer = null;

    function getSlides() {
      return Array.from(row.querySelectorAll('.img-slide'));
    }

    function updateState() {
      var slides = getSlides();
      var total = slides.length;
      if (total === 0) {
        gallery.remove();
        return;
      }
      if (currentIndex >= total) currentIndex = total - 1;
      if (currentIndex < 0) currentIndex = 0;

      var isMulti = total > 1;
      row.classList.toggle('is-multi', isMulti);
      controls.hidden = !isMulti;
      counter.textContent = (currentIndex + 1) + ' / ' + total;
      prevBtn.disabled = currentIndex <= 0;
      nextBtn.disabled = currentIndex >= total - 1;
    }

    function scrollToSlide(index) {
      var slides = getSlides();
      if (!slides.length) return;
      var clamped = Math.max(0, Math.min(slides.length - 1, index));
      currentIndex = clamped;
      updateState();

      var target = slides[clamped];
      var rowRect = row.getBoundingClientRect();
      var slideRect = target.getBoundingClientRect();
      var rawLeft = row.scrollLeft + (slideRect.left - rowRect.left) - (rowRect.width - slideRect.width) / 2;
      var maxLeft = Math.max(0, row.scrollWidth - row.clientWidth);
      var targetLeft = Math.max(0, Math.min(maxLeft, rawLeft));

      isProgrammatic = true;
      if (progTimer) clearTimeout(progTimer);
      progTimer = setTimeout(function () { isProgrammatic = false; }, 650);
      row.scrollTo({ left: targetLeft, behavior: 'smooth' });
    }

    imageList.forEach(function (src) {
      var slide = document.createElement('figure');
      slide.className = 'img-slide';
      var img = document.createElement('img');
      img.src = src;
      img.alt = altFallback || '';
      img.loading = 'lazy';
      img.referrerPolicy = 'no-referrer';
      img.addEventListener('error', function () {
        slide.remove();
        updateState();
      });
      img.addEventListener('click', function () {
        var liveSlides = getSlides();
        var liveImgs = liveSlides.map(function (s) {
          var im = s.querySelector('img');
          return { src: im.src, alt: im.alt };
        });
        var clickedIdx = liveSlides.indexOf(slide);
        openLightbox(liveImgs, Math.max(0, clickedIdx));
      });
      slide.appendChild(img);
      row.appendChild(slide);
    });

    prevBtn.addEventListener('click', function () {
      scrollToSlide(currentIndex - 1);
    });
    nextBtn.addEventListener('click', function () {
      scrollToSlide(currentIndex + 1);
    });

    if ('onscrollend' in row) {
      row.addEventListener('scrollend', function () {
        if (isProgrammatic) {
          if (progTimer) clearTimeout(progTimer);
          progTimer = setTimeout(function () { isProgrammatic = false; }, 80);
        }
      });
    }

    var scrollTimer = null;
    row.addEventListener('scroll', function () {
      if (isProgrammatic) return;
      if (scrollTimer) clearTimeout(scrollTimer);
      scrollTimer = setTimeout(function () {
        if (isProgrammatic) return;
        var slides = getSlides();
        if (!slides.length) return;
        var rowRect = row.getBoundingClientRect();
        var rowCenter = rowRect.left + rowRect.width / 2;
        var bestIdx = 0;
        var bestDist = Infinity;
        slides.forEach(function (s, i) {
          var sRect = s.getBoundingClientRect();
          var sCenter = sRect.left + sRect.width / 2;
          var d = Math.abs(sCenter - rowCenter);
          if (d < bestDist) {
            bestDist = d;
            bestIdx = i;
          }
        });
        if (bestIdx !== currentIndex) {
          currentIndex = bestIdx;
          updateState();
        }
      }, 120);
    }, { passive: true });

    updateState();
    return gallery;
  }

  function extractItemAnchor(el) {
    if (!el) return null;
    if (el.tagName === 'A' && el.id) return el.id;
    if (
      el.tagName === 'P' &&
      !el.textContent.trim() &&
      el.children.length === 1 &&
      el.firstElementChild.tagName === 'A' &&
      el.firstElementChild.id
    ) {
      return el.firstElementChild.id;
    }
    return null;
  }

  /* --- Transform Horizon Markdown Issue DOM into Editorial Briefing --- */
  function enhanceIssuePage() {
    var root = document.querySelector('.issue-content');
    if (!root) return;

    var scoreRe = /\s*⭐\ufe0f?\s*\d+(?:\.\d+)?\/10/g;

    // 1. Remove screening count blockquote (e.g. "从 51 条内容中筛选出 12 条重要资讯。")
    var firstQuote = root.querySelector(':scope > blockquote');
    if (firstQuote && /从\s*\d+\s*条内容中筛选出|From\s+\d+\s+items|已分析\s*\d+\s*条|Analyzed\s+\d+\s+items/i.test(firstQuote.textContent)) {
      var afterQuote = firstQuote.nextElementSibling;
      firstQuote.remove();
      if (afterQuote && afterQuote.tagName === 'HR') {
        afterQuote.remove();
      }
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
        var anchorId = extractItemAnchor(cursor);
        var isWrappedItem = Boolean(anchorId && cursor.nextElementSibling && cursor.nextElementSibling.tagName === 'H3');
        var isDirectH3 = cursor.tagName === 'H3';
        if (isWrappedItem || isDirectH3) {
          var anchorEl = isWrappedItem ? cursor : null;
          var h3 = isWrappedItem ? cursor.nextElementSibling : cursor;
          var resolvedId = anchorId || h3.id || ('item-' + (sIdx + 1) + '-' + Math.random().toString(36).slice(2, 6));
          var section = document.createElement('section');
          section.className = 'news-item';
          section.id = resolvedId;

          var headLink = h3.querySelector('a');
          var itemUrl = headLink ? headLink.getAttribute('href') : '';
          h3.innerHTML = h3.innerHTML.replace(scoreRe, '');
          h3.className = 'news-item__title';

          var num = anchorToNum[resolvedId];
          if (num) {
            itemUrlByNum[num] = itemUrl;
            var badge = document.createElement('a');
            badge.className = 'article-ref';
            badge.href = '#overview-' + num;
            badge.textContent = '#' + num;
            badge.title = '返回概览';
            h3.appendChild(badge);
          }

          var titleText = headLink ? headLink.textContent.trim() : h3.textContent.trim();
          tocSections.push({ id: section.id, title: titleText, isSection: false, num: num });

          // Collect siblings belonging to this item until next anchor/h2/h3/hr
          var children = [];
          var next = h3.nextElementSibling;
          while (
            next &&
            next.tagName !== 'H2' &&
            next.tagName !== 'H3' &&
            next.tagName !== 'HR' &&
            !(extractItemAnchor(next) && next.nextElementSibling && next.nextElementSibling.tagName === 'H3')
          ) {
            children.push(next);
            next = next.nextElementSibling;
          }

          section.appendChild(h3);

          var leadPromoted = false;
          var firstDetailSeen = false;
          var bodyWrap = document.createElement('div');
          bodyWrap.className = 'news-body';
          var itemImages = [];
          var seenImages = {};
          var relatedUrls = [];
          var seenUrls = {};

          function addImage(u) {
            if (!u || !/^https?:\/\//i.test(u) || seenImages[u]) return;
            seenImages[u] = true;
            itemImages.push(u);
          }

          function addRelatedUrl(u) {
            if (!u || !/^https?:\/\//i.test(u) || seenUrls[u]) return;
            seenUrls[u] = true;
            relatedUrls.push(u);
          }
          addRelatedUrl(itemUrl);

          children.forEach(function (el) {
            var text = el.textContent.trim();

            // Remove tag lines
            if (el.tagName === 'P' && /^(Tags|标签|Теги|الوسوم|Étiquettes)\s*:/.test(text)) {
              el.remove();
              return;
            }

            // Extract discussion link from source line, then drop source line
            if (el.tagName === 'P' && /^(rss|reddit|github|hackernews|hn|telegram|twitter|openbb|ossinsight|gdelt|google_news|bluesky)\s*·/i.test(text)) {
              el.querySelectorAll('a[href]').forEach(function (a) {
                addRelatedUrl(a.getAttribute('href'));
              });
              el.remove();
              return;
            }

            // Extract links from collapsible references, then drop <details>
            if (el.tagName === 'DETAILS') {
              el.querySelectorAll('a[href]').forEach(function (a) {
                addRelatedUrl(a.getAttribute('href'));
              });
              el.remove();
              return;
            }

            // Extract standalone or inline images into multi-image carousel
            if (el.tagName === 'P' && el.querySelector('img')) {
              var imgs = Array.from(el.querySelectorAll('img'));
              imgs.forEach(function (im) {
                addImage(im.getAttribute('src'));
                im.remove();
              });
              if (!el.textContent.trim()) {
                el.remove();
                return;
              }
            }

            // First paragraph -> rounded white lead callout card
            if (el.tagName === 'P' && !leadPromoted && !/^「/.test(text)) {
              var bq = document.createElement('blockquote');
              bq.className = 'lead-callout';
              bq.appendChild(el);
              section.appendChild(bq);
              leadPromoted = true;
              return;
            }

            // Clean Horizon block prefixes like **「详情」** / **「社区讨论」**
            if (el.tagName === 'P') {
              var leadStrongEl = el.firstElementChild;
              if (leadStrongEl && leadStrongEl.tagName === 'STRONG' && /^「[^」]+」$/.test(leadStrongEl.textContent.trim())) {
                var label = leadStrongEl.textContent.trim().slice(1, -1);
                if (/社区讨论|Discussion/i.test(label)) {
                  leadStrongEl.textContent = label + '：';
                  leadStrongEl.classList.add('discussion-label');
                  el.classList.add('discussion-note');
                } else if (!firstDetailSeen) {
                  leadStrongEl.remove();
                  if (el.firstChild && el.firstChild.nodeType === Node.TEXT_NODE) {
                    el.firstChild.textContent = el.firstChild.textContent.replace(/^\s+/, '');
                  }
                  firstDetailSeen = true;
                } else {
                  leadStrongEl.textContent = label + '：';
                }
              }
            }

            bodyWrap.appendChild(el);
          });

          if (bodyWrap.children.length) {
            section.appendChild(bodyWrap);
          }

          // Fallback GitHub OpenGraph card for legacy posts without embedded images
          if (!itemImages.length) {
            var ghCard = githubOgCard(itemUrl);
            if (ghCard) addImage(ghCard);
          }
          var galleryEl = makeImageGallery(itemImages, titleText);
          if (galleryEl) {
            section.appendChild(galleryEl);
          }

          // Image-2 style flat monospace Related Links list
          if (relatedUrls.length) {
            var linksWrap = document.createElement('div');
            linksWrap.className = 'event-related-links';
            var linksLabel = document.createElement('div');
            linksLabel.className = 'related-links-label';
            linksLabel.textContent = '相关链接：';
            linksWrap.appendChild(linksLabel);

            var linksUl = document.createElement('ul');
            relatedUrls.forEach(function (u) {
              var li = document.createElement('li');
              var a = document.createElement('a');
              a.href = u;
              a.target = '_blank';
              a.rel = 'noopener noreferrer';
              a.textContent = u;
              li.appendChild(a);
              linksUl.appendChild(li);
            });
            linksWrap.appendChild(linksUl);
            section.appendChild(linksWrap);
          }

          var insertTarget = anchorEl || h3;
          h2.parentNode.insertBefore(section, insertTarget);
          if (anchorEl) anchorEl.remove();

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
      // Always start with full article body visible; clear any stale persisted toggle.
      try { localStorage.removeItem('horizon-concise'); } catch (e) {}
      document.body.classList.remove('concise-mode');
      conciseBtn.setAttribute('aria-pressed', 'false');

      function updateConciseLabel(active) {
        var labelEl = conciseBtn.querySelector('.action-pill__text');
        if (labelEl) labelEl.textContent = active ? '全文' : '简洁';
        conciseBtn.setAttribute('title', active ? '展开正文详情' : '简洁模式（仅看导语）');
      }
      updateConciseLabel(false);

      conciseBtn.addEventListener('click', function () {
        var active = document.body.classList.toggle('concise-mode');
        conciseBtn.setAttribute('aria-pressed', active ? 'true' : 'false');
        updateConciseLabel(active);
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
