import json
from types import SimpleNamespace
from unittest.mock import Mock

import pygame
import pytest

import main
from track_labels import TrackLabelEditor, TrackLabels


@pytest.fixture
def store(tmp_path):
    return TrackLabels(tmp_path / 'track-labels.json')


@pytest.fixture
def editor(store, tmp_path, monkeypatch):
    pygame.init()
    pygame.display.set_mode((1200, 800))
    monkeypatch.setattr(pygame.key, 'get_repeat', lambda: (0, 0))
    monkeypatch.setattr(pygame.key, 'set_repeat', lambda *args: None)
    monkeypatch.setattr(pygame.key, 'start_text_input', lambda: None)
    monkeypatch.setattr(pygame.key, 'stop_text_input', lambda: None)
    monkeypatch.setattr(pygame.key, 'set_text_input_rect', lambda rect: None)
    track = tmp_path / 'song.mp3'
    track.write_bytes(b'not really audio, only a label target')
    edit = TrackLabelEditor(store)
    edit.open(str(track), 'File Title', 'File Artist')
    yield edit
    pygame.quit()


def key_event(key, mod=0):
    return pygame.event.Event(pygame.KEYDOWN, key=key, mod=mod)


def click(editor, name):
    rect = editor.layout((1200, 800))[2][name]
    return editor.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=rect.center),
        (1200, 800),
    )


def test_store_saves_reloads_and_never_touches_audio(store, tmp_path):
    track = tmp_path / 'song.mp3'
    track.write_bytes(b'original bytes')
    assert store.save(str(track), '  Custom   Title ', ' Custom Artist ')
    assert store.get(str(track), 'File Title', 'File Artist') == ('Custom Title', 'Custom Artist')
    assert track.read_bytes() == b'original bytes'

    reloaded = TrackLabels(store.path)
    assert reloaded.get(str(track), 'File Title', 'File Artist') == ('Custom Title', 'Custom Artist')
    data = json.loads(store.path.read_text(encoding='utf-8'))
    assert data['version'] == 1
    assert list(data['tracks'].values()) == [{'title': 'Custom Title', 'artist': 'Custom Artist'}]


def test_store_falls_back_to_file_tags_and_ignores_bad_json(store, tmp_path):
    track = tmp_path / 'song.mp3'
    assert store.get(str(track), 'File Title', 'File Artist') == ('File Title', 'File Artist')
    store.path.write_text('{not json', encoding='utf-8')
    bad = TrackLabels(store.path)
    assert bad.error
    assert bad.get(str(track), 'File Title', 'File Artist') == ('File Title', 'File Artist')


def test_store_rejects_empty_or_too_long_title(store, tmp_path):
    track = tmp_path / 'song.mp3'
    assert not store.save(str(track), '   ', 'Artist')
    assert store.error
    assert not store.path.exists()
    assert not store.save(str(track), 'x' * 301, 'Artist')
    assert '300' in store.error


def test_editor_edits_switches_fields_and_applies(editor, store):
    assert editor.fields == ['File Title', 'File Artist']
    editor.handle_event(pygame.event.Event(pygame.TEXTINPUT, text='!'), (1200, 800))
    assert editor.fields[0] == 'File Title!'
    editor.handle_event(key_event(pygame.K_TAB), (1200, 800))
    assert editor.active == 1
    editor.handle_event(key_event(pygame.K_a, pygame.KMOD_CTRL), (1200, 800))
    editor.handle_event(key_event(pygame.K_BACKSPACE), (1200, 800))
    assert editor.fields[1] == ''
    editor.handle_event(pygame.event.Event(pygame.TEXTINPUT, text='New Artist'), (1200, 800))
    assert click(editor, 'apply') == 'applied'
    assert not editor.opened
    assert store.get(editor.path, 'File Title', 'File Artist') == ('File Title!', 'New Artist')


def test_editor_cancel_and_original_button(editor, store):
    editor.handle_event(pygame.event.Event(pygame.TEXTINPUT, text=' changed'), (1200, 800))
    assert click(editor, 'original') is None
    assert editor.fields == ['File Title', 'File Artist']
    editor.handle_event(pygame.event.Event(pygame.TEXTINPUT, text=' changed'), (1200, 800))
    assert click(editor, 'cancel') == 'cancelled'
    assert store.get(editor.path, 'File Title', 'File Artist') == ('File Title', 'File Artist')


def test_editor_clipboard_paste_and_draw(editor):
    editor.handle_event(key_event(pygame.K_a, pygame.KMOD_CTRL), (1200, 800))
    editor.handle_event(key_event(pygame.K_v, pygame.KMOD_CTRL), (1200, 800), lambda: 'Pasted Title')
    assert editor.fields[0] == 'Pasted Title'
    screen = pygame.Surface((1200, 800))
    editor.draw(screen)
    panel, fields, buttons = editor.layout((1200, 800))
    assert all(panel.contains(rect) for rect in fields)
    assert all(panel.contains(rect) for rect in buttons.values())


@pytest.fixture
def app(monkeypatch, tmp_path):
    monkeypatch.setattr(main, 'AudioDeviceManager', lambda: SimpleNamespace(
        get_default_device=lambda: None, devices=[], close=Mock()))
    monkeypatch.setattr(main, 'AudioProcessor', lambda *_: SimpleNamespace(
        last_error='', close=Mock(), device_index=None))
    monkeypatch.setattr(main, 'TrackLabels', lambda: TrackLabels(tmp_path / 'track-labels.json'))
    instance = main.HotVisualizer()
    yield instance
    pygame.quit()


def ready_track(app, tmp_path):
    track = tmp_path / 'song.mp3'
    track.write_bytes(b'audio bytes')
    app.audio_mode = 'file'
    app.file_processor.file_path = str(track)
    app.file_processor.title = 'File Title'
    app.file_processor.artist = 'File Artist'
    app.file_processor.is_analyzed = True
    app.file_processor.loading = False
    return track


def test_app_uses_custom_labels_for_overlay_and_chapter(app, tmp_path):
    ready_track(app, tmp_path)
    assert app.get_track_labels() == ('File Title', 'File Artist')
    assert app.track_labels.save(app.file_processor.file_path, 'Export Title', 'Export Artist')
    assert app.get_track_labels() == ('Export Title', 'Export Artist')
    app.draw_title_overlay()
    assert app._title_key[0] == 'Export Title'
    assert app._title_key[1] == 'Export Artist'


def test_track_editor_blocked_while_recording(app, tmp_path):
    ready_track(app, tmp_path)
    app.export_manager.is_recording = True
    app.open_track_editor()
    assert not app.track_editor.opened
    assert 'Export' in app.notice


def test_t_opens_track_editor_escape_cancels_then_exits(app, tmp_path, monkeypatch):
    ready_track(app, tmp_path)
    app.clean_mode = True
    opened = Mock(wraps=app.track_editor.open)
    app.track_editor.open = opened
    keys = (pygame.K_t, pygame.K_ESCAPE, pygame.K_ESCAPE)
    events = iter([[pygame.event.Event(pygame.KEYDOWN, key=key)] for key in keys])
    monkeypatch.setattr(pygame.event, 'get', lambda: next(events))
    with pytest.raises(SystemExit):
        app.run()
    opened.assert_called_once_with(app.file_processor.file_path, 'File Title', 'File Artist')
    assert not app.track_editor.opened
