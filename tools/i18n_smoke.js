/* Rauchtest für die Übersetzungen (ohne Browser, ohne jsdom):
     node tools/i18n_smoke.js
   Lädt js/i18n.js und js/i18nrt.js mit einem Attrappen-window und prüft t()/tp() in allen Sprachen. */
'use strict';
const fs = require('fs'), vm = require('vm'), path = require('path');
const ROOT = path.join(__dirname, '..');

function boot(stored, navLang) {
  const store = stored ? { 'pd.lang': stored } : {};
  const win = {
    localStorage: { getItem: k => (k in store ? store[k] : null), setItem: (k, v) => { store[k] = String(v); } },
    navigator: { language: navLang || 'de-DE', languages: [navLang || 'de-DE'] },
    console
  };
  win.window = win;
  const ctx = vm.createContext(win);
  ['js/i18n.js', 'js/i18nrt.js'].forEach(f => vm.runInContext(fs.readFileSync(path.join(ROOT, f), 'utf8'), ctx, { filename: f }));
  return { win, store };
}

let fails = 0;
function eq(a, b, msg) { if (a !== b) { fails++; console.log('FEHLER ' + msg + ': ' + JSON.stringify(a) + ' != ' + JSON.stringify(b)); } }

const meta = JSON.parse(fs.readFileSync(path.join(ROOT, 'i18n/meta.json'), 'utf8'));
const codes = meta.languages.map(l => l.code);

// Sprachwahl: gespeichert > Browser > Deutsch
eq(boot(null, 'fr-CH').win.PD.i18n.lang(), 'fr', 'Browsersprache fr-CH');
eq(boot(null, 'ja-JP').win.PD.i18n.lang(), 'de', 'nicht unterstützte Sprache');
eq(boot('el', 'fr').win.PD.i18n.lang(), 'el', 'gespeicherte Sprache');

const { win, store } = boot('de');
const I = win.PD.i18n;
eq(I.t('Tafel {n}', { n: 4 }), 'Tafel 4', 'de Platzhalter');
eq(I.t('gibt es nicht'), 'gibt es nicht', 'unbekannter Schlüssel');
eq(I.tp('de', 'ein Drittel natürlicher Größe'), 'ein Drittel natürlicher Größe', 'de Tafeltext');

const sample = ['Datei', 'Exportieren', 'Ebenen', 'Deckkraft', 'Gefäß ergänzen'];
codes.forEach(code => {
  I.setLang(code);
  eq(I.lang(), code, 'setLang ' + code);
  const tab = code === 'de' ? null : JSON.parse(fs.readFileSync(path.join(ROOT, 'i18n', code + '.json'), 'utf8'));
  sample.forEach(k => eq(I.t(k), tab ? tab[k] : k, code + ' ' + k));
  const plate = I.t('Tafel {n}', { n: 7 });
  if (!/7/.test(plate) || /\{n\}/.test(plate)) { fails++; console.log('FEHLER Platzhalter ' + code + ': ' + plate); }
  const tp = I.tp(code, 'Tafel {n}', { n: 2 });
  console.log(code.padEnd(3), '|', I.t('Datei').padEnd(10), '|', tp.padEnd(12), '|', I.tp(code, 'ein Drittel natürlicher Größe'), '|', I.tp(code, 'Funde M. {s}.', { s: '1:3' }));
});
eq(store['pd.lang'], codes[codes.length - 1], 'Sprache gespeichert');
// Tafelsprache ist unabhängig von der Oberflächensprache
I.setLang('en');
eq(I.tp('de', 'Tafel {n}', { n: 1 }), 'Tafel 1', 'Tafel bleibt deutsch bei englischer Oberfläche');
['fr', 'en'].forEach(code => {
  const tab = JSON.parse(fs.readFileSync(path.join(ROOT, 'i18n', code + '.json'), 'utf8'));
  eq(I.tp(code, 'ein Drittel natürlicher Größe'), tab['plate:ein Drittel natürlicher Größe'], code + ' Maßstabswort');
});
eq(I.tp('en', 'gibt es nicht'), 'gibt es nicht', 'unbekannter Tafeltext fällt auf Deutsch zurück');

console.log(fails ? fails + ' Fehler' : 'Rauchtest bestanden.');
process.exit(fails ? 1 : 0);
