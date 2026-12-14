# -----------------------------------------------------------------------------
#  Awesome-Audio-Visualizer 1.1.0 by Volkan Sah
#  License:      AGPL-3.0-or-later (siehe LICENSE)
# -----------------------------------------------------------------------------
# Sprachen: der deutsche Text ist der Schlüssel, lang/<code>.json übersetzt ihn.
# Fehlt ein Eintrag (oder ist er leer), erscheint der deutsche Text.
# File: i18n.py
# -----------------------------------------------------------------------------
import json
from pathlib import Path

LANG_DIR = Path(__file__).resolve().parent / 'lang'
BASE = 'de'
_state = {'code': BASE, 'table': {}}


def available(directory=None):
    """[(code, display name)] including the built-in German base."""
    base = Path(directory) if directory is not None else LANG_DIR
    result = [(BASE, 'Deutsch')]
    for path in sorted(base.glob('*.json')):
        if path.stem.startswith('_') or path.stem == BASE:
            continue
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
            name = str(data.get('_name') or path.stem) if isinstance(data, dict) else path.stem
        except (OSError, ValueError):
            continue
        result.append((path.stem, name))
    return result


def set_language(code, directory=None):
    """Switches the language; False (and nothing changes) if there is no such file."""
    code = str(code or BASE).strip().lower()
    if code == BASE:
        _state.update(code=BASE, table={})
        return True
    base = Path(directory) if directory is not None else LANG_DIR
    try:
        data = json.loads((base / f'{code}.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return False
    if not isinstance(data, dict):
        return False
    table = {key: value for key, value in data.items()
             if not key.startswith('_') and isinstance(value, str)}
    _state.update(code=code, table=table)
    return True


def current():
    return _state['code']


def next_language(directory=None):
    """The code after the current one in available() order (wraps around)."""
    codes = [code for code, _ in available(directory)]
    return codes[(codes.index(_state['code']) + 1) % len(codes)] if _state['code'] in codes else BASE


def n_(text):
    """Marks a text for translation without translating it now (it is passed through t() when shown)."""
    return text


def t(text, **values):
    translated = _state['table'].get(text) or text
    if not values:
        return translated
    for candidate in (translated, text):
        try:
            return candidate.format(**values)
        except (KeyError, IndexError, ValueError):
            continue
    return text
