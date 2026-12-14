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
    fp = app.file_processor
    fp.is_analyzed = True
    fp.playlist = ['song.mp3']
    fp.index = 0
    fp.restart_track = Mock()
    fp.stop = Mock()
    fp.play_index = Mock()
    def start(width, height):
        app.export_manager.size = (width, height)
        app.export_manager.is_recording = True
        return True
    app.export_manager.start = Mock(side_effect=start)
    def stop(*args, **kwargs):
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
    app.set_render_target(pygame.Surface((1920, 1080)).convert())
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


def test_render_target_restores_original_preview(app):
    ready_file(app)
    window = app.screen
    app.set_render_target(pygame.Surface((1920, 1080)).convert())
    app.set_render_target(window)
    assert app.screen is window
    assert app.ui.screen is window
    assert (app.screen_width, app.screen_height) == (1200, 800)
    assert app.audio_mode == 'file'


def test_offline_export_current_resolution_and_cleanup(app):
    ready_file(app)
    window = app.screen
    app._render_export = Mock(return_value=True)
    assert app.start_export()
    app.export_manager.start.assert_called_once_with(1200, 800)
    app.export_manager.stop.assert_called_once_with(natural_end=True)
    assert app.screen is window
    app.file_processor.play_index.assert_called_once_with(0, autoplay=False)
    assert app._virtual_now is None and app._export_pos is None


def test_offline_export_abort_saves_partial_video(app):
    ready_file(app)
    app._render_export = Mock(return_value=False)
    assert not app.start_export((1920, 1080))
    app.export_manager.stop.assert_called_once_with(natural_end=False)
    assert app.screen is app.display_screen


def test_offline_export_error_keeps_app_alive(app):
    ready_file(app)
    app._render_export = Mock(side_effect=RuntimeError('kaputt'))
    assert not app.start_export((1920, 1080))
    assert app.screen is app.display_screen
    assert 'kaputt' in app.notice


def test_failed_encoder_keeps_window_and_does_not_touch_playback(app):
    ready_file(app)
    window = app.screen
    app.export_manager.start = Mock(return_value=False)
    assert not app.start_export((1920, 1080))
    assert app.screen is window
    app.file_processor.stop.assert_not_called()
    app.file_processor.play_index.assert_not_called()


def test_export_frame_is_native_full_hd(app, tmp_path):
    ready_file(app)
    fp = app.file_processor
    fp.file_path, fp.title, fp.artist, fp.duration = str(tmp_path / 'song.mp3'), 'Title', 'Artist', 10.0
    app.set_render_target(pygame.Surface((1920, 1080)).convert())
    app._export_pos = 0.5
    app._render_export_frame(app._draw_modes(), np.linspace(5, 90, 1024), True)
    grab = getattr(pygame.image, 'tobytes', None) or pygame.image.tostring
    assert len(grab(app.screen, 'RGB')) == 1920 * 1080 * 3


def test_virtual_clock_replaces_wall_clock(app):
    assert app._now() > 0
    app._virtual_now = 12.5
    assert app._now() == 12.5


def test_keyboard_r_choose_1080_start_exit(app, monkeypatch):
    ready_file(app)
    app.clean_mode = True
    app.start_export = Mock()
    keys = (pygame.K_r, pygame.K_2, pygame.K_RETURN, pygame.K_ESCAPE)
    events = iter([[pygame.event.Event(pygame.KEYDOWN, key=key)] for key in keys])
    monkeypatch.setattr(pygame.event, 'get', lambda: next(events))
    with pytest.raises(SystemExit):
        app.run()
    app.start_export.assert_called_once_with((1920, 1080))
    assert not app.show_export_menu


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


def test_click_logo_entry_in_menu_opens_editor(app, monkeypatch):
    app.audio_mode = 'file'
    app.clean_mode = False
    # Avoid unrelated audio-stat requirements of the lightweight test double.
    app.draw_ui = Mock()
    rows = {action: rect for rect, action, key, text in app.panel.rows(app.display_screen.get_size()) if action}
    events = iter([
        [pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=rows['logo'].center)],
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
    app.set_render_target(pygame.Surface((1920, 1080)).convert())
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


def test_esc_leaves_fullscreen_before_quitting(app, monkeypatch):
    app.fullscreen = True
    app.set_fullscreen = Mock(side_effect=lambda on: setattr(app, 'fullscreen', on))
    events = iter([[pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)],
                   [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE)]])
    monkeypatch.setattr(pygame.event, 'get', lambda: next(events))
    with pytest.raises(SystemExit):
        app.run()
    app.set_fullscreen.assert_called_once_with(False)


def test_menu_header_click_collapses_and_remembers(app):
    app.design.save = Mock()
    size = app.display_screen.get_size()
    header = (app.panel.panel_rect(size).x + 20, 20)
    assert app._handle_panel_click(header)
    assert not app.panel.is_open and not app.design.menu_open
    app.design.save.assert_called_once_with()
    assert app._handle_panel_click(app.panel.collapsed_rect(size).center)
    assert app.panel.is_open


def test_menu_entry_posts_the_same_key_as_the_shortcut(app, monkeypatch):
    posted = []
    monkeypatch.setattr(pygame.event, 'post', posted.append)
    app.run_action('mode')
    app.run_action('fullscreen')
    assert [e.key for e in posted] == [pygame.K_SPACE, pygame.K_f]


def test_menu_entries_follow_the_mode(app):
    app.audio_mode = 'live'
    assert app._action_enabled('any')
    assert not app._action_enabled('file') and not app._action_enabled('analyzed')
    ready_file(app)
    assert app._action_enabled('file') and app._action_enabled('analyzed')


def test_timeline_click_and_drag_seek_on_release(app):
    ready_file(app)
    fp = app.file_processor
    fp.loading, fp.duration, fp.seek = False, 200.0, Mock(return_value=True)
    app.clean_mode = False
    rect = app.timeline_rect()
    down = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=rect.center)
    move = pygame.event.Event(pygame.MOUSEMOTION, pos=(rect.x + rect.w // 4, rect.centery), rel=(0, 0), buttons=(1, 0, 0))
    up = pygame.event.Event(pygame.MOUSEBUTTONUP, button=1, pos=(0, 0))
    assert app._timeline_event(down) and app._timeline_event(move)
    fp.seek.assert_not_called()                      # dragging only previews
    assert app._timeline_event(up)
    assert fp.seek.call_args[0][0] == pytest.approx(50.0, abs=1.0)


def test_timeline_is_off_in_clean_mode_and_while_exporting(app):
    ready_file(app)
    fp = app.file_processor
    fp.loading, fp.duration, fp.seek = False, 200.0, Mock()
    down = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=app.timeline_rect().center)
    app.clean_mode = True
    assert not app._timeline_event(down)
    app.clean_mode = False
    app.export_manager.is_recording = True
    assert not app._timeline_event(down)
    fp.seek.assert_not_called()


def test_cli_language_and_paths():
    import main
    assert main.parse_cli(['-en', 'a.mp3']) == ('en', ['a.mp3'])
    assert main.parse_cli(['--lang', 'tr']) == ('tr', [])
    assert main.parse_cli(['--lang=de', 'x']) == ('de', ['x'])
    assert main.parse_cli(['song.mp3', 'folder/']) == (None, ['song.mp3', 'folder/'])


def test_time_format():
    import main
    assert main.HotVisualizer.format_time(65) == '1:05'
    assert main.HotVisualizer.format_time(3725) == '1:02:05'
