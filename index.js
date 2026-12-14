let ALL_POSTS = [];
    const HOME_LANGUAGE_KEY = 'bn-language';

    function setHomeLanguage(language) {
      const selected = language === 'hi-Latn' ? 'hi-Latn' : 'en';
      document.documentElement.lang = selected;
      document.querySelectorAll('[data-home-language]').forEach(button => {
        button.setAttribute('aria-pressed', String(button.dataset.homeLanguage === selected));
      });
      document.querySelectorAll('[data-en][data-hi]').forEach(element => {
        element.textContent = selected === 'hi-Latn' ? element.dataset.hi : element.dataset.en;
      });
      const search = document.getElementById('searchInput');
      search.placeholder = selected === 'hi-Latn' ? search.dataset.placeholderHi : search.dataset.placeholderEn;
      try { localStorage.setItem(HOME_LANGUAGE_KEY, selected); } catch (error) { console.warn('Could not save language preference.', error); }
    }

    document.querySelectorAll('[data-home-language]').forEach(button => {
      button.addEventListener('click', () => setHomeLanguage(button.dataset.homeLanguage));
    });
    let savedLanguage = 'en';
    try { savedLanguage = localStorage.getItem(HOME_LANGUAGE_KEY) === 'hi-Latn' ? 'hi-Latn' : 'en'; } catch (error) { console.warn('Could not read language preference.', error); }
    setHomeLanguage(savedLanguage);
    document.addEventListener('click', event => {
      const control = event.target.closest('[data-action]');
      if (!control) return;
      switch (control.dataset.action) {
        case 'reset': resetView(); break;
        case 'jobs': filterJobs(); break;
        case 'admit': filterAdmit(); break;
        case 'result': filterResult(); break;
        case 'category': filterCategory(control.dataset.category); break;
        case 'state': filterState(control.dataset.state); break;
        case 'quick-search': quickSearch(control.dataset.query); break;
        case 'menu-toggle': document.getElementById('mNav').classList.toggle('open'); break;
      }
    });
    document.getElementById('searchInput').addEventListener('input', handleSearch);

    function escapeHtml(value) {
      return String(value == null ? '' : value)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#039;');
    }

    function safePostLink(value) {
      const link = String(value == null ? '' : value);
      return /^posts\/[a-zA-Z0-9_-]+\.html$/.test(link) ? link : 'index.html';
    }

    function renderItem(p, idx) {
      const isNew = idx < 3 ? '<span class="tag-new">NEW</span>' : '';
      const lastDate = p.last_date && !/^(reference guide|check official notice|archived|exam & career guide)$/i.test(p.last_date)
        ? `Last Date: ${p.last_date}`
        : `Post Date: ${p.date || ''}`;
      return `<li>
        <a href="${escapeHtml(safePostLink(p.link))}">${escapeHtml(p.title)}</a>
        <div class="meta-row">
          ${isNew}
          <span class="tag-st">${escapeHtml(p.state || 'All India')}</span>
          <span>${escapeHtml(lastDate)}</span>
        </div>
      </li>`;
    }

    function renderQuickVacancies(items) {
      const container = document.getElementById('quickVacancies');
      const vacancies = items.filter(isJob).slice(0, 4);
      container.innerHTML = vacancies.length
        ? vacancies.map(post => `<a class="quick-vacancy" href="${escapeHtml(safePostLink(post.link))}">
            ${escapeHtml(post.title)}
            <small>${escapeHtml(post.state || 'All India')} · ${escapeHtml(post.date || 'Latest')}</small>
          </a>`).join('')
        : '<a class="quick-vacancy" href="index.html" data-action="jobs">Browse all government jobs</a>';
    }

    function fillBox(listId, cntId, items) {
      const ul = document.getElementById(listId);
      const cnt = document.getElementById(cntId);
      cnt.textContent = items.length;
      if (!items.length) {
        ul.innerHTML = '<li style="color:var(--muted);">No updates right now. Auto-updating soon...</li>';
        return;
      }
      ul.innerHTML = items.slice(0, 8).map((p, i) => renderItem(p, i)).join('');
    }

    function showFiltered(title, items) {
      document.getElementById('mNav').classList.remove('open');
      document.getElementById('mainGrid').style.display = 'none';
      const box = document.getElementById('searchResultsBox');
      box.classList.add('active');
      document.getElementById('srTitle').textContent = `${title} (${items.length})`;
      const ul = document.getElementById('srList');
      ul.innerHTML = items.length
        ? items.map((p, i) => renderItem(p, i)).join('')
        : '<li style="color:var(--muted);">No matching updates found.</li>';
    }

    function resetView() {
      document.getElementById('mNav').classList.remove('open');
      document.getElementById('searchInput').value = '';
      document.getElementById('searchResultsBox').classList.remove('active');
      document.getElementById('mainGrid').style.display = 'grid';
    }

    function isJob(p) {
      const c = (p.category || '').toLowerCase();
      return c.includes('job') || c.includes('bharti') || c.includes('recruit');
    }

    function isAdmit(p) {
      const c = (p.category || '').toLowerCase();
      const t = (p.title || '').toLowerCase();
      return c.includes('admit') || c.includes('hall ticket') || t.includes('admit card');
    }

    function isResult(p) {
      const c = (p.category || '').toLowerCase();
      const t = (p.title || '').toLowerCase();
      return c.includes('result') || c.includes('merit') || t.includes('result');
    }

    function filterJobs() { showFiltered('Latest Govt Jobs', ALL_POSTS.filter(isJob)); }
    function filterAdmit() { showFiltered('Admit Cards', ALL_POSTS.filter(isAdmit)); }
    function filterResult() { showFiltered('Exam Results', ALL_POSTS.filter(isResult)); }

    function filterCategory(cat) {
      const items = ALL_POSTS.filter(p => (p.category || '').toLowerCase() === cat.toLowerCase());
      showFiltered(cat, items);
    }

    function filterState(st) {
      const items = ALL_POSTS.filter(p => (p.state || '').toLowerCase().includes(st.toLowerCase()) || (p.title || '').toLowerCase().includes(st.toLowerCase()));
      showFiltered(`${st} Updates`, items);
    }

    function quickSearch(q) {
      document.getElementById('searchInput').value = q;
      handleSearch();
    }

    function handleSearch() {
      const q = document.getElementById('searchInput').value.trim().toLowerCase();
      if (!q) { resetView(); return; }
      const items = ALL_POSTS.filter(p =>
        (p.title || '').toLowerCase().includes(q) ||
        (p.org || '').toLowerCase().includes(q) ||
        (p.state || '').toLowerCase().includes(q) ||
        (p.category || '').toLowerCase().includes(q)
      );
      showFiltered(`Search: "${q}"`, items);
    }

    fetch('data/posts.json?v=' + Date.now())
      .then(r => r.json())
      .then(data => {
        ALL_POSTS = (data.posts || []).slice().sort((a, b) =>
          Date.parse(b.created_at || b.date || '') - Date.parse(a.created_at || a.date || '')
        );
        renderQuickVacancies(ALL_POSTS);
        if (ALL_POSTS.length) {
          const top = ALL_POSTS[0];
          document.getElementById('tickerBar').innerHTML = `🔥 Latest: <a href="${escapeHtml(safePostLink(top.link))}">${escapeHtml(top.title)}</a> &nbsp;|&nbsp; ⏱️ Updated: ${escapeHtml(data.last_updated || 'Today')}`;
        }
        fillBox('list-jobs', 'cnt-jobs', ALL_POSTS.filter(isJob));
        fillBox('list-admit', 'cnt-admit', ALL_POSTS.filter(isAdmit));
        fillBox('list-result', 'cnt-result', ALL_POSTS.filter(isResult));
        fillBox('list-raj', 'cnt-raj', ALL_POSTS.filter(p => (p.state || '').toLowerCase().includes('rajasthan') || (p.title || '').toLowerCase().includes('rajasthan') || (p.title || '').toLowerCase().includes('rpsc')));
        fillBox('list-guides', 'cnt-guides', ALL_POSTS.filter(p => p.category === 'Educational & Exam Guides'));
        fillBox('list-tender', 'cnt-tender', ALL_POSTS.filter(p => (p.category || '').includes('Tender')));
      })
      .catch(() => {
        document.getElementById('tickerBar').textContent = '⚠️ Unable to load live updates right now.';
      });
