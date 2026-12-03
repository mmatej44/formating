/* Formats – file manager UI. */
(function () {
  'use strict';

  const { UI, ui, bigIcon, kindOf, esc, NAMES } = window.Icons;
  const TOKEN = window.APP_TOKEN;
  const $ = (s, el = document) => el.querySelector(s);

  // ------------------------------------------------------------- API ----
  async function call(method, path, body) {
    const res = await fetch(path, {
      method,
      headers: { 'Content-Type': 'application/json', 'X-Token': TOKEN },
      body: body ? JSON.stringify(body) : undefined,
    });
    let data = {};
    try { data = await res.json(); } catch (_) { /* empty body */ }
    if (!res.ok) throw new Error(data.error || `Chyba ${res.status}`);
    return data;
  }
  const api = { get: (p) => call('GET', p), post: (p, b) => call('POST', p, b || {}) };

  const THUMB_EXT = new Set(('jpg png webp gif bmp tiff ico heic avif tga jp2 dib pdf svg epub xps oxps cbz fb2 mobi ' +
    'mp4 mkv avi mov webm wmv flv m4v mpg 3gp mts m2ts ogv f4v mp3 flac m4a ogg opus wma').split(' '));
  const thumbUrl = (it, s = 256) =>
    `/api/thumb?p=${encodeURIComponent(it.path)}&m=${Math.round(it.mtime)}&s=${s}&t=${encodeURIComponent(TOKEN)}`;

  // ----------------------------------------------------------- prefs ----
  const prefs = (() => {
    let d = {};
    try { d = JSON.parse(localStorage.getItem('formats.prefs') || '{}'); } catch (_) { d = {}; }
    return {
      get: (k, def) => (k in d ? d[k] : def),
      set: (k, v) => { d[k] = v; try { localStorage.setItem('formats.prefs', JSON.stringify(d)); } catch (_) { /* private mode */ } },
    };
  })();

  // ----------------------------------------------------------- state ----
  const state = {
    path: null, parent: null, items: [], shown: [], crumbs: [],
    selected: new Set(), anchor: -1,
    history: [], hIndex: -1,
    sortKey: prefs.get('sortKey', 'name'), sortDir: prefs.get('sortDir', 1),
    view: prefs.get('view', 'grid'), showHidden: prefs.get('hidden', false),
    query: '', clip: null, places: null,
  };

  const els = {
    view: $('#view'), places: $('#places'), crumbs: $('#crumbs'), address: $('#address'),
    addrInput: $('#address-input'), search: $('#search'), sort: $('#sort'), listHead: $('#list-head'),
    jobs: $('#jobs'), toasts: $('#toasts'), modalRoot: $('#modal-root'),
    count: $('#status-count'), sel: $('#status-sel'),
  };

  // ------------------------------------------------------ formatting ----
  function fmtSize(b) {
    if (!b && b !== 0) return '';
    if (b < 1024) return `${b} B`;
    const units = ['kB', 'MB', 'GB', 'TB'];
    let i = -1;
    do { b /= 1024; i++; } while (b >= 1024 && i < units.length - 1);
    return `${b.toLocaleString('cs-CZ', { maximumFractionDigits: b < 10 ? 1 : 0 })} ${units[i]}`;
  }
  const dateFmt = new Intl.DateTimeFormat('cs-CZ', { day: 'numeric', month: 'numeric', year: 'numeric', hour: '2-digit', minute: '2-digit' });
  const fmtDate = (t) => (t ? dateFmt.format(new Date(t * 1000)) : '');
  const collator = new Intl.Collator('cs', { numeric: true, sensitivity: 'base' });
  const plural = (n, one, few, many) => `${n.toLocaleString('cs-CZ')} ${n === 1 ? one : n >= 2 && n <= 4 ? few : many}`;
  const normPath = (p) => (p || '').replace(/[\\/]+$/, '').toLowerCase();
  const samePath = (a, b) => normPath(a) === normPath(b);
  const baseName = (p) => p.replace(/[\\/]+$/, '').split(/[\\/]/).pop();
  const dirName = (p) => {
    const i = Math.max(p.lastIndexOf('\\'), p.lastIndexOf('/'));
    return i > 2 ? p.slice(0, i) : p.slice(0, i + 1);
  };
  const catColor = (cat) => (window.Radial.CATS[cat] || window.Radial.CATS.action).color;

  function typeName(it) {
    if (it.drive) return 'Disk';
    if (it.dir) return 'Složka';
    const k = kindOf(it);
    if (!it.ext) return 'Soubor';
    const ext = it.ext.toUpperCase();
    return NAMES[k].includes(ext) ? NAMES[k] : `${NAMES[k]} (${ext})`;
  }

  // ---------------------------------------------------------- toasts ----
  function toast(msg, type = 'info', ms = 3800) {
    const el = document.createElement('div');
    el.className = `toast ${type}`;
    el.innerHTML = `${ui(type === 'error' ? 'alert' : type === 'success' ? 'check' : 'convert')}<span>${esc(msg)}</span>`;
    els.toasts.appendChild(el);
    requestAnimationFrame(() => el.classList.add('in'));
    setTimeout(() => { el.classList.remove('in'); setTimeout(() => el.remove(), 300); }, ms);
  }

  // ---------------------------------------------------------- modals ----
  function modal({ title, text, input, okText = 'OK', danger = false, selectStem = false }) {
    return new Promise((resolve) => {
      els.modalRoot.innerHTML = `<div class="modal-backdrop"><div class="modal" role="dialog" aria-modal="true">
        <h3>${esc(title)}</h3>${text ? `<p>${esc(text)}</p>` : ''}
        ${input != null ? `<input class="modal-input" spellcheck="false" autocomplete="off" value="${esc(input)}">` : ''}
        <div class="modal-btns"><button class="btn ghost" data-r="0">Zrušit</button>
        <button class="btn ${danger ? 'danger' : 'primary'}" data-r="1">${esc(okText)}</button></div></div></div>`;
      const root = els.modalRoot;
      const inp = $('.modal-input', root);
      const done = (ok) => {
        root.innerHTML = '';
        resolve(ok ? (inp ? inp.value : true) : null);
        els.view.focus({ preventScroll: true });
      };
      $('[data-r="0"]', root).onclick = () => done(false);
      $('[data-r="1"]', root).onclick = () => done(true);
      $('.modal-backdrop', root).addEventListener('mousedown', (e) => { if (e.target.classList.contains('modal-backdrop')) done(false); });
      $('.modal', root).addEventListener('keydown', (e) => {
        e.stopPropagation();
        if (e.key === 'Escape') { e.preventDefault(); done(false); }
        if (e.key === 'Enter') { e.preventDefault(); done(true); }
      });
      requestAnimationFrame(() => root.firstElementChild && root.firstElementChild.classList.add('in'));
      if (inp) {
        inp.focus();
        const dot = selectStem ? inp.value.lastIndexOf('.') : -1;
        inp.setSelectionRange(0, dot > 0 ? dot : inp.value.length);
      } else {
        $('[data-r="1"]', root).focus();
      }
    });
  }

  // ---------------------------------------------------------- places ----
  function renderPlaces() {
    const p = state.places;
    if (!p) return;
    const btn = (path, name, icon, extra = '') =>
      `<button class="place" data-path="${esc(path)}" title="${esc(path || name)}">${icon}<span class="place-text"><span class="place-name">${esc(name)}</span>${extra}</span></button>`;
    const quick = p.quick.map((q) => btn(q.path, q.name, ui(q.icon))).join('');
    const drives = p.drives.map((d) => {
      const used = d.total ? 1 - d.free / d.total : 0;
      const icon = ui({ usb: 'usb', net: 'net', cd: 'cd' }[d.type] || 'disk');
      return btn(d.path, d.name, icon, d.total ? `<span class="usage${used > 0.9 ? ' full' : ''}"><i style="width:${(used * 100).toFixed(1)}%"></i></span>` : '');
    }).join('');
    els.places.innerHTML = `<div class="places-title">Rychlý přístup</div>${quick}
      <div class="places-title">Tento počítač</div>${btn('', 'Tento počítač', ui('computer'))}${drives}`;
    highlightPlace();
  }

  function highlightPlace() {
    for (const el of els.places.querySelectorAll('.place')) {
      el.classList.toggle('active', state.path !== null && samePath(el.dataset.path, state.path));
    }
  }

  els.places.addEventListener('click', (e) => {
    const b = e.target.closest('.place');
    if (b) navigate(b.dataset.path);
  });

  // ------------------------------------------------------ navigation ----
  async function navigate(path, opts = {}) {
    const { push = true, select = null, keepScroll = false, flash = null, quiet = false } = opts;
    let data;
    try {
      data = await api.post('/api/list', { path, hidden: state.showHidden });
    } catch (e) {
      if (!quiet) toast(e.message, 'error');
      return false;
    }
    const sameFolder = state.path !== null && samePath(data.path, state.path);
    const scroll = els.view.scrollTop;
    state.path = data.path;
    state.parent = data.parent;
    state.items = data.items;
    state.crumbs = data.crumbs;
    if (push && !sameFolder) {
      state.history.splice(state.hIndex + 1);
      state.history.push(data.path);
      state.hIndex = state.history.length - 1;
    }
    if (!sameFolder) {
      state.selected.clear();
      state.anchor = -1;
      state.query = '';
      els.search.value = '';
    }
    const existing = new Set(data.items.map((i) => i.path));
    if (select) state.selected = new Set(select.filter((p) => existing.has(p)));
    else state.selected = new Set([...state.selected].filter((p) => existing.has(p)));
    render();
    els.view.scrollTop = sameFolder && keepScroll ? scroll : 0;
    if (flash) flashItems(flash);
    else if (select && select.length) scrollToPath(select[0]);
    prefs.set('lastPath', data.path);
    return true;
  }

  const refresh = (opts = {}) => navigate(state.path, { push: false, keepScroll: true, ...opts });

  function goBack() {
    if (state.hIndex > 0) { state.hIndex--; navigate(state.history[state.hIndex], { push: false }); }
  }
  function goForward() {
    if (state.hIndex < state.history.length - 1) { state.hIndex++; navigate(state.history[state.hIndex], { push: false }); }
  }
  function goUp() {
    if (state.path) {
      const from = state.path;
      navigate(state.parent || '', { select: [from] });
    }
  }

  // ---------------------------------------------------------- render ----
  function computeShown() {
    const q = state.query.trim().toLowerCase();
    const items = q ? state.items.filter((i) => i.name.toLowerCase().includes(q)) : state.items.slice();
    if (state.path) {
      const k = state.sortKey, d = state.sortDir;
      items.sort((a, b) => {
        if (a.dir !== b.dir) return a.dir ? -1 : 1;
        let r = 0;
        if (k === 'size') r = a.size - b.size;
        else if (k === 'mtime') r = a.mtime - b.mtime;
        else if (k === 'type') r = collator.compare(a.ext, b.ext);
        if (r === 0) r = collator.compare(a.name, b.name);
        return r * d;
      });
    }
    state.shown = items;
  }

  function tileHTML(it, i) {
    const kind = it.drive ? 'drive' : kindOf(it);
    const cls = ['item', `k-${kind}`];
    if (state.selected.has(it.path)) cls.push('selected');
    if (state.clip && state.clip.mode === 'cut' && state.clip.set.has(it.path)) cls.push('cut');
    if (it.hidden) cls.push('is-hidden');
    const thumb = !it.dir && THUMB_EXT.has(it.ext)
      ? `<img class="thumb" loading="lazy" decoding="async" src="${thumbUrl(it)}" alt="" draggable="false"><span class="xbadge">${esc(it.ext.toUpperCase())}</span>`
      : '';
    let meta;
    if (it.drive) {
      const used = it.size ? 1 - it.free / it.size : 0;
      meta = it.size
        ? `<span class="usage${used > 0.9 ? ' full' : ''}"><i style="width:${(used * 100).toFixed(1)}%"></i></span><span>${fmtSize(it.free)} volných z ${fmtSize(it.size)}</span>`
        : '';
    } else {
      meta = it.dir ? 'Složka' : fmtSize(it.size);
    }
    return `<div class="${cls.join(' ')}" data-i="${i}">
      <div class="icon">${bigIcon(it)}${thumb}</div>
      <div class="name" title="${esc(it.name)}">${esc(it.name)}</div>
      <div class="meta">${meta}</div>
      <div class="col c-date">${fmtDate(it.mtime)}</div>
      <div class="col c-type">${esc(typeName(it))}</div>
      <div class="col c-size">${it.dir ? '' : fmtSize(it.size)}</div>
    </div>`;
  }

  function renderView() {
    computeShown();
    const v = els.view;
    v.className = `view ${state.view}${state.path === '' ? ' computer' : ''}`;
    els.listHead.hidden = state.view !== 'list';
    for (const s of els.listHead.querySelectorAll('[data-sort]')) {
      s.classList.toggle('sorted', s.dataset.sort === state.sortKey);
      s.classList.toggle('desc', s.dataset.sort === state.sortKey && state.sortDir < 0);
    }
    if (!state.shown.length) {
      const q = state.query.trim();
      v.innerHTML = `<div class="empty">${ui(q ? 'search' : 'explorer')}<p>${q ? 'Nic nenalezeno' : 'Složka je prázdná'}</p>
        ${q ? '' : '<span>Pravým tlačítkem do prázdna můžeš vytvořit složku nebo vložit soubory.</span>'}</div>`;
    } else {
      v.innerHTML = state.shown.map(tileHTML).join('');
    }
    renderStatus();
  }

  function renderCrumbs() {
    els.crumbs.innerHTML = state.crumbs.map((c, i) =>
      `${i ? `<span class="crumb-sep">${ui('chevron')}</span>` : ''}<button class="crumb" data-path="${esc(c.path)}">${i === 0 ? ui('computer') : ''}<span>${esc(c.name)}</span></button>`
    ).join('');
    els.crumbs.scrollLeft = els.crumbs.scrollWidth;
  }

  function renderStatus() {
    const total = state.shown.length;
    els.count.textContent = plural(total, 'položka', 'položky', 'položek');
    const sel = selectedItems();
    if (sel.length) {
      const size = sel.reduce((s, it) => s + (it.dir ? 0 : it.size), 0);
      els.sel.textContent = `${plural(sel.length, 'vybraná', 'vybrané', 'vybraných')}${size ? ' · ' + fmtSize(size) : ''}`;
    } else {
      els.sel.textContent = '';
    }
  }

  function updateNavButtons() {
    $('#btn-back').disabled = state.hIndex <= 0;
    $('#btn-forward').disabled = state.hIndex >= state.history.length - 1;
    $('#btn-up').disabled = !state.path;
    $('#btn-newfolder').disabled = !state.path;
  }

  function render() {
    renderCrumbs();
    renderView();
    updateNavButtons();
    highlightPlace();
    updatePasteBtn();
  }

  function syncSelection() {
    for (const el of els.view.children) {
      const it = state.shown[+el.dataset.i];
      if (it) el.classList.toggle('selected', state.selected.has(it.path));
    }
    renderStatus();
  }

  function selectedItems() {
    return state.shown.filter((it) => state.selected.has(it.path));
  }

  function tileFor(path) {
    const i = state.shown.findIndex((it) => samePath(it.path, path));
    return i >= 0 ? els.view.querySelector(`.item[data-i="${i}"]`) : null;
  }

  function scrollToPath(path) {
    const el = tileFor(path);
    if (el) el.scrollIntoView({ block: 'nearest' });
  }

  function flashItems(paths) {
    let first = null;
    for (const p of paths) {
      const el = tileFor(p);
      if (!el) continue;
      el.classList.remove('fresh');
      void el.offsetWidth;
      el.classList.add('fresh');
      first = first || el;
    }
    if (first) first.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  }

  // Thumbnails: show once loaded, drop on error (falls back to the type icon).
  els.view.addEventListener('load', (e) => {
    if (e.target.classList && e.target.classList.contains('thumb')) e.target.parentElement.classList.add('has-thumb');
  }, true);
  els.view.addEventListener('error', (e) => {
    if (e.target.classList && e.target.classList.contains('thumb')) {
      const badge = e.target.nextElementSibling;
      if (badge) badge.remove();
      e.target.remove();
    }
  }, true);

  // ------------------------------------------------------- selection ----
  function selectOnly(i) {
    const it = state.shown[i];
    state.selected = new Set(it ? [it.path] : []);
    state.anchor = i;
    syncSelection();
  }

  function selectRange(from, to, add) {
    const [a, b] = from < to ? [from, to] : [to, from];
    const next = add ? new Set(state.selected) : new Set();
    for (let k = a; k <= b; k++) next.add(state.shown[k].path);
    state.selected = next;
    syncSelection();
  }

  els.view.addEventListener('click', (e) => {
    const el = e.target.closest('.item');
    if (!el) return;
    const i = +el.dataset.i;
    const it = state.shown[i];
    if (e.shiftKey && state.anchor >= 0) {
      selectRange(state.anchor, i, e.ctrlKey);
    } else if (e.ctrlKey) {
      if (state.selected.has(it.path)) state.selected.delete(it.path);
      else state.selected.add(it.path);
      state.anchor = i;
      syncSelection();
    } else {
      selectOnly(i);
    }
  });

  els.view.addEventListener('dblclick', (e) => {
    const el = e.target.closest('.item');
    if (el) openItem(state.shown[+el.dataset.i]);
  });

  // Rubber-band selection on empty space.
  els.view.addEventListener('mousedown', (e) => {
    if (e.button !== 0 || e.target.closest('.item')) return;
    e.preventDefault();
    els.view.focus({ preventScroll: true });
    const v = els.view;
    const vr = v.getBoundingClientRect();
    const pos = (ev) => [ev.clientX - vr.left + v.scrollLeft, ev.clientY - vr.top + v.scrollTop];
    const [sx, sy] = pos(e);
    const additive = e.ctrlKey || e.shiftKey;
    const base = additive ? new Set(state.selected) : new Set();
    const rects = Array.from(v.querySelectorAll('.item')).map((el) => ({
      path: state.shown[+el.dataset.i].path, x: el.offsetLeft, y: el.offsetTop, w: el.offsetWidth, h: el.offsetHeight,
    }));
    const box = document.createElement('div');
    box.className = 'marquee';
    let moved = false, lastEv = e, raf = 0;

    const update = () => {
      raf = 0;
      const [x, y] = pos(lastEv);
      const l = Math.min(x, sx), t = Math.min(y, sy), w = Math.abs(x - sx), h = Math.abs(y - sy);
      Object.assign(box.style, { left: `${l}px`, top: `${t}px`, width: `${w}px`, height: `${h}px` });
      const next = new Set(base);
      for (const r of rects) if (r.x < l + w && r.x + r.w > l && r.y < t + h && r.y + r.h > t) next.add(r.path);
      state.selected = next;
      syncSelection();
    };
    const onMove = (ev) => {
      lastEv = ev;
      const [x, y] = pos(ev);
      if (!moved && Math.hypot(x - sx, y - sy) < 5) return;
      if (!moved) { moved = true; v.appendChild(box); }
      if (ev.clientY > vr.bottom - 24) v.scrollTop += 14;
      else if (ev.clientY < vr.top + 24) v.scrollTop -= 14;
      if (!raf) raf = requestAnimationFrame(update);
    };
    const onUp = () => {
      window.removeEventListener('mousemove', onMove);
      window.removeEventListener('mouseup', onUp);
      if (moved) box.remove();
      else if (!additive) { state.selected.clear(); state.anchor = -1; syncSelection(); }
    };
    window.addEventListener('mousemove', onMove);
    window.addEventListener('mouseup', onUp);
  });

  // ---------------------------------------------------------- actions ----
  function openItem(it) {
    if (!it) return;
    if (it.dir) navigate(it.path);
    else api.post('/api/open', { path: it.path }).catch((e) => toast(e.message, 'error'));
  }

  async function renameItem(it) {
    const name = await modal({ title: 'Přejmenovat', input: it.name, okText: 'Přejmenovat', selectStem: !it.dir });
    if (!name || name === it.name) return;
    try {
      const r = await api.post('/api/rename', { path: it.path, name });
      await refresh({ select: [r.path] });
    } catch (e) { toast(e.message, 'error'); }
  }

  async function newFolder() {
    if (!state.path) return;
    const name = await modal({ title: 'Nová složka', input: 'Nová složka', okText: 'Vytvořit' });
    if (!name) return;
    try {
      const r = await api.post('/api/mkdir', { path: state.path, name });
      await refresh({ select: [r.path], flash: [r.path] });
    } catch (e) { toast(e.message, 'error'); }
  }

  async function deleteItems(items) {
    if (!items.length) return;
    const n = items.length;
    const ok = await modal({
      title: n === 1 ? `Přesunout „${items[0].name}“ do koše?` : `Přesunout ${plural(n, 'položku', 'položky', 'položek')} do koše?`,
      text: 'Smazané položky půjde obnovit z Koše.', okText: 'Přesunout do koše', danger: true,
    });
    if (!ok) return;
    try {
      await api.post('/api/delete', { paths: items.map((i) => i.path) });
      toast(n === 1 ? 'Přesunuto do koše' : `${plural(n, 'položka přesunuta', 'položky přesunuty', 'položek přesunuto')} do koše`, 'success');
    } catch (e) { toast(e.message, 'error'); }
    refresh();
  }

  function clipItems(items, mode) {
    if (!items.length) return;
    state.clip = { mode, paths: items.map((i) => i.path), set: new Set(items.map((i) => i.path)) };
    for (const el of els.view.children) {
      const it = state.shown[+el.dataset.i];
      if (it) el.classList.toggle('cut', mode === 'cut' && state.clip.set.has(it.path));
    }
    updatePasteBtn();
    toast(`${mode === 'cut' ? 'Vyjmuto' : 'Zkopírováno'}: ${plural(items.length, 'položka', 'položky', 'položek')} – vlož pomocí Ctrl+V`);
  }

  async function pasteHere() {
    if (!state.clip || !state.path) return;
    const { mode, paths } = state.clip;
    try {
      await api.post('/api/paste', { paths, dest: state.path, mode: mode === 'cut' ? 'move' : 'copy' });
      if (mode === 'cut') state.clip = null;
      updatePasteBtn();
      Jobs.poll();
    } catch (e) { toast(e.message, 'error'); }
  }

  function updatePasteBtn() {
    const b = $('#btn-paste');
    b.hidden = !state.clip || !state.path;
    if (state.clip) b.innerHTML = `${ui('paste')}<span>Vložit (${state.clip.paths.length})</span>`;
  }

  async function startConvert(paths, target) {
    try {
      await api.post('/api/convert', { paths, target: target.id });
      Jobs.poll();
    } catch (e) { toast(e.message, 'error'); }
  }

  // ------------------------------------------------------- radial menu ----
  function centerHTML(items, tile) {
    if (items.length === 1) {
      const it = items[0];
      const img = tile && tile.querySelector('.icon.has-thumb img');
      const visual = img ? `<img class="rc-thumb" src="${esc(img.src)}" alt="">` : `<div class="rc-icon-big">${bigIcon(it)}</div>`;
      const meta = it.drive ? 'Disk' : it.dir ? 'Složka' : `${(it.ext || 'soubor').toUpperCase()} · ${fmtSize(it.size)}`;
      return `<div class="rc-file">${visual}<div class="rc-name">${esc(it.name)}</div><div class="rc-meta">${esc(meta)}</div></div>`;
    }
    const size = items.reduce((s, it) => s + (it.dir ? 0 : it.size), 0);
    return `<div class="rc-file multi"><div class="rc-stack">${items.slice(0, 3).map((it) => `<span>${bigIcon(it)}</span>`).join('')}</div>
      <div class="rc-name">${plural(items.length, 'soubor', 'soubory', 'souborů')}</div><div class="rc-meta">${size ? fmtSize(size) : ''}</div></div>`;
  }

  function fileActions(items) {
    const single = items.length === 1 ? items[0] : null;
    const acts = [];
    if (single) acts.push({ icon: ui('open'), title: single.dir ? 'Otevřít složku' : 'Otevřít', desc: single.dir ? '' : 'Ve výchozím programu', onClick: () => openItem(single) });
    if (single && single.drive) {
      acts.push({ icon: ui('explorer'), title: 'Průzkumník', desc: 'Otevřít ve Windows', onClick: () => api.post('/api/explore', { path: single.path }) });
      return acts;
    }
    if (single) {
      acts.push({ icon: ui('reveal'), title: 'Ve složce', desc: 'Zobrazit v Průzkumníku', onClick: () => api.post('/api/reveal', { path: single.path }) });
      acts.push({ icon: ui('rename'), title: 'Přejmenovat', desc: 'F2', onClick: () => renameItem(single) });
    }
    acts.push({ icon: ui('copy'), title: 'Kopírovat', desc: 'Ctrl+C', onClick: () => clipItems(items, 'copy') });
    acts.push({ icon: ui('cut'), title: 'Vyjmout', desc: 'Ctrl+X', onClick: () => clipItems(items, 'cut') });
    acts.push({ icon: ui('trash'), title: 'Smazat', desc: 'Přesunout do koše', danger: true, onClick: () => deleteItems(items) });
    return acts;
  }

  async function openConvertRing(tile) {
    const items = selectedItems();
    if (!items.length) return;
    const iconRect = tile.querySelector('.icon').getBoundingClientRect();
    const single = items.length === 1 ? items[0] : null;
    const ring = Radial.open({
      x: iconRect.left + iconRect.width / 2,
      y: iconRect.top + iconRect.height / 2,
      source: tile.getBoundingClientRect(),
      center: centerHTML(items, tile),
      actions: fileActions(items),
      onPick: (t) => startConvert(items.map((i) => i.path), t),
      onCenter: single ? () => openItem(single) : null,
    });
    if (single && single.drive) {
      ring.setItems([], 'Disk nejde převést. Otevři ho a vyber soubory.');
      return;
    }
    try {
      const { targets } = await api.post('/api/targets', { paths: items.map((i) => i.path) });
      ring.setItems(targets, items.length > 1 ? 'Vybrané soubory nemají žádný společný formát.' : 'Pro tento typ souboru není k dispozici žádný převod.');
    } catch (e) {
      ring.setItems([], e.message);
    }
  }

  function openBackgroundRing(x, y) {
    const here = !!state.path;
    const items = [];
    if (here) items.push({ id: 'newfolder', label: 'Nová složka', icon: UI.newFolder, cat: 'action', desc: 'Vytvořit složku (Ctrl+Shift+N)' });
    if (here && state.clip) items.push({ id: 'paste', label: 'Vložit', icon: UI.paste, cat: 'action', desc: `Vložit ${plural(state.clip.paths.length, 'položku', 'položky', 'položek')} sem` });
    items.push({ id: 'refresh', label: 'Obnovit', icon: UI.refresh, cat: 'action', desc: 'Načíst složku znovu (F5)' });
    if (here) items.push({ id: 'explorer', label: 'Průzkumník', icon: UI.explorer, cat: 'action', desc: 'Otevřít tuto složku ve Windows' });
    if (here && state.shown.length) items.push({ id: 'all', label: 'Vybrat vše', icon: UI.selectAll, cat: 'action', desc: 'Ctrl+A' });
    items.push({ id: 'view', label: state.view === 'grid' ? 'Seznam' : 'Mřížka', icon: state.view === 'grid' ? UI.list : UI.grid, cat: 'action', desc: 'Přepnout zobrazení' });
    if (here) items.push({ id: 'hidden', label: state.showHidden ? 'Skrýt' : 'Skryté', icon: state.showHidden ? UI.eyeOff : UI.eye, cat: 'action', desc: state.showHidden ? 'Skrýt skryté soubory' : 'Zobrazit skryté soubory' });
    const folderName = state.crumbs.length ? state.crumbs[state.crumbs.length - 1].name : '';
    const ring = Radial.open({
      x, y,
      center: `<div class="rc-file"><div class="rc-icon-big">${state.path ? Icons.folderIcon() : Icons.driveIcon('disk')}</div><div class="rc-name">${esc(folderName)}</div><div class="rc-meta">${plural(state.items.length, 'položka', 'položky', 'položek')}</div></div>`,
      onPick: (it) => {
        if (it.id === 'newfolder') newFolder();
        else if (it.id === 'paste') pasteHere();
        else if (it.id === 'refresh') refresh();
        else if (it.id === 'explorer') api.post('/api/explore', { path: state.path });
        else if (it.id === 'all') { state.selected = new Set(state.shown.map((s) => s.path)); syncSelection(); }
        else if (it.id === 'view') setView(state.view === 'grid' ? 'list' : 'grid');
        else if (it.id === 'hidden') toggleHidden();
      },
    });
    ring.setItems(items);
  }

  els.view.addEventListener('contextmenu', (e) => {
    e.preventDefault();
    const el = e.target.closest('.item');
    if (el) {
      const i = +el.dataset.i;
      if (!state.selected.has(state.shown[i].path)) selectOnly(i);
      openConvertRing(el);
    } else {
      if (!e.ctrlKey) { state.selected.clear(); syncSelection(); }
      openBackgroundRing(e.clientX, e.clientY);
    }
  });

  document.addEventListener('contextmenu', (e) => {
    if (!e.target.closest('input, textarea')) e.preventDefault();
  });

  // ------------------------------------------------------------ jobs ----
  const Jobs = {
    looping: false, kick: false, seen: new Set(), cards: new Map(), timers: new Map(),

    poll() {
      this.kick = true;
      if (!this.looping) { this.looping = true; this.tick(); }
    },

    async tick() {
      this.kick = false;
      let jobs;
      try {
        ({ jobs } = await api.get('/api/jobs'));
      } catch (_) {
        setTimeout(() => this.tick(), 1500);
        return;
      }
      this.render(jobs);
      let changed = false;
      for (const j of jobs) {
        if (['done', 'error', 'cancelled'].includes(j.status) && !this.seen.has(j.id)) {
          this.seen.add(j.id);
          this.finished(j);
          changed = true;
        }
      }
      if (changed) this.refreshFolder(jobs);
      const active = jobs.some((j) => j.status === 'queued' || j.status === 'running');
      if (active || this.kick) setTimeout(() => this.tick(), 350);
      else this.looping = false;
    },

    refreshFolder(jobs) {
      const fresh = [];
      for (const j of jobs) {
        if (j.status === 'done' && j.finished && Date.now() / 1000 - j.finished < 5) fresh.push(...j.outputs);
      }
      const here = fresh.filter((p) => state.path && samePath(dirName(p), state.path));
      refresh({ flash: here.length ? here : null });
    },

    render(jobs) {
      const ids = new Set(jobs.map((j) => j.id));
      for (const [id, el] of this.cards) {
        if (!ids.has(id)) this.removeCard(id, el);
      }
      for (const j of jobs) {
        let el = this.cards.get(j.id);
        if (!el) {
          el = this.create(j);
          els.jobs.appendChild(el);
          this.cards.set(j.id, el);
          requestAnimationFrame(() => el.classList.add('in'));
        }
        this.update(el, j);
      }
      els.jobs.classList.toggle('has-jobs', this.cards.size > 0);
    },

    create(j) {
      const el = document.createElement('div');
      el.className = 'job';
      el.dataset.id = j.id;
      el.style.setProperty('--c', catColor(j.cat));
      el.innerHTML = `<div class="job-badge">${esc(j.label)}</div>
        <div class="job-body">
          <div class="job-title"><span class="job-name">${esc(j.title)}</span></div>
          <div class="job-bar"><i></i></div>
          <div class="job-msg"></div>
        </div>
        <div class="job-actions"></div>`;
      el.addEventListener('click', (e) => {
        const b = e.target.closest('[data-act]');
        if (!b) return;
        const job = el._job;
        const act = b.dataset.act;
        if (act === 'cancel') api.post('/api/jobs/cancel', { id: job.id }).then(() => this.poll());
        else if (act === 'open' && job.outputs[0]) api.post('/api/open', { path: job.outputs[0] }).catch((err) => toast(err.message, 'error'));
        else if (act === 'reveal' && job.outputs[0]) api.post('/api/reveal', { path: job.outputs[0] });
        else if (act === 'goto' && job.outputs[0]) navigate(dirName(job.outputs[0]), { flash: job.outputs });
        else if (act === 'close') this.dismiss(job.id);
      });
      el.addEventListener('mouseenter', () => this.pauseHide(j.id));
      el.addEventListener('mouseleave', () => { if (el._job && el._job.status === 'done') this.scheduleHide(el._job.id, 3500); });
      return el;
    },

    update(el, j) {
      el._job = j;
      if (el.dataset.status !== j.status) {
        el.dataset.status = j.status;
        const btn = (act, icon, title) => `<button class="job-btn" data-act="${act}" title="${title}">${ui(icon)}</button>`;
        let acts = '';
        if (j.status === 'queued' || j.status === 'running') acts = btn('cancel', 'close', 'Zrušit');
        else if (j.status === 'done') {
          acts = (j.cat === 'action' ? btn('goto', 'reveal', 'Přejít do složky') : btn('open', 'open', 'Otevřít výsledek') + btn('goto', 'reveal', 'Ukázat výsledek ve složce')) + btn('close', 'check', 'Zavřít');
        } else acts = btn('close', 'close', 'Zavřít');
        el.querySelector('.job-actions').innerHTML = acts;
      }
      const bar = el.querySelector('.job-bar');
      const fill = bar.firstElementChild;
      const p = j.progress;
      bar.classList.toggle('indeterminate', j.status === 'running' && (p === null || p === undefined));
      if (j.status === 'done') fill.style.width = '100%';
      else if (j.status === 'running' && p !== null && p !== undefined) fill.style.width = `${(p * 100).toFixed(1)}%`;
      else if (j.status === 'queued') fill.style.width = '0%';
      let msg = j.message;
      if (j.status === 'running' && p !== null && p !== undefined) msg = `${Math.round(p * 100)} % · ${j.message}`;
      if (j.status === 'done') {
        msg = j.outputs.length ? `Hotovo → ${baseName(j.outputs[0])}${j.outputs.length > 1 ? ` (+${j.outputs.length - 1})` : ''}` : 'Hotovo';
      }
      if (j.status === 'error') msg = j.error || 'Převod se nepovedl';
      const m = el.querySelector('.job-msg');
      if (m.textContent !== msg) { m.textContent = msg; m.title = msg; }
    },

    finished(j) {
      if (j.status === 'done') this.scheduleHide(j.id, 9000);
      else if (j.status === 'cancelled') this.scheduleHide(j.id, 2500);
    },

    scheduleHide(id, ms) {
      this.pauseHide(id);
      this.timers.set(id, setTimeout(() => this.dismiss(id), ms));
    },
    pauseHide(id) {
      clearTimeout(this.timers.get(id));
      this.timers.delete(id);
    },

    dismiss(id) {
      this.pauseHide(id);
      const el = this.cards.get(id);
      if (el) this.removeCard(id, el);
      api.post('/api/jobs/dismiss', { id }).catch(() => {});
    },

    removeCard(id, el) {
      this.cards.delete(id);
      el.classList.remove('in');
      el.classList.add('leaving');
      setTimeout(() => el.remove(), 260);
      els.jobs.classList.toggle('has-jobs', this.cards.size > 0);
    },
  };

  // ------------------------------------------------------- toolbar etc ----
  function setView(v) {
    state.view = v;
    prefs.set('view', v);
    $('#btn-grid').classList.toggle('on', v === 'grid');
    $('#btn-list').classList.toggle('on', v === 'list');
    renderView();
  }

  function setSort(key, dir) {
    state.sortKey = key;
    state.sortDir = dir;
    prefs.set('sortKey', key);
    prefs.set('sortDir', dir);
    els.sort.value = key;
    $('#btn-sortdir').innerHTML = ui(dir > 0 ? 'sortAsc' : 'sortDesc');
    renderView();
  }

  function toggleHidden() {
    state.showHidden = !state.showHidden;
    prefs.set('hidden', state.showHidden);
    $('#btn-hidden').classList.toggle('on', state.showHidden);
    $('#btn-hidden').innerHTML = ui(state.showHidden ? 'eye' : 'eyeOff');
    refresh();
  }

  function applyTheme(t) {
    document.documentElement.dataset.theme = t;
    prefs.set('theme', t);
    $('#btn-theme').innerHTML = ui(t === 'dark' ? 'sun' : 'moon');
  }

  function setupToolbar() {
    $('#brand-mark').innerHTML = '<img src="/static/favicon.svg" alt="">';
    $('#btn-back').innerHTML = ui('back');
    $('#btn-forward').innerHTML = ui('forward');
    $('#btn-up').innerHTML = ui('up');
    $('#btn-refresh').innerHTML = ui('refresh');
    $('#search-ico').innerHTML = ui('search');
    $('#btn-newfolder').innerHTML = `${ui('newFolder')}<span>Nová složka</span>`;
    $('#btn-grid').innerHTML = ui('grid');
    $('#btn-list').innerHTML = ui('list');
    $('#btn-hidden').innerHTML = ui(state.showHidden ? 'eye' : 'eyeOff');
    $('#btn-hidden').classList.toggle('on', state.showHidden);

    $('#btn-back').onclick = goBack;
    $('#btn-forward').onclick = goForward;
    $('#btn-up').onclick = goUp;
    $('#btn-refresh').onclick = () => refresh();
    $('#btn-newfolder').onclick = newFolder;
    $('#btn-paste').onclick = pasteHere;
    $('#btn-grid').onclick = () => setView('grid');
    $('#btn-list').onclick = () => setView('list');
    $('#btn-hidden').onclick = toggleHidden;
    $('#btn-theme').onclick = () => applyTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark');
    $('#btn-sortdir').onclick = () => setSort(state.sortKey, -state.sortDir);
    els.sort.onchange = () => setSort(els.sort.value, state.sortDir);
    els.listHead.addEventListener('click', (e) => {
      const s = e.target.closest('[data-sort]');
      if (!s) return;
      const k = s.dataset.sort;
      setSort(k, k === state.sortKey ? -state.sortDir : 1);
    });

    els.search.addEventListener('input', () => {
      state.query = els.search.value;
      renderView();
    });
    els.search.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') { els.search.value = ''; state.query = ''; renderView(); els.view.focus(); }
      if (e.key === 'Enter' || e.key === 'ArrowDown') { e.preventDefault(); els.view.focus(); if (state.shown.length) selectOnly(0); }
    });

    els.crumbs.addEventListener('click', (e) => {
      const c = e.target.closest('.crumb');
      if (c) { e.stopPropagation(); navigate(c.dataset.path); }
    });
    els.address.addEventListener('click', (e) => {
      if (!e.target.closest('.crumb') && !els.address.classList.contains('editing')) startEdit();
    });
    els.addrInput.addEventListener('keydown', async (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        const p = els.addrInput.value.trim().replace(/^"(.*)"$/, '$1');
        if (await navigate(p)) stopEdit();
      } else if (e.key === 'Escape') {
        stopEdit();
      }
    });
    els.addrInput.addEventListener('blur', () => setTimeout(stopEdit, 100));

    setView(state.view);
    setSort(state.sortKey, state.sortDir);
  }

  function startEdit() {
    els.address.classList.add('editing');
    els.addrInput.value = state.path || '';
    els.addrInput.focus();
    els.addrInput.select();
  }
  function stopEdit() {
    els.address.classList.remove('editing');
  }

  // -------------------------------------------------------- keyboard ----
  let typeBuf = '', typeTimer = 0;

  function gridColumns() {
    const kids = els.view.children;
    if (state.view !== 'grid' || kids.length < 2) return 1;
    const top = kids[0].offsetTop;
    let n = 0;
    while (n < kids.length && kids[n].offsetTop === top) n++;
    return Math.max(1, n);
  }

  function moveSelection(delta, extend) {
    const n = state.shown.length;
    if (!n) return;
    const cur = state.anchor >= 0 ? state.anchor : -1;
    let next = cur < 0 ? 0 : Math.min(n - 1, Math.max(0, cur + delta));
    if (extend && cur >= 0) {
      const from = state.rangeStart ?? cur;
      state.rangeStart = from;
      selectRange(from, next, false);
      state.anchor = next;
    } else {
      state.rangeStart = null;
      selectOnly(next);
    }
    const el = els.view.querySelector(`.item[data-i="${next}"]`);
    if (el) el.scrollIntoView({ block: 'nearest' });
  }

  document.addEventListener('keydown', (e) => {
    if (Radial.isOpen() || els.modalRoot.firstChild) return;
    const inInput = e.target.closest('input, textarea, select');
    const k = e.key;
    const ctrl = e.ctrlKey || e.metaKey;

    if (k === 'F5' || (ctrl && k.toLowerCase() === 'r')) { e.preventDefault(); refresh(); return; }
    if ((ctrl && k.toLowerCase() === 'l') || k === 'F4') { e.preventDefault(); startEdit(); return; }
    if (ctrl && k.toLowerCase() === 'f') { e.preventDefault(); els.search.focus(); els.search.select(); return; }
    if (e.altKey && k === 'ArrowLeft') { e.preventDefault(); goBack(); return; }
    if (e.altKey && k === 'ArrowRight') { e.preventDefault(); goForward(); return; }
    if (e.altKey && k === 'ArrowUp') { e.preventDefault(); goUp(); return; }
    if (ctrl && e.shiftKey && k.toLowerCase() === 'n') { e.preventDefault(); newFolder(); return; }
    if (inInput) return;

    const sel = selectedItems();
    if (k === 'Backspace') { e.preventDefault(); goUp(); }
    else if (k === 'Enter') { if (sel.length === 1) openItem(sel[0]); }
    else if (k === 'Delete') { e.preventDefault(); deleteItems(sel); }
    else if (k === 'F2') { e.preventDefault(); if (sel.length === 1 && !sel[0].drive) renameItem(sel[0]); }
    else if (ctrl && k.toLowerCase() === 'a') { e.preventDefault(); state.selected = new Set(state.shown.map((s) => s.path)); syncSelection(); }
    else if (ctrl && k.toLowerCase() === 'c') { clipItems(sel.filter((s) => !s.drive), 'copy'); }
    else if (ctrl && k.toLowerCase() === 'x') { clipItems(sel.filter((s) => !s.drive), 'cut'); }
    else if (ctrl && k.toLowerCase() === 'v') { pasteHere(); }
    else if (k === 'Escape') { state.selected.clear(); syncSelection(); }
    else if (k === 'ContextMenu' || (e.shiftKey && k === 'F10')) {
      e.preventDefault();
      if (sel.length) {
        const el = tileFor(sel[0].path);
        if (el) { el.scrollIntoView({ block: 'nearest' }); openConvertRing(el); }
      }
    } else if (k.startsWith('Arrow')) {
      e.preventDefault();
      const cols = gridColumns();
      const delta = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -cols, ArrowDown: cols }[k];
      moveSelection(state.view === 'list' && (k === 'ArrowLeft' || k === 'ArrowRight') ? 0 : delta, e.shiftKey);
    } else if (k === 'Home' || k === 'End') {
      e.preventDefault();
      moveSelection(k === 'Home' ? -1e9 : 1e9, e.shiftKey);
    } else if (k.length === 1 && !ctrl && !e.altKey && /\S/.test(k)) {
      clearTimeout(typeTimer);
      typeBuf += k.toLowerCase();
      typeTimer = setTimeout(() => { typeBuf = ''; }, 800);
      const i = state.shown.findIndex((it) => it.name.toLowerCase().startsWith(typeBuf));
      if (i >= 0) {
        selectOnly(i);
        const el = els.view.querySelector(`.item[data-i="${i}"]`);
        if (el) el.scrollIntoView({ block: 'nearest' });
      }
    }
  });

  // ------------------------------------------------------- lifecycle ----
  function heartbeat() {
    api.post('/api/ping').catch(() => {});
  }
  setInterval(heartbeat, 15000);
  window.addEventListener('pagehide', () => {
    try { navigator.sendBeacon(`/api/bye?t=${encodeURIComponent(TOKEN)}`); } catch (_) { /* ignore */ }
  });
  window.addEventListener('focus', () => {
    heartbeat();
    if (state.path !== null && !Radial.isOpen() && !els.modalRoot.firstChild) refresh();
  });

  async function init() {
    applyTheme(prefs.get('theme', 'dark'));
    setupToolbar();
    heartbeat();
    try {
      state.places = await api.get('/api/places');
      renderPlaces();
    } catch (e) {
      toast(e.message, 'error');
    }
    const last = prefs.get('lastPath', null);
    const quick = (state.places && state.places.quick) || [];
    const fallback = (quick.find((q) => q.icon === 'desktop') || quick[0] || { path: '' }).path;
    if (!(last !== null && (await navigate(last, { quiet: true })))) await navigate(fallback);
    els.view.focus({ preventScroll: true });
    Jobs.poll();
  }

  init();
})();
