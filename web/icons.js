/* Icons: small UI glyphs (stroke) and big colored file-type icons. */
(function () {
  'use strict';

  const UI = {
    back: '<path d="M15 18l-6-6 6-6"/>',
    forward: '<path d="M9 18l6-6-6-6"/>',
    up: '<path d="M12 19V5"/><path d="M5 12l7-7 7 7"/>',
    refresh: '<path d="M20 12a8 8 0 1 1-2.34-5.66"/><path d="M20 4v5h-5"/>',
    search: '<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4.2-4.2"/>',
    grid: '<rect x="4" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.5"/>',
    list: '<path d="M9 6h11M9 12h11M9 18h11"/><path d="M4.5 6h.01M4.5 12h.01M4.5 18h.01" stroke-width="2.6"/>',
    eye: '<path d="M2.5 12s3.5-6.5 9.5-6.5 9.5 6.5 9.5 6.5-3.5 6.5-9.5 6.5S2.5 12 2.5 12z"/><circle cx="12" cy="12" r="2.8"/>',
    eyeOff: '<path d="M3 3l18 18"/><path d="M10.6 5.6A10 10 0 0 1 12 5.5c6 0 9.5 6.5 9.5 6.5a17 17 0 0 1-2.9 3.7M6.6 6.6A16.6 16.6 0 0 0 2.5 12s3.5 6.5 9.5 6.5a9.6 9.6 0 0 0 4.4-1"/><path d="M9.9 9.9a2.8 2.8 0 0 0 4.2 4.2"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M4.6 4.6L6 6M18 18l1.4 1.4M2.5 12h2M19.5 12h2M4.6 19.4L6 18M18 6l1.4-1.4"/>',
    moon: '<path d="M20.5 13.5A8.5 8.5 0 1 1 10.5 3.5a6.6 6.6 0 0 0 10 10z"/>',
    sortAsc: '<path d="M7 4v16"/><path d="M3.5 16.5L7 20l3.5-3.5"/><path d="M13 6h7M13 11h5M13 16h3"/>',
    sortDesc: '<path d="M7 4v16"/><path d="M3.5 7.5L7 4l3.5 3.5"/><path d="M13 6h3M13 11h5M13 16h7"/>',
    newFolder: '<path d="M3.5 7.5a2 2 0 0 1 2-2h3.8l2 2h7.2a2 2 0 0 1 2 2v7.5a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/><path d="M12 10.5v5M9.5 13h5"/>',
    open: '<path d="M14 4h6v6"/><path d="M20 4l-8.5 8.5"/><path d="M18 14v4.5a1.5 1.5 0 0 1-1.5 1.5h-11A1.5 1.5 0 0 1 4 18.5v-11A1.5 1.5 0 0 1 5.5 6H10"/>',
    reveal: '<path d="M3.5 17V7.5a2 2 0 0 1 2-2h3.8l2 2h7.2a2 2 0 0 1 2 2V11"/><path d="M3.5 17a2 2 0 0 0 2 2H11"/><circle cx="16.5" cy="16" r="3"/><path d="M21 20.5l-2.3-2.3"/>',
    rename: '<path d="M4 20h4L19 9a2.1 2.1 0 0 0-4-4L4 16z"/><path d="M13.5 6.5l4 4"/>',
    copy: '<rect x="8.5" y="8.5" width="11.5" height="11.5" rx="2"/><path d="M15.5 8.5V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v7.5a2 2 0 0 0 2 2h2.5"/>',
    cut: '<circle cx="6" cy="6.5" r="2.7"/><circle cx="6" cy="17.5" r="2.7"/><path d="M8.3 8L20 19M8.3 16L20 5"/>',
    paste: '<path d="M9 4.5H7a2 2 0 0 0-2 2V19a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V6.5a2 2 0 0 0-2-2h-2"/><rect x="9" y="3" width="6" height="3.2" rx="1"/>',
    trash: '<path d="M4 6.5h16"/><path d="M9 6.5V4.5h6v2"/><path d="M6.5 6.5l.9 12.6a1.5 1.5 0 0 0 1.5 1.4h6.2a1.5 1.5 0 0 0 1.5-1.4l.9-12.6"/><path d="M10 10.5v6M14 10.5v6"/>',
    close: '<path d="M6.5 6.5l11 11M17.5 6.5l-11 11"/>',
    check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    alert: '<path d="M12 8v5M12 16.5h.01"/><circle cx="12" cy="12" r="9"/>',
    selectAll: '<rect x="4" y="4" width="16" height="16" rx="2.5"/><path d="M8.5 12.2l2.4 2.4 4.8-5"/>',
    explorer: '<path d="M3.5 17.5V7.5a2 2 0 0 1 2-2h3.8l2 2h7.2a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/><path d="M3.5 10.5h17"/>',
    home: '<path d="M3.5 11L12 4l8.5 7"/><path d="M5.5 9.5V20h4.5v-5.5h4V20h4.5V9.5"/>',
    desktop: '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8.5 20h7M12 16v4"/>',
    download: '<path d="M12 3.5v11"/><path d="M7.5 10l4.5 4.5 4.5-4.5"/><path d="M5 20h14"/>',
    docs: '<path d="M14 3.5H7a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-10z"/><path d="M14 3.5v5h5"/><path d="M9 13h6M9 16.5h4"/>',
    pictures: '<rect x="3.5" y="4.5" width="17" height="15" rx="2.5"/><circle cx="9" cy="10" r="1.8"/><path d="M20.5 16l-4.5-4.5-8.5 8"/>',
    music: '<path d="M9 18V5.5l10.5-2v12.5"/><circle cx="6.5" cy="18" r="2.5"/><circle cx="17" cy="16" r="2.5"/>',
    video: '<rect x="3" y="5.5" width="13" height="13" rx="2.5"/><path d="M16 10l5-3v10l-5-3z"/>',
    disk: '<rect x="3" y="13" width="18" height="7" rx="2"/><path d="M5 13l2.6-7h8.8L19 13"/><path d="M16.5 16.5h.01" stroke-width="2.6"/>',
    usb: '<rect x="7" y="9.5" width="10" height="11.5" rx="2"/><path d="M9 9.5V3.5h6v6"/><path d="M11 6h.01M13 6h.01" stroke-width="2.4"/>',
    net: '<rect x="4" y="3.5" width="16" height="8" rx="2"/><path d="M12 11.5v5M4 20.5h16M12 16.5v4"/>',
    cd: '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="2.2"/>',
    computer: '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8.5 20h7M12 16v4"/>',
    convert: '<path d="M4.5 10a7.5 7.5 0 0 1 13.4-3.6L19.5 8"/><path d="M19.5 3.5V8H15"/><path d="M19.5 14a7.5 7.5 0 0 1-13.4 3.6L4.5 16"/><path d="M4.5 20.5V16H9"/>',
    chevron: '<path d="M9.5 6l6 6-6 6"/>',
  };

  function ui(name, cls) {
    return `<svg class="ui-ico${cls ? ' ' + cls : ''}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${UI[name] || ''}</svg>`;
  }

  // ---- file kinds -------------------------------------------------------
  const KIND = {};
  const addKind = (kind, exts) => exts.split(' ').forEach((e) => (KIND[e] = kind));
  addKind('image', 'jpg png webp bmp gif tiff ico heic avif svg tga jp2 dib ppm pcx psd raw cr2 nef');
  addKind('video', 'mp4 mkv avi mov webm wmv flv m4v mpg 3gp ts mts m2ts ogv vob f4v asf');
  addKind('audio', 'mp3 wav ogg flac aac m4a opus wma aiff amr ac3 mka caf mid midi');
  addKind('pdf', 'pdf');
  addKind('doc', 'doc docx rtf odt');
  addKind('sheet', 'xls xlsx ods csv tsv');
  addKind('slides', 'ppt pptx odp');
  addKind('text', 'txt md log ini cfg');
  addKind('code', 'json xml html css js mjs py java c cpp h cs php sh bat cmd ps1 yml yaml sql go rs kt');
  addKind('archive', 'zip rar 7z tar tar.gz tar.bz2 tar.xz gz bz2 xz');
  addKind('ebook', 'epub mobi fb2 xps oxps cbz');
  addKind('exe', 'exe msi lnk appx');

  const COLORS = {
    folder: '#f5b83d', image: '#38bdf8', video: '#a78bfa', audio: '#34d399', pdf: '#f87171',
    doc: '#60a5fa', sheet: '#22c55e', slides: '#fb923c', text: '#94a3b8', code: '#f472b6',
    archive: '#fbbf24', ebook: '#e879f9', exe: '#64748b', other: '#94a3b8',
  };

  const NAMES = {
    folder: 'Folder', image: 'Image', video: 'Video', audio: 'Audio', pdf: 'PDF document',
    doc: 'Word document', sheet: 'Spreadsheet', slides: 'Presentation', text: 'Text', code: 'Code',
    archive: 'Archive', ebook: 'E-book', exe: 'Application', other: 'File',
  };

  // Glyph drawn in the middle of the file icon, in the kind's color.
  const GLYPH = {
    image: '<path d="M13 31l6.5-8 5 6 3.5-3.5L35 31z" fill="C" stroke="none"/><circle cx="29" cy="18" r="3" fill="C" stroke="none"/>',
    video: '<path d="M19 15.5l12 7.5-12 7.5z" fill="C" stroke="none"/>',
    audio: '<path d="M21 29V16.5l10-2V27"/><circle cx="18.5" cy="29" r="2.8" fill="C"/><circle cx="28.5" cy="27" r="2.8" fill="C"/>',
    pdf: '<path d="M15 17h18M15 22h18M15 27h12"/>',
    doc: '<path d="M15 17h18M15 22h18M15 27h14"/>',
    sheet: '<rect x="14" y="15" width="20" height="16" rx="1.5"/><path d="M14 20.5h20M14 25.5h20M21 15v16"/>',
    slides: '<rect x="14" y="15" width="20" height="13" rx="1.5"/><path d="M24 28v4M20 32h8"/>',
    text: '<path d="M15 17h18M15 22h18M15 27h10"/>',
    code: '<path d="M20 17l-5 6 5 6M28 17l5 6-5 6"/>',
    archive: '<path d="M24 12v4M24 18v2M24 22v2" stroke-width="3"/><rect x="21" y="25" width="6" height="7" rx="1.5"/>',
    ebook: '<path d="M15 16.5c3-1 6-1 9 1.5 3-2.5 6-2.5 9-1.5V31c-3-1-6-1-9 1.5-3-2.5-6-2.5-9-1.5z"/><path d="M24 18v14"/>',
    exe: '<circle cx="24" cy="23" r="3.5"/><path d="M24 14.5v3M24 28.5v3M15.5 23h3M29.5 23h3M18 17l2 2M28 27l2 2M18 29l2-2M28 19l2-2"/>',
    other: '',
  };

  function kindOf(item) {
    if (item.dir) return 'folder';
    return KIND[item.ext] || 'other';
  }

  function esc(s) {
    return String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  }

  function fileIcon(ext, kind) {
    const c = COLORS[kind] || COLORS.other;
    const label = (ext || '').toUpperCase().slice(0, 5);
    const w = Math.max(18, 8 + label.length * 5.8);
    const glyph = (GLYPH[kind] || '').replace(/="C"/g, `="${c}"`);
    return `<svg class="ficon" viewBox="0 0 48 56" style="--k:${c}" aria-hidden="true">
      <path d="M8 2h22l14 14v34a4 4 0 0 1-4 4H8a4 4 0 0 1-4-4V6a4 4 0 0 1 4-4z" class="f-body"/>
      <path d="M30 2v10a4 4 0 0 0 4 4h10" class="f-fold"/>
      <g fill="none" stroke="${c}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">${glyph}</g>
      ${label ? `<rect x="1" y="38" width="${w}" height="12" rx="3" fill="${c}"/>
      <text x="${1 + w / 2}" y="46.6" text-anchor="middle" class="f-ext">${esc(label)}</text>` : ''}
    </svg>`;
  }

  function folderIcon() {
    return `<svg class="ficon folder" viewBox="0 0 56 48" aria-hidden="true">
      <path d="M4 9a4 4 0 0 1 4-4h12.5l5 5H48a4 4 0 0 1 4 4v3H4z" fill="#d9951f"/>
      <path d="M4 15.5h48V39a4 4 0 0 1-4 4H8a4 4 0 0 1-4-4z" fill="url(#fg)"/>
      <path d="M4 15.5h48v2.5H4z" fill="#ffd27a" opacity=".55"/>
    </svg>`;
  }

  // Shared gradients, defined once (duplicate ids inside every icon would be fragile).
  document.addEventListener('DOMContentLoaded', () => {
    const defs = document.createElement('div');
    defs.innerHTML = `<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>
      <linearGradient id="fg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffc94d"/><stop offset="1" stop-color="#f2a926"/></linearGradient>
    </defs></svg>`;
    document.body.prepend(defs.firstChild);
  });

  function driveIcon(type) {
    const glyph = { usb: 'usb', net: 'net', cd: 'cd' }[type] || 'disk';
    return `<div class="drive-ico">${ui(glyph)}</div>`;
  }

  function bigIcon(item) {
    if (item.drive) return driveIcon(item.dtype);
    if (item.dir) return folderIcon();
    return fileIcon(item.ext, kindOf(item));
  }

  window.Icons = { UI, ui, fileIcon, folderIcon, driveIcon, bigIcon, kindOf, esc, COLORS, NAMES, KIND };
})();
