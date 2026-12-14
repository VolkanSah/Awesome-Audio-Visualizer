# Awesome-Audio-Visualizer -- one local logo with an editable circular crop.
# Copyright (c) 2024-2026 Volkan Sah -- AGPL-3.0-or-later, see LICENSE.
from collections import OrderedDict
from pathlib import Path
import json
import math
import os
import tempfile
import time

import pygame

from image_tune import adjust


def normalize_crop(source, crop=None):
    crop = crop or {}
    values = [float(crop.get(key, default)) for key, default in [('zoom', 1), ('cx', .5), ('cy', .5)]]
    if not all(math.isfinite(value) for value in values):
        raise ValueError('Ungültiger Bildausschnitt.')
    zoom = max(1., min(8., values[0]))
    width, height = source.get_size()
    side = min(width, height) / zoom
    cx = max(side / (2 * width), min(1 - side / (2 * width), values[1]))
    cy = max(side / (2 * height), min(1 - side / (2 * height), values[2]))
    return {'zoom': zoom, 'cx': cx, 'cy': cy}


def crop_square(source, crop, size):
    crop = normalize_crop(source, crop)
    width, height = source.get_size()
    side = max(1, min(width, height, round(min(width, height) / crop['zoom'])))
    left = max(0, min(width - side, round(crop['cx'] * width - side / 2)))
    top = max(0, min(height - side, round(crop['cy'] * height - side / 2)))
    return pygame.transform.smoothscale(source.subsurface((left, top, side, side)), (size, size))


def circular_image(square):
    result = pygame.Surface(square.get_size(), pygame.SRCALPHA)
    result.blit(square, (0, 0))
    mask = pygame.Surface(square.get_size(), pygame.SRCALPHA)
    pygame.draw.ellipse(mask, (255, 255, 255, 255), mask.get_rect())
    result.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return result


def load_logo_image(path):
    source = pygame.image.load(str(path))
    if max(source.get_size()) > 2048:
        factor = 2048 / max(source.get_size())
        source = pygame.transform.smoothscale(source, (max(1, round(source.get_width() * factor)),
                                                       max(1, round(source.get_height() * factor))))
    return source.convert_alpha() if pygame.display.get_surface() is not None else source.copy()


class LogoLibrary:
    """One selected image, not an album. Class name kept for existing draw helpers."""
    def __init__(self, directory=None):
        self.directory = Path(directory) if directory is not None else Path(__file__).resolve().parent / 'assets' / 'logos'
        self.source = self.image = None
        self.crop = {'zoom': 1., 'cx': .5, 'cy': .5}
        self.enabled = True
        self.name = ''
        self.error = ''
        self._cache = OrderedDict()
        self._load_saved()

    def _load_saved(self):
        path = self.directory / 'logo-source.png'
        if not path.exists():
            return
        try:
            source = load_logo_image(path)
            config_path = self.directory / 'logo.json'
            config = json.loads(config_path.read_text(encoding='utf-8')) if config_path.exists() else {}
            if not isinstance(config, dict):
                raise ValueError('Ungültige Logo-Einstellungen.')
            crop = normalize_crop(source, config.get('crop'))
            self.source, self.crop = source, crop
            self.image = crop_square(source, crop, 1024)
            self.enabled = bool(config.get('enabled', True))
            self.name = str(config.get('name') or 'Logo')
        except (pygame.error, OSError, ValueError, TypeError, AttributeError) as exc:
            self.error = str(exc)

    def apply(self, source, crop, name='Logo', enabled=True):
        """Save an owned copy + crop, then publish it to the draws; errors keep the old logo."""
        try:
            if source is None:
                raise ValueError('Bitte zuerst ein Bild auswählen.')
            crop = normalize_crop(source, crop)
            image = crop_square(source, crop, 1024)
            config = {'crop': crop, 'name': str(name), 'enabled': bool(enabled)}
            self.directory.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix='.logo-', dir=self.directory) as temporary:
                temporary = Path(temporary)
                pygame.image.save(source, str(temporary / 'source.png'))
                (temporary / 'settings.json').write_text(json.dumps(config, indent=2), encoding='utf-8')
                os.replace(temporary / 'source.png', self.directory / 'logo-source.png')
                os.replace(temporary / 'settings.json', self.directory / 'logo.json')
            self.source, self.image, self.crop = source, image, crop
            self.name, self.enabled, self.error = str(name), bool(enabled), ''
            self._cache.clear()
            return True
        except (pygame.error, OSError, ValueError, TypeError) as exc:
            self.error = str(exc)
            return False

    def disable(self):
        if self.source is not None:
            return self.apply(self.source, self.crop, self.name, enabled=False)
        self.enabled = False
        return True

    def enable(self):
        if self.source is not None:
            return self.apply(self.source, self.crop, self.name, enabled=True)
        self.enabled = True
        return True

    def draw(self, screen, center, radius, alpha=255):
        if not self.enabled or self.image is None or radius < 2:
            return False
        diameter = max(8, min(1024, int(radius * 2 / 8) * 8))
        if diameter not in self._cache:
            square = pygame.transform.smoothscale(self.image, (diameter, diameter))
            self._cache[diameter] = circular_image(square)
            if len(self._cache) > 12:
                self._cache.popitem(last=False)
        sprite = self._cache[diameter]
        self._cache.move_to_end(diameter)
        sprite.set_alpha(max(0, min(255, int(alpha))))
        screen.blit(sprite, sprite.get_rect(center=(round(center[0]), round(center[1]))))
        return True


def clamp_color(value, fallback):
    """Accept a 3-sequence of ints and clamp to valid rgb; else the fallback."""
    try:
        r, g, b = (max(0, min(255, int(v))) for v in value)
        return (r, g, b)
    except (TypeError, ValueError):
        return tuple(fallback)


def clamp_percent(value, fallback):
    try:
        return max(0, min(100, int(value)))
    except (TypeError, ValueError):
        return int(fallback)


class DesignSettings:
    """User design choices beyond the single features: one custom visual
    color and the title overlay visibility. Persisted in assets/design.json."""

    def __init__(self, directory=None):
        base = Path(directory) if directory is not None else Path(__file__).resolve().parent / 'assets'
        self.path = base / 'design.json'
        self.custom_color = None
        self.show_titles = True
        self.language = 'de'           # UI language code, 'de' is the built-in base
        self.menu_open = True          # shortcut menu expanded
        self._load()

    def _load(self):
        try:
            config = json.loads(self.path.read_text(encoding='utf-8')) if self.path.exists() else {}
            if not isinstance(config, dict):
                raise ValueError('Ungueltige Design-Einstellungen.')
            color = config.get('custom_color')
            self.custom_color = None if color is None else clamp_color(color, (255, 255, 255))
            self.show_titles = bool(config.get('show_titles', True))
            language = str(config.get('language') or 'de').strip().lower()
            self.language = language if language.isalnum() and len(language) <= 8 else 'de'
            self.menu_open = bool(config.get('menu_open', True))
        except (OSError, ValueError, TypeError, AttributeError):
            self.custom_color, self.show_titles = None, True
            self.language, self.menu_open = 'de', True

    def save(self):
        try:
            config = {'custom_color': list(self.custom_color) if self.custom_color else None,
                      'show_titles': bool(self.show_titles),
                      'language': self.language, 'menu_open': bool(self.menu_open)}
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = None
            try:
                with tempfile.NamedTemporaryFile('w', dir=self.path.parent, encoding='utf-8',
                                                 prefix='.design-', suffix='.json', delete=False) as output:
                    temporary = output.name
                    json.dump(config, output, indent=2)
                os.replace(temporary, self.path)
            finally:
                if temporary and os.path.exists(temporary):
                    os.unlink(temporary)
            return True
        except (OSError, ValueError, TypeError):
            return False


DEFAULT_CROP = {'zoom': 1.0, 'cx': 0.5, 'cy': 0.5}
DEFAULT_TUNE = {'brightness': 0, 'contrast': 0, 'saturation': 0, 'hue': 0}
TUNE_RANGES = {'brightness': (-100, 100), 'contrast': (-100, 100),
               'saturation': (-100, 100), 'hue': (-180, 180)}


def clean_crop(value):
    """zoom 1..5, centre 0..1; anything unusable falls back to the default."""
    try:
        zoom = max(1.0, min(5.0, float(value['zoom'])))
        cx, cy = (max(0.0, min(1.0, float(value[key]))) for key in ('cx', 'cy'))
        return {'zoom': zoom, 'cx': cx, 'cy': cy}
    except (TypeError, ValueError, KeyError):
        return dict(DEFAULT_CROP)


def clean_tune(value):
    result = {}
    for key, (low, high) in TUNE_RANGES.items():
        try:
            result[key] = max(low, min(high, int(round(float(value[key])))))
        except (TypeError, ValueError, KeyError):
            result[key] = DEFAULT_TUNE[key]
    return result


def tune_surface(surface, tune):
    """Brightness/contrast/saturation/hue on a copy; per-pixel alpha is kept."""
    if not any(tune.values()):
        return surface
    rgb = pygame.surfarray.array3d(surface)
    alpha = pygame.surfarray.array_alpha(surface) if surface.get_flags() & pygame.SRCALPHA else None
    tuned = pygame.surfarray.make_surface(adjust(rgb, **tune))
    if alpha is None:
        return tuned
    result = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    result.blit(tuned, (0, 0))
    pixels = pygame.surfarray.pixels_alpha(result)
    pixels[:, :] = alpha
    del pixels
    return result


class BackgroundLibrary:
    """One optional background image, cover-fitted, adjustable (crop + tuning)
    and dimmed so the visuals stay readable. Owned copy + json, like the logo."""

    def __init__(self, directory=None):
        self.directory = Path(directory) if directory is not None else Path(__file__).resolve().parent / 'assets' / 'backgrounds'
        self.source = None
        self.file = ''
        self.name = ''
        self.enabled = True
        self.error = ''
        self.overlay_color = (8, 10, 18)
        self.overlay_percent = 55
        self.bg_color = (10, 10, 20)
        self.crop = dict(DEFAULT_CROP)
        self.tune = dict(DEFAULT_TUNE)
        self._cache = OrderedDict()
        self._load_saved()

    def _load_saved(self):
        self._read_config()
        for name in dict.fromkeys((self.file, 'bg-source.png')):
            path = self.directory / name if name else None
            if path is None or not path.exists():
                continue
            try:
                self.source = load_logo_image(path)
                self.file = name
                return
            except (pygame.error, OSError, ValueError) as exc:
                self.error = str(exc)

    def _read_config(self):
        try:
            config_path = self.directory / 'bg.json'
            config = json.loads(config_path.read_text(encoding='utf-8')) if config_path.exists() else {}
            if not isinstance(config, dict):
                raise ValueError('Ungueltige Hintergrund-Einstellungen.')
            self.name = str(config.get('name') or 'Hintergrund')
            self.file = str(config.get('file') or '')
            self.enabled = bool(config.get('enabled', True))
            self.overlay_color = clamp_color(config.get('overlay_color'), (8, 10, 18))
            self.overlay_percent = clamp_percent(config.get('overlay_percent'), 55)
            self.bg_color = clamp_color(config.get('bg_color'), (10, 10, 20))
            self.crop = clean_crop(config.get('crop'))
            self.tune = clean_tune(config.get('tune'))
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            self.error = str(exc)

    def _write_config(self):
        config = {'name': self.name, 'file': self.file, 'enabled': bool(self.enabled),
                  'overlay_color': list(self.overlay_color),
                  'overlay_percent': int(self.overlay_percent),
                  'bg_color': list(self.bg_color),
                  'crop': self.crop, 'tune': self.tune}
        self.directory.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile('w', dir=self.directory, encoding='utf-8',
                                             prefix='.bg-', suffix='.json', delete=False) as output:
                temporary = output.name
                json.dump(config, output, indent=2)
            os.replace(temporary, self.directory / 'bg.json')
        finally:
            if temporary and os.path.exists(temporary):
                os.unlink(temporary)

    def _save(self):
        try:
            self._write_config()
            return True
        except (OSError, ValueError, TypeError) as exc:
            self.error = str(exc)
            return False

    def _remove_images(self, keep=None):
        for stale in self.directory.glob('bg-*.png'):
            if stale.name != keep:
                try:
                    stale.unlink()
                except OSError:
                    pass          # still held by Windows: harmless, the next apply removes it

    def apply(self, source, name='Hintergrund', enabled=True):
        """Stores the image under a NEW file name: replacing an existing file fails on
        Windows while something still holds it, a fresh name never does."""
        new_file = f'bg-{time.time_ns()}.png'
        try:
            if source is None:
                raise ValueError('Bitte zuerst ein Bild auswaehlen.')
            self.directory.mkdir(parents=True, exist_ok=True)
            try:
                pygame.image.save(source, str(self.directory / new_file))
            except (pygame.error, OSError):
                (self.directory / new_file).unlink(missing_ok=True)
                raise
            self.source, self.file = source, new_file
            self.name, self.enabled, self.error = str(name), bool(enabled), ''
            self.crop = dict(DEFAULT_CROP)
            self._cache.clear()
            self._write_config()
            self._remove_images(keep=new_file)
            return True
        except (pygame.error, OSError, ValueError, TypeError) as exc:
            self.error = str(exc)
            return False

    def set_enabled(self, enabled):
        self.enabled = bool(enabled)
        return self._save()

    def set_overlay(self, color=None, percent=None, persist=True):
        if color is not None:
            self.overlay_color = clamp_color(color, self.overlay_color)
        if percent is not None:
            self.overlay_percent = clamp_percent(percent, self.overlay_percent)
        self._cache.clear()
        return self._save() if persist else True

    def set_bg_color(self, color):
        self.bg_color = clamp_color(color, self.bg_color)
        return self._save()

    def set_crop(self, zoom=None, cx=None, cy=None):
        merged = dict(self.crop)
        for key, value in (('zoom', zoom), ('cx', cx), ('cy', cy)):
            if value is not None:
                merged[key] = value
        self.crop = clean_crop(merged)
        self._cache.clear()
        return self._save()

    def set_tune(self, persist=True, **values):
        """persist=False while a slider is dragged; call save() on release."""
        self.tune = clean_tune({**self.tune, **values})
        self._cache.clear()
        return self._save() if persist else True

    def save(self):
        return self._save()

    def remove_image(self):
        """Drops the image but keeps overlay/backdrop settings."""
        self.source, self.file, self.name = None, '', ''
        self.crop, self.tune = dict(DEFAULT_CROP), dict(DEFAULT_TUNE)
        self._cache.clear()
        try:
            self._remove_images()
        except OSError as exc:
            self.error = str(exc)
        return self._save()

    def reset_tune(self):
        self.tune = dict(DEFAULT_TUNE)
        self.crop = dict(DEFAULT_CROP)
        self._cache.clear()
        return self._save()

    def reset(self):
        self.source = None
        self.file = ''
        self.name = ''
        self.enabled = True
        self.overlay_color = (8, 10, 18)
        self.overlay_percent = 55
        self.bg_color = (10, 10, 20)
        self.crop = dict(DEFAULT_CROP)
        self.tune = dict(DEFAULT_TUNE)
        self._cache.clear()
        try:
            self._remove_images()
            config = self.directory / 'bg.json'
            if config.exists():
                config.unlink()
            return True
        except (OSError, ValueError, TypeError) as exc:
            self.error = str(exc)
            return False

    def render(self, size, crop=None, tune=None, overlay=True):
        """The image for a surface of `size`: crop, tuning and (optionally) the dim overlay."""
        width, height = max(1, int(size[0])), max(1, int(size[1]))
        crop, tune = clean_crop(crop or self.crop), clean_tune(tune or self.tune)
        source_w, source_h = self.source.get_size()
        scale = max(width / source_w, height / source_h) * crop['zoom']
        view_w, view_h = min(source_w, width / scale), min(source_h, height / scale)
        left = min(max(crop['cx'] * source_w - view_w / 2, 0), source_w - view_w)
        top = min(max(crop['cy'] * source_h - view_h / 2, 0), source_h - view_h)
        area = pygame.Rect(round(left), round(top), max(1, round(view_w)), max(1, round(view_h)))
        area.clamp_ip(self.source.get_rect())
        frame = pygame.transform.smoothscale(self.source.subsurface(area), (width, height))
        canvas = pygame.Surface((width, height), pygame.SRCALPHA)
        canvas.blit(tune_surface(frame, tune), (0, 0))
        if overlay:
            shade = pygame.Surface((width, height), pygame.SRCALPHA)
            shade.fill((*self.overlay_color, round(255 * (100 - self.overlay_percent) / 100)))
            canvas.blit(shade, (0, 0))
        return canvas

    def draw(self, screen):
        if not self.enabled or self.source is None:
            return False
        key = screen.get_size()
        if key not in self._cache:
            self._cache[key] = self.render(key)
            while len(self._cache) > 2:          # screen + dialog preview
                self._cache.popitem(last=False)
        self._cache.move_to_end(key)
        screen.blit(self._cache[key], (0, 0))
        return True
