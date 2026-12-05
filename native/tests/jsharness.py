"""Hilfen für die Paritätstests gegen js/app.js (über node).

prelude() liefert JavaScript, das die Übersetzung (PD.i18n: t, tp mit den echten Tabellen aus i18n/*.json – für
Deutsch also Identität mit Platzhalter-Ersetzung), die Konstanten und Stilvorlagen (PT … cap1) aus js/app.js bereitstellt.
Danach können einzelne Funktionen mit extract_js() herausgelöst und mit einem Stub-Dokument (S.doc) ausgeführt werden.
"""
import json
import os
import shutil
import subprocess
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
APP_JS = os.path.join(ROOT, 'js', 'app.js')
GEOM_JS = os.path.join(ROOT, 'js', 'geom.js').replace('\\', '/')


def node():
    return shutil.which('node')


def app_src() -> str:
    with open(APP_JS, encoding='utf8') as f:
        return f.read()


def extract_js(src, name):
    i = src.index('function ' + name + '(')
    j = src.index('{', i)
    depth = 0
    for k in range(j, len(src)):
        if src[k] == '{':
            depth += 1
        elif src[k] == '}':
            depth -= 1
            if depth == 0:
                return src[i:k + 1]
    raise ValueError(name)


def _tables() -> dict:
    d = os.path.join(ROOT, 'i18n')
    out = {}
    for fn in os.listdir(d):
        if fn.endswith('.json') and fn != 'meta.json':
            with open(os.path.join(d, fn), encoding='utf8') as f:
                out[fn[:-5]] = json.load(f)
    return out


def prelude(src: str | None = None) -> str:
    """JS-Vorspann: I (t/tp), N_/NP_, plateLang/tp/decP, PT … cap1 aus js/app.js. Erwartet ein globales S (mit S.doc)."""
    src = src or app_src()
    a = src.index('function N_(')
    b = src.index('var PT = ')
    c = src.index('var $ = function')
    i18n = """
var I18N_STRINGS = %s;
var I = (function () {
  function fill(s, p) { if (!p) return s; return String(s).replace(/\\{(\\w+)\\}/g, function (m, k) { return p[k] != null ? String(p[k]) : m; }); }
  function lookup(lg, key) { var tb = I18N_STRINGS[lg], v = tb && tb[key]; return typeof v === 'string' && v !== '' ? v : null; }
  function tr(lg, key, params, fallback) { var v = lg && lg !== 'de' ? lookup(lg, key) : null; return fill(v != null ? v : (fallback != null ? fallback : key), params); }
  return { t: function (s, p) { return tr('de', s, p); }, tp: function (lg, s, p) { return tr(lg || 'de', 'plate:' + s, p, s); },
           lang: function () { return 'de'; }, languages: [{ code: 'de', name: 'Deutsch' }] };
})();
var t = I.t;
""" % json.dumps(_tables(), ensure_ascii=False)
    return i18n + src[a:b] + src[b:c]


def run(script: str, inp) -> dict:
    """script liest process.argv[2] (JSON) und schreibt JSON nach stdout."""
    nd = node()
    tmp = tempfile.mkdtemp()
    try:
        with open(os.path.join(tmp, 'in.json'), 'w', encoding='utf8') as f:
            json.dump(inp, f, ensure_ascii=False)
        with open(os.path.join(tmp, 'run.js'), 'w', encoding='utf8') as f:
            f.write(script)
        res = subprocess.run([nd, os.path.join(tmp, 'run.js'), os.path.join(tmp, 'in.json')], capture_output=True, text=True,
                             encoding='utf8')
        assert res.returncode == 0, res.stderr
        return json.loads(res.stdout)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
