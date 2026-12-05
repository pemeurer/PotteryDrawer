#!/usr/bin/env python3
"""PotteryDrawer – Übersetzungen erzeugen und prüfen.

Quellsprache ist Deutsch: Jeder Schlüssel ist der exakte deutsche Originaltext.
Texte, die auf die Tafel gedruckt werden, tragen das Präfix "plate:".

Dateien:
  i18n/meta.json        Sprachenliste {"languages": [{"code", "name"}, ...]}
  i18n/<code>.json      flaches Objekt  deutscher Text -> Übersetzung  (für alle Sprachen außer de)
  js/i18n.js            erzeugt: window.PD.I18N = {meta, strings: {<code>: {...}}}

Aufruf:
  python tools/gen_i18n.py            JSON-Dateien einheitlich formatieren und js/i18n.js schreiben
  python tools/gen_i18n.py --check    Quelltexte (index.html, js/app.js, js/i18nrt.js und die native Fassung
                                      native/scherben/*.py) nach übersetzbaren Texten durchsuchen und fehlende
                                      Schlüssel je Sprache, unbenutzte Schlüssel (weder im Browser noch in der
                                      nativen Fassung benutzt), abweichende Platzhalter {name} und abweichendes
                                      HTML-Markup melden; prüft auch, ob js/i18n.js aktuell ist.
                                      Rückgabewert != 0 bei Problemen.
  python tools/gen_i18n.py --keys     alle benutzten Schlüssel als JSON-Liste ausgeben
  python tools/gen_i18n.py --missing <code>
                                      fehlende Schlüssel einer Sprache als JSON-Gerüst ausgeben

Erkannt werden im JavaScript: t('…'), N_('…')  -> Schlüssel der Oberfläche
                              tp('…'), NP_('…') -> Schlüssel "plate:…"
im HTML: data-i18n, data-i18n-html (Inhalt), data-i18n-title, data-i18n-placeholder (Attribute);
ein leerer Attributwert bedeutet, dass der deutsche Text im Dokument der Schlüssel ist.
im Python (native/scherben/*.py): t('…'), N_('…'), I18N.t('…')  -> Schlüssel der Oberfläche
                                  tp('…'), NP_('…'), M.tp('…'), I18N.tp(<sprache>, '…') -> Schlüssel "plate:…"
                                  (auch über mehrere Zeilen aneinandergereihte Literale 'a' 'b')
"""
import json
import os
import re
import sys
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
I18N_DIR = os.path.join(ROOT, 'i18n')
OUT_JS = os.path.join(ROOT, 'js', 'i18n.js')
HTML_SOURCES = ['index.html']
JS_SOURCES = ['js/app.js', 'js/i18nrt.js']
PY_DIR = os.path.join('native', 'scherben')          # native Fassung
SOURCE_LANG = 'de'

# ---------------------------------------------------------------- Laden / Schreiben

def load_meta():
    with open(os.path.join(I18N_DIR, 'meta.json'), encoding='utf-8') as f:
        return json.load(f)


def target_langs(meta):
    return [l['code'] for l in meta['languages'] if l['code'] != SOURCE_LANG]


def load_lang(code):
    path = os.path.join(I18N_DIR, code + '.json')
    if not os.path.exists(path):
        return {}
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise SystemExit('%s: kein JSON-Objekt' % path)
    return data


def dump_json(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + '\n'


def js_safe(text):
    return text.replace('\u2028', '\\u2028').replace('\u2029', '\\u2029')


def build_js(meta, strings):
    payload = {'meta': meta, 'strings': strings}
    body = js_safe(json.dumps(payload, ensure_ascii=False, indent=1, sort_keys=True))
    return ('/* Automatisch erzeugt von tools/gen_i18n.py aus i18n/*.json - nicht von Hand bearbeiten. */\n'
            '(function (root) {\n'
            '  root.PD = root.PD || {};\n'
            '  root.PD.I18N = ' + body + ';\n'
            '})(typeof window !== \'undefined\' ? window : globalThis);\n')


def read_text(path):
    with open(path, encoding='utf-8') as f:
        return f.read()


def write_text(path, text):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)

# ---------------------------------------------------------------- Schlüssel finden

JS_STR = r"""'(?:[^'\\\n]|\\.)*'|"(?:[^"\\\n]|\\.)*\""""
JS_CALL = re.compile(r'(?<![\w.$])(t|N_|tp|NP_)\(\s*(' + JS_STR + r')')
ESC = {'n': '\n', 't': '\t', 'r': '\r', '0': '\0', 'b': '\b', 'f': '\f', 'v': '\v'}


def js_unquote(lit):
    s, out, i = lit[1:-1], [], 0
    while i < len(s):
        c = s[i]
        if c != '\\':
            out.append(c)
            i += 1
            continue
        n = s[i + 1]
        if n == 'u':
            if s[i + 2] == '{':
                j = s.index('}', i)
                out.append(chr(int(s[i + 3:j], 16)))
                i = j + 1
            else:
                out.append(chr(int(s[i + 2:i + 6], 16)))
                i += 6
            continue
        if n == 'x':
            out.append(chr(int(s[i + 2:i + 4], 16)))
            i += 4
            continue
        out.append(ESC.get(n, n))
        i += 2
    return ''.join(out)


def scan_js(path, found):
    text = read_text(path)
    for m in JS_CALL.finditer(text):
        fn, lit = m.group(1), m.group(2)
        key = js_unquote(lit)
        if fn in ('tp', 'NP_'):
            key = 'plate:' + key
        line = text.count('\n', 0, m.start()) + 1
        found.setdefault(key, []).append('%s:%d' % (os.path.relpath(path, ROOT).replace('\\', '/'), line))


PY_STR = r"""(?<![\w'"])(?:'(?:[^'\\\n]|\\.)*'|"(?:[^"\\\n]|\\.)*")"""
PY_STRS = PY_STR + r'(?:\s*' + PY_STR + r')*'
PY_CALL = re.compile(r'(?<![\w$.])(?:(?:I18N|M)\.)?(t|N_|tp|NP_)\(\s*(' + PY_STRS + r')')
PY_TP_LANG = re.compile(r'(?<![\w$.])I18N\.tp\(\s*[A-Za-z_][\w.]*(?:\([^()]*\))?\s*,\s*(' + PY_STRS + r')')


def py_sources():
    d = os.path.join(ROOT, PY_DIR)
    if not os.path.isdir(d):
        return []
    return [os.path.join(d, f) for f in sorted(os.listdir(d)) if f.endswith('.py')]


def scan_py(path, found):
    import ast
    text = read_text(path)
    hits = [(m.group(1), m.group(2), m.start()) for m in PY_CALL.finditer(text)]
    hits += [('tp', m.group(1), m.start()) for m in PY_TP_LANG.finditer(text)]
    for fn, lit, pos in hits:
        try:
            key = ast.literal_eval('(' + lit + ')')
        except (ValueError, SyntaxError):
            continue
        if not isinstance(key, str):
            continue
        if fn in ('tp', 'NP_'):
            key = 'plate:' + key
        line = text.count('\n', 0, pos) + 1
        found.setdefault(key, []).append('%s:%d' % (os.path.relpath(path, ROOT).replace('\\', '/'), line))


VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}


def norm(s):
    return re.sub(r'\s+', ' ', s).strip()


def esc_text(s):   # wie innerHTML im Browser
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('\xa0', '&nbsp;')


def esc_attr(s):
    return s.replace('&', '&amp;').replace('"', '&quot;').replace('\xa0', '&nbsp;')


class HtmlScanner(HTMLParser):
    def __init__(self, path, found):
        super().__init__(convert_charrefs=True)
        self.path, self.found, self.caps = path, found, []

    def add(self, key):
        if not key:
            return
        line = self.getpos()[0]
        self.found.setdefault(key, []).append('%s:%d' % (os.path.relpath(self.path, ROOT).replace('\\', '/'), line))

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        for c in self.caps:
            if c['html']:
                c['buf'].append('<' + tag + ''.join(' %s="%s"' % (k, esc_attr(v or '')) if v is not None else ' ' + k for k, v in attrs) + '>')
            if tag not in VOID:
                c['depth'] += 1
        if 'data-i18n-title' in a:
            self.add(a['data-i18n-title'] or norm(a.get('title') or ''))
        if 'data-i18n-placeholder' in a:
            self.add(a['data-i18n-placeholder'] or norm(a.get('placeholder') or ''))
        for attr, html in (('data-i18n', False), ('data-i18n-html', True)):
            if attr in a:
                if a[attr]:
                    self.add(a[attr])
                elif tag not in VOID:
                    self.caps.append({'html': html, 'buf': [], 'depth': 1})

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        done = []
        for c in self.caps:
            c['depth'] -= 1
            if c['depth'] == 0:
                done.append(c)
            elif c['html'] and tag not in VOID:
                c['buf'].append('</' + tag + '>')
        for c in done:
            self.caps.remove(c)
            self.add(norm(''.join(c['buf'])))

    def handle_data(self, data):
        for c in self.caps:
            c['buf'].append(esc_text(data) if c['html'] else data)


def collect_web_keys():
    found = {}
    for rel in HTML_SOURCES:
        p = os.path.join(ROOT, rel)
        sc = HtmlScanner(p, found)
        sc.feed(read_text(p))
        sc.close()
    for rel in JS_SOURCES:
        scan_js(os.path.join(ROOT, rel), found)
    return found


def collect_native_keys():
    found = {}
    for p in py_sources():
        scan_py(p, found)
    return found


def collect_keys():
    """Alle benutzten Schlüssel (Browser-Fassung und native Fassung) -> Fundstellen."""
    found = collect_web_keys()
    for k, locs in collect_native_keys().items():
        found.setdefault(k, []).extend(locs)
    return found

# ---------------------------------------------------------------- Prüfen

PH = re.compile(r'\{(\w+)\}')
TAG = re.compile(r'</?([a-zA-Z][\w-]*)')


def placeholders(s):
    return sorted(PH.findall(s))


def tags(s):
    return sorted(m.group(0) for m in TAG.finditer(s))


def check(meta):
    web, native = collect_web_keys(), collect_native_keys()
    found = collect_keys()
    used = set(found)
    problems = 0
    langs = target_langs(meta)
    codes = [l['code'] for l in meta['languages']]
    if SOURCE_LANG not in codes:
        print('meta.json: Quellsprache "%s" fehlt' % SOURCE_LANG)
        problems += 1
    print('%d übersetzbare Texte gefunden (%d Oberfläche, %d Tafel).' % (
        len(used), len([k for k in used if not k.startswith('plate:')]), len([k for k in used if k.startswith('plate:')])))
    print('  Browser-Fassung: %d, native Fassung: %d (davon nur nativ: %d, nur im Browser: %d).' % (
        len(web), len(native), len(set(native) - set(web)), len(set(web) - set(native))))
    for code in langs:
        path = os.path.join(I18N_DIR, code + '.json')
        if not os.path.exists(path):
            print('[%s] Datei fehlt: i18n/%s.json' % (code, code))
            problems += 1
            continue
        data = load_lang(code)
        missing = sorted(k for k in used if not isinstance(data.get(k), str) or data.get(k) == '')
        unused = sorted(k for k in data if k not in used)
        bad_ph, bad_tag = [], []
        for k, v in data.items():
            if not isinstance(v, str) or not v:
                continue
            src = k[6:] if k.startswith('plate:') else k
            if placeholders(src) != placeholders(v):
                bad_ph.append((k, v))
            if tags(src) != tags(v):
                bad_tag.append((k, v))
        canonical = read_text(path) == dump_json(data)
        n = len(missing) + len(unused) + len(bad_ph) + len(bad_tag)
        status = 'OK' if n == 0 else '%d Problem(e)' % n
        print('[%s] %d Einträge – %s%s' % (code, len(data), status, '' if canonical else ' (Formatierung nicht einheitlich: gen_i18n.py ohne --check ausführen)'))
        for k in missing:
            print('  fehlt:      %r   (%s)' % (k, ', '.join(found[k][:3])))
        for k in unused:
            print('  unbenutzt:  %r' % k)
        for k, v in bad_ph:
            print('  Platzhalter: %r -> %r' % (k, v))
        for k, v in bad_tag:
            print('  Markup:     %r -> %r' % (k, v))
        problems += n
    strings = {code: load_lang(code) for code in langs}
    expected = build_js(meta, strings)
    if not os.path.exists(OUT_JS) or read_text(OUT_JS) != expected:
        print('js/i18n.js ist nicht aktuell: python tools/gen_i18n.py ausführen.')
        problems += 1
    if problems:
        print('FEHLER: %d Problem(e).' % problems)
        return 1
    print('Alles in Ordnung.')
    return 0


def generate(meta):
    strings = {}
    for code in target_langs(meta):
        data = load_lang(code)
        path = os.path.join(I18N_DIR, code + '.json')
        if os.path.exists(path):
            write_text(path, dump_json(data))
        strings[code] = data
    write_text(OUT_JS, build_js(meta, strings))
    print('js/i18n.js geschrieben (%s).' % ', '.join('%s: %d' % (c, len(s)) for c, s in strings.items()))
    return 0


def main(argv):
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    meta = load_meta()
    if '--check' in argv:
        return check(meta)
    if '--keys' in argv:
        print(json.dumps(sorted(collect_keys()), ensure_ascii=False, indent=2))
        return 0
    if '--missing' in argv:
        code = argv[argv.index('--missing') + 1]
        data = load_lang(code)
        print(dump_json({k: '' for k in sorted(collect_keys()) if not data.get(k)}), end='')
        return 0
    return generate(meta)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
