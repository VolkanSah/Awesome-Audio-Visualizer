from unittest.mock import Mock
import pygame
import pytest
from visual_assets import LogoLibrary
from logo_ui import LogoEditor


@pytest.fixture
def editor(tmp_path):
    pygame.init()
    pygame.display.set_mode((1200, 800))
    image = pygame.Surface((300, 100), pygame.SRCALPHA)
    image.fill((30, 240, 70))
    pygame.image.save(image, tmp_path / 'wide.png')
    edit = LogoEditor(LogoLibrary(tmp_path / 'saved'))
    edit.open()
    edit.test_image = str(tmp_path / 'wide.png')
    yield edit
    pygame.quit()


def click(editor, key, choose=None):
    rect = editor.layout((1200, 800))[2][key]
    event = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=rect.center)
    return editor.handle_event(event, (1200, 800), choose or (lambda: ''))


def test_pick_one_image_and_apply(editor):
    picker = Mock(return_value=editor.test_image)
    click(editor, 'choose', picker)
    picker.assert_called_once_with()
    assert editor.source is not None
    assert editor.library.source is None  # still just a draft
    assert click(editor, 'apply') == 'applied'
    assert editor.library.name == 'wide.png'
    assert not editor.opened


def test_cancel_does_not_change_active_logo(editor):
    editor.choose(editor.test_image)
    click(editor, 'apply')
    before = editor.library.image
    editor.open()
    editor.zoom(3)
    assert click(editor, 'cancel') == 'cancelled'
    assert editor.library.image is before
    assert editor.library.crop['zoom'] == 1


def test_wheel_and_drag_adjust_crop(editor):
    editor.choose(editor.test_image)
    preview = editor.layout((1200, 800))[1]
    editor.handle_event(pygame.event.Event(pygame.MOUSEWHEEL, y=2, pos=preview.center), (1200, 800), lambda: '')
    assert editor.crop['zoom'] > 1
    editor.handle_event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=preview.center), (1200, 800), lambda: '')
    editor.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=(preview.centerx + 80, preview.centery)), (1200, 800), lambda: '')
    assert editor.crop['cx'] < .5
    editor.handle_event(pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=preview.center), (1200, 800), lambda: '')
    assert not editor.dragging
    click(editor, 'reset')
    assert editor.crop == {'zoom': 1., 'cx': .5, 'cy': .5}


def test_disable_saved_and_apply_enables_again(editor):
    editor.choose(editor.test_image)
    click(editor, 'apply')
    editor.open()
    assert click(editor, 'off') == 'disabled'
    assert not editor.library.enabled
    editor.open()
    click(editor, 'apply')
    assert editor.library.enabled


def test_bad_file_and_cancelled_picker_keep_draft(editor):
    editor.choose(editor.test_image)
    before = editor.source
    assert not editor.choose('')
    assert not editor.choose(editor.test_image + '.missing')
    assert editor.source is before
    click(editor, 'choose', lambda: '')
    assert editor.source is before


def test_editor_without_image_cannot_apply(editor):
    assert click(editor, 'apply') is None
    assert editor.opened
    assert editor.error


@pytest.mark.parametrize('size', [(640, 480), (1200, 800), (1920, 1080)])
def test_draw_and_buttons_inside_panel(editor, size):
    editor.choose(editor.test_image)
    screen = pygame.Surface(size)
    editor.draw(screen)
    panel, preview, buttons = editor.layout(size)
    assert panel.contains(preview)
    assert all(panel.contains(rect) for rect in buttons.values())


def test_editor_errors_on_write_leave_it_open(editor, monkeypatch):
    editor.choose(editor.test_image)
    monkeypatch.setattr(editor.library, 'apply', Mock(return_value=False))
    editor.library.error = 'not writable'
    assert click(editor, 'apply') is None
    assert editor.opened
    assert editor.error == 'not writable'
