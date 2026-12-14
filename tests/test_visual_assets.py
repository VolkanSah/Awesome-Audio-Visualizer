from pathlib import Path
from unittest.mock import Mock
import json
import numpy as np
import pygame
import pytest
from visual_assets import LogoLibrary, load_logo_image, normalize_crop, crop_square


@pytest.fixture
def images(tmp_path):
    pygame.init()
    pygame.display.set_mode((640, 480))
    image = pygame.Surface((300, 100), pygame.SRCALPHA)
    for x, color in [(0, (240, 20, 20)), (100, (20, 240, 20)), (200, (20, 20, 240))]:
        image.fill(color, (x, 0, 100, 100))
    pygame.image.save(image, tmp_path / 'wide.png')
    yield tmp_path
    pygame.quit()


def select(images, crop=None):
    library = LogoLibrary(images / 'saved')
    assert library.apply(load_logo_image(images / 'wide.png'), crop, 'wide.png')
    return library


def test_no_album_or_automatic_selection(images):
    library = LogoLibrary(images)
    assert library.image is None
    assert library.name == ''
    assert not hasattr(library, 'cycle')


def test_center_crop_fills_the_circle_without_letterboxing(images):
    library = select(images)
    screen = pygame.Surface((240, 240), pygame.SRCALPHA)
    assert library.draw(screen, (120, 120), 80)
    assert screen.get_at((120, 120))[:3] == pytest.approx((20, 240, 20), abs=5)
    assert screen.get_at((120, 50)).a > 240
    assert screen.get_at((45, 45)).a == 0


def test_crop_can_move_to_other_region(images):
    library = select(images, {'cx': 1 / 6, 'cy': .5, 'zoom': 1})
    assert library.image.get_at((512, 512))[:3] == pytest.approx((240, 20, 20), abs=5)


def test_persist_and_reload_source_crop_and_visibility(images):
    library = select(images, {'cx': .25, 'cy': .5, 'zoom': 2})
    assert library.disable()
    (images / 'wide.png').unlink()  # the external original is no longer needed
    loaded = LogoLibrary(library.directory)
    assert loaded.name == 'wide.png'
    assert loaded.crop == library.crop
    assert not loaded.enabled
    assert loaded.source.get_size() == (300, 100)
    assert loaded.image.get_at((512, 512)) == library.image.get_at((512, 512))
    config = json.loads((library.directory / 'logo.json').read_text())
    assert 'path' not in config


def test_cached_draw_no_disk_read(images, monkeypatch):
    library = select(images)
    load = Mock(side_effect=AssertionError('must not read files per frame'))
    monkeypatch.setattr(pygame.image, 'load', load)
    screen = pygame.display.get_surface()
    library.draw(screen, (160, 120), 60)
    cached = next(iter(library._cache.values()))
    library.draw(screen, (160, 120), 60)
    assert next(iter(library._cache.values())) is cached
    load.assert_not_called()


def test_resize_cache_bounded(images):
    library = select(images)
    for radius in range(8, 220, 4):
        library.draw(pygame.display.get_surface(), (160, 120), radius)
    assert len(library._cache) <= 12


def test_bad_apply_keeps_previous_logo(images):
    library = select(images)
    before = library.image
    assert not library.apply(None, {})
    assert library.image is before
    assert library.error


def test_failed_save_keeps_active_logo(images, monkeypatch):
    library = select(images)
    before = library.image
    def fail(*args, **kwargs):
        raise OSError('read only')
    monkeypatch.setattr(Path, 'mkdir', fail)
    assert not library.apply(library.source, {'zoom': 3})
    assert library.image is before
    assert 'read only' in library.error


def test_corrupt_saved_image_safe(images):
    (images / 'logo-source.png').write_bytes(b'broken')
    library = LogoLibrary(images)
    assert library.image is None
    assert library.error


def test_default_folder_relative_to_module(images, monkeypatch):
    import visual_assets
    monkeypatch.chdir(images)
    assert LogoLibrary().directory == Path(visual_assets.__file__).resolve().parent / 'assets' / 'logos'


def test_crop_bounds_clamped(images):
    source = load_logo_image(images / 'wide.png')
    crop = normalize_crop(source, {'zoom': 999, 'cx': -10, 'cy': 10})
    assert crop['zoom'] == 8
    assert 0 < crop['cx'] < 1 and 0 < crop['cy'] < 1
    assert crop_square(source, crop, 64).get_size() == (64, 64)
    with pytest.raises(ValueError):
        normalize_crop(source, {'zoom': np.nan})


def test_rgb_source_still_gets_transparent_round_corners(images):
    library = LogoLibrary(images / 'saved')
    rgb = pygame.Surface((80, 80))
    rgb.fill((200, 120, 40))
    assert library.apply(rgb, {})
    screen = pygame.Surface((160, 160), pygame.SRCALPHA)
    library.draw(screen, (80, 80), 64)
    assert screen.get_at((80, 80)).a == 255
    assert screen.get_at((16, 16)).a == 0


# --------------------------------------------------------------- backgrounds
import pygame as _pygame
from visual_assets import BackgroundLibrary as _BackgroundLibrary


def _bg_setup(tmp_path):
    _pygame.init()
    _pygame.display.set_mode((640, 480))
    image = _pygame.Surface((300, 200), _pygame.SRCALPHA)
    image.fill((40, 90, 200))
    return image


def test_background_apply_draw_and_persistence(tmp_path):
    image = _bg_setup(tmp_path)
    try:
        library = _BackgroundLibrary(tmp_path / 'bg')
        assert library.draw(_pygame.Surface((640, 480))) is False
        assert library.apply(image, name='wall.png')
        surface = _pygame.Surface((640, 480))
        surface.fill((255, 0, 0))
        assert library.draw(surface) is True
        # cover fit: no red background remains visible
        assert surface.get_at((2, 2))[:3] != (255, 0, 0)
        assert surface.get_at((637, 455))[:3] != (255, 0, 0)
        reloaded = _BackgroundLibrary(tmp_path / 'bg')
        assert reloaded.name == 'wall.png'
        assert reloaded.enabled
        assert reloaded.source is not None
    finally:
        _pygame.quit()


def test_background_toggle_persists_and_bad_dir_reports_error(tmp_path):
    image = _bg_setup(tmp_path)
    try:
        library = _BackgroundLibrary(tmp_path / 'bg')
        assert library.apply(image)
        assert library.set_enabled(False)
        assert _BackgroundLibrary(tmp_path / 'bg').enabled is False
        broken = _BackgroundLibrary(tmp_path / 'bg' / 'missing' / 'deep')
        assert broken.source is None
        blocked = tmp_path / 'blocked'
        blocked.write_text('not a directory')
        assert not _BackgroundLibrary(blocked).apply(image)
    finally:
        _pygame.quit()


def test_background_overlay_and_backdrop_settings(tmp_path):
    image = _bg_setup(tmp_path)
    try:
        library = _BackgroundLibrary(tmp_path / 'bg')
        assert library.apply(image)
        assert library.set_overlay(color=(200, 30, 40), percent=25)
        assert library.set_bg_color((5, 6, 7))
        reloaded = _BackgroundLibrary(tmp_path / 'bg')
        assert reloaded.overlay_color == (200, 30, 40)
        assert reloaded.overlay_percent == 25
        assert reloaded.bg_color == (5, 6, 7)
        assert reloaded.set_overlay(percent=250)
        assert reloaded.overlay_percent == 100
        assert reloaded.set_bg_color((999, -5, 7))
        assert reloaded.bg_color == (255, 0, 7)
        assert reloaded.reset()
        again = _BackgroundLibrary(tmp_path / 'bg')
        assert again.source is None
        assert again.overlay_percent == 55
        assert again.overlay_color == (8, 10, 18)
        assert again.bg_color == (10, 10, 20)
    finally:
        _pygame.quit()


def test_design_settings_persist_and_reset(tmp_path):
    from visual_assets import DesignSettings
    design = DesignSettings(tmp_path)
    assert design.custom_color is None and design.show_titles
    design.custom_color = (12, 34, 56)
    design.show_titles = False
    assert design.save()
    reloaded = DesignSettings(tmp_path)
    assert reloaded.custom_color == (12, 34, 56)
    assert reloaded.show_titles is False
    reloaded.custom_color = None
    reloaded.show_titles = True
    assert reloaded.save()
    assert DesignSettings(tmp_path).custom_color is None


def test_logo_enable_after_disable(tmp_path):
    image = _bg_setup(tmp_path)
    try:
        library = LogoLibrary(tmp_path / 'logos')
        assert library.apply(image, {}, 'logo.png')
        assert library.disable()
        assert not library.enabled
        assert library.enable()
        assert library.enabled
        assert library.image is not None
    finally:
        _pygame.quit()


def _picture(path, size=(200, 100), color=(200, 40, 40)):
    image = pygame.Surface(size, pygame.SRCALPHA)
    image.fill(color)
    pygame.image.save(image, path)
    return load_logo_image(path)


@pytest.fixture
def display():
    pygame.init()
    pygame.display.set_mode((640, 480))
    yield
    pygame.quit()


def test_background_can_be_replaced_again_and_again(tmp_path, display):
    from visual_assets import BackgroundLibrary
    library = BackgroundLibrary(tmp_path / 'bg')
    for index in range(3):
        assert library.apply(_picture(tmp_path / f'p{index}.png', color=(40 * index, 90, 200)), f'p{index}.png'), library.error
    assert len(list((tmp_path / 'bg').glob('bg-*.png'))) == 1          # stale copies are removed
    assert BackgroundLibrary(tmp_path / 'bg').name == 'p2.png'          # and the last one is what comes back


def test_background_loads_the_old_fixed_file_name(tmp_path, display):
    from visual_assets import BackgroundLibrary
    (tmp_path / 'bg').mkdir()
    pygame.image.save(pygame.Surface((50, 50)), tmp_path / 'bg' / 'bg-source.png')
    (tmp_path / 'bg' / 'bg.json').write_text('{"name": "alt", "enabled": true}', encoding='utf-8')
    assert BackgroundLibrary(tmp_path / 'bg').source is not None


def test_background_tune_crop_render_and_persistence(tmp_path, display):
    from visual_assets import BackgroundLibrary
    library = BackgroundLibrary(tmp_path / 'bg')
    assert library.apply(_picture(tmp_path / 'wide.png', (400, 100), (200, 40, 40)), 'wide.png')
    plain = library.render((160, 90), overlay=False)
    assert plain.get_size() == (160, 90) and plain.get_at((80, 45))[:3] == (200, 40, 40)
    assert library.set_tune(saturation=-100)
    grey = library.render((160, 90), overlay=False).get_at((80, 45))
    assert grey[0] == grey[1] == grey[2]
    assert library.set_crop(zoom=2.0, cx=0.2, cy=0.5)
    again = BackgroundLibrary(tmp_path / 'bg')
    assert again.tune['saturation'] == -100 and again.crop == {'zoom': 2.0, 'cx': 0.2, 'cy': 0.5}
    library.set_tune(brightness=9999)
    assert library.tune['brightness'] == 100                          # clamped
    assert library.reset_tune() and library.tune['saturation'] == 0 and library.crop['zoom'] == 1.0


def test_background_tune_keeps_transparency(tmp_path, display):
    from visual_assets import tune_surface
    image = pygame.Surface((4, 4), pygame.SRCALPHA)
    image.fill((200, 40, 40, 0))
    image.set_at((1, 1), (200, 40, 40, 255))
    tuned = tune_surface(image, {'brightness': 0, 'contrast': 0, 'saturation': -100, 'hue': 0})
    assert tuned.get_at((0, 0))[3] == 0 and tuned.get_at((1, 1))[3] == 255


def test_background_remove_image_keeps_colours(tmp_path, display):
    from visual_assets import BackgroundLibrary
    library = BackgroundLibrary(tmp_path / 'bg')
    library.apply(_picture(tmp_path / 'p.png'), 'p.png')
    library.set_bg_color((1, 2, 3))
    assert library.remove_image()
    assert library.source is None and not list((tmp_path / 'bg').glob('bg-*.png'))
    assert BackgroundLibrary(tmp_path / 'bg').bg_color == (1, 2, 3)


def test_design_settings_language_and_menu_state_persist(tmp_path):
    from visual_assets import DesignSettings
    settings = DesignSettings(tmp_path)
    assert settings.language == 'de' and settings.menu_open
    settings.language, settings.menu_open = 'tr', False
    assert settings.save()
    again = DesignSettings(tmp_path)
    assert again.language == 'tr' and not again.menu_open
    (tmp_path / 'design.json').write_text('{"language": "../evil"}', encoding='utf-8')
    assert DesignSettings(tmp_path).language == 'de'                    # no path tricks via the language code

