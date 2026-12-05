"""Übersetzungen (Port von js/i18nrt.js, ohne Qt).

Die Texte stehen in i18n/<sprache>.json im Projektordner (flache Tabellen: deutscher Originaltext -> Übersetzung,
Platzhalter {name}). Schlüssel mit dem Präfix "plate:" sind Texte, die auf die Tafel gedruckt werden.
  - t(text, params)        Text der Benutzeroberfläche in der eingestellten UI-Sprache (ui_lang)
  - tp(lang, text, params) Text auf der Tafel in der Tafelsprache (Schlüssel "plate:" + text)
Deutsch ist die Quellsprache; fehlt eine Übersetzung, gilt der deutsche Text.
"""
from __future__ import annotations

import json
import os
import re
import sys

from .geom import js_str

if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):          # als gebautes Programm (PyInstaller)
    ROOT = sys._MEIPASS
else:
    ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # Projektordner
I18N_DIR = os.path.join(ROOT, 'i18n')

_tables: dict = {}
_meta: dict | None = None
_ui = ['de']
_PH = re.compile(r'\{(\w+)\}')


def _read(path: str):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def meta() -> dict:
    global _meta
    if _meta is None:
        m = _read(os.path.join(I18N_DIR, 'meta.json'))
        raw = m.get('languages') if isinstance(m, dict) and isinstance(m.get('languages'), list) else []
        langs, seen = [], set()
        for l in raw:                           # beschädigte Einträge überspringen, Deutsch immer vorhanden
            if not isinstance(l, dict) or not isinstance(l.get('code'), str) or not l['code'] or l['code'] in seen:
                continue
            seen.add(l['code'])
            name = l.get('name')
            langs.append({'code': l['code'], 'name': name if isinstance(name, str) and name else l['code']})
        if 'de' not in seen:
            langs.insert(0, {'code': 'de', 'name': 'Deutsch'})
        _meta = {**(m if isinstance(m, dict) else {}), 'languages': langs}
    return _meta


def languages() -> list:
    """[(code, name)] in der Reihenfolge von i18n/meta.json."""
    return [(l['code'], l['name']) for l in meta()['languages']]


def supported(code) -> bool:
    return any(c == code for c, _n in languages())


def table(lang: str) -> dict:
    """Übersetzungstabelle einer Sprache (leer für Deutsch oder fehlende Datei)."""
    if lang not in _tables:
        d = _read(os.path.join(I18N_DIR, str(lang) + '.json')) if lang and lang != 'de' else None
        _tables[lang] = d if isinstance(d, dict) else {}
    return _tables[lang]


def _str(v) -> str:
    """JS String(v)."""
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, (int, float)):
        return js_str(v)
    return str(v)


def fill(s, params: dict | None = None) -> str:
    if not params:
        return str(s)
    return _PH.sub(lambda m: _str(params[m.group(1)]) if params.get(m.group(1)) is not None else m.group(0), str(s))


def lookup(lang: str, key: str):
    v = table(lang).get(key)
    return v if isinstance(v, str) and v != '' else None


def tr(lang: str, key: str, params: dict | None = None, fallback: str | None = None) -> str:
    v = lookup(lang, key) if lang and lang != 'de' else None
    if fallback is None and '||' in key:          # Schlüssel mit Kontext: "Text||Kontext"
        fallback = key.split('||')[0]
    return fill(v if v is not None else (fallback if fallback is not None else key), params)


def ui_lang() -> str:
    return _ui[0]


# ---------- Sprache der Oberfläche: Einstellung, Umschalten, Benachrichtigung ----------
SETTINGS_KEY = 'lang'
_listeners: list = []          # schwache Verweise auf Rückrufe fn(code)
_notifier = [None]


def system_lang() -> str:
    """Sprache des Systems (QLocale.system()), falls unterstützt, sonst 'de'."""
    try:
        from PySide6.QtCore import QLocale
        code = QLocale.system().name().split('_')[0].lower()
    except Exception:
        code = ''
    return code if supported(code) else 'de'


def saved_lang() -> str | None:
    """In QSettings gespeicherte Sprache der Oberfläche (oder None)."""
    try:
        from PySide6.QtCore import QSettings
        v = QSettings().value(SETTINGS_KEY, None)
    except Exception:
        return None
    v = str(v) if v else None
    return v if v and supported(v) else None


def init_ui_lang() -> str:
    """Sprache der Oberfläche beim Start: QSettings 'lang', sonst Systemsprache, sonst Deutsch (ohne Benachrichtigung)."""
    _ui[0] = saved_lang() or system_lang()
    return _ui[0]


def add_listener(fn) -> None:
    """fn(code) wird nach jedem Sprachwechsel aufgerufen. Gebundene Methoden werden nur schwach gehalten."""
    import weakref
    remove_listener(fn)
    ref = weakref.WeakMethod(fn) if hasattr(fn, '__self__') else (lambda f=fn: f)
    _listeners.append((ref, _ident(fn)))


def _ident(fn):
    return (getattr(fn, '__func__', fn), id(fn.__self__) if hasattr(fn, '__self__') else None)


def remove_listener(fn) -> None:
    key = _ident(fn)
    _listeners[:] = [l for l in _listeners if l[1] != key]


def notifier():
    """QObject mit dem Signal languageChanged(str) (wird bei Bedarf angelegt; braucht Qt)."""
    if _notifier[0] is None:
        from PySide6.QtCore import QObject, Signal

        class _Notifier(QObject):
            languageChanged = Signal(str)
        _notifier[0] = _Notifier()
    return _notifier[0]


def set_ui_lang(code: str, persist: bool = True) -> bool:
    """Sprache der Oberfläche wechseln, in QSettings merken und alle Beobachter benachrichtigen.
    Liefert False bei unbekannter Sprache. Tafeltexte sind davon unabhängig (doc.style.lang)."""
    if not supported(code):
        return False
    changed = _ui[0] != code
    _ui[0] = code
    if persist:
        try:
            from PySide6.QtCore import QSettings
            QSettings().setValue(SETTINGS_KEY, code)
        except Exception:
            pass
    if changed:
        for entry in list(_listeners):
            fn = entry[0]()
            if fn is None:
                if entry in _listeners:
                    _listeners.remove(entry)
                continue
            try:
                fn(code)
            except RuntimeError:            # Qt-Objekt bereits gelöscht
                if entry in _listeners:
                    _listeners.remove(entry)
        if _notifier[0] is not None:
            _notifier[0].languageChanged.emit(code)
    return True


def t(src: str, params: dict | None = None, **kw) -> str:
    """Text der Benutzeroberfläche in der eingestellten Sprache (Deutsch als Rückfall, Platzhalter {name})."""
    if kw:
        params = dict(params or {}, **kw)
    return tr(_ui[0], src, params)


def amp(s: str) -> str:
    """Für Qt-Beschriftungen von Menüs/Knöpfen: & verdoppeln (sonst Tastenkürzel-Markierung)."""
    return s.replace('&', '&&')


def bare(s: str) -> str:
    """Text ohne abschließende Auslassungspunkte (für Fenstertitel aus Menüeinträgen wie „Öffnen…“)."""
    return s.rstrip(' .……')


def tp(lang: str | None, src: str, params: dict | None = None, **kw) -> str:
    """Text auf der Tafel in der Tafelsprache lang."""
    if kw:
        params = dict(params or {}, **kw)
    return tr(lang or 'de', 'plate:' + src, params, src)


def N_(s: str) -> str:
    """Markiert Texte der Oberfläche, die erst beim Anzeigen übersetzt werden."""
    return s


def NP_(s: str) -> str:
    """Markiert Tafeltexte, die erst beim Anzeigen übersetzt werden."""
    return s
