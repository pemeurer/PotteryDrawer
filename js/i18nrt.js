/* PotteryDrawer – Sprachumschaltung zur Laufzeit.
   Die Übersetzungen stehen in i18n/<sprache>.json und werden von tools/gen_i18n.py nach js/i18n.js
   (PD.I18N) übertragen; diese Datei muss vor js/i18nrt.js geladen werden. Deutsch ist die Quellsprache:
   Schlüssel = deutscher Originaltext, Platzhalter in der Form {name}.
   - t(text, params)      Text der Benutzeroberfläche in der eingestellten UI-Sprache
   - tp(lang, text, ...)  Text, der auf die Tafel gedruckt wird (Schlüssel "plate:" + text) in der Tafelsprache
   - HTML: data-i18n (Textinhalt), data-i18n-html (Inhalt mit einfachem Markup),
           data-i18n-title, data-i18n-placeholder (Attribute). Ein leerer Attributwert bedeutet:
           der deutsche Originaltext im Dokument ist der Schlüssel (wird beim ersten Durchlauf gemerkt). */
(function () {
  'use strict';
  var root = typeof window !== 'undefined' ? window : globalThis;
  var PD = root.PD = root.PD || {};
  var DATA = PD.I18N || { meta: { languages: [{ code: 'de', name: 'Deutsch' }] }, strings: {} };
  var LANGS = DATA.meta.languages.map(function (l) { return l.code; });
  var listeners = [];

  function supported(c) { return LANGS.indexOf(c) >= 0; }
  function detect() {
    var s = null;
    try { s = root.localStorage && root.localStorage.getItem('pd.lang'); } catch (e) { /* kein Speicher */ }
    if (s && supported(s)) return s;
    var nav = root.navigator ? [].concat(root.navigator.languages || [], root.navigator.language || []) : [];
    for (var i = 0; i < nav.length; i++) { var c = String(nav[i]).toLowerCase().split(/[-_]/)[0]; if (supported(c)) return c; }
    return 'de';
  }
  var lang = detect();

  function fill(s, p) {
    if (!p) return s;
    return String(s).replace(/\{(\w+)\}/g, function (m, k) { return p[k] != null ? String(p[k]) : m; });
  }
  function lookup(lg, key) { var tb = DATA.strings[lg], v = tb && tb[key]; return typeof v === 'string' && v !== '' ? v : null; }
  /* allgemeine Übersetzung: Sprache, Schlüssel, Platzhalter, Ersatztext (sonst der Schlüssel) */
  function tr(lg, key, params, fallback) {
    var v = lg && lg !== 'de' ? lookup(lg, key) : null;
    if (fallback == null && key.indexOf('||') > 0) fallback = key.split('||')[0];          // Schlüssel mit Kontext: "Text||Kontext"
    return fill(v != null ? v : (fallback != null ? fallback : key), params);
  }
  function t(src, params) { return tr(lang, src, params); }
  function tp(lg, src, params) { return tr(lg || 'de', 'plate:' + src, params, src); }

  /* ---------- DOM übersetzen ---------- */
  function norm(s) { return String(s).replace(/\s+/g, ' ').trim(); }
  function each(rootEl, sel, fn) { var l = rootEl.querySelectorAll(sel); for (var i = 0; i < l.length; i++) fn(l[i]); }
  function keyOf(el, attr, current) {
    var k = el.getAttribute(attr);
    if (!k) { k = norm(current); el.setAttribute(attr, k); }
    return k;
  }
  function translateDOM(rootEl) {
    if (typeof document === 'undefined') return;
    rootEl = rootEl || document;
    each(rootEl, '[data-i18n]', function (el) { el.textContent = t(keyOf(el, 'data-i18n', el.textContent)); });
    each(rootEl, '[data-i18n-html]', function (el) { el.innerHTML = t(keyOf(el, 'data-i18n-html', el.innerHTML)); });
    each(rootEl, '[data-i18n-title]', function (el) { el.title = t(keyOf(el, 'data-i18n-title', el.getAttribute('title') || '')); });
    each(rootEl, '[data-i18n-placeholder]', function (el) { el.placeholder = t(keyOf(el, 'data-i18n-placeholder', el.getAttribute('placeholder') || '')); });
    document.documentElement.lang = lang;
  }

  /* ---------- Flaggen (einfache, maßstäblich korrekte SVG-Zeichnungen) ---------- */
  var FLAGS = {
    de: ['0 0 5 3', '<rect width="5" height="3" fill="#FFCE00"/><rect width="5" height="2" fill="#DD0000"/><rect width="5" height="1" fill="#000"/>'],
    en: ['0 0 60 30', '<rect width="60" height="30" fill="#012169"/><path d="M0 0L60 30M60 0L0 30" stroke="#fff" stroke-width="6"/>' +
      '<path d="M0 0L60 30M60 0L0 30" stroke="#C8102E" stroke-width="2"/><path d="M30 0V30M0 15H60" stroke="#fff" stroke-width="10"/>' +
      '<path d="M30 0V30M0 15H60" stroke="#C8102E" stroke-width="6"/>'],
    fr: ['0 0 3 2', '<rect width="3" height="2" fill="#EF4135"/><rect width="2" height="2" fill="#fff"/><rect width="1" height="2" fill="#0055A4"/>'],
    it: ['0 0 3 2', '<rect width="3" height="2" fill="#CE2B37"/><rect width="2" height="2" fill="#fff"/><rect width="1" height="2" fill="#009246"/>'],
    el: ['0 0 27 18', '<rect width="27" height="18" fill="#0D5EAF"/><path d="M0 3H27M0 7H27M0 11H27M0 15H27" stroke="#fff" stroke-width="2"/>' +
      '<rect width="10" height="10" fill="#0D5EAF"/><path d="M5 0V10M0 5H10" stroke="#fff" stroke-width="2"/>'],
    tr: ['0 0 1200 800', '<rect width="1200" height="800" fill="#E30A17"/><circle cx="425" cy="400" r="200" fill="#fff"/>' +
      '<circle cx="475" cy="400" r="160" fill="#E30A17"/><path fill="#fff" d="M583.334 400l180.950 58.779-111.834-153.889v190.219l111.834-153.889z"/>'],
    ro: ['0 0 3 2', '<rect width="3" height="2" fill="#CE1126"/><rect width="2" height="2" fill="#FCD116"/><rect width="1" height="2" fill="#002B7F"/>'],
    es: ['0 0 750 500', '<rect width="750" height="500" fill="#AA151B"/><rect y="125" width="750" height="250" fill="#F1BF00"/>']
  };
  function flagSVG(code, w, hh) {
    var f = FLAGS[code]; w = w || 21; hh = hh || 14;
    if (!f) return '<svg class="flag" width="' + w + '" height="' + hh + '" aria-hidden="true"></svg>';
    return '<svg class="flag" viewBox="' + f[0] + '" width="' + w + '" height="' + hh + '" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">' + f[1] + '</svg>';
  }
  function escH(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'); }

  /* ---------- Umschalter oben rechts ---------- */
  var sw = null;
  function buildSwitcher() {
    if (typeof document === 'undefined') return;
    var host = document.getElementById('langSw'); if (!host) return;
    host.innerHTML = '';
    var btn = document.createElement('button'), dd = document.createElement('div');
    btn.type = 'button'; btn.className = 'langbtn'; btn.setAttribute('aria-haspopup', 'listbox'); btn.setAttribute('aria-expanded', 'false');
    dd.className = 'langdd'; dd.setAttribute('role', 'listbox');
    DATA.meta.languages.forEach(function (l) {
      var o = document.createElement('button');
      o.type = 'button'; o.className = 'langopt'; o.setAttribute('role', 'option'); o.setAttribute('lang', l.code); o.dataset.lang = l.code;
      o.innerHTML = flagSVG(l.code) + '<span class="nm">' + escH(l.name) + '</span><small>' + l.code.toUpperCase() + '</small>';
      o.addEventListener('click', function () { close(); setLang(l.code); });
      dd.appendChild(o);
    });
    function close() { host.classList.remove('open'); btn.setAttribute('aria-expanded', 'false'); }
    btn.addEventListener('click', function () { var op = !host.classList.contains('open'); host.classList.toggle('open', op); btn.setAttribute('aria-expanded', op ? 'true' : 'false'); });
    document.addEventListener('click', function (e) { if (!host.contains(e.target)) close(); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && host.classList.contains('open')) close(); }, true);
    host.appendChild(btn); host.appendChild(dd);
    sw = { host: host, btn: btn, dd: dd };
    updateSwitcher();
  }
  function updateSwitcher() {
    if (!sw) return;
    var cur = DATA.meta.languages.filter(function (l) { return l.code === lang; })[0] || { name: lang };
    sw.btn.innerHTML = flagSVG(lang) + '<span class="code">' + lang.toUpperCase() + '</span>';
    sw.btn.title = t('Sprache der Benutzeroberfläche') + ': ' + cur.name;
    sw.dd.querySelectorAll('.langopt').forEach(function (o) { var on = o.dataset.lang === lang; o.classList.toggle('on', on); o.setAttribute('aria-selected', on ? 'true' : 'false'); });
  }

  function setLang(code) {
    if (!supported(code) || code === lang) return;
    lang = code;
    try { root.localStorage && root.localStorage.setItem('pd.lang', code); } catch (e) { /* kein Speicher */ }
    translateDOM(); updateSwitcher();
    listeners.forEach(function (fn) { try { fn(lang); } catch (e) { if (root.console) root.console.error(e); } });
  }

  PD.t = t;
  PD.i18n = {
    t: t, tp: tp, tr: tr, fill: fill,
    lang: function () { return lang; },
    setLang: setLang,
    supported: supported,
    languages: DATA.meta.languages,
    onChange: function (fn) { listeners.push(fn); },
    translateDOM: translateDOM,
    flagSVG: flagSVG
  };

  if (typeof document !== 'undefined' && document.querySelector) { translateDOM(); buildSwitcher(); }
})();
