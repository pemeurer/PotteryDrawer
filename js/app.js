/* PotteryDrawer – Vektorzeichenprogramm für Keramikzeichnungen und archäologische Tafeln.
   Einheiten: Dokument in mm (DIN A4 hoch). Fund-Geometrie in Original-mm (1:1), dargestellt im Fundmaßstab. */
(function () {
  'use strict';
  var G = PD.G;
  /* Übersetzung: t() = Benutzeroberfläche, tp() = Texte auf der Tafel (Sprache der Tafel, doc.style.lang).
     N_() / NP_() markieren Texte in Tabellen, die erst beim Anzeigen durch t() bzw. tp() laufen (für tools/gen_i18n.py). */
  var I = PD.i18n, t = I.t;
  function N_(s) { return s; }
  function NP_(s) { return s; }
  function plateLang() { var d = S.doc && S.doc.style; return (d && d.lang) || 'de'; }
  function tp(s, p) { return I.tp(plateLang(), s, p); }
  function decP(s) { return plateLang() === 'en' ? String(s).replace(',', '.') : String(s); }   // Dezimaltrenner auf der Tafel
  var PT = 25.4 / 72;                                  // mm je Punkt
  var PAGE = { w: 210, h: 297 };
  var FRAME = { x: 15, y: 25, w: 180, h: 239 };        // aus den Vorlage-Tafeln gemessen
  var MINH = 8;
  var INK = '#1a1a1a';
  var SZ = { label: 7, title: 10, heading: 14, caption: 10, tafel: 8 };   // pt, aus den Vorlagen
  var FONTS = [
    [N_('Helvetica / Arial (wie Vorlage)'), "'Helvetica Neue', Helvetica, Arial, sans-serif"],
    ['Arial', 'Arial, sans-serif'], ['Arial Narrow', "'Arial Narrow', Arial, sans-serif"],
    ['Calibri', 'Calibri, sans-serif'], ['Segoe UI', "'Segoe UI', sans-serif"], ['Verdana', 'Verdana, sans-serif'],
    ['Times New Roman', "'Times New Roman', serif"], ['Cambria', 'Cambria, serif'], ['Georgia', 'Georgia, serif'],
    ['Garamond', 'Garamond, serif'], ['Courier New', "'Courier New', monospace"]
  ];
  var SCALES = ['1:1', '2:3', '1:2', '1:3', '1:4', '1:5', '1:10', '2:1'];
  var GARAMOND = "'Adobe Garamond Pro', 'EB Garamond', Garamond, 'Times New Roman', serif";
  var ROTIS = "'Rotis Sans Serif', 'Rotis Sans Serif Std', 'Segoe UI', 'Myriad Pro', Arial, sans-serif";
  /* Stilvorlagen, aus den Beispielseiten abgeleitet (Maße in pt bzw. mm auf dem Papier) */
  var STYLES = {
    standard: { name: N_('Standard (Grabungstafeln, Helvetica)'), font: FONTS[0][1], capFont: FONTS[0][1], frame: true, hlines: true, vlines: true, titles: true, header: 'tafel', headerSize: 8,
      labelPos: 'below', labelSize: 7, capSize: 10, capAlign: 'middle', capMode: 'standard', lineWidth: 0.5, ink: '#1a1a1a', radius: 'off', radiusSize: 6, scaleBar: false },
    air: { name: 'Archäologie im Rheinland', font: ROTIS, capFont: ROTIS, frame: false, hlines: false, vlines: false, titles: false, header: 'none', headerSize: 8,
      labelPos: 'right', labelSize: 8, capSize: 8, capAlign: 'start', capMode: 'air', lineWidth: 0.35, ink: '#333333', radius: 'off', radiusSize: 6, scaleBar: true },
    bjb: { name: 'Bonner Jahrbücher', font: "'Frutiger', 'Myriad Pro', 'Segoe UI', Arial, sans-serif", capFont: GARAMOND, frame: false, hlines: true, vlines: true, titles: false, header: 'running', headerSize: 10,
      labelPos: 'belowright', labelSize: 8, capSize: 9.5, capAlign: 'start', capMode: 'bjb', lineWidth: 0.35, ink: '#1a1a1a', radius: 'off', radiusSize: 6, scaleBar: false },
    kjb: { name: 'Kölner Jahrbuch', font: "Arial, 'Helvetica Neue', Helvetica, sans-serif", capFont: GARAMOND, frame: false, hlines: false, vlines: false, titles: false, header: 'running', headerSize: 10,
      labelPos: 'right', labelSize: 9, capSize: 9.5, capAlign: 'middle', capMode: 'kjb', lineWidth: 0.3, ink: '#1a1a1a', radius: 'above', radiusSize: 6, scaleBar: false }
  };
  function ST() { var d = S.doc && S.doc.style; return Object.assign({}, STYLES[(d && d.preset) || 'standard'] || STYLES.standard, d || {}); }
  var WORDS = { '1:1': NP_('natürliche Größe'), '2:1': NP_('doppelte natürliche Größe'), '1:2': NP_('halbe natürliche Größe'), '2:3': NP_('zwei Drittel natürlicher Größe'), '1:3': NP_('ein Drittel natürlicher Größe'),
    '3:4': NP_('drei Viertel natürlicher Größe'), '1:4': NP_('ein Viertel natürlicher Größe'), '1:5': NP_('ein Fünftel natürlicher Größe'), '1:6': NP_('ein Sechstel natürlicher Größe'), '1:10': NP_('ein Zehntel natürlicher Größe') };
  function scaleFmt(sc, approx) {
    var a = approx ? tp('ca.') + ' ' : '';
    return ST().capMode === 'kjb' ? tp('M {s}', { s: (a + sc).replace(':', ' : ') }) : tp('M. {s}', { s: a + sc });
  }
  function cap1(s) { var c = s.charAt(0); return (plateLang() === 'tr' ? c.toLocaleUpperCase('tr') : c.toUpperCase()) + s.slice(1); }   // el: Akzent behalten (Ένα)

  var $ = function (id) { return document.getElementById(id); };
  var svg = $('cv'), gPage = $('gPage'), gObjs = $('gObjs'), gUI = $('gUI'), panel = $('panel');

  var S = {
    doc: null, pi: 0, tool: 'select',
    sel: { ids: [], child: null, anchors: [] },
    view: { x: -20, y: -10, z: 3 },
    style: { stroke: INK, width: 0.5, fill: 'none', dash: 'solid' },
    showVorlagen: true, refPt: (function () { try { var v = parseInt(localStorage.getItem('pd.refPt'), 10); return v >= 0 && v <= 8 ? v : 4; } catch (e) { return 4; } })(), snap: localStorage.getItem('pd.snap') !== '0', guides: null, smooth: 1.5, tab: 'props', open: {},
    pen: null, free: null, marquee: null, calib: null, drag: null, cursor: null, space: false
  };
  var assets = {};           // id -> {dataUrl, url, w, h}
  var hist = [], hidx = -1, clip = null, fileHandle = null, els = {}, lastPanelKey = '';

  /* ---------- Hilfen ---------- */
  function uid() { return Math.random().toString(36).slice(2, 9); }
  function esc(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'); }
  function num(v, d) { var n = parseFloat(String(v).replace(',', '.')); return isFinite(n) ? n : d; }
  function de(n, dig) { return String(Math.round(n * Math.pow(10, dig)) / Math.pow(10, dig)).replace('.', ','); }
  function r3(n) { return Math.round(n * 1000) / 1000; }
  function clone(o) { return JSON.parse(JSON.stringify(o)); }
  function parseScale(s) {
    var m = String(s || '').replace(/,/g, '.').match(/([\d.]+)\s*:\s*([\d.]+)/);
    if (!m) return 1 / 3;
    var v = parseFloat(m[1]) / parseFloat(m[2]);
    return isFinite(v) && v > 0 ? v : 1 / 3;
  }
  function fmtScale(v) {
    for (var i = 0; i < SCALES.length; i++) if (Math.abs(parseScale(SCALES[i]) / v - 1) < 0.004) return SCALES[i];
    var nice = [[3, 4], [3, 2], [1, 6], [1, 8], [1, 20], [3, 1], [4, 1], [5, 1]];
    for (i = 0; i < nice.length; i++) if (Math.abs(nice[i][0] / nice[i][1] / v - 1) < 0.004) return nice[i][0] + ':' + nice[i][1];
    return v < 1 ? '1:' + de(1 / v, 2) : de(v, 2) + ':1';
  }
  function toast(msg, ms) {
    var t = $('toast'); t.textContent = msg; t.classList.add('show');
    clearTimeout(toast.t); toast.t = setTimeout(function () { t.classList.remove('show'); }, ms || 3200);
  }
  function h(tag, attrs) {
    var el = document.createElement(tag), k;
    for (k in attrs || {}) {
      var v = attrs[k];
      if (v == null || v === false) continue;
      if (k.slice(0, 2) === 'on') el.addEventListener(k.slice(2), v);
      else if (k === 'class') el.className = v;
      else if (k === 'text') el.textContent = v;
      else if (k in el && k !== 'list') el[k] = v;
      else el.setAttribute(k, v);
    }
    for (var i = 2; i < arguments.length; i++) {
      var c = arguments[i];
      if (c == null || c === false) continue;
      (Array.isArray(c) ? c : [c]).forEach(function (x) { if (x != null && x !== false) el.appendChild(typeof x === 'string' ? document.createTextNode(x) : x); });
    }
    return el;
  }

  /* ---------- Modell ---------- */
  function newPage(n, lang) {         // Vorgabetexte in der Sprache der Tafel
    var fs = I.tp(lang, NP_('FS {n}'), { n: 1 });
    return { id: uid(), number: n, title: fs, scale: '1:3', captionAuto: true, caption: '', showFrame: true,
      sectors: [{ id: uid(), heading: fs, title: I.tp(lang, NP_('Profil {p}, Nr. {n}'), { p: 1, n: 1 }), h: 60 }], objs: [] };
  }
  function newDoc() {                   // neue Dokumente: Tafelsprache = aktuelle Sprache der Oberfläche
    var lang = I.lang();
    return { app: 'PotteryDrawer', version: 1, font: FONTS[0][1], style: { preset: 'standard', lang: lang }, pages: [newPage(1, lang)] };
  }
  function page() { return S.doc.pages[S.pi]; }
  function objById(id) { var o = page().objs; for (var i = 0; i < o.length; i++) if (o[i].id === id) return o[i]; return null; }
  function childById(item, id) { for (var i = 0; i < item.ch.length; i++) if (item.ch[i].id === id) return item.ch[i]; return null; }
  function selObjs() { return S.sel.ids.map(objById).filter(Boolean); }
  function selItem() { var o = selObjs(); return o.length === 1 && o[0].type === 'item' ? o[0] : null; }
  function selChild() {
    if (!S.sel.child) return null;
    var it = objById(S.sel.child.item); if (!it) return null;
    var c = childById(it, S.sel.child.id); return c ? { item: it, ch: c } : null;
  }
  function isc(item) { return parseScale(item.scale); }
  function toLocal(item, p) { var s = isc(item); return { x: (p.x - item.x) / s, y: (p.y - item.y) / s }; }
  function toPage(item, p) { var s = isc(item); return { x: item.x + p.x * s, y: item.y + p.y * s }; }

  function imgCorners(c) {
    var cx = c.x + c.w / 2, cy = c.y + c.h / 2, a = (c.rot || 0) * Math.PI / 180, co = Math.cos(a), si = Math.sin(a);
    return [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(function (k) {
      var dx = k[0] * c.w / 2, dy = k[1] * c.h / 2;
      return { x: cx + dx * co - dy * si, y: cy + dx * si + dy * co };
    });
  }
  function childBBox(c) { return G.polyBBox(c.t === 'img' ? imgCorners(c) : G.flatten(c)); }
  function isVorlage(c) { return c.t === 'img' && c.role === 'vorlage'; }
  function itemBBoxLocal(item, contentOnly) {
    var bb = null, any = false;
    item.ch.forEach(function (c) {
      if (c.t === 'path' && !c.pts.length) return;
      if (contentOnly && isVorlage(c)) return;
      bb = G.unionBBox(bb, childBBox(c)); any = true;
    });
    if (!any && contentOnly) return itemBBoxLocal(item, false);
    return bb;
  }
  function itemBBox(item, contentOnly) {
    var b = itemBBoxLocal(item, contentOnly), s = isc(item);
    if (!b) return { x0: item.x, y0: item.y, x1: item.x, y1: item.y };
    return { x0: item.x + b.x0 * s, y0: item.y + b.y0 * s, x1: item.x + b.x1 * s, y1: item.y + b.y1 * s };
  }
  function objBBox(o) {
    if (o.type === 'item') return itemBBox(o, false);
    var e = els[o.id];
    if (e) { try {
      var b = e.g.getBBox(), bb = { x0: b.x, y0: b.y, x1: b.x + b.width, y1: b.y + b.height };
      if (!o.rot) return bb;
      var a = o.rot * Math.PI / 180, co = Math.cos(a), si = Math.sin(a);          // gedrehter Text: Hülle der gedrehten Ecken
      return G.polyBBox([[bb.x0, bb.y0], [bb.x1, bb.y0], [bb.x1, bb.y1], [bb.x0, bb.y1]].map(function (q) { var dx = q[0] - o.x, dy = q[1] - o.y; return { x: o.x + dx * co - dy * si, y: o.y + dx * si + dy * co }; }));
    } catch (err) { /* nicht sichtbar */ } }
    return { x0: o.x, y0: o.y - 3, x1: o.x + 10, y1: o.y };
  }
  function labelText(item) {
    var show = item.showScale === 'always' || (item.showScale !== 'never' && Math.abs(isc(item) / parseScale(refScale(item)) - 1) > 0.004);
    var t = (item.no || '').trim();
    if (show) t += (t ? ' ' : '') + '(' + scaleFmt(item.scale, item.approx) + ')';
    return t;
  }
  function labelPos(item) {
    var b = itemBBox(item, true), l = item.label || { dx: 0, dy: 0 }, st = ST(), extra = st.radius === 'below' && showsRadius(item) ? 2.8 : 0;
    if (st.labelPos === 'right') return { x: b.x1 + 1.6 + l.dx, y: b.y1 + l.dy, a: 'start' };
    if (st.labelPos === 'belowright') return { x: b.x1 + l.dx, y: b.y1 + 3.6 + extra + l.dy, a: 'end' };
    return { x: (b.x0 + b.x1) / 2 + l.dx, y: b.y1 + 3.6 + extra + l.dy, a: 'middle' };
  }
  function captionText(pg) {
    if (!pg.captionAuto) return pg.caption || '';
    var info = si(pg), st = ST(), t = pg.title || '';
    var sc = (!info.uniform || st.scaleBar || !info.all.length && st.capMode !== 'standard') ? '' : scalePhrase(info.all.length ? info.all : [], info.R);
    if (st.capMode === 'bjb') return tp('Tafel {n}', { n: pg.number }) + '  ' + (t ? t + (sc ? ', ' + sc : '.') : (sc ? cap1(sc) : ''));
    if (st.capMode === 'kjb') return tp('Abb. {n}.', { n: pg.number }) + ' ' + (t ? t + (sc ? ' ' : '.') : '') + sc;
    if (st.capMode === 'air') return pg.number + ' ' + (t ? t + (sc ? '. ' : '') : '') + sc;
    return (t ? t + (sc ? '. ' : '.') : '') + sc;       // Maßstäbe je Sektor verschieden -> Angabe steht in den Sektoren
  }
  function layout(pg) {
    var y = FRAME.y, end = FRAME.y + FRAME.h, n = pg.sectors.length, out = [];
    pg.sectors.forEach(function (s, i) {
      var hh = i === n - 1 ? end - y : Math.max(MINH, Math.min(s.h, end - y - MINH * (n - 1 - i)));
      out.push({ s: s, y0: y, y1: y + hh }); y += hh;
    });
    return out;
  }
  function anchorY(o) { if (o.type === 'item') { var b = itemBBox(o, true); return (b.y0 + b.y1) / 2; } return o.y; }
  /* Maßstab je Sektor/Spalte: fest (ref.scale) oder automatisch der häufigste Maßstab der Funde darin */
  var SI = null;
  function scalePhrase(items, ref) {
    var dev = items.some(function (o) { return Math.abs(isc(o) / parseScale(ref) - 1) > 0.004; }), cm = ST().capMode;
    var unless = dev ? ', ' + tp('soweit nicht anders angegeben') : '';
    if (cm === 'bjb') return (WORDS[ref] ? tp(WORDS[ref]) : tp('M. {s}', { s: ref })) + unless + '.';
    if (cm === 'kjb') return scaleFmt(ref) + unless + '.';
    return dev ? tp('Funde soweit nicht anders angegeben M. {s}.', { s: ref }) : tp('Funde M. {s}.', { s: ref });
  }
  function si(pg) {
    if (SI && SI.pg === pg) return SI;
    var cs = [], byId = {}, all = [];
    layout(pg).forEach(function (l) { cols(l.s).forEach(function (c) { cs.push({ x0: c.x0, x1: c.x1, y0: l.y0, y1: l.y1, ref: c.split || l.s, items: [] }); }); });
    pg.objs.forEach(function (o) {
      if (o.type !== 'item' || o.hidden) return;
      var b = itemBBox(o, true), x = (b.x0 + b.x1) / 2, y = (b.y0 + b.y1) / 2, best = null, bd = Infinity;
      cs.forEach(function (c) { var d = Math.hypot(Math.max(c.x0 - x, 0, x - c.x1), Math.max(c.y0 - y, 0, y - c.y1)); if (d < bd) { bd = d; best = c; } });
      best.items.push(o); all.push(o);
    });
    var uniq = {};
    cs.forEach(function (c) {
      var cnt = {}, top = null;
      c.items.forEach(function (o) { cnt[o.scale] = (cnt[o.scale] || 0) + 1; });
      Object.keys(cnt).forEach(function (k) { if (top == null || cnt[k] > cnt[top] || (cnt[k] === cnt[top] && k === pg.scale)) top = k; });
      c.scale = c.ref.scale || top || pg.scale;
      c.items.forEach(function (o) { byId[o.id] = c.scale; });
      if (c.items.length) uniq[c.scale] = 1;
    });
    var u = Object.keys(uniq);
    return (SI = { pg: pg, cells: cs, byId: byId, all: all, uniform: u.length <= 1, R: u[0] || pg.scale });
  }
  function refScale(item) { return si(page()).byId[item.id] || page().scale; }
  function anchorX(o) { if (o.type === 'item') { var b = itemBBox(o, true); return (b.x0 + b.x1) / 2; } return o.x; }
  var MINW = 10;
  function op(c) { return c.opacity != null && c.opacity < 1 ? ' opacity="' + c.opacity + '"' : ''; }
  /* Spalten eines Sektors. Senkrechte Trennlinien: s.v = [{id, x (mm ab Rahmen links), heading, title}] */
  function cols(s) {
    var v = (s.v || []).slice().sort(function (a, b) { return a.x - b.x; }), out = [{ x0: FRAME.x, split: null, heading: s.heading, title: s.title }];
    v.forEach(function (c) { out[out.length - 1].x1 = FRAME.x + c.x; out.push({ x0: FRAME.x + c.x, split: c, heading: c.heading, title: c.title }); });
    out[out.length - 1].x1 = FRAME.x + FRAME.w; return out;
  }
  function setSplitX(pg, li, split, newX, moveObjs) {       // newX in mm ab Rahmen links
    var L = layout(pg)[li], cs = cols(L.s), k;
    for (k = 1; k < cs.length; k++) if (cs[k].split === split) break;
    if (k >= cs.length) return;
    var lo = cs[k - 1].x0 - FRAME.x + MINW, hi = cs[k].x1 - FRAME.x - MINW;
    newX = Math.max(lo, Math.min(hi, newX)); var d = newX - split.x; if (!d || lo > hi) return;
    if (moveObjs) pg.objs.forEach(function (o) { var y = anchorY(o), x = anchorX(o); if (y >= L.y0 && y < L.y1 && x >= cs[k].x0 && x < cs[k].x1) o.x += d; });
    split.x = newX;
  }
  function setSectorHeight(pg, i, newH, moveObjs) {
    var L = layout(pg), n = pg.sectors.length;
    if (i >= n - 1) return;
    var cur = L[i].y1 - L[i].y0, maxH = FRAME.y + FRAME.h - L[i].y0 - MINH * (n - 1 - i);
    newH = Math.max(MINH, Math.min(newH, maxH));
    var d = newH - cur;
    for (var k = i + 1; k < n - 1; k++) pg.sectors[k].h = L[k].y1 - L[k].y0;
    pg.sectors[i].h = newH;
    if (moveObjs && d) pg.objs.forEach(function (o) { if (anchorY(o) >= L[i].y1) o.y += d; });
  }

  /* ---------- SVG-Erzeugung (Anzeige und Export teilen sich den Code) ---------- */
  function fontAttr(f) { return ' font-family="' + esc(f || S.doc.font) + '"'; }
  function textEl(x, y, str, sizePt, extra, font) {
    return '<text x="' + r3(x) + '" y="' + r3(y) + '" font-size="' + r3(sizePt * PT) + '"' + fontAttr(font) + ' fill="' + INK + '"' + (extra || '') + ' xml:space="preserve">' + esc(str) + '</text>';
  }
  var mctx = null;
  function measure(str, sizePt, font) {
    mctx = mctx || document.createElement('canvas').getContext('2d');
    mctx.font = (sizePt * PT * 10) + 'px ' + (font || S.doc.font); return mctx.measureText(str).width / 10;
  }
  function wrapText(str, x, y, maxW, sizePt, align, font) {
    var lines = [];
    String(str).split('\n').forEach(function (para) {
      var cur = '';
      para.split(/ +/).forEach(function (w) { var t = cur ? cur + ' ' + w : w; if (cur && measure(t, sizePt, font) > maxW) { lines.push(cur); cur = w; } else cur = t; });
      lines.push(cur);
    });
    var lh = sizePt * PT * 1.25, a = align && align !== 'start' ? ' text-anchor="' + align + '"' : '';
    return lines.map(function (l, i) { return textEl(x, y + i * lh, l, sizePt, a, font); }).join('');
  }
  /* Maßstabsleiste: wählt eine runde Länge (cm), die auf dem Papier etwa 3 cm lang ist */
  function scaleBarMarkup(cx, y, sc) {
    var s = parseScale(sc), best = null, st = ST();
    [1, 2, 3, 4, 5, 10, 20, 25, 50, 100].forEach(function (cm) { var len = cm * 10 * s, d = Math.abs(len - 32); if (len >= 12 && len <= 70 && (!best || d < best.d)) best = { cm: cm, len: len, d: d }; });
    if (!best) best = { cm: 1, len: 10 * s };
    var x0 = cx - best.len / 2, x1 = cx + best.len / 2, tk = 1.1;
    return '<path d="M' + r3(x0) + ' ' + r3(y - tk) + 'V' + r3(y) + 'H' + r3(x1) + 'V' + r3(y - tk) + 'M' + r3(cx) + ' ' + r3(y) + 'V' + r3(y - tk * 0.7) + '" fill="none" stroke="' + INK + '" stroke-width="' + r3(0.4 * PT) + '"/>' +
      textEl(x0, y - tk - 0.9, '0', st.labelSize, ' text-anchor="middle"') + textEl(x1, y - tk - 0.9, tp('{n} cm', { n: decP(de(best.cm, 1)) }), st.labelSize, ' text-anchor="middle"');
  }
  function pageMarkup(pg, exp, bg) {
    var m = '', st = ST();
    if (bg !== false) m += '<rect x="0" y="0" width="' + PAGE.w + '" height="' + PAGE.h + '" fill="#fff"/>';
    var autoLeft = S.doc.headerAuto === 'evenRight' ? Math.abs(pg.number % 2) === 1 : pg.number % 2 === 0;          // projektweite Automatik
    var left = pg.headerSide === 'left' || (pg.headerSide !== 'right' && autoLeft), ox = left ? FRAME.x : FRAME.x + FRAME.w, oa = left ? '' : ' text-anchor="end"';
    if (st.header === 'tafel') m += textEl(ox, 17.6, tp('Tafel {n}', { n: pg.number }), st.headerSize || SZ.tafel, ' font-weight="bold"' + oa);
    else if (st.header === 'running') {
      if (st.runTitle) m += textEl(PAGE.w / 2, 17.6, st.runTitle, st.headerSize, ' text-anchor="middle"', st.capFont);
      m += textEl(ox, 17.6, tp('Tafel {n}', { n: pg.number }), st.headerSize, oa, st.capFont);
    }
    var L = layout(pg), lw = r3(0.4 * PT), fr = pg.showFrame;
    L.forEach(function (l, i) {
      cols(l.s).forEach(function (c) {
        var y = l.y0;
        if (st.titles) {
          if (c.heading) { m += textEl(c.x0 + 2.6, y + 6.6, c.heading, SZ.heading); y += 5.2; }
          if (c.title) m += textEl(c.x0 + 2.6, y + 5.2, c.title, SZ.title);
        }
        if (c.split && fr && st.vlines) m += '<line x1="' + r3(c.x0) + '" x2="' + r3(c.x0) + '" y1="' + r3(l.y0) + '" y2="' + r3(l.y1) + '" stroke="' + INK + '" stroke-width="' + lw + '"/>';
      });
      if (i > 0 && fr && st.hlines) m += '<line x1="' + FRAME.x + '" x2="' + (FRAME.x + FRAME.w) + '" y1="' + r3(l.y0) + '" y2="' + r3(l.y0) + '" stroke="' + INK + '" stroke-width="' + lw + '"/>';
    });
    if (fr && st.frame) m += '<rect x="' + FRAME.x + '" y="' + FRAME.y + '" width="' + FRAME.w + '" height="' + FRAME.h + '" fill="none" stroke="' + INK + '" stroke-width="' + lw + '"/>';
    var info = si(pg);
    if (!info.uniform) info.cells.forEach(function (c) {
      if (!c.items.length) return;
      if (st.scaleBar) m += scaleBarMarkup((c.x0 + c.x1) / 2, c.y1 - 3, c.scale);
      else { var ph = scalePhrase(c.items, c.scale); m += textEl((c.x0 + c.x1) / 2, c.y1 - 2.4, st.capMode === 'bjb' ? cap1(ph) : ph, SZ.tafel, ' text-anchor="middle"'); }
    });
    else if (st.scaleBar && info.all.length) m += scaleBarMarkup(PAGE.w / 2, FRAME.y + FRAME.h - 3, info.R);
    var cap = captionText(pg);
    if (cap) m += wrapText(cap, st.capAlign === 'middle' ? PAGE.w / 2 : FRAME.x, FRAME.y + FRAME.h + 6.6, FRAME.w, st.capSize, st.capAlign, st.capFont);
    return m;
  }
  function pathMarkup(c, s) {
    if (!c.pts.length) return '';
    var w = (c.width || 0.5) * PT / s, a = ' d="' + G.pathD(c) + '" fill="' + (c.fill && c.fill !== 'none' ? c.fill : 'none') + '" fill-rule="evenodd"';
    if (c.stroke && c.stroke !== 'none') {
      a += ' stroke="' + c.stroke + '" stroke-width="' + r3(w) + '" stroke-linejoin="round" stroke-linecap="' + (c.dash === 'dotted' ? 'round' : 'butt') + '"';
      if (c.dash === 'dashed') a += ' stroke-dasharray="' + r3(1.3 / s) + ' ' + r3(0.9 / s) + '"';
      if (c.dash === 'dotted') a += ' stroke-dasharray="' + r3(0.01 / s) + ' ' + r3(0.7 / s) + '"';
    } else a += ' stroke="none"';
    return '<path' + a + op(c) + '/>';
  }
  function imgMarkup(c, exp) {
    var as = assets[c.asset]; if (!as) return '';
    var cx = r3(c.x + c.w / 2), cy = r3(c.y + c.h / 2), tr = '';
    if (c.rot) tr += 'rotate(' + r3(c.rot) + ' ' + cx + ' ' + cy + ')';
    if (c.flip) tr += ' translate(' + cx + ' 0) scale(-1 1) translate(' + (-cx) + ' 0)';
    return '<image href="' + (exp ? as.dataUrl : as.url) + '" x="' + r3(c.x) + '" y="' + r3(c.y) + '" width="' + r3(c.w) + '" height="' + r3(c.h) + '" preserveAspectRatio="none"' +
      (c.opacity != null && c.opacity < 1 ? ' opacity="' + c.opacity + '"' : '') + (!exp && c.role === 'vorlage' ? ' style="mix-blend-mode:multiply"' : '') + (tr ? ' transform="' + tr.trim() + '"' : '') + '/>';
  }
  function geoMarkup(item, exp, withVorlagen) {
    var s = isc(item), m = '';
    item.ch.forEach(function (c) {
      if (c.hidden) return;
      if (c.t === 'img') { if (c.role !== 'vorlage' || withVorlagen) m += imgMarkup(c, exp); }
      else m += pathMarkup(c, s);
    });
    return m;
  }
  function geoTransform(item) { return 'translate(' + r3(item.x) + ' ' + r3(item.y) + ') scale(' + r3(isc(item) * 1000) / 1000 + ')'; }
  function labelMarkup(item) {
    var st = ST(), m = '', t = labelText(item);
    if (t) { var p = labelPos(item); m += textEl(p.x, p.y, t, st.labelSize, ' text-anchor="' + p.a + '"'); }
    if (showsRadius(item)) { var r = radiusPos(item); m += textEl(r.x, r.y, tp('r = {r} cm', { r: (item.diaUnsure ? tp('ca.') + ' ' : '') + decP(de(item.dia / 2, 2)) }), st.radiusSize || 6, ' text-anchor="middle"'); }
    return m;
  }
  function showsRadius(item) { return ST().radius !== 'off' && item.dia > 0 && item.showRadius !== false; }
  /* Achse (Innen/Außen-Trennlinie) und Randhöhe eines ergänzten Gefäßes in Seiten-mm */
  function vesselRefs(item) {
    var ax = null, rim = null;
    item.ch.forEach(function (c) {
      if (c.t !== 'path' || !c.gen || c.pts.length !== 2 || c.hidden) return;
      var a = c.pts[0], b = c.pts[1];
      if (Math.abs(a.x - b.x) < 1e-6) ax = toPage(item, a).x; else if (Math.abs(a.y - b.y) < 1e-6 && rim == null) rim = toPage(item, a).y;
    });
    return { axis: ax, rim: rim };
  }
  function radiusPos(item) {
    var b = itemBBox(item, true), v = vesselRefs(item), x = v.axis != null ? v.axis : (b.x0 + b.x1) / 2;
    return ST().radius === 'below' ? { x: x, y: b.y1 + 2.6 } : { x: x, y: b.y0 - 1.2 };
  }
  /* ---------- Einrasten ---------- */
  function objRefs(o) {
    var b = o.type === 'item' ? itemBBox(o, true) : objBBox(o), v = o.type === 'item' ? vesselRefs(o) : {};
    var xs = [b.x0, (b.x0 + b.x1) / 2, b.x1], ys = [b.y0, (b.y0 + b.y1) / 2, b.y1];
    if (v.axis != null) xs.push(v.axis);
    if (v.rim != null) ys.push(v.rim);
    return { b: b, xs: xs, ys: ys, ax: v.axis != null ? v.axis : null, rim: v.rim != null ? v.rim : null };
  }
  function snapPrep(objs) {
    var mb = null; objs.forEach(function (o) { mb = G.unionBBox(mb, objRefs(o).b); });
    var R = objs.length === 1 ? objRefs(objs[0]) : { xs: [mb.x0, (mb.x0 + mb.x1) / 2, mb.x1], ys: [mb.y0, (mb.y0 + mb.y1) / 2, mb.y1] };
    return { objs: objs, b: mb, xs: R.xs, ys: R.ys, ax: objs.length === 1 ? R.ax : null, rim: objs.length === 1 ? R.rim : null };
  }
  function snapMove(M, d) {
    var pg = page(), t = 7 * px(), mb = M.b, cx = (mb.x0 + mb.x1) / 2 + d.x, cy = (mb.y0 + mb.y1) / 2 + d.y, tx = [], ty = [];
    layout(pg).forEach(function (l) { cols(l.s).forEach(function (c) {
      if (cx >= c.x0 && cx <= c.x1 && cy >= l.y0 && cy <= l.y1) { tx.push({ v: (c.x0 + c.x1) / 2, a: l.y0, b: l.y1, ax: true }); ty.push({ v: (l.y0 + l.y1) / 2, a: c.x0, b: c.x1 }); }
    }); });
    pg.objs.forEach(function (o) {
      if (M.objs.indexOf(o) >= 0 || o.hidden) return;
      var R = objRefs(o);
      R.xs.forEach(function (v) { tx.push({ v: v, a: Math.min(R.b.y0, mb.y0 + d.y), b: Math.max(R.b.y1, mb.y1 + d.y), ax: v === R.ax }); });
      R.ys.forEach(function (v) { ty.push({ v: v, a: Math.min(R.b.x0, mb.x0 + d.x), b: Math.max(R.b.x1, mb.x1 + d.x), rim: v === R.rim }); });
    });
    function best(ms, ts, dd) { var r = null; ms.forEach(function (m) { ts.forEach(function (T) { var e = T.v - (m + dd); if (Math.abs(e) <= t && (!r || Math.abs(e) < Math.abs(r.e))) r = { e: e, T: T }; }); }); return r; }
    /* Achse (Innen/Außen-Trennlinie) und Randhöhe haben Vorrang vor Kanten und Mitten */
    var bx = M.ax != null ? best([M.ax], tx.filter(function (T) { return T.ax; }), d.x) : null, by = M.rim != null ? best([M.rim], ty.filter(function (T) { return T.rim; }), d.y) : null, g = [];
    if (!bx) bx = best(M.xs, tx, d.x);
    if (!by) by = best(M.ys, ty, d.y);
    if (bx) { d.x += bx.e; g.push({ x: bx.T.v, a: bx.T.a, b: bx.T.b }); }
    if (by) { d.y += by.e; g.push({ y: by.T.v, a: by.T.a, b: by.T.b }); }
    S.guides = g; return d;
  }
  function snap1(v, list, axis, a, b) {
    var t = 7 * px(), r = null;
    list.forEach(function (c) { if (Math.abs(c - v) <= t && (r == null || Math.abs(c - v) < Math.abs(r - v))) r = c; });
    if (r == null) { S.guides = null; return v; }
    var g = { a: a, b: b }; g[axis] = r; S.guides = [g]; return r;
  }
  function itemsIn(pg, x0, x1, y0, y1) { return pg.objs.filter(function (o) { if (o.hidden) return false; var x = anchorX(o), y = anchorY(o); return x >= x0 && x < x1 && y >= y0 && y < y1; }); }
  function snapTargetsH(pg, idx) {
    var L = layout(pg), n = L.length, out = [L[idx].y0 + (L[idx + 1].y1 - L[idx].y0) / 2, FRAME.y + FRAME.h * (idx + 1) / n], bot = null;
    itemsIn(pg, -1e9, 1e9, L[idx].y0, L[idx].y1).forEach(function (o) { var b = objBBox(o), y = b.y1 + (o.type === 'item' && labelText(o) && ST().labelPos !== 'right' ? 4.5 : 0); if (bot == null || y > bot) bot = y; });
    if (bot != null) out.push(bot + 3);
    return out;
  }
  function snapTargetsV(pg, li, split) {
    var l = layout(pg)[li], cs = cols(l.s), k, out = [FRAME.x + FRAME.w / 2], right = null;
    for (k = 1; k < cs.length; k++) if (cs[k].split === split) break;
    if (k >= cs.length) return out;
    out.push((cs[k - 1].x0 + cs[k].x1) / 2);
    for (var j = 1; j < 4; j++) out.push(FRAME.x + FRAME.w * j / 4), out.push(FRAME.x + FRAME.w * j / 3);
    itemsIn(pg, cs[k - 1].x0, cs[k - 1].x1, l.y0, l.y1).forEach(function (o) { var b = objBBox(o); if (right == null || b.x1 > right) right = b.x1; });
    if (right != null) out.push(right + 4);
    return out;
  }
  function textMarkup(o) {
    var lines = String(o.text || '').split('\n'), fs = (o.size || 7) * PT;
    var a = ' x="' + r3(o.x) + '" y="' + r3(o.y) + '" font-size="' + r3(fs) + '"' + fontAttr(o.font) + ' fill="' + (o.color || INK) + '"' +
      (o.bold ? ' font-weight="bold"' : '') + (o.italic ? ' font-style="italic"' : '') + (o.align && o.align !== 'start' ? ' text-anchor="' + o.align + '"' : '') + op(o) + (o.rot ? ' transform="rotate(' + r3(o.rot) + ' ' + r3(o.x) + ' ' + r3(o.y) + ')"' : '') + ' xml:space="preserve"';
    if (lines.length === 1) return '<text' + a + '>' + esc(lines[0]) + '</text>';
    return '<text' + a + '>' + lines.map(function (l, i) { return '<tspan x="' + r3(o.x) + '" dy="' + (i ? r3(fs * 1.2) : 0) + '">' + esc(l || ' ') + '</tspan>'; }).join('') + '</text>';
  }
  function buildSVG(pg, opt) {
    var m = '<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="297mm" viewBox="0 0 210 297">\n';
    var keep = S.pi; S.pi = S.doc.pages.indexOf(pg); SI = null;
    m += '<g id="tafel">' + pageMarkup(pg, true, opt.bg) + '</g>\n';
    pg.objs.forEach(function (o) {
      if (o.hidden) return;
      if (o.type === 'item') m += '<g id="fund-' + esc(o.no || o.id) + '"' + op(o) + '><g transform="' + geoTransform(o) + '">' + geoMarkup(o, true, opt.vorlagen) + '</g>' + labelMarkup(o) + '</g>\n';
      else m += textMarkup(o) + '\n';
    });
    S.pi = keep; SI = null;
    return m + '</svg>\n';
  }

  /* ---------- Anzeige ---------- */
  function svgEl(tag) { return document.createElementNS('http://www.w3.org/2000/svg', tag); }
  function applyView() {
    var r = svg.getBoundingClientRect(), v = S.view;
    svg.setAttribute('viewBox', v.x + ' ' + v.y + ' ' + Math.max(1, r.width) / v.z + ' ' + Math.max(1, r.height) / v.z);
    $('stZoom').textContent = Math.round(v.z / (96 / 25.4) * 100) + ' %';
  }
  var pageKey = '';
  function render() {
    SI = null;
    var pg = page();
    var pm = '<rect x="0.6" y="0.6" width="' + PAGE.w + '" height="' + PAGE.h + '" fill="rgba(0,0,0,.25)"/>' + pageMarkup(pg, false);
    if (pm !== pageKey) { gPage.innerHTML = pm; pageKey = pm; }
    var seen = {};
    pg.objs.forEach(function (o) {
      var e = els[o.id];
      if (!e) {
        e = els[o.id] = { g: svgEl('g'), key: null };
        if (o.type === 'item') { e.geo = svgEl('g'); e.lab = svgEl('g'); e.g.appendChild(e.geo); e.g.appendChild(e.lab); }
      }
      if (o.type === 'item') {
        var gm = geoMarkup(o, false, S.showVorlagen);
        if (gm !== e.key) { e.geo.innerHTML = gm; e.key = gm; }
        e.geo.setAttribute('transform', geoTransform(o));
        var lm = labelMarkup(o);
        if (lm !== e.lkey) { e.lab.innerHTML = lm; e.lkey = lm; }
      } else {
        var tm = textMarkup(o);
        if (tm !== e.key) { e.g.innerHTML = tm; e.key = tm; }
      }
      e.g.style.display = o.hidden ? 'none' : '';
      e.g.setAttribute('opacity', o.type === 'item' && o.opacity != null ? o.opacity : 1);
      gObjs.appendChild(e.g); seen[o.id] = 1;
    });
    Object.keys(els).forEach(function (id) { if (!seen[id]) { els[id].g.remove(); delete els[id]; } });
    renderUI();
    var key = S.pi + '|' + S.sel.ids.join(',') + '|' + (S.sel.child ? S.sel.child.id : '') + '|' + S.tool + '|' + S.tab + '|' + S.sel.anchors.length + '|' + (S.sel.seg == null ? '' : S.sel.seg);
    if (key !== lastPanelKey) { lastPanelKey = key; buildPanel(); }
    updateStatus();
  }
  function px() { return 1 / S.view.z; }
  function renderUI() {
    var u = px(), m = '', pg = page(), SEL = '#1f7ae0';
    function rect(b, extra) { return '<rect x="' + b.x0 + '" y="' + b.y0 + '" width="' + (b.x1 - b.x0) + '" height="' + (b.y1 - b.y0) + '" fill="none" stroke="' + SEL + '" stroke-width="' + u + '" ' + (extra || '') + '/>'; }
    function sq(p, fill) { var k = 3.5 * u; return '<rect x="' + (p.x - k) + '" y="' + (p.y - k) + '" width="' + 2 * k + '" height="' + 2 * k + '" fill="' + (fill || '#fff') + '" stroke="' + SEL + '" stroke-width="' + u + '"/>'; }
    // Sektor-Griffe
    if (S.tool === 'select') layout(pg).forEach(function (l, i) {
      if (i === 0) return;
      m += '<path d="M' + (FRAME.x - 1) + ' ' + l.y0 + 'l-3 -1.8v3.6z M' + (FRAME.x + FRAME.w + 1) + ' ' + l.y0 + 'l3 -1.8v3.6z" fill="#b4532a" opacity=".85"/>';
    });
    if (S.tool === 'select') layout(pg).forEach(function (l) { cols(l.s).forEach(function (c) { if (c.split) m += '<path d="M' + c.x0 + ' ' + (l.y0 + 0.2) + 'l-1.8 3h3.6z M' + c.x0 + ' ' + (l.y1 - 0.2) + 'l-1.8 -3h3.6z" fill="#b4532a" opacity=".85"/>'; }); });
    var ch = selChild();
    selObjs().forEach(function (o) {
      var b = objBBox(o), pad = 1.5 * u;
      b = { x0: b.x0 - pad, y0: b.y0 - pad, x1: b.x1 + pad, y1: b.y1 + pad };
      var drawing = S.tool !== 'select';
      m += rect(b, drawing || ch ? 'stroke-dasharray="' + 3 * u + ' ' + 3 * u + '" opacity=".6"' : '');
    });
    if (S.tool === 'select' && !ch && selObjs().length) {
      var gb = selBBox(), gp = 1.5 * u, G2 = { x0: gb.x0 - gp, y0: gb.y0 - gp, x1: gb.x1 + gp, y1: gb.y1 + gp };
      if (selObjs().length > 1) m += rect(G2);
      [[G2.x0, G2.y0], [G2.x1, G2.y0], [G2.x1, G2.y1], [G2.x0, G2.y1]].forEach(function (c) { m += sq({ x: c[0], y: c[1] }); });
      var RH = rotHandleSel(G2);
      m += '<line x1="' + RH.x + '" y1="' + G2.y0 + '" x2="' + RH.x + '" y2="' + RH.y + '" stroke="' + SEL + '" stroke-width="' + u + '"/><circle cx="' + RH.x + '" cy="' + RH.y + '" r="' + 4.5 * u + '" fill="#fff" stroke="' + SEL + '" stroke-width="' + u + '"/>' +
        '<path d="M' + (RH.x - 2.4 * u) + ' ' + (RH.y + 0.8 * u) + 'a2.6 2.6 0 1 1 1.2 1.6" fill="none" stroke="' + SEL + '" stroke-width="' + 0.9 * u + '"/>';
      var rp = refPoint(gb); m += '<circle cx="' + rp.x + '" cy="' + rp.y + '" r="' + 2.2 * u + '" fill="' + SEL + '" opacity=".7"/>';
    }
    if (ch) {
      var it = ch.item, c = ch.ch;
      if (c.t === 'path') {
        var s = isc(it);
        m += '<g transform="' + geoTransform(it) + '"><path d="' + G.pathD(c) + '" fill="none" stroke="' + SEL + '" stroke-width="' + u / s + '"/></g>';
        if (S.tool === 'direct') c.pts.forEach(function (p, i) {
          var P = toPage(it, p), on = S.sel.anchors.indexOf(i) >= 0;
          if (on) [['ix', 'iy'], ['ox', 'oy']].forEach(function (k) {
            if (!p[k[0]] && !p[k[1]]) return;
            var H = toPage(it, { x: p.x + p[k[0]], y: p.y + p[k[1]] });
            m += '<line x1="' + P.x + '" y1="' + P.y + '" x2="' + H.x + '" y2="' + H.y + '" stroke="' + SEL + '" stroke-width="' + u + '"/><circle cx="' + H.x + '" cy="' + H.y + '" r="' + 3 * u + '" fill="#fff" stroke="' + SEL + '" stroke-width="' + u + '"/>';
          });
          m += sq(P, on ? SEL : '#fff');
        });
      } else {
        var cs = imgCorners(c).map(function (p) { return toPage(it, p); });
        m += '<polygon points="' + cs.map(function (p) { return p.x + ',' + p.y; }).join(' ') + '" fill="none" stroke="' + SEL + '" stroke-width="' + u + '"/>';
        if (S.tool === 'direct') {
          cs.forEach(function (p) { m += sq(p); });
          var rh = rotHandle(it, c);
          m += '<line x1="' + rh.base.x + '" y1="' + rh.base.y + '" x2="' + rh.p.x + '" y2="' + rh.p.y + '" stroke="' + SEL + '" stroke-width="' + u + '"/><circle cx="' + rh.p.x + '" cy="' + rh.p.y + '" r="' + 4 * u + '" fill="#fff" stroke="' + SEL + '" stroke-width="' + u + '"/>';
        }
      }
    }
    if (S.pen) {
      var pit = objById(S.pen.item), pp = pit && childById(pit, S.pen.path);
      if (pp) {
        pp.pts.forEach(function (p, i) { m += sq(toPage(pit, p), i === 0 ? '#ffd9c7' : '#fff'); });
        var last = pp.pts[pp.pts.length - 1];
        if (last && S.cursor && !S.drag) {
          var a = toPage(pit, last), b1 = toPage(pit, { x: last.x + last.ox, y: last.y + last.oy });
          m += '<path d="M' + a.x + ' ' + a.y + 'C' + b1.x + ' ' + b1.y + ' ' + S.cursor.x + ' ' + S.cursor.y + ' ' + S.cursor.x + ' ' + S.cursor.y + '" fill="none" stroke="' + SEL + '" stroke-width="' + u + '" stroke-dasharray="' + 3 * u + ' ' + 2 * u + '"/>';
        }
        if (last && (last.ox || last.oy)) {
          var A = toPage(pit, last), O = toPage(pit, { x: last.x + last.ox, y: last.y + last.oy }), I = toPage(pit, { x: last.x + last.ix, y: last.y + last.iy });
          m += '<line x1="' + I.x + '" y1="' + I.y + '" x2="' + O.x + '" y2="' + O.y + '" stroke="' + SEL + '" stroke-width="' + u + '"/><circle cx="' + O.x + '" cy="' + O.y + '" r="' + 3 * u + '" fill="#fff" stroke="' + SEL + '" stroke-width="' + u + '"/>';
        }
      }
    }
    if (ch && ch.ch.t === 'path' && S.sel.seg != null && S.tool === 'direct') {
      var sg = G.segments(ch.ch)[S.sel.seg];
      if (sg) { var A0 = toPage(ch.item, sg[0]), A1 = toPage(ch.item, sg[1]), A2 = toPage(ch.item, sg[2]), A3 = toPage(ch.item, sg[3]);
        m += '<path d="M' + A0.x + ' ' + A0.y + 'C' + A1.x + ' ' + A1.y + ' ' + A2.x + ' ' + A2.y + ' ' + A3.x + ' ' + A3.y + '" fill="none" stroke="' + SEL + '" stroke-width="' + 3 * u + '"/>'; }
    }
    if (S.tool === 'pen' && S.cursor && !S.drag) {
      var hvv = penHover(S.cursor);
      if (hvv) m += '<text x="' + (S.cursor.x + 9 * u) + '" y="' + (S.cursor.y + 16 * u) + '" font-size="' + 13 * u + '" font-family="Segoe UI, Arial, sans-serif" font-weight="bold" fill="' + SEL + '">' + PEN_MARK[hvv.kind] + '</text>';
      if (hvv) $('stHint').textContent = t(PEN_HINT[hvv.kind]); else if (S.penHinted) updateStatus();
      S.penHinted = !!hvv;
    }
    if (S.tool === 'measure') {
      var MC = '#d9480f';
      if (S.msnap) {
        var sp = S.msnap.p, k5 = 5 * u;
        if (S.msnap.kind === 'point') m += '<rect x="' + (sp.x - k5) + '" y="' + (sp.y - k5) + '" width="' + 2 * k5 + '" height="' + 2 * k5 + '" fill="none" stroke="' + MC + '" stroke-width="' + 1.5 * u + '"/>';
        else if (S.msnap.kind === 'cross') m += '<path d="M' + (sp.x - k5) + ' ' + (sp.y - k5) + 'L' + (sp.x + k5) + ' ' + (sp.y + k5) + 'M' + (sp.x - k5) + ' ' + (sp.y + k5) + 'L' + (sp.x + k5) + ' ' + (sp.y - k5) + '" stroke="' + MC + '" stroke-width="' + 1.5 * u + '"/>';
        else m += '<circle cx="' + sp.x + '" cy="' + sp.y + '" r="' + 4 * u + '" fill="none" stroke="' + MC + '" stroke-width="' + 1.5 * u + '"/>';
      }
      var ms = S.measure;
      if (ms && ms.path) {
        m += '<g transform="' + geoTransform(ms.item) + '"><path d="' + G.pathD(ms.path) + '" fill="none" stroke="' + MC + '" stroke-width="' + 3 * u / isc(ms.item) + '" opacity=".8"/></g>';
      } else if (ms && (ms.a.x !== ms.b.x || ms.a.y !== ms.b.y)) {
        var ax = ms.a, bx2 = ms.b, ddx = bx2.x - ax.x, ddy = bx2.y - ax.y, dl = Math.hypot(ddx, ddy), nx = -ddy / dl * 4 * u, ny = ddx / dl * 4 * u;
        m += '<path d="M' + ax.x + ' ' + ax.y + 'L' + bx2.x + ' ' + bx2.y + 'M' + (ax.x - nx) + ' ' + (ax.y - ny) + 'L' + (ax.x + nx) + ' ' + (ax.y + ny) + 'M' + (bx2.x - nx) + ' ' + (bx2.y - ny) + 'L' + (bx2.x + nx) + ' ' + (bx2.y + ny) + '" stroke="' + MC + '" stroke-width="' + 1.5 * u + '"/>';
        var lab = measureText(false), fs = 12 * u, tw = lab.length * fs * 0.56 + 6 * u, mx = (ax.x + bx2.x) / 2 + nx * 2.5, my = (ax.y + bx2.y) / 2 + ny * 2.5;
        m += '<rect x="' + (mx - tw / 2) + '" y="' + (my - fs * 0.85) + '" width="' + tw + '" height="' + fs * 1.25 + '" rx="' + 3 * u + '" fill="#fff" stroke="' + MC + '" stroke-width="' + u + '" opacity=".95"/>' +
          '<text x="' + mx + '" y="' + (my + fs * 0.2) + '" text-anchor="middle" font-size="' + fs + '" font-family="Segoe UI, Arial, sans-serif" fill="' + MC + '">' + esc(lab) + '</text>';
      }
    }
    if (S.free) m += '<polyline points="' + S.free.pts.map(function (p) { return p.x + ',' + p.y; }).join(' ') + '" fill="none" stroke="' + S.style.stroke + '" stroke-width="' + Math.max(u, S.style.width * PT) + '"/>';
    if (S.guides) S.guides.forEach(function (g) {
      var st = '" stroke="#e0218a" stroke-width="' + u + '" stroke-dasharray="' + 4 * u + ' ' + 2 * u + '"/>';
      m += g.x != null ? '<line x1="' + g.x + '" x2="' + g.x + '" y1="' + (g.a - 3) + '" y2="' + (g.b + 3) + st : '<line y1="' + g.y + '" y2="' + g.y + '" x1="' + (g.a - 3) + '" x2="' + (g.b + 3) + st;
    });
    if (S.marquee) m += rect(S.marquee, 'stroke-dasharray="' + 3 * u + ' ' + 2 * u + '"');
    if (S.calib && S.calib.p1) {
      var c2 = S.calib.p2 || S.cursor || S.calib.p1;
      m += '<line x1="' + S.calib.p1.x + '" y1="' + S.calib.p1.y + '" x2="' + c2.x + '" y2="' + c2.y + '" stroke="#e0331f" stroke-width="' + 1.5 * u + '"/>';
    }
    gUI.innerHTML = m;
  }
  function rotHandle(it, c) {
    var cs = imgCorners(c), top = { x: (cs[0].x + cs[1].x) / 2, y: (cs[0].y + cs[1].y) / 2 }, cen = { x: c.x + c.w / 2, y: c.y + c.h / 2 };
    var dx = top.x - cen.x, dy = top.y - cen.y, l = Math.hypot(dx, dy) || 1, off = 22 * px() / isc(it);
    return { base: toPage(it, top), p: toPage(it, { x: top.x + dx / l * off, y: top.y + dy / l * off }) };
  }
  var HINTS = {
    select: N_('Auswahl: Fund ziehen (rastet ein; Alt = frei, S = Einrasten aus) · Ecke ziehen = Maßstab ändern · Trennlinie ziehen = Sektor ändern'),
    direct: N_('Direktauswahl: Punkte/Griffe ziehen · Segment ziehen = biegen, anklicken = wählen · Rahmen = Punkte wählen · Alt+Punkt = Griffe neu · Doppelklick = Punkt einfügen / Ecke↔Kurve · Entf = löschen'),
    measure: N_('Messen: Linie anklicken = ihre Länge · Ziehen = Abstand · rastet an Punkten, Schnittpunkten und Linien ein (Alt = frei, ⇧ = 45°)'),
    pen: N_('Zeichenstift: Klick = Ecke · Ziehen = Kurve · ⌫ = letzter Punkt · Enter/Doppelklick = fertig · Startpunkt = schließen · Linienende = fortsetzen/verbinden · auf Linie = Punkt +, auf Punkt = Punkt −'),
    free: N_('Freihand: mit gedrückter Maustaste nachfahren'), line: N_('Linie ziehen (⇧ = 45°)'), rect: N_('Rechteck ziehen (⇧ = Quadrat)'),
    ellipse: N_('Ellipse ziehen (⇧ = Kreis)'), fill: N_('Füllen: in eine geschlossene Fläche klicken'), text: N_('Text: an die gewünschte Stelle klicken'), hand: N_('Ansicht verschieben')
  };
  function updateStatus() {
    var it = selItem(), hint = S.calib ? t('Kalibrieren: zwei Punkte mit bekanntem Abstand anklicken (Esc = abbrechen)') : HINTS[S.tool] ? t(HINTS[S.tool]) : '';
    if (it && ['pen', 'free', 'line', 'rect', 'ellipse'].indexOf(S.tool) >= 0) hint = t('Zeichnet in Fund {no} · N = neuer Fund', { no: it.no || t('(ohne Nr.)') }) + '  |  ' + hint;
    if (S.tool === 'measure' && S.measure) hint = measureText(true);
    $('stHint').textContent = hint; $('stHint').title = hint;
  }

  /* ---------- Verlauf ---------- */
  function cleanup() {
    S.doc.pages.forEach(function (pg) {
      pg.objs = pg.objs.filter(function (o) {
        if (o.type !== 'item') return true;
        o.ch = o.ch.filter(function (c) { return c.t !== 'path' || c.pts.length >= 2; });
        return o.ch.length > 0;
      });
    });
    S.sel.ids = S.sel.ids.filter(objById);
    if (S.sel.child && !selChild()) { S.sel.child = null; S.sel.anchors = []; }
  }
  function commit(noPanel) {
    cleanup();
    var snap = JSON.stringify({ doc: S.doc, pi: S.pi });
    if (hist[hidx] !== snap) { hist = hist.slice(0, hidx + 1); hist.push(snap); if (hist.length > 300) hist.shift(); hidx = hist.length - 1; autosave(); }
    if (!noPanel) lastPanelKey = '';
    render(); updateButtons();
  }
  function restore() {
    var s = JSON.parse(hist[hidx]); S.doc = s.doc; S.pi = Math.min(s.pi, S.doc.pages.length - 1);
    S.pen = null; S.free = null; S.sel.ids = S.sel.ids.filter(objById);
    if (S.sel.child && !selChild()) S.sel.child = null;
    S.sel.anchors = []; lastPanelKey = ''; buildTabs(); render(); updateButtons(); autosave();
  }
  function undo() { if (S.pen) return penBack(); if (hidx > 0) { hidx--; restore(); } }
  function redo() { if (hidx < hist.length - 1) { hidx++; restore(); } }
  function updateButtons() {
    document.querySelectorAll('.quick [data-cmd=undo]').forEach(function (b) { b.disabled = hidx <= 0 && !S.pen; });
    document.querySelectorAll('.quick [data-cmd=redo]').forEach(function (b) { b.disabled = hidx >= hist.length - 1; });
    document.querySelectorAll('[data-cmd=toggleSnap]').forEach(function (b) { b.classList.toggle('on', !!S.snap); });
  }

  /* ---------- Speicher (IndexedDB-Autosave) ---------- */
  var db = null;
  function idb() {
    return new Promise(function (res) {
      if (db) return res(db);
      try {
        var rq = indexedDB.open('scherbenzeichner', 1);
        rq.onupgradeneeded = function () { rq.result.createObjectStore('kv'); };
        rq.onsuccess = function () { db = rq.result; res(db); };
        rq.onerror = function () { res(null); };
      } catch (e) { res(null); }
    });
  }
  function kvPut(k, v) { return idb().then(function (d) { if (d) try { d.transaction('kv', 'readwrite').objectStore('kv').put(v, k); } catch (e) { /* egal */ } }); }
  function kvGet(k) { return idb().then(function (d) { return new Promise(function (res) { if (!d) return res(null); var rq = d.transaction('kv').objectStore('kv').get(k); rq.onsuccess = function () { res(rq.result); }; rq.onerror = function () { res(null); }; }); }); }
  function autosave() { clearTimeout(autosave.t); autosave.t = setTimeout(function () { kvPut('doc', JSON.stringify(S.doc)); }, 800); }
  function usedAssets() {
    var u = {};
    S.doc.pages.forEach(function (pg) { pg.objs.forEach(function (o) { if (o.type === 'item') o.ch.forEach(function (c) { if (c.t === 'img' && assets[c.asset]) u[c.asset] = assets[c.asset].dataUrl; }); }); });
    return u;
  }
  function dataUrlToBlob(d) {
    var m = d.match(/^data:([^;,]+)[^,]*,(.*)$/), bin = atob(m[2]), a = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) a[i] = bin.charCodeAt(i);
    return new Blob([a], { type: m[1] });
  }
  function addAsset(id, dataUrl, blob, w, hh) { assets[id] = { dataUrl: dataUrl, url: URL.createObjectURL(blob || dataUrlToBlob(dataUrl)), w: w, h: hh }; }
  function loadDocData(data) {
    Object.keys(data.assets || {}).forEach(function (id) { if (!assets[id]) addAsset(id, data.assets[id]); });
    S.doc = data.doc; S.style.width = ST().lineWidth; S.style.stroke = ST().ink; S.pi = 0; S.sel = { ids: [], child: null, anchors: [] }; hist = []; hidx = -1;
    Object.keys(els).forEach(function (id) { els[id].g.remove(); delete els[id]; });
    buildTabs(); commit(); fit();
  }

  /* ---------- Datei: Projekt ---------- */
  function projectJson() { return JSON.stringify({ app: 'PotteryDrawer', version: 1, doc: S.doc, assets: usedAssets() }); }
  function download(blob, name) {
    var a = h('a', { href: URL.createObjectURL(blob), download: name }); document.body.appendChild(a); a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 2000);
  }
  async function saveProject(as) {
    var blob = new Blob([projectJson()], { type: 'application/json' });
    if (window.showSaveFilePicker) {
      try {
        if (!fileHandle || as) fileHandle = await window.showSaveFilePicker({ suggestedName: 'Tafeln.potterydrawer.json', types: [{ description: t('PotteryDrawer-Projekt'), accept: { 'application/json': ['.json'] } }] });
        var w = await fileHandle.createWritable(); await w.write(blob); await w.close();
        toast(t('Gespeichert: {name}', { name: fileHandle.name })); return;
      } catch (e) { if (e.name === 'AbortError') return; fileHandle = null; }
    }
    download(blob, 'Tafeln.potterydrawer.json'); toast(t('Projektdatei wurde heruntergeladen'));
  }
  function openProject(file) {
    file.text().then(function (txt) {
      var d = JSON.parse(txt);
      if (!d.doc || !d.doc.pages) throw new Error('kein Projekt');
      fileHandle = null; loadDocData(d); Object.keys(d.assets || {}).forEach(function (id) { kvPut('asset:' + id, d.assets[id]); });
      toast(t('Projekt geöffnet: {name}', { name: file.name }));
    }).catch(function () { toast(t('Diese Datei ist kein PotteryDrawer-Projekt.')); });
  }

  /* ---------- Datei: Bilder importieren ---------- */
  function ask(title, text, buttons) {
    return new Promise(function (res) {
      var d = $('dlgAsk'); $('askTitle').textContent = title; $('askText').textContent = text;
      var bx = $('askBtns'); bx.innerHTML = '';
      buttons.forEach(function (b, i) { bx.appendChild(h('button', { text: b[1], value: b[0], class: i === buttons.length - 1 ? 'primary' : '' })); });
      d.onclose = function () { res(d.returnValue || null); };
      d.returnValue = ''; d.showModal();
    });
  }
  function blobToDataUrl(b) { return new Promise(function (res, rej) { var fr = new FileReader(); fr.onload = function () { res(fr.result); }; fr.onerror = rej; fr.readAsDataURL(b); }); }
  function loadImg(url) { return new Promise(function (res, rej) { var i = new Image(); i.onload = function () { res(i); }; i.onerror = function () { rej(new Error(t('Bild kann nicht gelesen werden'))); }; i.src = url; }); }
  /* Bilddatei lesen (auch TIFF) und als Asset anlegen: {id, w, h, dpi} */
  async function loadImageFile(f) {
    var buf = await f.arrayBuffer(), type = PD.sniffImageType ? PD.sniffImageType(buf) : null, dpi = PD.readImageDpi ? PD.readImageDpi(buf) : null, blob = f;
    if (type === 'tiff' || /\.tiff?$/i.test(f.name)) {
      if (!PD.decodeTiff) throw new Error(t('TIFF-Unterstützung fehlt'));
      toast(t('TIFF wird gelesen …'), 20000);
      await new Promise(function (r) { setTimeout(r, 30); });
      var tif = PD.decodeTiff(buf), cv = h('canvas', { width: tif.width, height: tif.height });
      cv.getContext('2d').putImageData(new ImageData(tif.rgba, tif.width, tif.height), 0, 0);
      blob = await new Promise(function (r) { cv.toBlob(r, 'image/png'); });
      if (tif.dpiX) dpi = { dpiX: tif.dpiX, dpiY: tif.dpiY };
    }
    var dataUrl = await blobToDataUrl(blob), id = uid();
    var probe = URL.createObjectURL(blob), im = await loadImg(probe); URL.revokeObjectURL(probe);
    addAsset(id, dataUrl, blob, im.naturalWidth, im.naturalHeight); kvPut('asset:' + id, dataUrl);
    return { id: id, w: im.naturalWidth, h: im.naturalHeight, dpi: dpi && dpi.dpiX >= 150 ? dpi.dpiX : null };
  }
  /* Überarbeitete Fassung an gleicher Stelle: Mitte, Drehung, Spiegelung, Deckkraft, Rolle und Ebene bleiben */
  async function replaceImage(it, c, f) {
    try {
      var r = await loadImageFile(f), cx = c.x + c.w / 2, cy = c.y + c.h / 2;
      var w = r.dpi ? r.w / r.dpi * 25.4 : c.w, hh = w * r.h / r.w;
      c.asset = r.id; c.w = w; c.h = hh; c.x = cx - w / 2; c.y = cy - hh / 2; c.name = f.name;
      commit();
      toast(t('„{name}“ ersetzt das Bild an gleicher Stelle ({w} × {h} mm).', { name: f.name, w: decUI(w, 0), h: decUI(hh, 0) }), 5000);
    } catch (e) { toast('„' + f.name + '“: ' + e.message, 6000); }
  }
  var replaceTarget = null;
  $('fileImg').addEventListener('change', function () {
    if (replaceTarget && this.files[0]) { var rt = replaceTarget; replaceTarget = null; replaceImage(rt.it, rt.c, this.files[0]); this.value = ''; this.multiple = true; }
  }, true);
  async function importFiles(files, role, at) {
    var n = 0, lastId = null;
    for (var k = 0; k < files.length; k++) {
      var f = files[k];
      try {
        var li = await loadImageFile(f), id = li.id, im = { naturalWidth: li.w, naturalHeight: li.h };
        var pg = page(), s = parseScale(pg.scale), wReal, known = !!li.dpi;
        if (known) wReal = li.w / li.dpi * 25.4;
        else if (role === 'vorlage') {
          var d = num(prompt(t('„{name}“ enthält keine Scan-Auflösung.\nMit wie viel dpi wurde gescannt? (bestimmt die Originalgröße)', { name: f.name }), '300'), 300);
          wReal = im.naturalWidth / d * 25.4; known = true;
        } else wReal = 55 / s;
        var hReal = wReal * im.naturalHeight / im.naturalWidth;
        var r = svg.getBoundingClientRect(), c = at || { x: S.view.x + r.width / 2 / S.view.z, y: S.view.y + r.height / 2 / S.view.z };
        c = { x: Math.max(FRAME.x + 5, Math.min(FRAME.x + FRAME.w - 5, c.x)) + n * 5, y: Math.max(FRAME.y + 5, Math.min(FRAME.y + FRAME.h - 5, c.y)) + n * 5 };
        var item = { id: uid(), type: 'item', x: c.x - wReal * s / 2, y: c.y - hReal * s / 2, scale: pg.scale, no: '', showScale: 'auto', approx: !known && role === 'foto',
          ch: [{ id: uid(), t: 'img', asset: id, x: 0, y: 0, w: wReal, h: hReal, rot: 0, opacity: 1, role: role, name: f.name }] };
        var dm = f.name.match(/dm\s*(\d+(?:[.,]\d+)?)/i); if (dm) item.dia = num(dm[1], null);
        pg.objs.push(item); lastId = item.id; n++;
        if (!known) toast(t('Foto ohne Maßangabe: bitte rechts „Kalibrieren“ nutzen, damit der Maßstab stimmt.'), 6000);
        else toast(t('„{name}“ importiert – Originalgröße {w} × {h} mm, dargestellt M. {s}', { name: f.name, w: de(wReal, 0), h: de(hReal, 0), s: pg.scale }));
      } catch (e) { toast(t('„{name}“: {msg}', { name: f.name, msg: t(e.message) }), 6000); }
    }
    if (lastId) { S.sel = { ids: [lastId], child: null, anchors: [] }; if (role === 'vorlage') { S.showVorlagen = true; setTool('pen'); } else setTool('select'); commit(); }
  }
  var pendingRole = 'vorlage';
  $('fileImg').addEventListener('change', function () { if (!this.files.length) return; importFiles(Array.from(this.files), pendingRole); this.value = ''; });
  $('fileProj').addEventListener('change', function () { if (this.files[0]) openProject(this.files[0]); this.value = ''; });

  /* ---------- Export ---------- */
  function rasterize(svgText, dpi, fmt, bg) {
    return new Promise(function (res, rej) {
      var url = URL.createObjectURL(new Blob([svgText], { type: 'image/svg+xml' })), im = new Image();
      im.onload = function () {
        var cv = h('canvas', { width: Math.round(PAGE.w / 25.4 * dpi), height: Math.round(PAGE.h / 25.4 * dpi) }), cx = cv.getContext('2d');
        if (bg || fmt === 'jpg') { cx.fillStyle = '#fff'; cx.fillRect(0, 0, cv.width, cv.height); }
        cx.drawImage(im, 0, 0, cv.width, cv.height); URL.revokeObjectURL(url);
        cv.toBlob(function (b) { b ? res(b) : rej(new Error(t('Bild zu groß'))); }, fmt === 'jpg' ? 'image/jpeg' : 'image/png', 0.95);
      };
      im.onerror = function () { rej(new Error(t('SVG konnte nicht gerendert werden'))); };
      im.src = url;
    });
  }
  function exportDialog(fmt) {
    var d = $('dlgExport'); $('exFmt').value = fmt;
    function upd() { var raster = $('exFmt').value !== 'svg'; $('exDpiRow').style.display = raster ? '' : 'none'; $('exBgRow').style.display = $('exFmt').value === 'jpg' ? 'none' : ''; }
    $('exFmt').onchange = upd; upd();
    d.onclose = async function () {
      if (d.returnValue !== 'ok') return;
      var f = $('exFmt').value, pages = $('exAll').checked ? S.doc.pages : [page()];
      for (var i = 0; i < pages.length; i++) {
        var text = buildSVG(pages[i], { vorlagen: $('exVorl').checked, bg: f === 'jpg' || $('exBg').checked }), name = t('Tafel') + '_' + pages[i].number;
        try {
          if (f === 'svg') download(new Blob([text], { type: 'image/svg+xml' }), name + '.svg');
          else download(await rasterize(text, +$('exDpi').value, f, $('exBg').checked), name + '.' + f);
        } catch (e) { toast(t('Export fehlgeschlagen: {msg}', { msg: e.message }), 6000); return; }
      }
      toast(pages.length > 1 ? t('{n} Tafeln exportiert', { n: pages.length }) : t('Tafel {n} exportiert', { n: page().number }));
    };
    d.returnValue = ''; d.showModal();
  }

  /* ---------- Ansicht ---------- */
  function fit() {
    var r = svg.getBoundingClientRect(); if (!r.width) return;
    var z = Math.min(r.width / (PAGE.w + 16), r.height / (PAGE.h + 16));
    S.view = { z: z, x: -(r.width / z - PAGE.w) / 2, y: -(r.height / z - PAGE.h) / 2 }; applyView(); renderUI();
  }
  function zoomTo(b) {
    var r = svg.getBoundingClientRect(), w = Math.max(b.x1 - b.x0, 5), hh = Math.max(b.y1 - b.y0, 5);
    var z = Math.min(r.width / (w * 1.3), r.height / (hh * 1.3), 60);
    S.view = { z: z, x: (b.x0 + b.x1) / 2 - r.width / z / 2, y: (b.y0 + b.y1) / 2 - r.height / z / 2 }; applyView(); renderUI();
  }
  function zoomAt(f, cx, cy) {
    var v = S.view, r = svg.getBoundingClientRect(), z = Math.max(0.4, Math.min(120, v.z * f));
    var mx = v.x + (cx - r.left) / v.z, my = v.y + (cy - r.top) / v.z;
    S.view = { z: z, x: mx - (cx - r.left) / z, y: my - (cy - r.top) / z }; applyView(); renderUI();
  }
  function evPt(e) { var r = svg.getBoundingClientRect(); return { x: S.view.x + (e.clientX - r.left) / S.view.z, y: S.view.y + (e.clientY - r.top) / S.view.z }; }

  /* ---------- Treffer ---------- */
  function hitChild(item, p, tolPx) {
    if (item.hidden) return null;
    var l = toLocal(item, p), tol = (tolPx || 5) * px() / isc(item);
    for (var i = item.ch.length - 1; i >= 0; i--) {
      var c = item.ch[i];
      if (c.hidden) continue;
      if (c.t === 'path') {
        if (!c.pts.length) continue;
        if (G.nearest(c, l).dist <= tol + (c.width || 0.5) * PT / isc(item) / 2) return c;
        if (c.fill && c.fill !== 'none' && G.pointInPoly(l, G.flatten(c))) return c;
      } else {
        if (c.role === 'vorlage' && !S.showVorlagen) continue;
        if (G.pointInPoly(l, imgCorners(c))) return c;
      }
    }
    return null;
  }
  function hitObject(p, noVorlage) {
    var o = page().objs, pass, i;
    for (pass = 0; pass < (noVorlage ? 1 : 2); pass++) for (i = o.length - 1; i >= 0; i--) {
      if (o[i].type === 'item') {
        var c = hitChild(o[i], p);
        if (c && (pass === 1 || !isVorlage(c))) return o[i];      // Linien und Fotos haben Vorrang vor Vorzeichnungen
        if (pass === 0 && !o[i].hidden && els[o[i].id] && els[o[i].id].lab.firstChild && inBox(p, els[o[i].id].lab.getBBox(), 0.6)) return o[i];
      } else if (pass === 0 && !o[i].hidden && inBox(p, els[o[i].id] ? els[o[i].id].g.getBBox() : null, 0.8)) return o[i];
    }
    return null;
  }
  function inBox(p, b, pad) { return b && b.width > 0 && p.x >= b.x - pad && p.x <= b.x + b.width + pad && p.y >= b.y - pad && p.y <= b.y + b.height + pad; }
  function near(a, b, tolPx) { return Math.hypot(a.x - b.x, a.y - b.y) <= (tolPx || 6) * px(); }
  function snap45(from, p) {
    var dx = p.x - from.x, dy = p.y - from.y, a = Math.round(Math.atan2(dy, dx) / (Math.PI / 4)) * (Math.PI / 4), l = Math.hypot(dx, dy);
    return { x: from.x + Math.cos(a) * l, y: from.y + Math.sin(a) * l };
  }

  /* ---------- Aktiver Fund / neue Pfade ---------- */
  function activeItem(p) {
    var it = selItem();
    if (it) return it;
    it = { id: uid(), type: 'item', x: p.x, y: p.y, scale: page().scale, no: '', showScale: 'auto', ch: [] };
    page().objs.push(it); S.sel = { ids: [it.id], child: null, anchors: [] };
    return it;
  }
  function newPath(pts, closed) { return { id: uid(), t: 'path', pts: pts, closed: !!closed, stroke: S.style.stroke, width: S.style.width, fill: S.style.fill, dash: S.style.dash }; }

  /* ---------- Werkzeuge ---------- */
  var tools = {};
  function startDrag(move, up) { S.drag = { move: move, up: up }; }

  tools.hand = { down: function (p, e) { panDrag(e); } };
  function panDrag(e) {
    var sx = e.clientX, sy = e.clientY, vx = S.view.x, vy = S.view.y;
    startDrag(function (p, ev) { S.view.x = vx - (ev.clientX - sx) / S.view.z; S.view.y = vy - (ev.clientY - sy) / S.view.z; applyView(); }, function () {});
  }

  /* ---------- Transformieren: Auswahl drehen, skalieren, spiegeln, verschieben ---------- */
  function normDeg(d) { d = ((d % 360) + 360) % 360; if (d > 180) d -= 360; return Math.round(d * 1000) / 1000; }
  function selBBox(objs) { var b = null; (objs || selObjs()).forEach(function (o) { b = G.unionBBox(b, objBBox(o)); }); return b; }
  function refPoint(b, idx) { var i = idx == null ? (S.refPt == null ? 4 : S.refPt) : idx; return { x: b.x0 + (b.x1 - b.x0) * (i % 3) / 2, y: b.y0 + (b.y1 - b.y0) * Math.floor(i / 3) / 2 }; }
  /* f(x,y) in Seitenkoordinaten auf ein Objekt anwenden (nur Drehung/Spiegelung um einen Seitenpunkt) */
  function rotateObj(o, deg, pv) {
    var a = deg * Math.PI / 180, co = Math.cos(a), si = Math.sin(a);
    if (o.type === 'item') {
      var lp = toLocal(o, pv), f = function (x, y) { return { x: lp.x + (x - lp.x) * co - (y - lp.y) * si, y: lp.y + (x - lp.x) * si + (y - lp.y) * co }; };
      o.ch.forEach(function (c) {
        if (c.t === 'path') return G.mapPath(c, f);
        var n = f(c.x + c.w / 2, c.y + c.h / 2); c.x = n.x - c.w / 2; c.y = n.y - c.h / 2; c.rot = normDeg((c.rot || 0) + deg);
      });
      o.rot = normDeg((o.rot || 0) + deg);
    } else {
      var dx = o.x - pv.x, dy = o.y - pv.y; o.x = pv.x + dx * co - dy * si; o.y = pv.y + dx * si + dy * co; o.rot = normDeg((o.rot || 0) + deg);
    }
  }
  function scaleObj(o, f, pv) {
    o.x = pv.x + (o.x - pv.x) * f; o.y = pv.y + (o.y - pv.y) * f;
    if (o.type === 'item') { o.scale = fmtScale(isc(o) * f); if (o.label) { o.label.dx *= f; o.label.dy *= f; } }
    else o.size = Math.max(1, Math.round((o.size || 7) * f * 100) / 100);
  }
  function flipObj(o, vert, pv) {
    if (o.type === 'item') {
      var lp = toLocal(o, pv), f = vert ? function (x, y) { return { x: x, y: 2 * lp.y - y }; } : function (x, y) { return { x: 2 * lp.x - x, y: y }; };
      o.ch.forEach(function (c) {
        if (c.t === 'path') return G.mapPath(c, f);
        var n = f(c.x + c.w / 2, c.y + c.h / 2); c.x = n.x - c.w / 2; c.y = n.y - c.h / 2;
        c.flip = !c.flip; c.rot = normDeg(vert ? 180 - (c.rot || 0) : -(c.rot || 0));
      });
      o.rot = normDeg(vert ? 180 - (o.rot || 0) : -(o.rot || 0));
    } else if (vert) o.y = 2 * pv.y - o.y; else o.x = 2 * pv.x - o.x;
  }
  function rotateSel(deg, pv) { var so = selObjs(), b = selBBox(so); if (!b) return; pv = pv || refPoint(b); so.forEach(function (o) { rotateObj(o, deg, pv); }); commit(); }
  function scaleSel(f, pv) { var so = selObjs(), b = selBBox(so); if (!b || !(f > 0)) return; pv = pv || refPoint(b); so.forEach(function (o) { scaleObj(o, f, pv); }); commit(); }
  function flipSel(vert) { var so = selObjs(), b = selBBox(so); if (!b) return; var pv = refPoint(b, 4); so.forEach(function (o) { flipObj(o, vert, pv); }); commit(); }
  function snapshot(objs) { return objs.map(function (o) { return clone(o); }); }
  function restoreSnap(objs, snap) { objs.forEach(function (o, i) { Object.keys(o).forEach(function (k) { delete o[k]; }); Object.assign(o, clone(snap[i])); }); }
  function rotHandleSel(b) { return { x: (b.x0 + b.x1) / 2, y: b.y0 - 1.5 * px() - 22 * px() }; }
  tools.select = {
    down: function (p, e) {
      var pg = page(), it = selItem(), so = selObjs();
      // 1) Auswahlrahmen: Drehgriff und Eckgriffe (Größe) – für ein oder mehrere Objekte
      if (so.length && !S.sel.child) {
        var gb0 = selBBox(so), pd = 1.5 * px(), b = { x0: gb0.x0 - pd, y0: gb0.y0 - pd, x1: gb0.x1 + pd, y1: gb0.y1 + pd };
        if (near(p, rotHandleSel(b), 8)) {
          var pvr = refPoint(gb0, 4), snapR = snapshot(so), a0 = Math.atan2(p.y - pvr.y, p.x - pvr.x);
          return startDrag(function (q, ev) {
            var deg = (Math.atan2(q.y - pvr.y, q.x - pvr.x) - a0) * 180 / Math.PI;
            deg = ev.shiftKey ? Math.round(deg / 15) * 15 : Math.round(deg * 10) / 10;
            restoreSnap(so, snapR); so.forEach(function (o) { rotateObj(o, deg, pvr); });
            $('stHint').textContent = t('Drehen um {deg}°  (⇧ = 15°-Schritte)', { deg: decUI(normDeg(deg), 1) });
          }, function () { commit(); });
        }
        var cs = [[b.x0, b.y0, gb0.x1, gb0.y1], [b.x1, b.y0, gb0.x0, gb0.y1], [b.x1, b.y1, gb0.x0, gb0.y0], [b.x0, b.y1, gb0.x1, gb0.y0]];
        for (var i = 0; i < 4; i++) if (near(p, { x: cs[i][0], y: cs[i][1] }, 8)) {
          var opp = { x: cs[i][2], y: cs[i][3] }, snapS = snapshot(so), d0 = Math.hypot(cs[i][0] - opp.x, cs[i][1] - opp.y) || 1, s0 = it ? isc(it) : 1;
          return startDrag(function (q, ev) {
            var f = Math.max(0.01, Math.hypot(q.x - opp.x, q.y - opp.y) / d0);
            if (it && !ev.altKey) { var s = s0 * f; for (var k = 0; k < SCALES.length; k++) { var v = parseScale(SCALES[k]); if (Math.abs(s / v - 1) < 0.035) s = v; } f = s / s0; }
            restoreSnap(so, snapS); so.forEach(function (o) { scaleObj(o, f, opp); });
            if (it) { it.scale = fmtScale(s0 * f); $('stHint').textContent = t('Maßstab {s}  (Alt = ohne Einrasten)', { s: it.scale }); }
            else $('stHint').textContent = t('Größe {p} %', { p: decUI(f * 100, 1) });
          }, function () { commit(); });
        }
      }
      // 2a) senkrechte Trennlinien
      var LV = layout(pg);
      for (var li = 0; li < LV.length; li++) if (p.y > LV[li].y0 && p.y < LV[li].y1) {
        var cv = cols(LV[li].s);
        for (var ci = 1; ci < cv.length; ci++) if (Math.abs(p.x - cv[ci].x0) < 4 * px() && !hitObject(p, true)) {
          return (function (li, sp) { var tg = snapTargetsV(pg, li, sp), L0 = LV[li]; startDrag(function (q, ev) { var x = S.snap ? snap1(q.x, tg, 'x', L0.y0, L0.y1) : q.x; setSplitX(pg, li, sp, x - FRAME.x, !ev.altKey); }, function () { S.guides = null; commit(); }); })(li, cv[ci].split);
        }
      }
      // 2) Sektor-Trennlinien
      var L = layout(pg);
      for (var k = 1; k < L.length; k++) if (Math.abs(p.y - L[k].y0) < 4 * px() && p.x > FRAME.x - 6 && p.x < FRAME.x + FRAME.w + 6 && !hitObject(p, true)) {
        var idx = k - 1, top = L[idx].y0;
        var tgh = snapTargetsH(pg, idx);
        return startDrag(function (q, ev) { var y = S.snap ? snap1(q.y, tgh, 'y', FRAME.x, FRAME.x + FRAME.w) : q.y; setSectorHeight(pg, idx, y - top, !ev.altKey); }, function () { S.guides = null; commit(); });
      }
      // 3) Objekt / Beschriftung
      var o = hitObject(p);
      if (o) {
        var onLabel = o.type === 'item' && els[o.id] && els[o.id].lab.firstChild && inBox(p, els[o.id].lab.getBBox(), 0.6) && !hitChild(o, p);
        if (e.shiftKey || e.ctrlKey || e.metaKey) { var ix = S.sel.ids.indexOf(o.id); if (ix >= 0) { S.sel.ids.splice(ix, 1); S.sel.child = null; render(); return; } S.sel.ids.push(o.id); }
        else if (S.sel.ids.indexOf(o.id) < 0) S.sel.ids = [o.id];
        S.sel.child = null; S.sel.anchors = [];
        var last = p, moved = false;
        if (onLabel) {
          o.label = o.label || { dx: 0, dy: 0 };
          return startDrag(function (q) { o.label.dx += q.x - last.x; o.label.dy += q.y - last.y; last = q; moved = true; }, function () { if (moved) commit(); });
        }
        var orig = selObjs().map(function (x) { return { o: x, x: x.x, y: x.y }; }), SM = snapPrep(selObjs());
        return startDrag(function (q, ev) {
          if (!moved && !near(q, p, 3)) moved = true;
          if (!moved) return;
          var d = { x: q.x - p.x, y: q.y - p.y };
          if (S.snap && !ev.altKey) d = snapMove(SM, d); else S.guides = null;
          orig.forEach(function (r) { r.o.x = r.x + d.x; r.o.y = r.y + d.y; });
        }, function () { S.guides = null; if (moved) commit(); });
      }
      // 4) Rahmenauswahl
      if (!e.shiftKey && !e.ctrlKey && !e.metaKey) S.sel = { ids: [], child: null, anchors: [] };
      startDrag(function (q) { S.marquee = { x0: Math.min(p.x, q.x), y0: Math.min(p.y, q.y), x1: Math.max(p.x, q.x), y1: Math.max(p.y, q.y) }; }, function () {
        var m = S.marquee; S.marquee = null;
        if (m && (m.x1 - m.x0 > 2 * px() || m.y1 - m.y0 > 2 * px())) page().objs.forEach(function (x) {
          if (x.hidden) return;
          var b = x.type === 'item' ? itemBBox(x, true) : objBBox(x);
          if (b.x0 >= m.x0 && b.x1 <= m.x1 && b.y0 >= m.y0 && b.y1 <= m.y1 && S.sel.ids.indexOf(x.id) < 0) S.sel.ids.push(x.id);
        });
      });
    },
    dbl: function (p) {
      var o = hitObject(p);
      if (o && o.type === 'item') { var c = hitChild(o, p); if (c) { S.sel = { ids: [o.id], child: { item: o.id, id: c.id }, anchors: [] }; setTool('direct'); } }
      else if (o) { var ta = panel.querySelector('textarea'); if (ta) { ta.focus(); ta.select(); } }
    }
  };

  /* ---------- Pfade nachträglich bearbeiten (wie Photoshop/Illustrator) ---------- */
  function editablePath(c) { return c && c.t === 'path' && !c.hidden && c.pts.length >= 1; }
  function hitAnchorIdx(it, c, p, tol) { for (var i = c.pts.length - 1; i >= 0; i--) if (near(p, toPage(it, c.pts[i]), tol || 6)) return i; return -1; }
  function hitSegment(it, c, p) {
    if (c.pts.length < 2) return null;
    var nr = G.nearest(c, toLocal(it, p));
    if (nr.seg < 0 || nr.dist > 6 * px() / isc(it)) return null;
    var tt = nr.t - Math.floor(nr.t); if (nr.t >= 1) tt = 1;
    return { seg: nr.seg, t: tt };
  }
  /* offenes Linienende unter dem Zeiger (oberste zuerst) */
  function findEndpoint(p, except) {
    var o = page().objs;
    for (var n = o.length - 1; n >= 0; n--) {
      var it = o[n]; if (it.type !== 'item' || it.hidden) continue;
      for (var k = it.ch.length - 1; k >= 0; k--) {
        var c = it.ch[k];
        if (!editablePath(c) || c.closed || c.pts.length < 2 || c === except) continue;
        if (near(p, toPage(it, c.pts[c.pts.length - 1]), 7)) return { item: it, ch: c, end: 'end' };
        if (near(p, toPage(it, c.pts[0]), 7)) return { item: it, ch: c, end: 'start' };
      }
    }
    return null;
  }
  function isSmooth(a) { return (a.ix || a.iy) && (a.ox || a.oy) && Math.abs(a.ix * a.oy - a.iy * a.ox) < 1e-3 * Math.hypot(a.ix, a.iy) * Math.hypot(a.ox, a.oy) + 1e-9 && a.ix * a.ox + a.iy * a.oy < 0; }
  /* Was ein Klick mit dem Zeichenstift hier bewirken würde */
  function penHover(p) {
    if (S.pen) {
      var it = objById(S.pen.item), path = it && childById(it, S.pen.path);
      if (!path) return null;
      if (path.pts.length >= 2 && near(p, toPage(it, path.pts[0]), 7)) return { kind: 'close' };
      var ep = findEndpoint(p, path); if (ep) return Object.assign({ kind: 'join' }, ep);
      return null;
    }
    var e = findEndpoint(p, null); if (e) return Object.assign({ kind: 'continue' }, e);
    var si = selItem(), sc = selChild(), list = [];
    if (sc && sc.ch.t === 'path') list = [{ it: sc.item, c: sc.ch }];
    else if (si) si.ch.forEach(function (c) { if (editablePath(c) && !c.gen) list.push({ it: si, c: c }); });
    for (var k = 0; k < list.length; k++) {
      var ai = hitAnchorIdx(list[k].it, list[k].c, p); if (ai >= 0) return { kind: 'remove', item: list[k].it, ch: list[k].c, i: ai };
      var hs = hitSegment(list[k].it, list[k].c, p); if (hs) return { kind: 'add', item: list[k].it, ch: list[k].c, seg: hs.seg, t: hs.t };
    }
    return null;
  }
  var PEN_HINT = { close: N_('Klick: Linie schließen'), join: N_('Klick: mit dieser Linie verbinden'), 'continue': N_('Klick: diese Linie fortsetzen'), remove: N_('Klick: Ankerpunkt löschen'), add: N_('Klick: Ankerpunkt hinzufügen') };
  var PEN_MARK = { close: '○', join: '⊃', 'continue': '↗', remove: '−', add: '+' };
  function joinPaths(it, path, hv) {
    var other = hv.ch, oit = hv.item, f = isc(oit) / isc(it);
    if (hv.end === 'end') G.reverse(other);
    var add = other.pts.map(function (q) { var P = toLocal(it, toPage(oit, q)); return { x: P.x, y: P.y, ix: q.ix * f, iy: q.iy * f, ox: q.ox * f, oy: q.oy * f }; });
    if (add.length) { var last = path.pts[path.pts.length - 1]; if (Math.hypot(last.x - add[0].x, last.y - add[0].y) < 1e-6) { last.ox = add[0].ox; last.oy = add[0].oy; add.shift(); } }
    path.pts = path.pts.concat(add);
    oit.ch.splice(oit.ch.indexOf(other), 1);
  }
  function deleteSegment(it, c, seg) {
    var n = c.pts.length;
    if (c.closed) { c.pts = c.pts.slice(seg + 1).concat(c.pts.slice(0, seg + 1)); c.closed = false; return; }
    var a = c.pts.slice(0, seg + 1), b = c.pts.slice(seg + 1);
    c.pts = a;
    if (b.length >= 2) { var np = clone(c); np.id = uid(); np.pts = b; it.ch.splice(it.ch.indexOf(c) + 1, 0, np); }
  }
  function splitAt(it, c, i) {
    var n = c.pts.length, dup = clone(c.pts[i]);
    if (c.closed) { c.pts = c.pts.slice(i).concat(c.pts.slice(0, i)); dup.ix = dup.iy = 0; c.pts[0].ix = c.pts[0].iy = 0; dup.ox = dup.oy = 0; c.pts.push(dup); c.closed = false; return; }
    if (i <= 0 || i >= n - 1) return;
    var np = clone(c); np.id = uid(); np.pts = [dup].concat(c.pts.slice(i + 1)); np.pts[0].ix = np.pts[0].iy = 0;
    c.pts = c.pts.slice(0, i + 1); c.pts[i].ox = c.pts[i].oy = 0;
    it.ch.splice(it.ch.indexOf(c) + 1, 0, np);
  }
  function continuePath(it, c, atStart) {
    if (atStart) G.reverse(c);
    S.pen = { item: it.id, path: c.id, t: 0, lp: null };
    S.sel = { ids: [it.id], child: null, anchors: [] };
    if (S.tool !== 'pen') { S.tool = 'pen'; document.querySelectorAll('#tools button').forEach(function (b) { b.classList.toggle('on', b.dataset.tool === 'pen'); }); svg.style.cursor = 'crosshair'; }
    toast(t('Linie wird fortgesetzt – weiterklicken; Enter = fertig'));
  }
  /* ---------- Messen (Lineal) ---------- */
  function decUI(n, dig) { var v = de(n, dig); return PD.i18n && PD.i18n.lang && PD.i18n.lang() === 'en' ? v.replace(',', '.') : v; }
  function segX(a, b, c, d) {          // Schnittpunkt zweier Strecken oder null
    var r = { x: b.x - a.x, y: b.y - a.y }, q = { x: d.x - c.x, y: d.y - c.y }, den = r.x * q.y - r.y * q.x;
    if (Math.abs(den) < 1e-12) return null;
    var u = ((c.x - a.x) * q.y - (c.y - a.y) * q.x) / den, v = ((c.x - a.x) * r.y - (c.y - a.y) * r.x) / den;
    return u >= -1e-9 && u <= 1 + 1e-9 && v >= -1e-9 && v <= 1 + 1e-9 ? { x: a.x + u * r.x, y: a.y + u * r.y } : null;
  }
  /* Messpunkt einrasten: Ankerpunkt > Schnittpunkt > auf Linie (Fundlinien, Rahmen, Trennlinien) */
  function measureSnap(p, e) {
    if (!S.snap || (e && e.altKey)) return { p: p, kind: null };
    var tol = 7 * px(), segs = [], pt = null, pg = page();
    function addSeg(a, b) { if (G.distSeg(p, a, b) <= tol * 4) segs.push([a, b]); }
    pg.objs.forEach(function (o) {
      if (o.type !== 'item' || o.hidden) return;
      var bb = itemBBox(o, false);
      if (p.x < bb.x0 - tol * 4 || p.x > bb.x1 + tol * 4 || p.y < bb.y0 - tol * 4 || p.y > bb.y1 + tol * 4) return;
      o.ch.forEach(function (c) {
        if (c.t !== 'path' || c.hidden || c.pts.length < 1) return;
        c.pts.forEach(function (a) { var A = toPage(o, a), d = Math.hypot(A.x - p.x, A.y - p.y); if (d <= tol && (!pt || d < pt.d)) pt = { p: A, kind: 'point', d: d }; });
        var poly = G.flatten(c, 16).map(function (q) { return toPage(o, q); });
        for (var i = 0; i < poly.length - 1; i++) addSeg(poly[i], poly[i + 1]);
      });
    });
    if (pg.showFrame) {
      var st = ST(), F = FRAME, x1 = F.x + F.w, y1 = F.y + F.h;
      if (st.frame) [[F.x, F.y, x1, F.y], [x1, F.y, x1, y1], [x1, y1, F.x, y1], [F.x, y1, F.x, F.y]].forEach(function (L) { addSeg({ x: L[0], y: L[1] }, { x: L[2], y: L[3] }); });
      layout(pg).forEach(function (l, i) {
        if (i > 0 && st.hlines) addSeg({ x: F.x, y: l.y0 }, { x: x1, y: l.y0 });
        cols(l.s).forEach(function (c) { if (c.split && st.vlines) addSeg({ x: c.x0, y: l.y0 }, { x: c.x0, y: l.y1 }); });
      });
    }
    if (pt) return pt;
    var cr = null;
    for (var i = 0; i < segs.length; i++) for (var j = i + 1; j < segs.length; j++) {
      if (segs[i][1] === segs[j][0] || segs[i][0] === segs[j][1]) continue;          // Nachbarstücke derselben Linie
      var X = segX(segs[i][0], segs[i][1], segs[j][0], segs[j][1]);
      if (X) { var d = Math.hypot(X.x - p.x, X.y - p.y); if (d <= tol && (!cr || d < cr.d)) cr = { p: X, kind: 'cross', d: d }; }
    }
    if (cr) return cr;
    var ln = null;
    segs.forEach(function (sg) {
      var a = sg[0], b = sg[1], dx = b.x - a.x, dy = b.y - a.y, l2 = dx * dx + dy * dy, u = l2 ? Math.max(0, Math.min(1, ((p.x - a.x) * dx + (p.y - a.y) * dy) / l2)) : 0;
      var Q = { x: a.x + u * dx, y: a.y + u * dy }, d = Math.hypot(Q.x - p.x, Q.y - p.y);
      if (d <= tol && (!ln || d < ln.d)) ln = { p: Q, kind: 'line', d: d };
    });
    return ln || { p: p, kind: null };
  }
  function measureScaleAt(p) {          // Maßstab des Fundes an dieser Stelle, sonst Standardmaßstab der Tafel
    var o = page().objs;
    for (var i = o.length - 1; i >= 0; i--) if (o[i].type === 'item' && !o[i].hidden) { var b = itemBBox(o[i], false); if (p.x >= b.x0 && p.x <= b.x1 && p.y >= b.y0 && p.y <= b.y1) return o[i].scale; }
    return page().scale;
  }
  function measureText(full) {
    var m = S.measure; if (!m) return '';
    if (m.path) {
      var it = m.item, c = m.path, poly = G.flatten(c, 32), L = 0;
      for (var i = 0; i < poly.length - 1; i++) L += Math.hypot(poly[i + 1].x - poly[i].x, poly[i + 1].y - poly[i].y);
      var pr = { real: decUI(L, 1), s: it.scale, paper: decUI(L * isc(it), 1) };
      return c.closed ? t('Umfang: {real} mm am Original (M. {s}) · {paper} mm auf der Tafel', pr) : t('Linie: {real} mm am Original (M. {s}) · {paper} mm auf der Tafel', pr);
    }
    var d = Math.hypot(m.b.x - m.a.x, m.b.y - m.a.y), sc = m.scale, ang = Math.atan2(-(m.b.y - m.a.y), m.b.x - m.a.x) * 180 / Math.PI;
    if (!full) return decUI(d / parseScale(sc), 1) + ' mm';
    return t('{real} mm am Original (M. {s}) · {paper} mm auf der Tafel · {deg}°', { real: decUI(d / parseScale(sc), 1), s: sc, paper: decUI(d, 1), deg: decUI(ang, 1) });
  }
  tools.measure = {
    down: function (p, e) {
      var s0 = measureSnap(p, e), a = s0.p, moved = false;
      S.measure = { a: a, b: a, scale: measureScaleAt(a) };
      startDrag(function (q, ev) {
        if (!moved && !near(q, p, 3)) moved = true;
        if (!moved) return;
        var m = measureSnap(q, ev), b = m.p;
        if (ev.shiftKey) b = snap45(a, b);
        S.measure.b = b; S.msnap = m.kind ? m : null;
        $('stHint').textContent = measureText(true);
      }, function () {
        if (!moved) {          // Klick: Länge der Linie unter dem Zeiger
          var o = page().objs, hit = null;
          for (var i = o.length - 1; i >= 0 && !hit; i--) if (o[i].type === 'item') { var c = hitChild(o[i], p); if (c && c.t === 'path') hit = { item: o[i], path: c }; }
          S.measure = hit;
        }
        S.msnap = null;
        $('stHint').textContent = S.measure ? measureText(true) : t(HINTS.measure);
      });
    }
  };
  tools.direct = {
    down: function (p, e) {
      var sc = selChild(), last = p, moved = false;
      if (sc && sc.ch.t === 'path') {
        var it = sc.item, c = sc.ch, i, k;
        for (k = 0; k < S.sel.anchors.length; k++) {            // Griffe
          var ai = S.sel.anchors[k], a = c.pts[ai];
          for (var hi = 0; hi < 2; hi++) {
            var kx = hi ? 'ox' : 'ix', ky = hi ? 'oy' : 'iy', qx = hi ? 'ix' : 'ox', qy = hi ? 'iy' : 'oy';
            if ((a[kx] || a[ky]) && near(p, toPage(it, { x: a.x + a[kx], y: a.y + a[ky] }), 6)) {
              var smooth = (a[qx] || a[qy]) && Math.abs(a[kx] * a[qy] - a[ky] * a[qx]) < 1e-3 * Math.hypot(a[kx], a[ky]) * Math.hypot(a[qx], a[qy]) + 1e-9;
              return (function (a, kx, ky, qx, qy, smooth) {
                startDrag(function (q, ev) {
                  var l = toLocal(it, q); a[kx] = l.x - a.x; a[ky] = l.y - a.y; moved = true;
                  if (smooth && !ev.altKey) { var ol = Math.hypot(a[qx], a[qy]), nl = Math.hypot(a[kx], a[ky]) || 1; a[qx] = -a[kx] / nl * ol; a[qy] = -a[ky] / nl * ol; }
                }, function () { if (moved) commit(true); });
              })(a, kx, ky, qx, qy, smooth);
            }
          }
        }
        for (i = 0; i < c.pts.length; i++) if (near(p, toPage(it, c.pts[i]), 6)) {          // Ankerpunkte
          if (e.altKey) {          // Alt: Griffe neu herausziehen (Klick ohne Ziehen = Ecke)
            var aa = c.pts[i]; S.sel.anchors = [i]; S.sel.seg = null;
            return startDrag(function (q) {
              if (!moved && near(q, p, 3)) return; moved = true;
              var l = toLocal(it, q); aa.ox = l.x - aa.x; aa.oy = l.y - aa.y; aa.ix = -aa.ox; aa.iy = -aa.oy;
            }, function () { if (!moved) aa.ix = aa.iy = aa.ox = aa.oy = 0; commit(true); });
          }
          S.sel.seg = null;
          if (e.shiftKey) { var at = S.sel.anchors.indexOf(i); if (at >= 0) S.sel.anchors.splice(at, 1); else S.sel.anchors.push(i); }
          else if (S.sel.anchors.indexOf(i) < 0) S.sel.anchors = [i];
          return startDrag(function (q) {
            var s = isc(it), dx = (q.x - last.x) / s, dy = (q.y - last.y) / s; last = q; moved = true;
            S.sel.anchors.forEach(function (j) { c.pts[j].x += dx; c.pts[j].y += dy; });
          }, function () { if (moved) commit(true); });
        }
      }
      if (sc && sc.ch.t === 'path' && !e.altKey && !e.shiftKey) {          // Segment ziehen = Kurve biegen, Klick = Segment wählen
        var hs = hitSegment(sc.item, sc.ch, p);
        if (hs) {
          var cc = sc.ch, sit = sc.item, nn = cc.pts.length, s0 = cc.pts[hs.seg], s1 = cc.pts[(hs.seg + 1) % nn];
          var tt = Math.max(0.15, Math.min(0.85, hs.t)), b1 = 3 * (1 - tt) * (1 - tt) * tt, b2 = 3 * (1 - tt) * tt * tt, den = b1 * b1 + b2 * b2;
          var o0 = { x: s0.ox, y: s0.oy }, i1 = { x: s1.ix, y: s1.iy }, sm0 = isSmooth(s0), sm1 = isSmooth(s1);
          return startDrag(function (q) {
            if (!moved && near(q, p, 3)) return; moved = true;
            var sk = isc(sit), dx = (q.x - p.x) / sk, dy = (q.y - p.y) / sk;
            s0.ox = o0.x + dx * b1 / den; s0.oy = o0.y + dy * b1 / den; s1.ix = i1.x + dx * b2 / den; s1.iy = i1.y + dy * b2 / den;
            if (sm0) { var l0 = Math.hypot(s0.ix, s0.iy), m0 = Math.hypot(s0.ox, s0.oy) || 1; s0.ix = -s0.ox / m0 * l0; s0.iy = -s0.oy / m0 * l0; }
            if (sm1) { var l1 = Math.hypot(s1.ox, s1.oy), m1 = Math.hypot(s1.ix, s1.iy) || 1; s1.ox = -s1.ix / m1 * l1; s1.oy = -s1.iy / m1 * l1; }
          }, function () { if (!moved) { S.sel.seg = hs.seg; S.sel.anchors = []; lastPanelKey = ''; } else commit(true); });
        }
      }
      if (sc && sc.ch.t === 'img') {
        var im = sc.ch, iit = sc.item, cen = { x: im.x + im.w / 2, y: im.y + im.h / 2 };
        if (near(p, rotHandle(iit, im).p, 8)) {
          var a0 = Math.atan2(toLocal(iit, p).y - cen.y, toLocal(iit, p).x - cen.x), r0 = im.rot || 0;
          return startDrag(function (q, ev) {
            var l = toLocal(iit, q), r = r0 + (Math.atan2(l.y - cen.y, l.x - cen.x) - a0) * 180 / Math.PI;
            im.rot = ev.shiftKey ? Math.round(r / 15) * 15 : Math.round(r * 10) / 10; moved = true;
          }, function () { if (moved) commit(); });
        }
        var cs = imgCorners(im);
        for (var ci = 0; ci < 4; ci++) if (near(p, toPage(iit, cs[ci]), 7)) {
          var d0 = Math.hypot(cs[ci].x - cen.x, cs[ci].y - cen.y) || 1, w0 = im.w, h0 = im.h;
          return startDrag(function (q) {
            var l = toLocal(iit, q), f = Math.max(0.02, Math.hypot(l.x - cen.x, l.y - cen.y) / d0);
            im.w = w0 * f; im.h = h0 * f; im.x = cen.x - im.w / 2; im.y = cen.y - im.h / 2; moved = true;
          }, function () { if (moved) commit(); });
        }
      }
      // Teil auswählen und verschieben
      var o = page().objs, found = null;
      for (var pass = 0; pass < 2 && !found; pass++) for (var n = o.length - 1; n >= 0 && !found; n--) if (o[n].type === 'item') {
        var hc = hitChild(o[n], p); if (hc && (pass === 1 || !isVorlage(hc))) found = { item: o[n], ch: hc };
      }
      if (!found && sc && sc.ch.t === 'path') {          // Rahmen aufziehen = Ankerpunkte wählen
        var pc = sc.ch, pit = sc.item;
        return startDrag(function (q) { S.marquee = { x0: Math.min(p.x, q.x), y0: Math.min(p.y, q.y), x1: Math.max(p.x, q.x), y1: Math.max(p.y, q.y) }; }, function () {
          var m = S.marquee; S.marquee = null;
          if (!m || (m.x1 - m.x0 < 2 * px() && m.y1 - m.y0 < 2 * px())) { S.sel.child = null; S.sel.anchors = []; S.sel.seg = null; var hh = hitObject(p); S.sel.ids = hh ? [hh.id] : []; return; }
          var sel = e.shiftKey ? S.sel.anchors.slice() : [];
          pc.pts.forEach(function (a, i) { var P = toPage(pit, a); if (P.x >= m.x0 && P.x <= m.x1 && P.y >= m.y0 && P.y <= m.y1 && sel.indexOf(i) < 0) sel.push(i); });
          S.sel.anchors = sel; S.sel.seg = null; lastPanelKey = '';
        });
      }
      if (!found) { S.sel.child = null; S.sel.anchors = []; var ho = hitObject(p); S.sel.ids = ho ? [ho.id] : []; return; }
      if (!sc || sc.ch !== found.ch) {
        S.sel = { ids: [found.item.id], child: { item: found.item.id, id: found.ch.id }, anchors: [] };
        if (found.ch.t === 'path') S.style = { stroke: found.ch.stroke, width: found.ch.width, fill: found.ch.fill || 'none', dash: found.ch.dash || 'solid' };
      } else if (!e.shiftKey) S.sel.anchors = [];
      startDrag(function (q) {
        if (!moved && !near(q, p, 3)) moved = true;
        if (!moved) return;
        var s = isc(found.item), dx = (q.x - last.x) / s, dy = (q.y - last.y) / s; last = q;
        if (found.ch.t === 'img') { found.ch.x += dx; found.ch.y += dy; } else found.ch.pts.forEach(function (pt) { pt.x += dx; pt.y += dy; });
      }, function () { if (moved) commit(true); });
    },
    dbl: function (p) {
      var sc = selChild(); if (!sc || sc.ch.t !== 'path') return;
      var c = sc.ch, it = sc.item, n = c.pts.length;
      for (var i = 0; i < n; i++) if (near(p, toPage(it, c.pts[i]), 6)) {
        var a = c.pts[i];
        if (a.ix || a.iy || a.ox || a.oy) a.ix = a.iy = a.ox = a.oy = 0;
        else {
          var A = c.closed ? c.pts[(i - 1 + n) % n] : c.pts[i - 1], B = c.closed ? c.pts[(i + 1) % n] : c.pts[i + 1];
          if (A && B) { var tx = B.x - A.x, ty = B.y - A.y, tl = Math.hypot(tx, ty) || 1, la = Math.hypot(a.x - A.x, a.y - A.y) / 3, lb = Math.hypot(B.x - a.x, B.y - a.y) / 3; a.ix = -tx / tl * la; a.iy = -ty / tl * la; a.ox = tx / tl * lb; a.oy = ty / tl * lb; }
        }
        S.sel.anchors = [i]; return commit(true);
      }
      var nr = G.nearest(c, toLocal(it, p));
      if (nr.dist <= 6 * px() / isc(it)) { S.sel.anchors = [G.insertPoint(c, nr.seg, nr.t - Math.floor(nr.t) || nr.t)]; commit(true); }
    }
  };

  tools.pen = {
    down: function (p, e) {
      var now = performance.now();
      if (S.pen && S.pen.lp && now - S.pen.t < 350 && near(p, S.pen.lp, 5)) { penBack(true); return finishPen(); }
      var hv = penHover(p);
      if (!S.pen && hv) {
        if (hv.kind === 'continue') { continuePath(hv.item, hv.ch, hv.end === 'start'); return; }
        if (hv.kind === 'remove') { hv.ch.pts.splice(hv.i, 1); S.sel = { ids: [hv.item.id], child: { item: hv.item.id, id: hv.ch.id }, anchors: [] }; return commit(); }
        if (hv.kind === 'add') { var ni = G.insertPoint(hv.ch, hv.seg, hv.t); S.sel = { ids: [hv.item.id], child: { item: hv.item.id, id: hv.ch.id }, anchors: [ni] }; return commit(); }
      }
      var it, path;
      if (S.pen) { it = objById(S.pen.item); path = it && childById(it, S.pen.path); }
      if (path && hv && hv.kind === 'join') { joinPaths(it, path, hv); return finishPen(); }
      if (path && path.pts.length && near(p, toPage(it, path.pts[path.pts.length - 1]), 6)) {          // letzter Punkt: Klick = Ecke, Ziehen = nur ausgehender Griff
        var la = path.pts[path.pts.length - 1], mv = false; S.pen.t = now; S.pen.lp = p;
        return startDrag(function (q) { if (!mv && near(q, p, 3)) return; mv = true; var m = toLocal(it, q); la.ox = m.x - la.x; la.oy = m.y - la.y; }, function () { if (!mv) la.ox = la.oy = 0; });
      }
      if (!path) { it = activeItem(p); path = newPath([]); it.ch.push(path); S.pen = { item: it.id, path: path.id }; }
      if (path.pts.length >= 2 && near(p, toPage(it, path.pts[0]), 7)) { path.closed = true; return finishPen(); }
      if (e.shiftKey && path.pts.length) p = snap45(toPage(it, path.pts[path.pts.length - 1]), p);
      var l = toLocal(it, p), a = G.pt(l.x, l.y); path.pts.push(a);
      S.pen.t = now; S.pen.lp = p;
      startDrag(function (q) {
        if (near(q, p, 3)) { a.ix = a.iy = a.ox = a.oy = 0; return; }
        var m = toLocal(it, q); a.ox = m.x - a.x; a.oy = m.y - a.y; a.ix = -a.ox; a.iy = -a.oy;
      }, function () { updateButtons(); });
    }
  };
  function penBack(silent) {
    if (!S.pen) return;
    var it = objById(S.pen.item), path = it && childById(it, S.pen.path);
    if (path) path.pts.pop();
    if (!path || !path.pts.length) { if (it && path) it.ch.splice(it.ch.indexOf(path), 1); S.pen = null; cleanup(); }
    if (!silent) render();
  }
  function finishPen() {
    if (!S.pen) return;
    var it = objById(S.pen.item); S.pen = null;
    if (it) S.sel = { ids: [it.id], child: null, anchors: [] };
    commit();
  }

  tools.free = {
    down: function (p) {
      var it = activeItem(p); S.free = { pts: [p] };
      startDrag(function (q) { var l = S.free.pts[S.free.pts.length - 1]; if (Math.hypot(q.x - l.x, q.y - l.y) > 0.6 * px()) S.free.pts.push(q); }, function () {
        var raw = S.free.pts; S.free = null;
        if (raw.length < 3) { cleanup(); return render(); }
        var closed = raw.length > 12 && near(raw[0], raw[raw.length - 1], 9);
        var simp = G.rdp(raw, S.smooth * px()); if (closed) simp.pop();
        it.ch.push(newPath(G.smooth(simp.map(function (q) { return toLocal(it, q); }), closed, 65), closed)); commit();
      });
    }
  };
  function shapeTool(make) {
    return { down: function (p) {
      var it = activeItem(p), path = newPath([], false), a = toLocal(it, p); it.ch.push(path);
      startDrag(function (q, ev) { make(path, a, toLocal(it, ev.shiftKey && make.line ? snap45(p, q) : q), ev.shiftKey); }, function (q) {
        if (near(q, p, 3)) it.ch.splice(it.ch.indexOf(path), 1);
        commit();
      });
    } };
  }
  var mkLine = function (path, a, b) { path.pts = [G.pt(a.x, a.y), G.pt(b.x, b.y)]; }; mkLine.line = true;
  tools.line = shapeTool(mkLine);
  tools.rect = shapeTool(function (path, a, b, sq) {
    if (sq) { var d = Math.max(Math.abs(b.x - a.x), Math.abs(b.y - a.y)); b = { x: a.x + d * Math.sign(b.x - a.x || 1), y: a.y + d * Math.sign(b.y - a.y || 1) }; }
    path.pts = [G.pt(a.x, a.y), G.pt(b.x, a.y), G.pt(b.x, b.y), G.pt(a.x, b.y)]; path.closed = true;
  });
  tools.ellipse = shapeTool(function (path, a, b, sq) {
    var rx = Math.abs(b.x - a.x) / 2, ry = Math.abs(b.y - a.y) / 2;
    if (sq) { rx = ry = Math.max(rx, ry); b = { x: a.x + 2 * rx * Math.sign(b.x - a.x || 1), y: a.y + 2 * ry * Math.sign(b.y - a.y || 1) }; }
    path.pts = G.ellipsePts((a.x + b.x) / 2, (a.y + b.y) / 2, rx, ry); path.closed = true;
  });
  tools.text = {
    down: function (p) {
      var to = { id: uid(), type: 'text', x: p.x, y: p.y, text: tp('Text'), size: SZ.label, bold: false, italic: false, align: 'start', font: null };
      page().objs.push(to); S.sel = { ids: [to.id], child: null, anchors: [] }; setTool('select'); commit();
      setTimeout(function () { var ta = panel.querySelector('textarea'); if (ta) { ta.focus(); ta.select(); } }, 30);
    }
  };
  tools.fill = {
    down: function (p) {
      var color = S.style.fill !== 'none' ? S.style.fill : '#1a1a1a', o = page().objs, best = null, i;
      for (i = o.length - 1; i >= 0; i--) if (o[i].type === 'item') {
        var l = toLocal(o[i], p);
        o[i].ch.forEach(function (c) {
          if (c.t !== 'path' || !c.closed) return;
          var poly = G.flatten(c); if (!G.pointInPoly(l, poly)) return;
          var area = 0;
          for (var q = 0; q < poly.length; q++) { var u = poly[q], v = poly[(q + 1) % poly.length]; area += u.x * v.y - v.x * u.y; }
          area = Math.abs(area) / 2 * isc(o[i]) * isc(o[i]);
          if (!best || area < best.area) best = { c: c, area: area };
        });
      }
      // Fläche, die von mehreren Linien umschlossen wird (oder Teilfläche): gerasterte Flutfüllung
      var cand = selItem() ? [selItem()] : [];
      for (i = o.length - 1; i >= 0; i--) if (o[i].type === 'item' && cand.indexOf(o[i]) < 0) cand.push(o[i]);
      for (i = 0; i < cand.length; i++) {
        var b2 = itemBBox(cand[i], true);
        if (p.x < b2.x0 || p.x > b2.x1 || p.y < b2.y0 || p.y > b2.y1) continue;
        var reg = floodRegion(cand[i], p, color);
        if (reg && (!best || reg.area < best.area * 0.8)) { cand[i].ch.splice(reg.index, 0, reg.path); S.sel = { ids: [cand[i].id], child: null, anchors: [] }; return commit(); }
        if (reg || best) break;
      }
      if (best) { best.c.fill = color; return commit(); }
      toast(t('Hier ist keine geschlossene Fläche. Lücken in der Umrisslinie schließen (Direktauswahl) und noch einmal klicken.'));
    }
  };
  function floodRegion(item, p, color) {
    var s = isc(item), b = itemBBoxLocal(item, true); if (!b) return null;
    var pad = 2 / s, x0 = b.x0 - pad, y0 = b.y0 - pad, w = b.x1 - b.x0 + 2 * pad, hh = b.y1 - b.y0 + 2 * pad;
    var res = Math.min(40 * s, 2600 / Math.max(w, hh)), W = Math.ceil(w * res), H = Math.ceil(hh * res);
    var cv = h('canvas', { width: W, height: H }), cx = cv.getContext('2d', { willReadFrequently: true });
    cx.setTransform(res, 0, 0, res, -x0 * res, -y0 * res); cx.strokeStyle = '#000'; cx.lineJoin = 'round'; cx.lineCap = 'round';
    item.ch.forEach(function (c) {
      if (c.t !== 'path' || !c.stroke || c.stroke === 'none') return;
      cx.lineWidth = Math.max((c.width || 0.5) * PT / s, 2.2 / res); cx.stroke(new Path2D(G.pathD(c)));
    });
    var d = cx.getImageData(0, 0, W, H).data, wall = new Uint8Array(W * H);
    for (var i = 0; i < W * H; i++) wall[i] = d[i * 4 + 3] > 60 ? 1 : 0;
    var l = toLocal(item, p), mask = G.flood(wall, W, H, Math.floor((l.x - x0) * res), Math.floor((l.y - y0) * res));
    if (!mask) return null;
    var n = 0; for (i = 0; i < mask.length; i++) n += mask[i];
    mask = G.dilate(G.dilate(mask, W, H), W, H);
    var poly = G.rdp(G.trace(mask, W, H), 0.7); if (poly.length < 3) return null;
    var path = { id: uid(), t: 'path', closed: true, stroke: 'none', width: 0, fill: color, dash: 'solid', pts: poly.map(function (q) { return G.pt(x0 + q.x / res, y0 + q.y / res); }) };
    var idx = 0; item.ch.forEach(function (c, k) { if (c.t === 'img' || (c.stroke === 'none' && c.fill !== 'none')) idx = k + 1; });
    return { path: path, index: idx, area: n / res / res * s * s };
  }

  /* ---------- Zeiger-Ereignisse ---------- */
  svg.addEventListener('pointerdown', function (e) {
    if (document.activeElement && document.activeElement !== document.body) document.activeElement.blur();
    closeMenus(); svg.setPointerCapture(e.pointerId);
    var p = evPt(e);
    if (e.button === 1 || e.button === 2 || S.space || S.tool === 'hand') { panDrag(e); e.preventDefault(); return; }
    if (S.calib) return calibClick(p);
    tools[S.tool].down(p, e); render();
  });
  svg.addEventListener('pointermove', function (e) {
    var p = evPt(e); S.cursor = p;
    $('stPos').textContent = de(p.x, 1) + ' / ' + de(p.y, 1) + ' mm';
    if (S.drag) { S.drag.move(p, e); if (S.drag.move && (S.space || e.buttons & 6 || S.tool === 'hand')) renderUI(); else render(); }
    else if (S.tool === 'measure') { var ms0 = measureSnap(p, e); S.msnap = ms0.kind ? ms0 : null; renderUI(); }
    else if (S.pen || S.calib || S.tool === 'pen') renderUI();
  });
  function endDrag(e) { if (!S.drag) return; var d = S.drag; S.drag = null; d.up(evPt(e), e); render(); }
  svg.addEventListener('pointerup', endDrag);
  svg.addEventListener('pointercancel', endDrag);
  svg.addEventListener('dblclick', function (e) { var t = tools[S.tool]; if (t.dbl) { t.dbl(evPt(e), e); render(); } });
  svg.addEventListener('contextmenu', function (e) { e.preventDefault(); });
  svg.addEventListener('wheel', function (e) {
    e.preventDefault();
    if (e.shiftKey) { S.view.x += (e.deltaY || e.deltaX) / S.view.z; applyView(); return; }
    zoomAt(Math.pow(1.0016, -e.deltaY * (e.deltaMode ? 30 : 1)), e.clientX, e.clientY);
  }, { passive: false });
  window.addEventListener('resize', function () { applyView(); renderUI(); });

  var stage = $('stage');
  stage.addEventListener('dragover', function (e) { e.preventDefault(); stage.classList.add('dropping'); });
  stage.addEventListener('dragleave', function () { stage.classList.remove('dropping'); });
  stage.addEventListener('drop', async function (e) {
    e.preventDefault(); stage.classList.remove('dropping');
    var files = Array.from(e.dataTransfer.files || []), at = evPt(e); if (!files.length) return;
    if (/\.json$/i.test(files[0].name)) return openProject(files[0]);
    var role = await ask(t('Bild importieren'), t('{n} Datei(en): als Vorzeichnung zum Nachzeichnen oder als Fundfoto für die Tafel?', { n: files.length }), [['', t('Abbrechen')], ['foto', t('Foto')], ['vorlage', t('Vorzeichnung')]]);
    if (role) importFiles(files, role, at);
  });

  /* ---------- Kalibrieren ---------- */
  function calibClick(p) {
    var c = S.calib, it = objById(c.item); if (!it) { S.calib = null; return render(); }
    if (!c.p1) { c.p1 = p; return renderUI(); }
    c.p2 = p; renderUI();
    var a = toLocal(it, c.p1), b = toLocal(it, p), d = Math.hypot(b.x - a.x, b.y - a.y);
    S.calib = null;
    var real = num(prompt(t('Wie lang ist diese Strecke am Original? (in mm)'), de(d, 1)), 0);
    if (real > 0 && d > 0) {
      var f = real / d;
      it.ch.forEach(function (ch) {
        if (ch.t === 'img') { var cx = a.x + (ch.x + ch.w / 2 - a.x) * f, cy = a.y + (ch.y + ch.h / 2 - a.y) * f; ch.w *= f; ch.h *= f; ch.x = cx - ch.w / 2; ch.y = cy - ch.h / 2; }
        else G.mapPath(ch, function (x, y) { return { x: a.x + (x - a.x) * f, y: a.y + (y - a.y) * f }; });
      });
      it.approx = false; toast(t('Kalibriert – der Fund ist jetzt maßstäblich (M. {s}).', { s: it.scale })); commit();
    } else render();
  }

  /* ---------- Befehle für Funde ---------- */
  function restateScale(it, str) {      // Zeichnung bleibt auf dem Blatt gleich groß, gilt aber als anderer Maßstab
    var f = isc(it) / parseScale(str);
    it.ch.forEach(function (c) {
      if (c.t === 'img') { c.x *= f; c.y *= f; c.w *= f; c.h *= f; }
      else G.mapPath(c, function (x, y) { return { x: x * f, y: y * f }; });
    });
    if (it.dia) it.dia = Math.round(it.dia * f * 100) / 100;
    it.scale = fmtScale(parseScale(str)); it.approx = false;
  }
  function setItemScale(it, str) {
    var b = itemBBoxLocal(it, true), s0 = isc(it), c = b ? { x: (b.x0 + b.x1) / 2, y: (b.y0 + b.y1) / 2 } : { x: 0, y: 0 };
    var P = { x: it.x + c.x * s0, y: it.y + c.y * s0 };
    it.scale = fmtScale(parseScale(str)); var s = isc(it); it.x = P.x - c.x * s; it.y = P.y - c.y * s;
  }
  function transformItem(it, kind, deg) {
    var sc = selChild(), list = sc && sc.item === it ? [sc.ch] : it.ch, bb = null;
    list.forEach(function (c) { bb = G.unionBBox(bb, childBBox(c)); });
    if (!bb) return;
    var cx = (bb.x0 + bb.x1) / 2, cy = (bb.y0 + bb.y1) / 2, a = (deg || 0) * Math.PI / 180, co = Math.cos(a), si = Math.sin(a);
    var f = kind === 'flip' ? function (x, y) { return { x: 2 * cx - x, y: y }; } : function (x, y) { return { x: cx + (x - cx) * co - (y - cy) * si, y: cy + (x - cx) * si + (y - cy) * co }; };
    list.forEach(function (c) {
      if (c.t === 'path') return G.mapPath(c, f);
      var n = f(c.x + c.w / 2, c.y + c.h / 2); c.x = n.x - c.w / 2; c.y = n.y - c.h / 2;
      if (kind === 'flip') { c.flip = !c.flip; c.rot = -(c.rot || 0); } else c.rot = (c.rot || 0) + deg;
    });
    commit();
  }
  /* Gefäß ergänzen: Mittelachse, Randlinie und gespiegelte Außenkontur aus Profil + Durchmesser */
  function buildVessel(it) {
    var dia = num(it.dia, 0);
    if (!(dia > 0)) return toast(t('Bitte zuerst den Randdurchmesser (cm) eintragen.'));
    var sc = selChild(), prof = sc && sc.item === it && sc.ch.t === 'path' ? sc.ch : null;
    if (!prof) it.ch.forEach(function (c) {
      if (c.t !== 'path' || c.gen || c.stroke === 'none') return;
      var b = childBBox(c); if (!prof || (b.y1 - b.y0) > prof._h) { prof = c; prof._h = b.y1 - b.y0; }
    });
    it.ch.forEach(function (c) { delete c._h; });
    if (!prof) return toast(t('Bitte zuerst das Profil (Schnitt) zeichnen.'));
    it.ch = it.ch.filter(function (c) { return !c.gen; });
    var s = isc(it), poly = G.flatten(prof, 24), top = poly[0];
    poly.forEach(function (q) { if (q.y < top.y - 1e-6 || (Math.abs(q.y - top.y) < 1e-6 && q.x < top.x)) top = q; });
    var bb = G.polyBBox(poly), r = dia * 5, right = it.profRight, ax = right ? top.x - r : top.x + r, mir = function (x) { return 2 * ax - x; };
    if (prof.closed) poly.push(poly[0]);
    var env = [];
    for (var y = top.y; y <= bb.y1 + 1e-6; y += 0.2) {
      var ext = null;
      for (var i = 0; i < poly.length - 1; i++) {
        var a = poly[i], b = poly[i + 1];
        if ((a.y <= y && b.y >= y) || (b.y <= y && a.y >= y)) {
          var x = Math.abs(b.y - a.y) < 1e-9 ? (right ? Math.max(a.x, b.x) : Math.min(a.x, b.x)) : a.x + (y - a.y) / (b.y - a.y) * (b.x - a.x);
          if (ext == null || (right ? x > ext : x < ext)) ext = x;
        }
      }
      if (ext != null) env.push({ x: mir(ext), y: y });
    }
    function add(pts, closed) { var p = newPath(pts, closed); p.gen = true; p.fill = 'none'; p.dash = 'solid'; it.ch.push(p); }
    var gap = it.diaUnsure ? Math.min(r * 0.14, 14) : 0, drop = 1.6 / s;
    if (gap) { add([G.pt(top.x, top.y), G.pt(ax - Math.sign(ax - top.x) * gap, top.y)]); add([G.pt(ax + Math.sign(ax - top.x) * gap, top.y), G.pt(mir(top.x), top.y)]); }
    else add([G.pt(top.x, top.y), G.pt(mir(top.x), top.y)]);
    add([G.pt(ax, top.y + (gap ? drop : 0)), G.pt(ax, bb.y1 + drop)]);
    if (env.length > 2) add(G.smooth(G.rdp(env, 0.06), false, 40));
    it.label = { dx: 0, dy: 0 };
    toast(t('Gefäß ergänzt (Ø {d} cm). Die neuen Linien lassen sich mit der Direktauswahl nachbearbeiten.', { d: de(dia, 1) }));
    commit();
  }

  /* ---------- Befehle ---------- */
  function delSel() {
    var sc = selChild();
    if (sc && S.tool === 'direct' && sc.ch.t === 'path' && S.sel.seg != null && !S.sel.anchors.length) {
      deleteSegment(sc.item, sc.ch, S.sel.seg); S.sel.seg = null;
    } else if (sc && S.tool === 'direct' && sc.ch.t === 'path' && S.sel.anchors.length) {
      S.sel.anchors.sort(function (a, b) { return b - a; }).forEach(function (i) { sc.ch.pts.splice(i, 1); }); S.sel.anchors = [];
    } else if (sc) { sc.item.ch.splice(sc.item.ch.indexOf(sc.ch), 1); S.sel.child = null; }
    else { var pg = page(); pg.objs = pg.objs.filter(function (o) { return S.sel.ids.indexOf(o.id) < 0; }); S.sel.ids = []; }
    commit();
  }
  function reId(o) { o.id = uid(); if (o.ch) o.ch.forEach(function (c) { c.id = uid(); }); return o; }
  function copySel() { var sc = selChild(); clip = sc ? { child: clone(sc.ch) } : { objs: clone(selObjs()) }; }
  function pasteClip(off) {
    if (!clip) return;
    if (clip.child) { var it = selItem(); if (!it) return toast(t('Zum Einfügen einen Fund auswählen.')); var c = reId(clone(clip.child)); it.ch.push(c); S.sel.child = { item: it.id, id: c.id }; }
    else { var ids = []; clone(clip.objs).forEach(function (o) { reId(o); o.x += off; o.y += off; page().objs.push(o); ids.push(o.id); }); S.sel = { ids: ids, child: null, anchors: [] }; }
    commit();
  }
  function order(front) {
    var sc = selChild(), arr = sc ? sc.item.ch : page().objs, pick = sc ? [sc.ch] : selObjs();
    pick.forEach(function (x) { arr.splice(arr.indexOf(x), 1); if (front) arr.push(x); else arr.unshift(x); }); commit();
  }
  function setTool(t) {
    if (S.pen && t !== 'pen') finishPen();
    S.tool = t; S.calib = null; S.measure = null; S.msnap = null;
    if (t !== 'direct' && t !== 'select') { S.sel.child = null; S.sel.anchors = []; }
    document.querySelectorAll('#tools button').forEach(function (b) { b.classList.toggle('on', b.dataset.tool === t); });
    svg.style.cursor = { select: 'default', direct: 'default', hand: 'grab', text: 'text' }[t] || 'crosshair';
  }
  var cmds = {
    new: async function () { if (await ask(t('Neues Projekt'), t('Alle Tafeln des aktuellen Projekts werden verworfen (vorher speichern!).'), [['', t('Abbrechen')], ['ok', t('Neu beginnen')]])) { fileHandle = null; loadDocData({ doc: newDoc(), assets: {} }); } },
    open: function () { $('fileProj').click(); }, save: function () { saveProject(false); }, saveAs: function () { saveProject(true); },
    importVorlage: function () { pendingRole = 'vorlage'; $('fileImg').click(); }, importFoto: function () { pendingRole = 'foto'; $('fileImg').click(); },
    exportSvg: function () { exportDialog('svg'); }, exportPng: function () { exportDialog('png'); }, exportJpg: function () { exportDialog('jpg'); },
    undo: undo, redo: redo, copy: copySel, paste: function () { pasteClip(4); }, pasteInPlace: function () { pasteClip(0); }, duplicate: function () { copySel(); pasteClip(4); }, delete: delSel,
    selectAll: function () { S.sel = { ids: page().objs.map(function (o) { return o.id; }), child: null, anchors: [] }; setTool('select'); render(); },
    front: function () { order(true); }, back: function () { order(false); },
    newItem: function () { if (S.pen) finishPen(); S.sel = { ids: [], child: null, anchors: [] }; render(); toast(t('Die nächste Linie beginnt einen neuen Fund.')); },
    vessel: function () { var it = selItem(); if (!it) return toast(t('Bitte zuerst einen Fund auswählen.')); if (!(num(it.dia, 0) > 0)) { var d = prompt(t('Randdurchmesser in cm:'), ''); if (d == null) return; it.dia = num(d, 0); } buildVessel(it); },
    flipH: function () { var sc = selChild(); if (sc) transformItem(sc.item, 'flip'); else flipSel(false); }, flipV: function () { flipSel(true); }, rotL: function () { var sc = selChild(); if (sc) transformItem(sc.item, 'rot', -15); else rotateSel(-15); }, rotR: function () { var sc = selChild(); if (sc) transformItem(sc.item, 'rot', 15); else rotateSel(15); },
    fit: fit, zoom100: function () { var r = svg.getBoundingClientRect(); zoomAt(96 / 25.4 / S.view.z, r.left + r.width / 2, r.top + r.height / 2); },
    zoomSel: function () { var b = null; selObjs().forEach(function (o) { b = G.unionBBox(b, objBBox(o)); }); if (b) zoomTo(b); else fit(); },
    toggleSnap: function () { S.snap = !S.snap; try { localStorage.setItem('pd.snap', S.snap ? '1' : '0'); } catch (e) { /* egal */ } toast(S.snap ? t('Einrasten an (beim Ziehen Alt halten = frei)') : t('Einrasten aus (beim Ziehen Alt halten = frei)')); updateButtons(); },
    toggleVorlagen: function () { S.showVorlagen = !S.showVorlagen; toast(S.showVorlagen ? t('Vorzeichnungen sichtbar') : t('Vorzeichnungen ausgeblendet')); lastPanelKey = ''; render(); },
    help: function () { $('dlgHelp').showModal(); },
    about: function () { $('dlgAbout').showModal(); }
  };
  function closeMenus() { document.querySelectorAll('.menu.open').forEach(function (m) { m.classList.remove('open'); }); }
  document.addEventListener('click', function (e) {
    var mb = e.target.closest('.menu > button'), c = e.target.closest('[data-cmd]');
    if (mb) { var m = mb.parentNode, was = m.classList.contains('open'); closeMenus(); if (!was) m.classList.add('open'); return; }
    closeMenus();
    if (c && cmds[c.dataset.cmd]) cmds[c.dataset.cmd]();
  });
  document.querySelectorAll('.menu > button').forEach(function (b) { b.addEventListener('mouseenter', function () { if (document.querySelector('.menu.open')) { closeMenus(); b.parentNode.classList.add('open'); } }); });

  /* ---------- Tastatur ---------- */
  var KEYTOOLS = { v: 'select', a: 'direct', p: 'pen', b: 'free', l: 'line', r: 'rect', e: 'ellipse', g: 'fill', t: 'text', h: 'hand', m: 'measure' };
  window.addEventListener('keydown', function (e) {
    var tg = e.target, typing = tg && (tg.tagName === 'INPUT' || tg.tagName === 'TEXTAREA' || tg.tagName === 'SELECT');
    if (document.querySelector('dialog[open]')) return;
    var k = e.key.toLowerCase(), ctrl = e.ctrlKey || e.metaKey;
    if (ctrl && k === 's') { e.preventDefault(); return saveProject(e.shiftKey); }
    if (ctrl && k === 'o') { e.preventDefault(); return cmds.open(); }
    if (typing) { if (k === 'escape' || (k === 'enter' && tg.tagName !== 'TEXTAREA')) tg.blur(); return; }
    if (ctrl && k === 'z') { e.preventDefault(); return e.shiftKey ? redo() : undo(); }
    if (ctrl && k === 'y') { e.preventDefault(); return redo(); }
    if (ctrl && k === 'c') return copySel();
    if (ctrl && k === 'x') { copySel(); return delSel(); }
    if (ctrl && k === 'v') return pasteClip(e.shiftKey ? 0 : 4);
    if (ctrl && k === 'd') { e.preventDefault(); return cmds.duplicate(); }
    if (ctrl && k === 'a') { e.preventDefault(); return cmds.selectAll(); }
    if (ctrl && k.indexOf('arrow') === 0 && selObjs().length && !selChild()) {
      e.preventDefault();
      if (k === 'arrowleft' || k === 'arrowright') rotateSel((k === 'arrowleft' ? -1 : 1) * (e.shiftKey ? 1 : 15));
      else scaleSel(k === 'arrowup' ? (e.shiftKey ? 1.01 : 1.1) : (e.shiftKey ? 1 / 1.01 : 1 / 1.1));
      return;
    }
    if (ctrl && k === '0') { e.preventDefault(); return fit(); }
    if (ctrl && k === '1') { e.preventDefault(); return cmds.zoom100(); }
    if (ctrl) return;
    if (k === 'backspace') { e.preventDefault(); return undo(); }
    if (k === 'delete') return delSel();
    if (k === 'enter') { if (S.pen) finishPen(); return; }
    if (k === 'escape') { if (S.measure) { S.measure = null; return render(); } if (S.calib) { S.calib = null; return render(); } if (S.pen) return finishPen(); S.sel = { ids: [], child: null, anchors: [] }; return render(); }
    if (k === ' ') { e.preventDefault(); if (!S.space) { S.space = true; svg.style.cursor = 'grab'; } return; }
    if (k === 'f1') { e.preventDefault(); return cmds.help(); }
    if (k === '+' || k === '=') { var r = svg.getBoundingClientRect(); return zoomAt(1.25, r.left + r.width / 2, r.top + r.height / 2); }
    if (k === '-') { var r2 = svg.getBoundingClientRect(); return zoomAt(0.8, r2.left + r2.width / 2, r2.top + r2.height / 2); }
    if (k === 'n') return cmds.newItem();
    if (k === 'o') return cmds.toggleVorlagen();
    if (k === 's') return cmds.toggleSnap();
    if (k === 'f') return cmds.zoomSel();
    if (k.indexOf('arrow') === 0) {
      var d = e.shiftKey ? 1 : 0.1, dx = k === 'arrowleft' ? -d : k === 'arrowright' ? d : 0, dy = k === 'arrowup' ? -d : k === 'arrowdown' ? d : 0, sc = selChild();
      e.preventDefault();
      if (sc && S.tool === 'direct') {
        var s = isc(sc.item);
        if (sc.ch.t === 'img') { sc.ch.x += dx / s; sc.ch.y += dy / s; }
        else (S.sel.anchors.length ? S.sel.anchors.map(function (i) { return sc.ch.pts[i]; }) : sc.ch.pts).forEach(function (pt) { pt.x += dx / s; pt.y += dy / s; });
      } else selObjs().forEach(function (o) { o.x += dx; o.y += dy; });
      return commit(S.tool === 'direct');
    }
    if (KEYTOOLS[k]) { setTool(KEYTOOLS[k]); render(); }
  });
  window.addEventListener('keyup', function (e) { if (e.key === ' ') { S.space = false; setTool(S.tool); } });

  /* ---------- Werkzeugleiste ---------- */
  var ICONS = {
    select: [N_('Auswahl (V)'), '<path d="M5 3l11 9-5 1 3 6-2 1-3-6-4 3z" fill="currentColor" stroke="none"/>'],
    direct: [N_('Direktauswahl – Punkte bearbeiten (A)'), '<path d="M5 3l11 9-5 1 3 6-2 1-3-6-4 3z"/>'],
    pen: [N_('Zeichenstift – Linien nachfahren (P)'), '<path d="M4 20l2-7 9-9 5 5-9 9z"/><path d="M13 6l5 5"/><circle cx="4.5" cy="19.5" r="1.2" fill="currentColor"/>'],
    free: [N_('Freihand (B)'), '<path d="M3 17c3-8 5-9 7-4s4 4 6-2 3-5 5-3"/>'],
    line: [N_('Linie (L)'), '<path d="M4 19L20 5"/>'],
    rect: [N_('Rechteck (R)'), '<rect x="4" y="6" width="16" height="12"/>'],
    ellipse: [N_('Ellipse / Kreis (E)'), '<ellipse cx="12" cy="12" rx="8.5" ry="6.5"/>'],
    fill: [N_('Fläche füllen (G)'), '<path d="M5 13l7-8 7 8-7 6z" fill="currentColor"/><path d="M20 16c1.5 2 1.5 4 0 4s-1.5-2 0-4z"/>'],
    text: [N_('Text (T)'), '<path d="M5 6V4h14v2M12 4v16M9 20h6"/>'],
    measure: [N_('Messen – Länge von Linien und Abständen (M)'), '<path d="M3 16.5L16.5 3l4.5 4.5L7 21z"/><path d="M7.5 12l2 2M10.5 9l2 2M13.5 6l2 2"/>'],
    hand: [N_('Ansicht verschieben (H oder Leertaste)'), '<path d="M8 12V6a1.5 1.5 0 013 0v5V4.5a1.5 1.5 0 013 0V11V6a1.5 1.5 0 013 0v8c0 4-2.500 6-6 6-3 0-4.500-1.500-6.500-5L5 12.500c-.8-1.500 1.200-2.600 2.200-1.300z"/>']
  };
  ['select', 'direct', null, 'pen', 'free', 'line', 'rect', 'ellipse', null, 'fill', 'text', 'measure', null, 'hand'].forEach(function (tl) {
    if (!tl) return $('tools').appendChild(h('div', { class: 'gap' }));
    var b = h('button', { title: t(ICONS[tl][0]), onclick: function () { setTool(tl); render(); } });
    b.dataset.tool = tl; b.innerHTML = '<svg viewBox="0 0 24 24" style="color:#26231f">' + ICONS[tl][1] + '</svg>';
    $('tools').appendChild(b);
  });
  function toolTitles() { document.querySelectorAll('#tools button').forEach(function (b) { if (ICONS[b.dataset.tool]) b.title = t(ICONS[b.dataset.tool][0]); }); }

  /* ---------- Seitenleiste ---------- */
  function bind(el, set, refresh) {
    el.addEventListener('input', function () { set(el.type === 'checkbox' ? el.checked : el.value); render(); });
    el.addEventListener('change', function () { commit(!refresh); });
    return el;
  }
  function row(label) { var r = h('div', { class: 'row' }, h('label', { text: label })); (function add(x) { if (Array.isArray(x)) x.forEach(add); else if (x) r.appendChild(x); })(Array.prototype.slice.call(arguments, 1)); return r; }
  function sel(options, value, set, refresh) {
    var s = h('select', {});
    options.forEach(function (o) { var v = Array.isArray(o) ? o : [o, o]; s.appendChild(h('option', { value: v[0], text: v[1], selected: v[0] === value })); });
    return bind(s, set, refresh);
  }
  function unit(t) { return h('span', { class: 'unit', text: t }); }
  function btn(text, fn, title) { return h('button', { class: 'btn', text: text, title: title, onclick: fn }); }
  function scaleSelect(value, set) {
    var opts = SCALES.slice(); if (opts.indexOf(value) < 0) opts.push(value); opts.push(['?', t('Eigener …')]);
    var s = h('select', {});
    opts.forEach(function (o) { var v = Array.isArray(o) ? o : [o, t('M. {s}', { s: o })]; s.appendChild(h('option', { value: v[0], text: v[1], selected: v[0] === value })); });
    s.addEventListener('change', function () {
      var v = s.value;
      if (v === '?') { v = prompt(t('Maßstab eingeben (z. B. 1:2,5 oder 3:4):'), value); if (!v || !/:/.test(v)) { s.value = value; return; } }
      set(fmtScale(parseScale(v))); commit();
    });
    return s;
  }
  function styleTargets() {
    var sc = selChild(); if (sc) return sc.ch.t === 'path' ? [sc.ch] : [];
    var out = []; selObjs().forEach(function (o) { if (o.type === 'item') o.ch.forEach(function (c) { if (c.t === 'path') out.push(c); }); });
    return out;
  }
  function setStyle(k, v, final) {
    S.style[k] = v;
    styleTargets().forEach(function (c) { if (c.stroke === 'none' && k !== 'fill') return; if (k === 'fill' && !c.closed && v !== 'none') return; c[k] = v; });
    if (final) commit(); else render();
  }
  function buildPanel() {
    var pg = page(), it = selItem(), objs = selObjs(), sc = selChild(), secs = [];

    // --- Zeichenstil
    var st = h('section', {}, h('h4', { text: t('Linie & Füllung') }));
    var wIn = h('input', { type: 'number', min: 0.05, max: 10, step: 0.05, value: S.style.width });
    wIn.addEventListener('input', function () { setStyle('width', Math.max(0.05, num(wIn.value, 0.5))); });
    wIn.addEventListener('change', function () { commit(true); });
    st.appendChild(row(t('Linienstärke'), wIn, unit('pt')));
    st.appendChild(h('div', { class: 'chips', style: 'margin-left:98px' }, [0.25, 0.35, 0.5, 0.75, 1, 1.5].map(function (w) {
      return h('button', { class: 'chip' + (Math.abs(S.style.width - w) < 1e-6 ? ' on' : ''), text: de(w, 2), onclick: function () { setStyle('width', w, true); } });
    })));
    function swatches(key, list) {
      var ci = h('input', { type: 'color', value: /^#/.test(S.style[key]) ? S.style[key] : '#1a1a1a', title: t('Eigene Farbe') });
      ci.addEventListener('input', function () { setStyle(key, ci.value); }); ci.addEventListener('change', function () { commit(); });
      return [list.map(function (c) { return h('button', { class: 'sw' + (c === 'none' ? ' none' : ''), style: c === 'none' ? '' : 'background:' + c + (S.style[key] === c ? ';outline:2px solid #b4532a;outline-offset:1px' : ''), title: c === 'none' ? t('keine Füllung') : c, onclick: function () { setStyle(key, c, true); } }); }), ci];
    }
    st.appendChild(row(t('Linienfarbe'), swatches('stroke', [INK, '#000000', '#6e6e6e', '#c0392b'])));
    st.appendChild(row(t('Füllfarbe'), swatches('fill', ['none', INK, '#8c8c8c', '#d0d0d0', '#ffffff'])));
    st.appendChild(row(t('Linienart'), sel([['solid', t('durchgezogen')], ['dashed', t('gestrichelt (ergänzt)')], ['dotted', t('gepunktet')]], S.style.dash, function (v) { setStyle('dash', v); })));
    var sm = h('input', { type: 'range', min: 0.3, max: 5, step: 0.1, value: S.smooth, oninput: function () { S.smooth = +sm.value; } });
    st.appendChild(row(t('Freihand glätten'), sm));
    secs.push(st);

    // --- Auswahl
    var s2 = h('section', {});
    if (it) {
      s2.appendChild(h('h4', { text: t('Fund') }));
      s2.appendChild(row(t('Fundnummer'), bind(h('input', { type: 'text', value: it.no || '', placeholder: t('z. B. 510') }), function (v) { it.no = v; })));
      s2.appendChild(row(t('Maßstab'), scaleSelect(it.scale, function (v) { if (S.keepSize) restateScale(it, v); else setItemScale(it, v); })));
      s2.appendChild(row('', btn(t('Maßstabsangabe korrigieren …'), function () {
        var v = prompt(t('Welcher Maßstab stimmt für diese Zeichnung wirklich?\n(Die Zeichnung bleibt auf dem Blatt gleich groß; nur die Angabe und die Originalmaße ändern sich – z. B. nach einem Scan- oder Vergrößerungsfehler.)'), it.scale);
        if (!v || !/:/.test(v)) return; restateScale(it, v); commit(); toast(t('Maßstabsangabe auf {s} korrigiert – Größe auf dem Blatt unverändert.', { s: it.scale }));
      }, t('Nur die Angabe ändern, die Zeichnung bleibt gleich groß'))));
      var ks = h('input', { type: 'checkbox', checked: !!S.keepSize }); ks.addEventListener('change', function () { S.keepSize = ks.checked; });
      s2.appendChild(row('', h('label', { style: 'width:auto', title: t('Aus: Die Zeichnung wird auf dem Blatt größer/kleiner, die Originalmaße bleiben. An: Die Zeichnung bleibt auf dem Blatt unverändert und gilt künftig als der gewählte Maßstab (die Originalmaße werden umgerechnet).') }, ks, ' ' + t('Größe auf dem Blatt beibehalten (nur Maßstabsangabe ändern)'))));
      s2.appendChild(row(t('M. anzeigen'), sel([['auto', t('wenn abweichend')], ['always', t('immer')], ['never', t('nie')]], it.showScale || 'auto', function (v) { it.showScale = v; })));
      var bl = itemBBoxLocal(it, true);
      if (bl) s2.appendChild(h('p', { class: 'hint', text: t('Originalgröße {w} × {h} mm · auf der Tafel {pw} × {ph} mm', { w: de(bl.x1 - bl.x0, 0), h: de(bl.y1 - bl.y0, 0), pw: de((bl.x1 - bl.x0) * isc(it), 1), ph: de((bl.y1 - bl.y0) * isc(it), 1) }) }));
      s2.appendChild(h('div', { class: 'btnrow' }, btn('⇋ ' + t('Spiegeln'), cmds.flipH), btn('↺ 15°', cmds.rotL), btn('↻ 15°', cmds.rotR), btn(t('Winkel …'), function () { var a = num(prompt(t('Drehen um (Grad, im Uhrzeigersinn):'), '90'), 0); if (a) transformItem(it, 'rot', a); }), it.label && (it.label.dx || it.label.dy) ? btn(t('Nr. zurücksetzen'), function () { it.label = null; commit(); }) : null));
      s2.appendChild(h('h4', { text: t('Gefäß ergänzen'), style: 'margin-top:12px' }));
      s2.appendChild(row(t('Rand-Ø'), bind(h('input', { type: 'text', value: it.dia != null ? de(it.dia, 1) : '', placeholder: t('z. B. 26') }), function (v) { it.dia = num(v, null); }), unit('cm')));
      s2.appendChild(row('', h('label', { style: 'width:auto' }, bind(h('input', { type: 'checkbox', checked: !!it.diaUnsure }), function (v) { it.diaUnsure = v; }), ' ' + t('Ø unsicher (Linie unterbrochen)'))));
      s2.appendChild(row('', h('label', { style: 'width:auto' }, bind(h('input', { type: 'checkbox', checked: !!it.profRight }), function (v) { it.profRight = v; }), ' ' + t('Profil steht rechts'))));
      s2.appendChild(row('', h('label', { style: 'width:auto', title: t('Nur sichtbar, wenn unter „Stil & Beschriftung“ eine Radius-Angabe gewählt ist') }, bind(h('input', { type: 'checkbox', checked: it.showRadius !== false }), function (v) { it.showRadius = v; }), ' ' + t('Radius auf der Tafel angeben'))));
      s2.appendChild(h('div', { class: 'btnrow' }, btn(t('Achse & Spiegelung erzeugen'), function () { buildVessel(it); }, t('Erzeugt Mittelachse, Randlinie und die gespiegelte Außenkontur aus dem gezeichneten Profil'))));
      it.ch.filter(function (c) { return c.t === 'img'; }).forEach(function (c) {
        var bx = h('div', { class: 'imgbox' }, h('b', { text: (c.role === 'vorlage' ? t('Vorzeichnung') : t('Foto')) + (c.name ? ' · ' + c.name.slice(0, 22) : '') }));
        bx.appendChild(row(t('Verwendung'), sel([['vorlage', t('Vorzeichnung (nicht exportieren)')], ['foto', t('Foto (wird exportiert)')]], c.role, function (v) { c.role = v; if (v === 'foto') c.opacity = 1; }, true)));
        bx.appendChild(row(t('Deckkraft'), bind(h('input', { type: 'range', min: 0.1, max: 1, step: 0.05, value: c.opacity == null ? 1 : c.opacity }), function (v) { c.opacity = +v; })));
        bx.appendChild(row(t('Breite (Orig.)'), bind(h('input', { type: 'text', value: de(c.w, 1) }), function (v) { var w = num(v, 0); if (w > 0) { var f = w / c.w, cx = c.x + c.w / 2, cy = c.y + c.h / 2; c.w = w; c.h *= f; c.x = cx - c.w / 2; c.y = cy - c.h / 2; } }), unit('mm')));
        bx.appendChild(row(t('Drehung'), bind(h('input', { type: 'number', step: 0.5, value: c.rot || 0 }), function (v) { c.rot = num(v, 0); }), unit('°')));
        bx.appendChild(h('div', { class: 'btnrow' }, btn(t('Kalibrieren …'), function () { S.calib = { item: it.id }; toast(t('Zwei Punkte anklicken, deren Abstand am Original bekannt ist (z. B. Maßstabsleiste).'), 6000); render(); }, t('Maßstab über eine bekannte Strecke festlegen')),
          btn(t('Ausrichten (A)'), function () { S.sel.child = { item: it.id, id: c.id }; setTool('direct'); render(); }, t('Bild innerhalb des Fundes verschieben, drehen, skalieren')),
          btn(t('Ersetzen …'), function () { replaceTarget = { it: it, c: c }; var fi = $('fileImg'); fi.multiple = false; fi.click(); }, t('Überarbeitete Fassung laden – Position, Drehung und Ebene bleiben erhalten')),
          btn(t('Entfernen'), function () { it.ch.splice(it.ch.indexOf(c), 1); commit(); })));
        s2.appendChild(bx);
      });
    } else if (objs.length === 1 && objs[0].type === 'text') {
      var tob = objs[0];
      s2.appendChild(h('h4', { text: t('Text') }));
      s2.appendChild(bind(h('textarea', { value: tob.text }), function (v) { tob.text = v; }));
      s2.appendChild(row(t('Größe'), bind(h('input', { type: 'number', min: 3, max: 72, step: 0.5, value: tob.size }), function (v) { tob.size = Math.max(2, num(v, 7)); }), unit('pt')));
      s2.appendChild(row(t('Schrift'), sel([['', t('wie Tafel')]].concat(FONTS.map(function (f) { return [f[1], t(f[0])]; })), tob.font || '', function (v) { tob.font = v || null; })));
      s2.appendChild(row(t('Ausrichtung'), sel([['start', t('links')], ['middle', t('zentriert')], ['end', t('rechts')]], tob.align || 'start', function (v) { tob.align = v; })));
      s2.appendChild(row('', h('label', { style: 'width:auto' }, bind(h('input', { type: 'checkbox', checked: !!tob.bold }), function (v) { tob.bold = v; }), ' ' + t('fett')), h('label', { style: 'width:auto' }, bind(h('input', { type: 'checkbox', checked: !!tob.italic }), function (v) { tob.italic = v; }), ' ' + t('kursiv'))));
    } else if (objs.length > 1) {
      s2.appendChild(h('h4', { text: t('{n} Objekte ausgewählt', { n: objs.length }) }));
      s2.appendChild(row(t('Maßstab'), scaleSelect('', function (v) { objs.forEach(function (o) { if (o.type === 'item') setItemScale(o, v); }); })));
    } else {
      s2.appendChild(h('h4', { text: t('Auswahl') }));
      s2.appendChild(h('p', { class: 'hint', text: t('Nichts ausgewählt. „＋ Vorzeichnung“ lädt einen Scan zum Nachzeichnen; jede neue Linie ohne Auswahl beginnt einen neuen Fund.') }));
    }
    if (sc && sc.ch.t === 'path') s2.appendChild(h('p', { class: 'hint', text: sc.ch.closed ? t('Linie mit {n} Punkten, geschlossen.', { n: sc.ch.pts.length }) : t('Linie mit {n} Punkten, offen.', { n: sc.ch.pts.length }) }),
      h('div', { class: 'btnrow' }, btn(sc.ch.closed ? t('Öffnen') : t('Schließen'), function () { sc.ch.closed = !sc.ch.closed; commit(); }), btn(t('Glätten'), function () { sc.ch.pts = G.smooth(sc.ch.pts, sc.ch.closed, 75); commit(); }), btn(t('Eckig'), function () { sc.ch.pts.forEach(function (p) { p.ix = p.iy = p.ox = p.oy = 0; }); commit(); })),
      h('div', { class: 'btnrow' },
        !sc.ch.closed ? btn(t('Fortsetzen'), function () { continuePath(sc.item, sc.ch, false); render(); }, t('Am Linienende mit dem Zeichenstift weiterzeichnen (oder mit dem Zeichenstift auf ein Linienende klicken)')) : null,
        S.sel.anchors.length ? btn(t('Punkt löschen'), function () { delSel(); }, t('Gewählte Ankerpunkte entfernen (Entf)')) : null,
        S.sel.anchors.length === 1 ? btn(t('Hier auftrennen'), function () { splitAt(sc.item, sc.ch, S.sel.anchors[0]); S.sel.anchors = []; commit(); }, t('Linie am gewählten Ankerpunkt in zwei Linien teilen')) : null,
        S.sel.seg != null ? btn(t('Segment löschen'), function () { delSel(); }, t('Gewähltes Segment entfernen (Entf); eine offene Linie wird dabei geteilt')) : null,
        btn(t('Richtung umkehren'), function () { G.reverse(sc.ch); S.sel.anchors = []; commit(); })));
    if (S.tool === 'select' && objs.length && !sc) secs.push(buildTransform(objs));
    secs.push(s2);

    // --- Tafel
    var s3 = h('section', {}, h('h4', {}, t('Tafel'), h('span', {}, btn(t('Duplizieren'), function () { var c = clone(pg); c.id = uid(); c.number = Math.max.apply(null, S.doc.pages.map(function (p) { return p.number; })) + 1; c.objs.forEach(reId); c.sectors.forEach(function (s) { s.id = uid(); }); S.doc.pages.splice(S.pi + 1, 0, c); S.pi++; S.sel = { ids: [], child: null, anchors: [] }; buildTabs(); commit(); }),
      ' ', btn(t('Löschen'), async function () { if (S.doc.pages.length < 2) return toast(t('Die letzte Tafel kann nicht gelöscht werden.')); if (await ask(t('Tafel löschen'), t('Tafel {n} mit allen Funden löschen?', { n: pg.number }), [['', t('Abbrechen')], ['ok', t('Löschen')]])) { S.doc.pages.splice(S.pi, 1); S.pi = Math.max(0, S.pi - 1); S.sel = { ids: [], child: null, anchors: [] }; buildTabs(); commit(); } }))));
    s3.appendChild(row(t('Tafelnummer'), bind(h('input', { type: 'number', min: 1, step: 1, value: pg.number }), function (v) { pg.number = Math.max(1, Math.round(num(v, 1))); buildTabs(); })));
    var sideVal = pg.headerSide === 'left' || pg.headerSide === 'right' ? pg.headerSide : (S.doc.headerAuto === 'evenRight' ? 'autoR' : 'auto');
    s3.appendChild(row(t('„Tafel N“ steht'), sel([['auto', t('automatisch (gerade links, ungerade rechts)')], ['autoR', t('automatisch (gerade rechts, ungerade links)')], ['left', t('links')], ['right', t('rechts')]], sideVal, function (v) {
      if (v === 'left' || v === 'right') { pg.headerSide = v; return; }
      delete pg.headerSide;                                   // Automatik gilt für alle Tafeln ohne eigene Einstellung
      if (v === 'autoR') S.doc.headerAuto = 'evenRight'; else delete S.doc.headerAuto;
      toast(t('Gilt für alle Tafeln ohne eigene Einstellung.'));
    })));
    s3.appendChild(row(t('Bezeichnung'), bind(h('input', { type: 'text', value: pg.title, placeholder: t('z. B. FS 1') }), function (v) { pg.title = v; })));
    s3.appendChild(row(t('Standard-M.'), scaleSelect(pg.scale, function (v) {
      var old = pg.scale; pg.scale = v;
      pg.objs.forEach(function (o) { if (o.type === 'item' && o.scale === old && !o.ch.some(function (c) { return c.t === 'img' && c.role === 'foto'; })) setItemScale(o, v); });
    })));
    var capTa = bind(h('textarea', { value: captionText(pg), disabled: pg.captionAuto }), function (v) { pg.caption = v; });
    s3.appendChild(row(t('Unterschrift'), h('label', { style: 'width:auto' }, bind(h('input', { type: 'checkbox', checked: pg.captionAuto }), function (v) { pg.captionAuto = v; if (!v) pg.caption = captionText(Object.assign({}, pg, { captionAuto: true })); }, true), ' ' + t('automatisch'))));
    s3.appendChild(capTa);
    s3.appendChild(row(t('Rahmen'), h('label', { style: 'width:auto' }, bind(h('input', { type: 'checkbox', checked: pg.showFrame }), function (v) { pg.showFrame = v; }), ' ' + t('Rahmen und Trennlinien zeichnen'))));
    var fopts = FONTS.map(function (f) { return [f[1], t(f[0])]; }); if (!FONTS.some(function (f) { return f[1] === S.doc.font; })) fopts.push([S.doc.font, S.doc.font]); fopts.push(['?', t('Andere Schrift …')]);
    var fs = h('select', {}); fopts.forEach(function (o) { fs.appendChild(h('option', { value: o[0], text: o[1], selected: o[0] === S.doc.font })); });
    fs.addEventListener('change', function () { var v = fs.value; if (v === '?') { v = prompt(t('Name einer installierten Schriftart:'), 'Frutiger'); if (!v) { fs.value = S.doc.font; return; } v = "'" + v.replace(/['"]/g, '') + "', sans-serif"; } S.doc.font = v; commit(); });
    secs.push(s3);

    // --- Stil (gilt für alle Tafeln)
    var stv = ST(), sSt = h('section', {}, h('h4', { text: t('Stil & Beschriftung') }));
    function setSt(k, v) { S.doc.style = Object.assign({ preset: stv.preset || 'standard' }, S.doc.style || {}); S.doc.style[k] = v; }
    var pre = h('select', {});
    Object.keys(STYLES).forEach(function (k) { pre.appendChild(h('option', { value: k, text: t(STYLES[k].name), selected: (stv.preset || 'standard') === k })); });
    pre.addEventListener('change', function () { applyPreset(pre.value); });
    sSt.appendChild(row(t('Vorlage'), pre));
    sSt.appendChild(row(t('Sprache der Tafel'), sel(I.languages.map(function (l) { return [l.code, l.name]; }), plateLang(), function (v) { setSt('lang', v); }, true)));
    function chk(label, key, tip) { return h('label', { style: 'width:auto;display:block', title: tip || '' }, bind(h('input', { type: 'checkbox', checked: !!stv[key] }), function (v) { setSt(key, v); }), ' ' + label); }
    sSt.appendChild(row(t('Linien'), h('div', {}, chk(t('Rahmen'), 'frame'), chk(t('waagrechte Trennlinien'), 'hlines'), chk(t('senkrechte Trennlinien'), 'vlines'), chk(t('Sektorüberschriften'), 'titles'))));
    sSt.appendChild(row(t('Kopfzeile'), sel([['tafel', t('„Tafel N“ fett')], ['running', t('Kolumnentitel + Tafel N')], ['none', t('keine')]], stv.header, function (v) { setSt('header', v); }, true)));
    if (stv.header === 'running') sSt.appendChild(row(t('Kolumnentitel'), bind(h('input', { type: 'text', value: stv.runTitle || '', placeholder: t('z. B. Die Helenenkapelle von Vilvenich') }), function (v) { setSt('runTitle', v); })));
    function ptIn(key, d) { return bind(h('input', { type: 'number', min: 3, max: 24, step: 0.5, value: stv[key], style: 'max-width:58px;flex:none' }), function (v) { setSt(key, Math.max(3, num(v, d))); }); }
    sSt.appendChild(row(t('Fundnummer'), sel([['below', t('unter der Mitte')], ['belowright', t('unten rechts')], ['right', t('rechts am Fuß')]], stv.labelPos, function (v) { setSt('labelPos', v); }), ptIn('labelSize', 7), unit('pt')));
    sSt.appendChild(row(t('Radius'), sel([['off', t('nicht angeben')], ['above', t('mittig über der Zeichnung')], ['below', t('mittig unter der Zeichnung')]], stv.radius, function (v) { setSt('radius', v); }), ptIn('radiusSize', 6), unit('pt')));
    sSt.appendChild(row('', chk(t('Maßstabsleiste mittig unten (passt sich dem Maßstab an)'), 'scaleBar', t('Zeichnet eine Leiste mit runder Länge in cm; bei verschiedenen Maßstäben je Sektor eine eigene. Die Maßstabsangabe in der Unterschrift entfällt dann.'))));
    sSt.appendChild(row(t('Schrift Nr.'), fs));
    var copts = FONTS.map(function (f) { return [f[1], t(f[0])]; }).concat([[GARAMOND, t('Garamond (Bonner/Kölner Jb.)')], [ROTIS, t('Rotis Sans (Arch. im Rheinland)')]]);
    if (!copts.some(function (o) { return o[0] === stv.capFont; })) copts.push([stv.capFont, stv.capFont]);
    sSt.appendChild(row(t('Schrift Unters.'), sel(copts, stv.capFont, function (v) { setSt('capFont', v); }), ptIn('capSize', 10), unit('pt')));
    sSt.appendChild(row(t('Unterschrift'), sel([['middle', t('zentriert')], ['start', t('linksbündig')]], stv.capAlign, function (v) { setSt('capAlign', v); })));
    sSt.appendChild(h('p', { class: 'hint', text: t('Die Bezeichnung der Tafel geht in die automatische Unterschrift ein (BJB: „Tafel 1  …, ein Drittel natürlicher Größe.“ · KJB: „Abb. 1. … M 1 : 3.“). Nicht installierte Schriften werden durch ähnliche ersetzt.') }));
    sSt.appendChild(h('p', { class: 'hint', text: t('Die Sprache der Tafel gilt für Kopfzeile, automatische Unterschriften und Maßstabsangaben; sie ist unabhängig von der Sprache der Oberfläche.') }));
    secs.push(sSt);

    // --- Sektoren
    var s4 = h('section', {}, h('h4', {}, t('Sektoren'), btn('＋ ' + t('Sektor'), function () {
      var L = layout(pg), last = L[L.length - 1], hh = last.y1 - last.y0;
      if (hh < MINH * 2) return toast(t('Kein Platz mehr – erst einen Sektor verkleinern.'));
      pg.sectors[pg.sectors.length - 1].h = Math.max(MINH, hh / 2); pg.sectors.push({ id: uid(), heading: '', title: tp('Profil …'), h: 40 }); commit();
    })));
    var L = layout(pg);
    pg.sectors.forEach(function (s, i) {
      var lastOne = i === pg.sectors.length - 1, hh = L[i].y1 - L[i].y0;
      var hIn = h('input', { type: 'text', class: 'hh', value: de(hh, 1), disabled: lastOne, title: lastOne ? t('Der letzte Sektor füllt den Rest') : t('Höhe in mm') });
      hIn.addEventListener('change', function () { setSectorHeight(pg, i, num(hIn.value, hh), true); commit(); });
      var cell = si(pg).cells.filter(function (c) { return c.ref === s; })[0], mSel = h('select', { class: 'msel', title: t('Maßstab dieses Sektors. Automatisch = häufigster Maßstab der Funde darin; eine feste Wahl stellt die Funde des Sektors um. Haben die Sektoren verschiedene Maßstäbe, bekommt jeder seine eigene Maßstabszeile und die gemeinsame Unterschrift nennt keinen Maßstab mehr.') });
      [['', t('M. auto ({s})', { s: cell.scale })]].concat(SCALES.map(function (x) { return [x, t('M. {s}', { s: x })]; })).forEach(function (o) { mSel.appendChild(h('option', { value: o[0], text: o[1], selected: (s.scale || '') === o[0] })); });
      mSel.addEventListener('change', function () {
        var old = cell.scale, v = mSel.value;
        if (v) { s.scale = v; cell.items.forEach(function (o) { if (o.scale === old && !o.ch.some(function (c) { return c.t === 'img' && c.role === 'foto'; })) setItemScale(o, v); }); } else delete s.scale;
        commit();
      });
      var box = h('div', { class: 'sector' },
        h('div', { class: 'srow' }, bind(h('input', { type: 'text', class: 'big', value: s.heading || '', placeholder: t('Überschrift'), title: t('Große Überschrift, z. B. FS 1 (leer lassen = keine)') }), function (v) { s.heading = v; }),
          bind(h('input', { type: 'text', value: s.title || '', placeholder: t('Titel, z. B. Profil 83, Nr. 31') }), function (v) { s.title = v; })),
        h('div', { class: 'srow' }, h('small', { text: t('Höhe') }), hIn, h('small', { text: 'mm' }), mSel, h('span', { style: 'flex:1' }),
          h('button', { class: 'ib', text: '↑', title: t('Sektor samt Inhalt nach oben'), disabled: i === 0, onclick: function () { swapSectors(pg, i - 1); } }),
          h('button', { class: 'ib', text: '↓', title: t('Sektor samt Inhalt nach unten'), disabled: lastOne, onclick: function () { swapSectors(pg, i); } }),
          h('button', { class: 'ib', text: '✕', title: t('Sektor entfernen (Inhalt bleibt auf der Tafel)'), disabled: pg.sectors.length < 2, onclick: function () {
            var LL = layout(pg), hx = LL[i].y1 - LL[i].y0, nb = i > 0 ? i - 1 : 1;
            if (nb < pg.sectors.length - 1) pg.sectors[nb].h = LL[nb].y1 - LL[nb].y0 + hx;
            pg.sectors.splice(i, 1); commit();
          } })));
      (s.v || []).slice().sort(function (a, b) { return a.x - b.x; }).forEach(function (sp) {
        var xIn = h('input', { type: 'text', class: 'hh', value: de(sp.x, 1), title: t('Abstand der senkrechten Trennlinie vom linken Rahmen in mm') });
        xIn.addEventListener('change', function () { setSplitX(pg, i, sp, num(xIn.value, sp.x), true); commit(); });
        box.appendChild(h('div', { class: 'srow' }, h('small', { text: '┃' }),
          bind(h('input', { type: 'text', class: 'big', value: sp.heading || '', placeholder: t('Überschr.'), title: t('Große Überschrift der Spalte (leer = keine)') }), function (v) { sp.heading = v; }),
          bind(h('input', { type: 'text', value: sp.title || '', placeholder: t('Titel der Spalte') }), function (v) { sp.title = v; }),
          xIn, h('button', { class: 'ib', text: '✕', title: t('Senkrechte Trennlinie entfernen'), onclick: function () { s.v.splice(s.v.indexOf(sp), 1); commit(); } })));
      });
      box.appendChild(h('div', { class: 'srow' }, h('button', { class: 'chip', text: '┃ ' + t('Senkrechte Trennlinie'), title: t('Teilt die breiteste Spalte dieses Sektors in der Mitte; die Linie lässt sich danach auf der Tafel verschieben'), onclick: function () {
        var cs = cols(s), w = cs[0]; cs.forEach(function (c) { if (c.x1 - c.x0 > w.x1 - w.x0) w = c; });
        if (w.x1 - w.x0 < 2 * MINW) return toast(t('Kein Platz mehr für eine weitere Spalte.'));
        (s.v = s.v || []).push({ id: uid(), x: (w.x0 + w.x1) / 2 - FRAME.x, heading: '', title: '' }); commit();
      } })));
      s4.appendChild(box);
    });
    s4.appendChild(h('p', { class: 'hint', text: t('Waagrechte und senkrechte Trennlinien lassen sich direkt auf der Tafel ziehen; die Funde dahinter wandern mit (Alt = Funde bleiben stehen).') }));
    secs.push(s4);

    var tabs = h('div', { class: 'ptabs' }, [['props', t('Eigenschaften')], ['layers', t('Ebenen')]].map(function (tb) {
      return h('button', { class: S.tab === tb[0] ? 'on' : '', text: tb[1], title: tb[1], onclick: function () { S.tab = tb[0]; lastPanelKey = ''; render(); } });
    }));
    if (S.tab === 'layers') secs = [buildLayers()];
    var sy = panel.scrollTop, xff = S.xfFocus; S.xfFocus = null; panel.innerHTML = ''; panel.appendChild(tabs); secs.forEach(function (s) { panel.appendChild(s); }); panel.scrollTop = sy;
    if (xff) { var fe = panel.querySelector('[data-xf="' + xff + '"]'); if (fe) { fe.focus(); fe.select(); } }
  }
  /* ---------- Ebenen ---------- */
  function layerName(o) {
    if (o.type === 'text') return t('Text „{text}“', { text: String(o.text).split('\n')[0].slice(0, 18) });
    if (o.type === 'item') return t('Fund {no}', { no: o.no || t('(ohne Nr.)') });
    if (o.t === 'img') return (o.role === 'vorlage' ? t('Vorzeichnung') : t('Foto')) + (o.name ? ' · ' + o.name.slice(0, 16) : '');
    if (o.gen) return t('Hilfslinie (ergänzt)');
    if (o.stroke === 'none') return t('Füllfläche');
    return (o.closed ? t('Umriss') : t('Linie')) + (o.fill && o.fill !== 'none' ? ', ' + t('gefüllt') : '') + ' · ' + t('{n} Pkt.', { n: o.pts.length });
  }
  function moveIn(arr, el, how) {
    var i = arr.indexOf(el); if (i < 0) return; arr.splice(i, 1);
    arr.splice(how === 'front' ? arr.length : how === 'back' ? 0 : Math.max(0, Math.min(arr.length, i + how)), 0, el);
  }
  function layerTarget() { var sc = selChild(); if (sc) return { arr: sc.item.ch, el: sc.ch }; var o = selObjs(); return o.length === 1 ? { arr: page().objs, el: o[0] } : null; }
  function buildLayers() {
    var pg = page(), sec = h('section', {}, h('h4', { text: t('Ebenen – oben liegt vorne') })), tg = layerTarget(), dragged = null;
    function act(how) { return function () { var lt = layerTarget(); if (!lt) return toast(t('Zuerst eine Ebene anklicken.')); moveIn(lt.arr, lt.el, how); commit(); }; }
    sec.appendChild(h('div', { class: 'btnrow' }, btn('⤒ ' + t('ganz vorne'), act('front')), btn('▲ ' + t('vor'), act(1)), btn('▼ ' + t('zurück'), act(-1)), btn('⤓ ' + t('ganz hinten'), act('back'))));
    var o0 = tg && tg.el.opacity != null ? tg.el.opacity : 1;
    var opIn = h('input', { type: 'range', min: 0, max: 1, step: 0.05, value: o0, disabled: !tg }), opTx = h('span', { class: 'unit', text: tg ? Math.round(o0 * 100) + ' %' : '–' });
    opIn.addEventListener('input', function () { tg.el.opacity = +opIn.value; opTx.textContent = Math.round(opIn.value * 100) + ' %'; render(); });
    opIn.addEventListener('change', function () { commit(true); });
    sec.appendChild(row(t('Deckkraft'), opIn, opTx));
    function line(arr, el, parent) {
      var on = parent ? !!(S.sel.child && S.sel.child.id === el.id) : (S.sel.ids.indexOf(el.id) >= 0 && !S.sel.child);
      var open = !parent && el.type === 'item' && (S.open[el.id] != null ? S.open[el.id] : S.sel.ids.indexOf(el.id) >= 0);
      var r = h('div', { class: 'layer' + (parent ? ' sub' : '') + (on ? ' on' : '') + (el.hidden ? ' off' : ''), draggable: true },
        h('button', { class: 'ib', text: el.hidden ? '○' : '●', title: t('Sichtbar / ausgeblendet (ausgeblendete Ebenen werden nicht exportiert)'), onclick: function (e) { e.stopPropagation(); el.hidden = !el.hidden; commit(); } }),
        !parent && el.type === 'item' ? h('button', { class: 'ib', text: open ? '▾' : '▸', title: t('Teile dieses Fundes zeigen'), onclick: function (e) { e.stopPropagation(); S.open[el.id] = !open; lastPanelKey = ''; render(); } }) : h('span', { class: 'sp' }),
        h('span', { class: 'nm', text: layerName(el) }),
        el.opacity != null && el.opacity < 1 ? h('small', { text: Math.round(el.opacity * 100) + ' %' }) : null);
      r.addEventListener('click', function () {
        if (parent) { S.sel = { ids: [parent.id], child: { item: parent.id, id: el.id }, anchors: [] }; if (S.tool !== 'select' && S.tool !== 'direct') setTool('direct'); }
        else { S.sel = { ids: [el.id], child: null, anchors: [] }; if (S.tool !== 'select' && S.tool !== 'direct') setTool('select'); }
        render();
      });
      r.addEventListener('dragstart', function (e) { dragged = { arr: arr, el: el }; e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', el.id); });
      r.addEventListener('dragover', function (e) { if (dragged && dragged.arr === arr && dragged.el !== el) { e.preventDefault(); r.classList.add('drop'); } });
      r.addEventListener('dragleave', function () { r.classList.remove('drop'); });
      r.addEventListener('drop', function (e) {
        e.preventDefault(); if (!dragged || dragged.arr !== arr || dragged.el === el) return;
        var to = arr.indexOf(el); arr.splice(arr.indexOf(dragged.el), 1); arr.splice(to, 0, dragged.el); dragged = null; commit();
      });
      sec.appendChild(r);
      if (open) el.ch.slice().reverse().forEach(function (c) { line(el.ch, c, el); });
    }
    pg.objs.slice().reverse().forEach(function (o) { line(pg.objs, o, null); });
    if (!pg.objs.length) sec.appendChild(h('p', { class: 'hint', text: t('Noch keine Elemente auf dieser Tafel.') }));
    sec.appendChild(h('p', { class: 'hint', text: t('Ebene anklicken = auswählen; mit der Maus ziehen = umsortieren. ▸ zeigt die Teile eines Fundes (Linien, Füllflächen, Fotos, Vorzeichnungen), die sich innerhalb des Fundes ebenso ordnen lassen. Die Deckkraft gilt auch im Export.') }));
    return sec;
  }
  function applyPreset(k) {
    var old = ST(), P = STYLES[k], rt = (S.doc.style && S.doc.style.runTitle) || '';
    S.doc.style = Object.assign(clone(P), { preset: k, runTitle: rt, lang: plateLang() }); delete S.doc.style.name;
    S.doc.font = P.font;
    S.doc.pages.forEach(function (pg) { pg.objs.forEach(function (o) {
      if (o.type === 'item') o.ch.forEach(function (c) {
        if (c.t !== 'path' || c.stroke === 'none') return;
        if (Math.abs((c.width || 0.5) - old.lineWidth) < 1e-6) c.width = P.lineWidth;
        if (c.stroke === old.ink) c.stroke = P.ink;
      });
    }); });
    S.style.width = P.lineWidth; S.style.stroke = P.ink;
    toast(t('Stil „{name}“ übernommen – Linien {w} pt.', { name: t(P.name), w: de(P.lineWidth, 2) }));
    commit();
  }
  function swapSectors(pg, i) {       // tauscht Sektor i mit i+1, Inhalt wandert mit
    var L = layout(pg), hA = L[i].y1 - L[i].y0, hB = L[i + 1].y1 - L[i + 1].y0, a0 = L[i].y0, a1 = L[i].y1, b1 = L[i + 1].y1;
    pg.objs.forEach(function (o) { var y = anchorY(o); if (y >= a0 && y < a1) o.y += hB; else if (y >= a1 && y < b1) o.y -= hA; });
    var A = pg.sectors[i], B = pg.sectors[i + 1]; A.h = hA; B.h = hB; pg.sectors[i] = B; pg.sectors[i + 1] = A; commit();
  }
  function buildTransform(objs) {
    var b = selBBox(objs), sec = h('section', {}, h('h4', { text: t('Transformieren') }));
    var grid = h('div', { class: 'refgrid', title: t('Bezugspunkt für Position, Größe und Drehung') });
    for (var i = 0; i < 9; i++) (function (i) {
      grid.appendChild(h('button', { class: (S.refPt == null ? 4 : S.refPt) === i ? 'on' : '', onclick: function () { S.refPt = i; try { localStorage.setItem('pd.refPt', i); } catch (e) { /* egal */ } lastPanelKey = ''; render(); } }));
    })(i);
    var rp = refPoint(b), W = b.x1 - b.x0, H = b.y1 - b.y0, one = objs.length === 1 ? objs[0] : null;
    var xfk = 0;
    function numIn(val, apply, step, tip) {
      var key = 'xf' + (xfk++), el = h('input', { type: 'text', value: decUI(val, 2), title: tip || '' });
      el.dataset.xf = key;
      el.addEventListener('keydown', function (e) {
        if (e.key === 'ArrowUp' || e.key === 'ArrowDown') { e.preventDefault(); el.value = decUI(num(el.value, val) + (e.key === 'ArrowUp' ? 1 : -1) * step * (e.shiftKey ? 10 : 1), 2); el.dispatchEvent(new Event('change')); }
      });
      el.addEventListener('change', function () {
        var v = num(el.value, NaN); if (!isFinite(v)) return;
        setTimeout(function () {          // erst nach dem Fokuswechsel (Tab) anwenden; danach den Fokus im neu aufgebauten Feld wiederherstellen
          var a = document.activeElement;
          S.xfFocus = a && a.dataset && a.dataset.xf ? a.dataset.xf : (!a || a === document.body ? key : null);
          apply(v);
        }, 0);
      });
      return el;
    }
    var xIn = numIn(rp.x, function (v) { objs.forEach(function (o) { o.x += v - rp.x; }); commit(); }, 0.5),
      yIn = numIn(rp.y, function (v) { objs.forEach(function (o) { o.y += v - rp.y; }); commit(); }, 0.5),
      wIn = numIn(W, function (v) { if (v > 0 && W > 0) scaleSel(v / W, rp); }, 0.5, t('Proportional: Höhe und Maßstab ändern sich mit')),
      hIn = numIn(H, function (v) { if (v > 0 && H > 0) scaleSel(v / H, rp); }, 0.5, t('Proportional: Breite und Maßstab ändern sich mit')),
      cur = one ? (one.rot || 0) : 0,
      aIn = numIn(cur, function (v) { var d = one ? v - cur : v; if (d) rotateSel(d, rp); }, 1, one ? t('Drehwinkel gegenüber dem Ausgangszustand (gegen den Uhrzeigersinn negativ)') : t('Alle ausgewählten Objekte um diesen Winkel drehen'));
    var row1 = h('div', { class: 'xform' }, grid, h('div', { class: 'xfields' },
      h('label', {}, 'X', xIn, unit('mm')), h('label', {}, 'Y', yIn, unit('mm')),
      h('label', {}, t('B'), wIn, unit('mm')), h('label', {}, t('H'), hIn, unit('mm')),
      h('label', { class: 'wide' }, one ? t('Winkel') : t('Drehen um'), aIn, unit('°'))));
    sec.appendChild(row1);
    sec.appendChild(h('div', { class: 'btnrow' },
      btn('↺ 90°', function () { rotateSel(-90); }, t('90° gegen den Uhrzeigersinn')), btn('↻ 90°', function () { rotateSel(90); }, t('90° im Uhrzeigersinn')),
      btn('↺ 15°', function () { rotateSel(-15); }, t('15° gegen den Uhrzeigersinn (Strg+←)')), btn('↻ 15°', function () { rotateSel(15); }, t('15° im Uhrzeigersinn (Strg+→)')),
      btn('⇋', function () { flipSel(false); }, t('Horizontal spiegeln')), btn('⇵', function () { flipSel(true); }, t('Vertikal spiegeln')),
      btn('− 10 %', function () { scaleSel(1 / 1.1); }, t('Verkleinern (Strg+↓)')), btn('+ 10 %', function () { scaleSel(1.1); }, t('Vergrößern (Strg+↑)'))));
    if (one && one.type === 'item') sec.appendChild(h('p', { class: 'hint', text: t('Maßstab {s} – Größe ändern passt den Maßstab an.', { s: one.scale }) }));
    sec.appendChild(h('p', { class: 'hint', text: t('Ecken ziehen = Größe · runder Griff = drehen (⇧ 15°) · Strg/⇧+Klick = Auswahl ergänzen · Strg+←/→ drehen · Strg+↑/↓ Größe') }));
    return sec;
  }
  function buildTabs() {
    var tb = $('tabs'); tb.innerHTML = '';
    S.doc.pages.forEach(function (pg, i) {
      tb.appendChild(h('button', { class: i === S.pi ? 'on' : '', text: t('Tafel {n}', { n: pg.number }), onclick: function () { if (S.pen) finishPen(); S.pi = i; S.sel = { ids: [], child: null, anchors: [] }; pageKey = ''; buildTabs(); lastPanelKey = ''; render(); } }));
    });
    tb.appendChild(h('button', { text: '＋', title: t('Neue Tafel'), onclick: function () {
      var n = Math.max.apply(null, S.doc.pages.map(function (p) { return p.number; })) + 1, np = newPage(n, plateLang()), cur = page();
      np.title = cur.title; np.scale = cur.scale; np.sectors[0].heading = cur.title;
      S.doc.pages.push(np); S.pi = S.doc.pages.length - 1; S.sel = { ids: [], child: null, anchors: [] }; buildTabs(); commit();
    } }));
  }

  /* ---------- Start ---------- */
  window.addEventListener('beforeunload', function () { try { kvPut('doc', JSON.stringify(S.doc)); } catch (e) { /* egal */ } });
  async function boot() {
    S.doc = newDoc(); setTool('select'); buildTabs(); applyView();
    try {
      var saved = await kvGet('doc');
      if (saved) {
        var doc = JSON.parse(saved), as = {}, ids = {};
        doc.pages.forEach(function (pg) { pg.objs.forEach(function (o) { if (o.type === 'item') o.ch.forEach(function (c) { if (c.t === 'img') ids[c.asset] = 1; }); }); });
        for (var id in ids) { var d = await kvGet('asset:' + id); if (d) as[id] = d; }
        loadDocData({ doc: doc, assets: as }); return;
      }
    } catch (e) { /* frisch beginnen */ }
    commit(); fit();
  }
  /* Sprache der Oberfläche umgeschaltet: alles neu beschriften, Dokument und Verlauf bleiben unberührt */
  I.onChange(function () { lastPanelKey = ''; buildTabs(); toolTitles(); render(); updateButtons(); });
  PD.app = { S: S, cmds: cmds, importFiles: importFiles, buildSVG: buildSVG, page: page, commit: commit, setTool: setTool, render: render, fit: fit };
  boot().then(function () { requestAnimationFrame(fit); setTimeout(fit, 250); });
})();
