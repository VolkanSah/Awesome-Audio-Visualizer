import pygame
import pytest

import ui_kit
from actions import ACTION_GROUPS, ACTION_IDS, ShortcutPanel
from background_ui import BackgroundCropEditor, BackgroundMenu, ColorDialog

SIZE = (1200, 800)


@pytest.fixture
def screen():
    pygame.init()
    surface = pygame.display.set_mode(SIZE)
    yield surface
    pygame.quit()


def font(size, bold=False):
    return pygame.font.Font(None, size)


def mouse(kind, pos, button=1):
    if kind == pygame.MOUSEMOTION:
        return pygame.event.Event(kind, pos=pos, rel=(0, 0), buttons=(1, 0, 0))
    return pygame.event.Event(kind, pos=pos, button=button)


def key(code, char=''):
    return pygame.event.Event(pygame.KEYDOWN, key=code, unicode=char, mod=0)


def test_hex_parsing_and_formatting():
    assert ui_kit.parse_hex('#1a2b3c') == (26, 43, 60)
    assert ui_kit.parse_hex('1A2B3C') == (26, 43, 60)
    assert ui_kit.parse_hex('#abc') == (170, 187, 204)
    for bad in ('', '12345', 'zzzzzz', '#12', '#1234567'):
        assert ui_kit.parse_hex(bad) is None
    assert ui_kit.to_hex((255, 0, 128)) == '#FF0080'


def test_slider_click_drag_release():
    slider = ui_kit.Slider(pygame.Rect(100, 100, 200, 20), -100, 100, 0)
    assert slider.handle_event(mouse(pygame.MOUSEBUTTONDOWN, (300, 110)))
    assert slider.value == 100
    assert slider.handle_event(mouse(pygame.MOUSEMOTION, (100, 110)))
    assert slider.value == -100
    slider.handle_event(mouse(pygame.MOUSEBUTTONUP, (0, 0)))
    assert not slider.dragging
    assert not slider.handle_event(mouse(pygame.MOUSEMOTION, (200, 110)))   # not dragging any more


def test_color_picker_widget_square_hue_and_hex(screen):
    widget = ui_kit.ColorPickerWidget(pygame.Rect(40, 100, 440, 340), (255, 0, 0))
    assert widget.color == (255, 0, 0) and widget.text == '#FF0000'
    square = widget.square_rect()
    assert widget.handle_event(mouse(pygame.MOUSEBUTTONDOWN, (square.x + 1, square.y + 1))) == 'changed'
    assert min(widget.color) >= 250                       # top left = white
    widget.handle_event(mouse(pygame.MOUSEBUTTONUP, (0, 0)))
    widget.handle_event(mouse(pygame.MOUSEBUTTONDOWN, widget.hex_rect().center))
    assert widget.focus
    for char in '#1a2b3c':
        widget.handle_event(key(0, char))
    assert widget.color == (26, 43, 60)
    widget.handle_event(key(pygame.K_BACKSPACE))
    assert widget.text == '#1a2b3'
    assert widget.commit_hex() is False and not widget.focus   # incomplete hex is rejected
    assert widget.color == (26, 43, 60)
    bar = widget.hue_rect()
    widget.handle_event(mouse(pygame.MOUSEBUTTONDOWN, (bar.x + 3, bar.centery)))
    assert widget.h == pytest.approx(0.5, abs=0.05)
    widget.draw(screen, font)


def test_color_picker_keeps_hue_for_grey_and_black(screen):
    widget = ui_kit.ColorPickerWidget(pygame.Rect(40, 100, 440, 340), (0, 255, 0))
    hue = widget.h
    widget.set_color((0, 0, 0))
    assert widget.h == hue
    widget.set_color((120, 120, 120))
    assert widget.h == hue


def test_color_dialog_apply_cancel_and_swatch(screen):
    dialog = ColorDialog(screen, font, 'T', (10, 20, 30))
    dialog.handle_event(key(pygame.K_RETURN))
    assert dialog.result == (10, 20, 30) and not dialog.running
    dialog = ColorDialog(screen, font, 'T', (10, 20, 30))
    dialog.handle_event(key(pygame.K_ESCAPE))
    assert dialog.result is None and not dialog.running
    dialog = ColorDialog(screen, font, 'T', (10, 20, 30))
    cell, color = dialog._swatch_cells(dialog.panel_rect())[3]
    dialog.handle_event(mouse(pygame.MOUSEBUTTONDOWN, cell.center))
    assert dialog.picker.color == color
    dialog.draw()


def test_shortcut_panel_layout_click_scroll_collapse(screen):
    panel = ShortcutPanel(font, True)
    rows = {action: rect for rect, action, k, text in panel.rows(SIZE) if action}
    assert set(rows) == set(ACTION_IDS)
    assert panel.click(rows['logo'].center, SIZE, lambda requirement: True) == 'logo'
    assert panel.click(rows['play'].center, SIZE, lambda requirement: requirement == 'any') is None
    assert panel.click((panel.panel_rect(SIZE).x + 20, 20), SIZE, lambda requirement: True) == 'toggle'
    assert panel.panel_rect(SIZE).bottom <= SIZE[1] - 60            # the music bar stays free
    small = (1200, 500)
    before = panel.scroll
    assert panel.wheel(panel.panel_rect(small).center, -3, small) and panel.scroll > before
    panel.draw(screen, lambda requirement: True, {'language': 'Sprache: Deutsch'})
    panel.is_open = False
    assert panel.click(panel.collapsed_rect(SIZE).center, SIZE, lambda requirement: True) == 'toggle'
    assert panel.click((10, 10), SIZE, lambda requirement: True) is None
    panel.draw(screen, lambda requirement: True)


def test_every_shortcut_group_has_entries_and_known_requirements():
    for group, entries in ACTION_GROUPS:
        assert entries
        for action_id, shortcut, text, requirement in entries:
            assert requirement in ('any', 'file', 'analyzed')


class FakeLibrary:
    def __init__(self):
        self.tune = {'brightness': 0, 'contrast': 0, 'saturation': 0, 'hue': 0}
        self.overlay_percent, self.overlay_color, self.bg_color = 55, (8, 10, 18), (10, 10, 20)
        self.source, self.name, self.enabled, self.error = pygame.Surface((400, 300)), 'x.png', True, ''
        self.crop, self.saved, self.applied = {'zoom': 1.0, 'cx': .5, 'cy': .5}, 0, []

    def set_tune(self, persist=True, **values):
        self.tune.update(values)
        self.saved += persist

    def set_overlay(self, color=None, percent=None, persist=True):
        self.overlay_percent = self.overlay_percent if percent is None else percent
        self.saved += persist

    def save(self):
        self.saved += 1

    def apply(self, source, name='', enabled=True):
        self.applied.append(name)
        return not self.error

    def draw(self, surface):
        return True

    def render(self, size, crop=None, tune=None, overlay=True):
        return pygame.Surface(size)

    def set_crop(self, zoom=None, cx=None, cy=None):
        self.crop = {'zoom': zoom, 'cx': cx, 'cy': cy}

    def reset(self):
        return True


def test_background_menu_sliders_save_only_on_release(screen):
    library = FakeLibrary()
    menu = BackgroundMenu(screen, library, lambda: '', font)
    slider = menu.sliders['brightness']
    menu.handle_event(mouse(pygame.MOUSEBUTTONDOWN, (slider.rect.right, slider.rect.centery)))
    assert library.tune['brightness'] == 100 and library.saved == 0
    menu.handle_event(mouse(pygame.MOUSEBUTTONUP, (0, 0)))
    assert library.saved == 1
    menu.draw()


def test_background_menu_shows_errors_instead_of_swallowing_them(screen, monkeypatch):
    import background_ui
    library = FakeLibrary()
    menu = BackgroundMenu(screen, library, lambda: '/x/pic.png', font)
    monkeypatch.setattr(background_ui, 'load_logo_image', lambda path: (_ for _ in ()).throw(ValueError('kaputtes Bild')))
    menu.activate('pick')
    assert 'kaputtes Bild' in menu.message
    monkeypatch.setattr(background_ui, 'load_logo_image', lambda path: pygame.Surface((10, 10)))
    library.error = 'WinError 5'
    menu.activate('pick')
    assert 'WinError 5' in menu.message
    library.error = ''
    menu.activate('pick')
    assert menu.message == '' and library.applied[-1] == 'pic.png'


def test_crop_editor_wheel_drag_and_apply(screen):
    library = FakeLibrary()
    editor = BackgroundCropEditor(screen, library, font)
    frame = editor.frame_rect(editor.panel_rect())
    editor.handle_event(pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=3, flipped=False))
    zoom = editor.crop['zoom']
    assert 1.3 < zoom <= 5.0
    editor.handle_event(mouse(pygame.MOUSEBUTTONDOWN, frame.center))
    editor.handle_event(mouse(pygame.MOUSEMOTION, (frame.centerx + 60, frame.centery)))
    assert editor.crop['cx'] < 0.5                          # drag right = view moves left
    editor.handle_event(mouse(pygame.MOUSEBUTTONUP, (0, 0)))
    editor.handle_event(key(pygame.K_RETURN))
    assert library.crop['zoom'] == zoom and not editor.running
    editor.draw()
