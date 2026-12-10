from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pygame
import pytest
import main


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setattr(main, 'AudioDeviceManager', lambda: SimpleNamespace(
        get_default_device=lambda: None, devices=[], close=Mock()))
    monkeypatch.setattr(main, 'AudioProcessor', lambda *_: SimpleNamespace(
        last_error='', close=Mock(), device_index=None))
    instance = main.HotVisualizer()
    yield instance
    pygame.quit()


def ready_file(app):
    app.audio_mode = 'file'
    app.file_processor.is_analyzed = True
    app.file_processor.restart_track = Mock()
    def start(width, height):
        app.export_manager.size = (width, height)
        app.export_manager.is_recording = True
        return True
    app.export_manager.start = Mock(side_effect=start)
    def stop(*args):
        app.export_manager.is_recording = False
    app.export_manager.stop = Mock(side_effect=stop)


def test_r_selection_only_available_for_analyzed_file(app):
    app.request_export()
    assert not app.show_export_menu  # live mode
    app.audio_mode = 'file'
    app.request_export()
    assert not app.show_export_menu  # no file
    app.file_processor.is_analyzed = True
    app.request_export()
    assert app.show_export_menu
    assert app.export_sizes() == [(1200, 800), (1920, 1080)]
    app.draw_export_menu()
    assert not app.export_manager.is_recording


def test_full_hd_native_render_all_nine_modes_and_screenshot(app, tmp_path):
    ready_file(app)
    window = app.display_screen
    app.start_export((1920, 1080))
    assert app.screen.get_size() == (1920, 1080)
    assert pygame.display.get_surface() is window
    assert window.get_size() == (1200, 800)
    assert app.ui.screen is app.screen
    fft = np.linspace(5, 90, 1024)
    for name in sorted(n for n in dir(app) if n.startswith('draw_mode_')):
        app.screen.fill((10, 10, 20))
        getattr(app, name)(fft, True)
    output = tmp_path / 'full-hd.png'
    pygame.image.save(app.screen, output)
    assert pygame.image.load(output).get_size() == (1920, 1080)
    pygame.transform.smoothscale(app.screen, window.get_size(), window)
    pygame.display.flip()


def test_stop_restores_original_preview_and_file_mode(app):
    ready_file(app)
    window = app.screen
    app.start_export((1920, 1080))
    app.stop_export()
    assert app.screen is window
    assert app.ui.screen is window
    assert (app.screen_width, app.screen_height) == (1200, 800)
    assert app.audio_mode == 'file'
    app.export_manager.stop.assert_called_once_with(False)


def test_current_resolution_export_preserves_existing_behavior(app):
    ready_file(app)
    window = app.screen
    app.start_export()
    app.export_manager.start.assert_called_once_with(1200, 800)
    assert app.screen is window
    app.file_processor.restart_track.assert_called_once()


def test_failed_encoder_keeps_window_and_does_not_restart_track(app):
    ready_file(app)
    window = app.screen
    app.export_manager.start = Mock(return_value=False)
    app.start_export((1920, 1080))
    assert app.screen is window
    app.file_processor.restart_track.assert_not_called()


def test_export_receives_native_full_hd_frame(app):
    ready_file(app)
    app.start_export((1920, 1080))
    ex = app.export_manager
    ex.frames_due = Mock(return_value=1)
    ex.write = Mock()
    app.grab_export_frame()
    data, count = ex.write.call_args.args
    assert len(data) == 1920 * 1080 * 3
    assert count == 1


def test_keyboard_r_choose_1080_start_stop_exit(app, monkeypatch):
    ready_file(app)
    app.clean_mode = True
    app.export_manager.frames_due = Mock(return_value=0)
    keys = (pygame.K_r, pygame.K_2, pygame.K_RETURN, pygame.K_e, pygame.K_ESCAPE)
    events = iter([[pygame.event.Event(pygame.KEYDOWN, key=key)] for key in keys])
    monkeypatch.setattr(pygame.event, 'get', lambda: next(events))
    with pytest.raises(SystemExit):
        app.run()
    app.export_manager.start.assert_called_once_with(1920, 1080)
    app.export_manager.stop.assert_called_once_with(False)
    assert not app.show_export_menu
    assert app.screen is app.display_screen


def test_keyboard_cancel_does_not_start_export(app, monkeypatch):
    ready_file(app)
    app.clean_mode = True
    keys = (pygame.K_r, pygame.K_ESCAPE, pygame.K_ESCAPE)
    events = iter([[pygame.event.Event(pygame.KEYDOWN, key=key)] for key in keys])
    monkeypatch.setattr(pygame.event, 'get', lambda: next(events))
    with pytest.raises(SystemExit):
        app.run()
    app.export_manager.start.assert_not_called()
    app.file_processor.restart_track.assert_not_called()


def test_device_menu_scroll_and_empty_list(app):
    class FontSpy:
        def __init__(self):
            self.texts = []
        def render(self, text, *args):
            self.texts.append(text)
            return pygame.Surface((1, 1))
    spy = FontSpy()
    app.ui.small_font = spy
    app.ui.show_device_menu = True
    app.ui.selected_menu_item = 14
    devices = [dict(index=i, name=f'Input {i}', channels=1, sample_rate=48000) for i in range(15)]
    app.ui.draw_device_menu(devices, 14, 50, 50)
    assert 'Input 14' in spy.texts
    app.ui.draw_device_menu([], None, 50, 50)
    assert 'Keine Audio-Eingänge gefunden.' in spy.texts



def test_g_opens_one_logo_editor_escape_cancels_then_exits(app, monkeypatch):
    app.audio_mode = 'file'
    app.clean_mode = True
    opened = Mock(wraps=app.logo_editor.open)
    app.logo_editor.open = opened
    keys = (pygame.K_g, pygame.K_ESCAPE, pygame.K_ESCAPE)
    events = iter([[pygame.event.Event(pygame.KEYDOWN, key=key)] for key in keys])
    monkeypatch.setattr(pygame.event, 'get', lambda: next(events))
    with pytest.raises(SystemExit):
        app.run()
    opened.assert_called_once_with()
    assert not app.logo_editor.opened


def test_logo_editor_blocked_while_recording(app):
    app.export_manager.is_recording = True
    app.open_logo_editor()
    assert not app.logo_editor.opened


def test_click_logo_button_opens_editor(app, monkeypatch):
    app.audio_mode = 'file'
    app.clean_mode = False
    # Avoid unrelated audio-stat requirements of the lightweight test double.
    app.draw_ui = Mock()
    events = iter([
        [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=app.logo_button_rect().center)],
        [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)],
        [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)],
    ])
    opened = Mock(wraps=app.logo_editor.open)
    app.logo_editor.open = opened
    monkeypatch.setattr(pygame.event, 'get', lambda: next(events))
    with pytest.raises(SystemExit):
        app.run()
    opened.assert_called_once_with()


def test_export_preview_letterboxes_without_distortion(app):
    """The 16:9 export frame must show undistorted in the 3:2 window: a drawn
    circle stays a circle and the unused band stays black."""
    ready_file(app)
    app.start_export((1920, 1080))
    app.screen.fill((10, 10, 20))
    pygame.draw.circle(app.screen, (255, 255, 255), (960, 540), 200)
    app.present_preview()
    preview = app.display_screen
    assert preview.get_size() == (1200, 800)
    assert preview.get_at((600, 2))[:3] == (0, 0, 0)
    assert preview.get_at((600, 797))[:3] == (0, 0, 0)

    def extent(horizontal):
        points = []

        def bright(color):
            return min(color[:3]) > 200

        if horizontal:
            for x in range(1200):
                if bright(preview.get_at((x, 400))):
                    points.append(x)
        else:
            for y in range(800):
                if bright(preview.get_at((600, y))):
                    points.append(y)
        return (min(points), max(points)) if points else (0, 0)

    hor = extent(True)
    ver = extent(False)
    assert hor[1] > hor[0] and ver[1] > ver[0]
    assert abs((hor[1] - hor[0]) - (ver[1] - ver[0])) <= 6
