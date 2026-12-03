/* Radial menu: a ring of options drawn around a point (the right-clicked file).
 *
 *   const ring = Radial.open({ x, y, center, actions, onPick, onCenter, source });
 *   ring.setItems([{ id, label, sub, cat, desc, icon }], emptyMessage);
 *
 * Pointing anywhere in a segment's direction highlights it (classic pie menu),
 * so the target is large. Keyboard: arrows, Enter, Esc, or type the first letter.
 */
(function () {
  'use strict';

  const CATS = {
    video: { name: 'Video', color: '#a78bfa' },
    audio: { name: 'Audio', color: '#34d399' },
    image: { name: 'Image', color: '#38bdf8' },
    document: { name: 'Document', color: '#fb923c' },
    data: { name: 'Data', color: '#2dd4bf' },
    archive: { name: 'Archive', color: '#fbbf24' },
    action: { name: 'Actions', color: '#f472b6' },
  };
  const ORDER = Object.keys(CATS);

  const R_IN = 88;          // inner radius of the ring
  const R_OUT = 192;        // outer radius of the ring
  const R = R_OUT + 36;     // half of the drawing size (room for labels and hover pop-out)
  const RC = R_IN - 12;     // center disc radius
  const GAP = 11;           // gap between segments (px, before stroke rounding)
  const STROKE = 6;         // stroke that rounds the segment corners
  const GROUP_GAP = 0.45;   // extra space between categories, in segment widths
  const MIN_SLOTS = 6;      // fewer items than this are drawn as a fan, not a full ring
  const DOCK_SPACE = 64;
  const TAU = Math.PI * 2;

  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const n2 = (v) => v.toFixed(2);
  const polar = (r, a) => [R + r * Math.cos(a), R + r * Math.sin(a)];
  const angDist = (a, b) => {
    let d = (a - b) % TAU;
    if (d > Math.PI) d -= TAU;
    if (d < -Math.PI) d += TAU;
    return Math.abs(d);
  };

  function segPath(r0, r1, a0, a1) {
    if (a1 - a0 >= TAU - 1e-4) {
      return `M${R + r1} ${R}A${r1} ${r1} 0 1 1 ${R - r1} ${R}A${r1} ${r1} 0 1 1 ${R + r1} ${R}Z` +
             `M${R + r0} ${R}A${r0} ${r0} 0 1 0 ${R - r0} ${R}A${r0} ${r0} 0 1 0 ${R + r0} ${R}Z`;
    }
    const p1 = GAP / 2 / r1, p0 = GAP / 2 / r0;
    const s1 = a0 + p1, e1 = a1 - p1, s0 = a0 + p0, e0 = a1 - p0;
    const big1 = e1 - s1 > Math.PI ? 1 : 0, big0 = e0 - s0 > Math.PI ? 1 : 0;
    const [x1, y1] = polar(r1, s1), [x2, y2] = polar(r1, e1), [x3, y3] = polar(r0, e0), [x4, y4] = polar(r0, s0);
    return `M${n2(x1)} ${n2(y1)}A${r1} ${r1} 0 ${big1} 1 ${n2(x2)} ${n2(y2)}` +
           `L${n2(x3)} ${n2(y3)}A${r0} ${r0} 0 ${big0} 0 ${n2(x4)} ${n2(y4)}Z`;
  }

  function arcPath(r, a0, a1, reverse) {
    const [x0, y0] = polar(r, reverse ? a1 : a0);
    const [x1, y1] = polar(r, reverse ? a0 : a1);
    const big = a1 - a0 > Math.PI ? 1 : 0;
    return `M${n2(x0)} ${n2(y0)}A${r} ${r} 0 ${big} ${reverse ? 0 : 1} ${n2(x1)} ${n2(y1)}`;
  }

  function layout(items) {
    const groups = [];
    for (const it of items) {
      const last = groups[groups.length - 1];
      if (!last || last.cat !== it.cat) groups.push({ cat: it.cat, items: [] });
      groups[groups.length - 1].items.push(it);
    }
    // Many items: a full ring with the first item at the top.
    // Few items: a fan centered at the top (one item would otherwise fill the whole ring).
    const full = items.length + (groups.length > 1 ? groups.length * GROUP_GAP : 0);
    const partial = full < MIN_SLOTS;
    let u, a;
    if (partial) {
      u = TAU / MIN_SLOTS;
      const span = (items.length + (groups.length - 1) * GROUP_GAP) * u;
      a = -Math.PI / 2 - span / 2;
    } else {
      u = TAU / full;
      a = -Math.PI / 2 - u / 2;
    }
    const start = a;
    for (const g of groups) {
      g.a0 = a;
      for (const it of g.items) {
        it.a0 = a;
        it.a1 = a + u;
        it.ac = a + u / 2;
        a += u;
      }
      g.a1 = a;
      a += GROUP_GAP * u;
    }
    return { groups, u, partial, start, end: groups[groups.length - 1].a1 };
  }

  // Backing plate: a full disc, or for a fan just the wedge behind it plus the middle.
  function platePath(lay) {
    const rp = R_OUT + 3;
    const disc = (r) => `M${R + r} ${R}A${r} ${r} 0 1 1 ${R - r} ${R}A${r} ${r} 0 1 1 ${R + r} ${R}Z`;
    if (!lay.partial) return disc(rp);
    const pad = 4 / rp;
    const s = lay.start - pad, e = lay.end + pad;
    const [x0, y0] = polar(rp, s), [x1, y1] = polar(rp, e);
    return `M${R} ${R}L${n2(x0)} ${n2(y0)}A${rp} ${rp} 0 ${e - s > Math.PI ? 1 : 0} 1 ${n2(x1)} ${n2(y1)}Z` + disc(R_IN);
  }

  let current = null;
  let uid = 0;

  function open(opts) {
    close(true);
    const W = window.innerWidth, H = window.innerHeight;
    const minX = R + 6, maxX = W - R - 6, minY = R + 6, maxY = H - R - DOCK_SPACE;
    const cx = maxX < minX ? W / 2 : Math.min(maxX, Math.max(minX, opts.x));
    const cy = maxY < minY ? (H - DOCK_SPACE) / 2 + 20 : Math.min(maxY, Math.max(minY, opts.y));
    // Outline the clicked file only when the ring had to move far away from it.
    const moved = Math.hypot(cx - opts.x, cy - opts.y) > R_OUT * 0.85;
    const id = ++uid;

    const ov = document.createElement('div');
    ov.className = 'radial-overlay';
    ov.tabIndex = -1;
    ov.setAttribute('role', 'menu');
    ov.style.setProperty('--cx', `${cx}px`);
    ov.style.setProperty('--cy', `${cy}px`);
    const src = opts.source;
    const actions = opts.actions || [];
    ov.innerHTML = `
      ${src && moved ? `<div class="radial-source" style="left:${src.left}px;top:${src.top}px;width:${src.width}px;height:${src.height}px"></div>` : ''}
      <div class="radial loading" style="left:${cx - R}px;top:${cy - R}px;width:${2 * R}px;height:${2 * R}px">
        <svg class="radial-svg" viewBox="0 0 ${2 * R} ${2 * R}" width="${2 * R}" height="${2 * R}">
          <circle class="ring-track" cx="${R}" cy="${R}" r="${R_OUT + 3}"/>
          <g class="bands"></g>
          <g class="segs"></g>
        </svg>
        <div class="radial-center" style="width:${2 * RC}px;height:${2 * RC}px;left:${R - RC}px;top:${R - RC}px">
          <div class="rc-default">${opts.center || ''}</div>
          <div class="rc-hover"><div class="rc-icon"></div><div class="rc-label"></div><div class="rc-sub"></div><div class="rc-desc"></div></div>
          <svg class="rc-spinner" viewBox="0 0 100 100"><circle cx="50" cy="50" r="48"/></svg>
        </div>
      </div>
      ${actions.length ? `<div class="radial-dock" style="left:${cx}px;top:${cy + R_OUT + 30}px">
        ${actions.map((a, i) => `<button class="dock-btn${a.danger ? ' danger' : ''}" data-a="${i}" title="${esc(a.title)}" aria-label="${esc(a.title)}" style="--i:${i}">${a.icon}</button>`).join('')}
      </div>` : ''}`;
    document.body.appendChild(ov);

    const ring = ov.querySelector('.radial');
    const center = ov.querySelector('.radial-center');
    const segsG = ov.querySelector('.segs');
    const bandsG = ov.querySelector('.bands');
    const state = { ov, opts, items: [], segs: [], cur: -1, cx, cy, prevFocus: document.activeElement };
    current = state;

    // ---- hover / focus ----
    function showInfo(info) {
      if (!info) {
        center.classList.remove('hovering');
        return;
      }
      const color = info.color || (CATS[info.cat] || CATS.action).color;
      center.style.setProperty('--c', color);
      const label = ov.querySelector('.rc-label');
      label.textContent = info.label;
      label.style.fontSize = info.label.length > 8 ? '15px' : info.label.length > 5 ? '19px' : '26px';
      ov.querySelector('.rc-icon').innerHTML = info.icon || '';
      ov.querySelector('.rc-sub').textContent = info.sub || '';
      ov.querySelector('.rc-desc').textContent = info.desc || '';
      center.classList.add('hovering');
    }

    function focus(i) {
      if (i === state.cur) return;
      if (state.cur >= 0 && state.segs[state.cur]) state.segs[state.cur].classList.remove('focus');
      state.cur = i;
      if (i >= 0 && state.segs[i]) {
        state.segs[i].classList.add('focus');
        showInfo(state.items[i]);
      } else {
        showInfo(null);
      }
    }

    function zone(e) {
      const x = e.clientX - cx, y = e.clientY - cy;
      const d = Math.hypot(x, y);
      if (e.target.closest && e.target.closest('.radial-dock')) return { kind: 'dock' };
      if (d < RC) return { kind: 'center' };
      if (d <= R_OUT + 34 && state.items.length) {
        const a = Math.atan2(y, x);
        let best = 0, bestD = Infinity;
        state.items.forEach((it, i) => {
          const dd = angDist(a, it.ac);
          if (dd < bestD) { bestD = dd; best = i; }
        });
        if (state.partial && bestD > state.u * 0.75) return { kind: 'out' };
        return { kind: 'seg', i: best };
      }
      return { kind: 'out' };
    }

    function pick(i) {
      const it = state.items[i];
      if (!it) return;
      state.segs[i].classList.add('picked');
      setTimeout(() => {
        close();
        opts.onPick && opts.onPick(it);
      }, 140);
    }

    ov.addEventListener('mousemove', (e) => {
      const z = zone(e);
      ov.classList.toggle('hot', z.kind === 'seg' || (z.kind === 'center' && !!opts.onCenter));
      center.classList.toggle('center-hot', z.kind === 'center' && !!opts.onCenter);
      if (z.kind === 'seg') focus(z.i);
      else if (z.kind !== 'dock') focus(-1);
    });

    ov.addEventListener('click', (e) => {
      const btn = e.target.closest('.dock-btn');
      if (btn) {
        const a = actions[+btn.dataset.a];
        close();
        a && a.onClick && a.onClick();
        return;
      }
      const z = zone(e);
      if (z.kind === 'seg') pick(z.i);
      else if (z.kind === 'center' && opts.onCenter) { close(); opts.onCenter(); }
      else if (z.kind !== 'dock') close();
    });

    ov.addEventListener('mouseover', (e) => {
      const btn = e.target.closest('.dock-btn');
      if (!btn) return;
      const a = actions[+btn.dataset.a];
      focus(-1);
      showInfo({ label: a.title, desc: a.desc || '', color: a.danger ? '#f87171' : 'var(--accent)', icon: a.icon });
    });
    ov.addEventListener('mouseout', (e) => {
      if (e.target.closest('.dock-btn') && !(e.relatedTarget && e.relatedTarget.closest && e.relatedTarget.closest('.dock-btn'))) {
        if (state.cur < 0) showInfo(null);
      }
    });

    ov.addEventListener('contextmenu', (e) => {
      e.preventDefault();
      const z = zone(e);
      if (z.kind === 'seg') return pick(z.i);
      // Right-click elsewhere: close and pass the click to whatever is underneath.
      close(true);
      const under = document.elementFromPoint(e.clientX, e.clientY);
      if (under) {
        under.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: e.clientX, clientY: e.clientY }));
      }
    });

    ov.addEventListener('wheel', () => close(), { passive: true });

    ov.addEventListener('keydown', (e) => {
      const n = state.items.length;
      if (e.key === 'Escape') { e.preventDefault(); close(); return; }
      if (!n) return;
      if (e.key === 'ArrowRight' || e.key === 'ArrowDown' || (e.key === 'Tab' && !e.shiftKey)) {
        e.preventDefault(); focus((state.cur + 1 + n) % n);
      } else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp' || (e.key === 'Tab' && e.shiftKey)) {
        e.preventDefault(); focus(state.cur <= 0 ? n - 1 : state.cur - 1);
      } else if ((e.key === 'Enter' || e.key === ' ') && state.cur >= 0) {
        e.preventDefault(); pick(state.cur);
      } else if (e.key.length === 1 && /\S/.test(e.key)) {
        const k = e.key.toLowerCase();
        for (let s = 1; s <= n; s++) {
          const i = (Math.max(state.cur, -1) + s) % n;
          if (state.items[i].label.toLowerCase().startsWith(k)) { focus(i); break; }
        }
      }
    });

    state.onResize = () => close(true);
    window.addEventListener('resize', state.onResize);
    window.addEventListener('blur', state.onResize);

    requestAnimationFrame(() => {
      ov.classList.add('open');
      ov.focus({ preventScroll: true });
    });

    // ---- items ----
    function setItems(items, emptyMsg) {
      if (current !== state) return;
      items = (items || []).map((it, k) => ({ ...it, _k: k }));
      items.sort((a, b) => (ORDER.indexOf(a.cat) - ORDER.indexOf(b.cat)) || a._k - b._k);
      state.items = items;
      ring.classList.remove('loading');
      ring.classList.add('loaded');
      if (!items.length) {
        ring.classList.add('empty');
        if (emptyMsg) showInfo({ label: '—', desc: emptyMsg, color: 'var(--muted)' });
        return;
      }
      const lay = layout(items);
      const { groups, u } = lay;
      state.u = u;
      state.partial = lay.partial;
      const rMid = (R_IN + R_OUT) / 2;
      const track = ring.querySelector('.ring-track');
      const plate = document.createElementNS('http://www.w3.org/2000/svg', 'path');
      plate.setAttribute('class', 'ring-track');
      plate.setAttribute('d', platePath(lay));
      track.replaceWith(plate);

      let segHtml = '';
      items.forEach((it, i) => {
        const color = (CATS[it.cat] || CATS.action).color;
        const [tx, ty] = polar(rMid, it.ac);
        const dx = Math.cos(it.ac) * 9, dy = Math.sin(it.ac) * 9;
        const arcW = Math.min(u * rMid, 220);
        const fs = Math.max(10, Math.min(15, (arcW - 12) / (Math.max(3, it.label.length) * 0.66)));
        let content;
        if (it.icon) {
          content = `<svg x="${n2(tx - 11)}" y="${n2(ty - 26)}" width="22" height="22" viewBox="0 0 24 24" class="seg-icon">${it.icon}</svg>
            <text class="seg-label" x="${n2(tx)}" y="${n2(ty + 10)}" style="font-size:${Math.min(fs, 12.5)}px">${esc(it.label)}</text>`;
        } else if (it.sub) {
          content = `<text class="seg-label" x="${n2(tx)}" y="${n2(ty - 5)}" style="font-size:${n2(fs)}px">${esc(it.label)}</text>
            <text class="seg-sub" x="${n2(tx)}" y="${n2(ty + 10)}">${esc(it.sub)}</text>`;
        } else {
          content = `<text class="seg-label" x="${n2(tx)}" y="${n2(ty)}" style="font-size:${n2(fs)}px">${esc(it.label)}</text>`;
        }
        segHtml += `<g class="seg" data-i="${i}" style="--i:${i};--c:${color};--dx:${n2(dx)}px;--dy:${n2(dy)}px">
          <g class="seg-inner"><path class="seg-shape" d="${segPath(R_IN + STROKE / 2, R_OUT - STROKE / 2, it.a0, it.a1)}" fill-rule="evenodd"/>${content}</g></g>`;
      });
      segsG.innerHTML = segHtml;
      state.segs = Array.from(segsG.querySelectorAll('.seg'));

      // Category bands: a thin arc outside the ring with the category name.
      let bandHtml = '';
      const rl = R_OUT + 11;
      groups.forEach((g, gi) => {
        const cat = CATS[g.cat] || CATS.action;
        const name = cat.name.toUpperCase();
        if (groups.length === 1 && !lay.partial) {
          bandHtml += `<circle class="band-line" cx="${R}" cy="${R}" r="${rl}" stroke="${cat.color}"/>`;
          const pid = `rb${id}-${gi}`;
          bandHtml += `<path id="${pid}" d="${arcPath(rl + 6, -Math.PI / 2 - 0.9, -Math.PI / 2 + 0.9, false)}" fill="none"/>
            <text class="band-label" fill="${cat.color}"><textPath href="#${pid}" startOffset="50%" text-anchor="middle">${esc(name)}</textPath></text>`;
          return;
        }
        const p = (GAP / 2 + 2) / rl;
        bandHtml += `<path class="band-line" d="${arcPath(rl, g.a0 + p, g.a1 - p, false)}" stroke="${cat.color}"/>`;
        const am = (g.a0 + g.a1) / 2;
        const bottom = Math.sin(am) > 0.25;
        const rt = bottom ? rl + 15 : rl + 6;
        const need = name.length * 7.4 + 10;
        if ((g.a1 - g.a0) * rt >= need) {
          const pid = `rb${id}-${gi}`;
          bandHtml += `<path id="${pid}" d="${arcPath(rt, g.a0, g.a1, bottom)}" fill="none"/>
            <text class="band-label" fill="${cat.color}"><textPath href="#${pid}" startOffset="50%" text-anchor="middle">${esc(name)}</textPath></text>`;
        }
      });
      bandsG.innerHTML = bandHtml;

      void segsG.getBoundingClientRect();
      requestAnimationFrame(() => segsG.classList.add('in'));
    }

    return {
      setItems,
      close: () => { if (current === state) close(); },
      get isOpen() { return current === state; },
    };
  }

  function close(immediate) {
    const st = current;
    if (!st) return;
    current = null;
    window.removeEventListener('resize', st.onResize);
    window.removeEventListener('blur', st.onResize);
    const ov = st.ov;
    if (immediate) {
      ov.remove();
    } else {
      ov.classList.add('closing');
      ov.classList.remove('open');
      setTimeout(() => ov.remove(), 220);
    }
    if (st.prevFocus && st.prevFocus.focus) st.prevFocus.focus({ preventScroll: true });
    st.opts.onClose && st.opts.onClose();
  }

  window.Radial = { open, close, isOpen: () => !!current, CATS };
})();
