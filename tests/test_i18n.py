import importlib.util
import json
from pathlib import Path

import pytest

import i18n

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def back_to_german():
    yield
    i18n.set_language('de')


@pytest.fixture
def lang_dir(tmp_path):
    (tmp_path / 'en.json').write_text(json.dumps(
        {'_name': 'English', 'Hallo {n}': 'Hello {n}', 'Leer': '', 'Kaputt {x}': 'Broken {y}'}), encoding='utf-8')
    (tmp_path / 'tr.json').write_text(json.dumps({'_name': 'Türkçe', 'Hallo {n}': 'Merhaba {n}'}), encoding='utf-8')
    (tmp_path / 'wrong.json').write_text('[1, 2]', encoding='utf-8')
    return tmp_path


def test_german_is_the_untranslated_base():
    assert i18n.current() == 'de'
    assert i18n.t('Fertig') == 'Fertig'
    assert i18n.t('{n} Titel', n=3) == '3 Titel'


def test_other_language_translates_and_falls_back(lang_dir):
    assert i18n.set_language('en', lang_dir)
    assert i18n.t('Hallo {n}', n=2) == 'Hello 2'
    assert i18n.t('Leer') == 'Leer'                 # empty = not translated
    assert i18n.t('Nicht da') == 'Nicht da'         # unknown = German
    assert i18n.t('Kaputt {x}', x=1) == 'Kaputt 1'  # broken placeholder falls back to German


def test_unknown_or_broken_language_changes_nothing(lang_dir):
    assert i18n.set_language('en', lang_dir)
    assert not i18n.set_language('xx', lang_dir)
    assert not i18n.set_language('wrong', lang_dir)
    assert i18n.current() == 'en'


def test_available_and_cycling(lang_dir):
    assert [code for code, _ in i18n.available(lang_dir)][:3] == ['de', 'en', 'tr']
    assert i18n.next_language(lang_dir) == 'en'
    i18n.set_language('en', lang_dir)
    assert i18n.next_language(lang_dir) == 'tr'


def test_shipped_languages_cover_every_text_in_the_code():
    spec = importlib.util.spec_from_file_location('check_lang', ROOT / 'tools' / 'check_lang.py')
    check_lang = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check_lang)
    keys, report = check_lang.report(ROOT)
    assert keys
    assert {'en', 'tr'} <= set(report)
    for code, info in report.items():
        assert not info['missing'], f"{code} misses: {info['missing']}"


def test_placeholders_match_between_languages():
    import string
    formatter = string.Formatter()
    for code in ('en', 'tr'):
        data = json.loads((ROOT / 'lang' / f'{code}.json').read_text(encoding='utf-8'))
        for german, translated in data.items():
            if german.startswith('_') or not translated:
                continue
            fields = lambda text: {name for _, name, _, _ in formatter.parse(text) if name}
            assert fields(german) == fields(translated), (code, german)
