# Awesome-Audio-Visualizer -- one local logo with an editable circular crop.
# Copyright (c) 2024-2026 Volkan Sah -- AGPL-3.0-or-later, see LICENSE.
from collections import OrderedDict
from pathlib import Path
import json
import math
import os
import tempfile

import pygame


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
