from collections import deque
import math
import random

import numpy as np
import pygame
import pytest
import main
from visual_assets import LogoLibrary


@pytest.fixture
def visual(tmp_path):
    pygame.init()
    pygame.display.set_mode((1200, 800))
    app = main.HotVisualizer.__new__(main.HotVisualizer)
    app.screen_width, app.screen_height = 1200, 800
    app.screen = pygame.display.get_surface()
    app.palettes = ['fire', 'electric', 'ocean', 'rainbow', 'neon']
    app.color_palette_index = 0
    app.time = 0
    app.matrix_drops = []
    app.plexus_nodes = []
    app.wave_history = deque(maxlen=35)
    app.init_matrix()
    app.init_plexus()
    logo = pygame.Surface((100, 100), pygame.SRCALPHA)
    logo.fill((10, 240, 75))
    pygame.image.save(logo, tmp_path / 'logo.png')
    app.logos = LogoLibrary(tmp_path)
    assert app.logos.apply(logo, {}, "logo.png")
    yield app
    pygame.quit()


def draw(app, mode, fft):
    app.mode = mode
    method = sorted(n for n in dir(app) if n.startswith('draw_mode_'))[mode]
    app.screen.fill((10, 10, 20))
    getattr(app, method)(fft, True)
    app.time += 1


@pytest.mark.parametrize('mode', [0, 1, 2, 4, 5, 6, 7, 8, 9])
@pytest.mark.parametrize('size', [(1200, 800), (1920, 1080)])
def test_all_upgraded_draws_both_sizes_all_palettes(visual, mode, size):
    visual.screen_width, visual.screen_height = size
    visual.screen = pygame.Surface(size)
    visual.init_matrix()
    visual.init_plexus()
    for palette in range(5):
        visual.color_palette_index = palette
        draw(visual, mode, np.linspace(0, 100, 1024))
    assert visual.screen.get_size() == size


@pytest.mark.parametrize('mode', [0, 1, 2, 4, 5, 7, 8, 9])
def test_empty_short_nonfinite_input_and_no_logo(visual, mode):
    visual.logos.image = None
    for fft in ([], [80], [np.nan, np.inf, -np.inf], np.zeros(1025)):
        draw(visual, mode, fft)


def test_classic_synthwave_handles_empty_and_short_input(visual):
    """The authentic original stays byte-for-byte simple: finite inputs only."""
    visual.logos.image = None
    for fft in ([], [80], np.zeros(1025)):
        draw(visual, 6, fft)


@pytest.mark.parametrize('mode', [0, 1, 2, 5, 6, 7, 8])
def test_logo_visible_in_all_central_motifs(visual, mode):
    draw(visual, mode, np.ones(1024) * 50)
    x = visual.screen_width // 2
    special = {5: int(visual.screen_height * 0.37),
               6: int(visual.screen_height * 0.55) - 40,
               8: int(visual.screen_height * 0.5)}
    y = special.get(mode, int(visual.screen_height * 0.46))
    assert visual.screen.get_at((x, y))[:3] == pytest.approx((10, 240, 75), abs=5)


def test_histories_and_sun_cache_bounded(visual):
    for frame in range(90):
        draw(visual, 1, np.ones(1024) * frame)
        draw(visual, 5, np.ones(1024) * frame)
        draw(visual, 9, np.ones(1024) * frame)
    assert visual._radial_eq_state['levels'].size == 64
    assert len(visual.wave_history) <= 35
    assert len(visual._synth_suns) <= 12


def test_synthwave_sun_shakes_but_ground_stays_steady(visual, monkeypatch):
    """Same spectrum shape, different bass: the sun vibrates, the floor must
    not move at all (no messy shaking grid)."""
    levels = np.full(96, 0.3)

    def quiet(fft, beat=False):
        return levels, 0.0, 0.3, 0.3, 0.0

    def loud(fft, beat=False):
        return levels, 1.0, 0.3, 0.3, 0.0

    def render(stub):
        visual.time = 5
        monkeypatch.setattr(visual, '_visual_data', stub)
        visual.screen.fill((10, 10, 20))
        draw(visual, 5, np.zeros(1024))
        return visual.screen.copy()

    quiet_frame = render(quiet)
    loud_frame = render(loud)
    assert pygame.image.tobytes(quiet_frame, 'RGB') != pygame.image.tobytes(loud_frame, 'RGB')
    w, h = visual.screen_width, visual.screen_height
    ground = pygame.Rect(0, int(h * 0.60), w, int(h * 0.08))
    assert (pygame.image.tobytes(quiet_frame.subsurface(ground), 'RGB')
            == pygame.image.tobytes(loud_frame.subsurface(ground), 'RGB'))


def test_plexus_beats_form_constellation(visual):
    """Beats pull the drifting swarm toward its rotating formation."""
    random.seed(7)
    visual.init_plexus()
    cx, cy = visual.screen_width * 0.5, visual.screen_height * 0.46

    def avg_distance():
        return float(np.mean([math.hypot(n['x'] - cx, n['y'] - cy) for n in visual.plexus_nodes]))

    before = avg_distance()
    for _ in range(120):
        draw(visual, 7, np.ones(1024) * 100)
    assert avg_distance() < before
