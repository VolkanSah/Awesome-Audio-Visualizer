"""The new draw stays isolated from live input, file playback and exporting."""
import numpy as np
import pygame
import pytest
import main


@pytest.fixture
def visualizer():
    pygame.init()
    pygame.display.set_mode((1200, 800))
    app = main.HotVisualizer.__new__(main.HotVisualizer)
    app.screen_width, app.screen_height = 1200, 800
    app.screen = pygame.display.get_surface()
    app.palettes = ['fire', 'electric', 'ocean', 'rainbow', 'neon']
    app.color_palette_index = 0
    app.particles = []
    app.beat_flash = 0
    yield app
    pygame.quit()


def step(app, monkeypatch, at, fft, beat=False):
    monkeypatch.setattr(main.time, 'perf_counter', lambda: at)
    app.screen.fill((10, 10, 20))
    app.draw_mode_3_beat_explosion(fft, beat)


def test_beat_never_spawns_particles_or_white_flash(visualizer, monkeypatch):
    app = visualizer
    for frame in range(30):
        step(app, monkeypatch, frame / 60, np.ones(1024) * 80, True)
    assert app.particles == []
    assert app.beat_flash == 0
    # Outside the spectrum remains the original background, not a white overlay.
    assert app.screen.get_at((20, 20))[:3] == (10, 10, 20)
    assert np.any(app._equalizer_state['levels'] > 0)


def test_release_peak_hold_and_return_to_silence(visualizer, monkeypatch):
    app = visualizer
    for frame in range(60):
        step(app, monkeypatch, frame / 60, np.ones(1024) * 85)
    previous = app._equalizer_state['levels'].copy()
    step(app, monkeypatch, 1.0, np.zeros(1024))
    state = app._equalizer_state
    assert np.all(state['levels'] < previous)
    assert np.all(state['peaks'] > state['levels'])
    for frame in range(61, 420):
        step(app, monkeypatch, frame / 60, np.zeros(1024))
    assert np.max(state['levels']) < 0.001
    assert np.max(state['peaks']) < 0.001


@pytest.mark.parametrize('fft', [[], [50], [0, 100], [np.nan, np.inf, -np.inf], np.zeros(1025)])
def test_empty_short_and_nonfinite_input(visualizer, monkeypatch, fft):
    step(visualizer, monkeypatch, 0, fft, True)
    state = visualizer._equalizer_state
    assert np.isfinite(state['levels']).all()
    assert np.all((state['levels'] >= 0) & (state['levels'] <= 1))


def test_size_change_and_all_existing_palettes(visualizer, monkeypatch):
    app = visualizer
    step(app, monkeypatch, 0, np.linspace(0, 100, 1024))
    first = app._equalizer_state
    app.screen_width, app.screen_height = 1920, 1080
    app.screen = pygame.Surface((1920, 1080))
    for palette in range(5):
        app.color_palette_index = palette
        step(app, monkeypatch, 1 + palette * 0.1, np.linspace(0, 100, 1024), True)
    assert app._equalizer_state is not first
    assert app._equalizer_state['glow_full'].get_size() == (1920, 1080)


def test_uses_high_frequency_bins_too(visualizer, monkeypatch):
    fft = np.zeros(1024)
    fft[800:] = 90
    step(visualizer, monkeypatch, 0, fft)
    levels = visualizer._equalizer_state['levels']
    assert np.max(levels[:30]) == 0
    assert np.max(levels[-5:]) > 0
