# -----------------------------------------------------------------------------
#  Awesome-Audio-Visualizer 1.1.0 by Volkan Sah
#  License:      AGPL-3.0-or-later (siehe LICENSE)
# -----------------------------------------------------------------------------
# Kleine UI-Bausteine: Hex-Parser, Slider und ein Farbwähler (SV-Fläche, Farbton, Hex).
# File: ui_kit.py
# -----------------------------------------------------------------------------
import colorsys

import numpy as np
import pygame

from image_tune import hsv_to_rgb as _hsv_array_to_rgb

ACCENT = (120, 235, 225)
PANEL = (14, 20, 32)
EDGE = (40, 54, 76)
TEXT = (230, 238, 248)
MUTED = (170, 185, 205)


def to_hex(color):
    return '#%02X%02X%02X' % tuple(int(c) for c in color)


def parse_hex(text):
    """'#1a2b3c', '1A2B3C' or '#abc' -> (r, g, b), otherwise None."""
    digits = str(text).strip().lstrip('#')
    if len(digits) == 3:
        digits = ''.join(c * 2 for c in digits)
    if len(digits) != 6:
        return None
    try:
        value = int(digits, 16)
    except ValueError:
        return None
    return (value >> 16 & 255, value >> 8 & 255, value & 255)


def rgb_to_hsv(color):
    return colorsys.rgb_to_hsv(*(c / 255.0 for c in color))


def hsv_to_rgb(h, s, v):
    return tuple(int(round(c * 255)) for c in colorsys.hsv_to_rgb(h, s, v))


class Slider:
    """Horizontal slider on integer values; handle_event() returns True when the value changed."""

    def __init__(self, rect, minimum, maximum, value=0):
        self.rect = pygame.Rect(rect)
        self.minimum, self.maximum = minimum, maximum
        self.value = max(minimum, min(maximum, int(value)))
        self.dragging = False

    def _value_at(self, x):
        track = max(1, self.rect.w)
        fraction = min(1.0, max(0.0, (x - self.rect.x) / track))
        return int(round(self.minimum + fraction * (self.maximum - self.minimum)))

    def _set(self, value):
        changed = value != self.value
        self.value = value
        return changed

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.rect.inflate(12, 18).collidepoint(event.pos):
            self.dragging = True
            return self._set(self._value_at(event.pos[0]))
        if event.type == pygame.MOUSEMOTION and self.dragging:
            return self._set(self._value_at(event.pos[0]))
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.dragging = False
        return False

    def draw(self, surface):
        track = pygame.Rect(self.rect.x, self.rect.centery - 3, self.rect.w, 6)
        pygame.draw.rect(surface, (32, 44, 62), track, border_radius=3)
        fraction = (self.value - self.minimum) / max(1, self.maximum - self.minimum)
        knob_x = self.rect.x + round(fraction * self.rect.w)
        if self.minimum < 0 < self.maximum:
            zero_x = self.rect.x + round(-self.minimum / (self.maximum - self.minimum) * self.rect.w)
            filled = pygame.Rect(min(zero_x, knob_x), track.y, abs(knob_x - zero_x), track.h)
        else:
            filled = pygame.Rect(self.rect.x, track.y, knob_x - self.rect.x, track.h)
        pygame.draw.rect(surface, ACCENT, filled, border_radius=3)
        pygame.draw.circle(surface, TEXT, (knob_x, self.rect.centery), 8)
        pygame.draw.circle(surface, ACCENT, (knob_x, self.rect.centery), 8, 2)


class ColorPickerWidget:
    """Saturation/value square, hue bar, hex field and preview. The colour is
    always available as `.color`; handle_event() returns 'changed' or None."""

    HEX_CHARS = set('0123456789abcdefABCDEF#')

    def __init__(self, rect, color=(255, 255, 255)):
        self.rect = pygame.Rect(rect)
        self.h, self.s, self.v = 0.0, 0.0, 1.0
        self.set_color(color)
        self.focus = False
        self.drag = None
        self._square_cache = (None, None)

    # ---- state
    @property
    def color(self):
        return hsv_to_rgb(self.h, self.s, self.v)

    def set_color(self, color):
        h, s, v = rgb_to_hsv(color)
        if s > 0 and v > 0:
            self.h = h               # grey/black carry no hue: keep the last one
        self.s, self.v = s, v
        self.text = to_hex(self.color)

    def commit_hex(self):
        parsed = parse_hex(self.text)
        if parsed is not None:
            self.set_color(parsed)
        else:
            self.text = to_hex(self.color)
        self.focus = False
        return parsed is not None

    # ---- layout
    def square_rect(self):
        size = max(40, min(self.rect.w - 60, self.rect.h - 56))
        return pygame.Rect(self.rect.x, self.rect.y, size, size)

    def hue_rect(self):
        square = self.square_rect()
        return pygame.Rect(square.right + 16, square.y, 24, square.h)

    def hex_rect(self):
        square = self.square_rect()
        return pygame.Rect(square.x, square.bottom + 14, 130, 34)

    def preview_rect(self):
        hex_rect = self.hex_rect()
        return pygame.Rect(hex_rect.right + 12, hex_rect.y, 70, hex_rect.h)

    # ---- events
    def _pick_square(self, pos):
        square = self.square_rect()
        self.s = min(1.0, max(0.0, (pos[0] - square.x) / max(1, square.w - 1)))
        self.v = 1.0 - min(1.0, max(0.0, (pos[1] - square.y) / max(1, square.h - 1)))

    def _pick_hue(self, pos):
        bar = self.hue_rect()
        self.h = min(0.9999, max(0.0, (pos[1] - bar.y) / max(1, bar.h - 1)))

    def handle_event(self, event):
        before = self.color
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.square_rect().collidepoint(event.pos):
                self.drag = 'square'
                self.focus = False
                self._pick_square(event.pos)
            elif self.hue_rect().inflate(10, 0).collidepoint(event.pos):
                self.drag = 'hue'
                self.focus = False
                self._pick_hue(event.pos)
            elif self.hex_rect().collidepoint(event.pos):
                self.focus = True
                self.text = ''
            else:
                self.focus = False
        elif event.type == pygame.MOUSEMOTION and self.drag:
            (self._pick_square if self.drag == 'square' else self._pick_hue)(event.pos)
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.drag = None
        elif event.type == pygame.KEYDOWN and self.focus:
            if event.key == pygame.K_BACKSPACE:
                self.text = self.text[:-1]
            elif event.unicode and event.unicode in self.HEX_CHARS and len(self.text) < 7:
                self.text += event.unicode
            parsed = parse_hex(self.text)
            if parsed is not None and len(self.text.lstrip('#')) == 6:
                self.set_color_keep_text(parsed)
        if self.drag:
            self.text = to_hex(self.color)
        return 'changed' if self.color != before else None

    def set_color_keep_text(self, color):
        text = self.text
        self.set_color(color)
        self.text = text

    # ---- drawing
    def _square_surface(self):
        hue_key = int(self.h * 360)
        if self._square_cache[0] != hue_key:
            steps = 96
            s, v = np.meshgrid(np.linspace(0, 1, steps), np.linspace(1, 0, steps), indexing='ij')
            hsv = np.stack((np.full_like(s, hue_key / 360.0), s, v), axis=-1)
            rgb = (np.clip(_hsv_array_to_rgb(hsv), 0, 1) * 255).astype(np.uint8)
            small = pygame.surfarray.make_surface(rgb)
            size = self.square_rect().size
            self._square_cache = (hue_key, pygame.transform.smoothscale(small, size))
        return self._square_cache[1]

    def draw(self, surface, get_font):
        square, bar = self.square_rect(), self.hue_rect()
        surface.blit(self._square_surface(), square)
        pygame.draw.rect(surface, EDGE, square, 1)
        for y in range(bar.h):
            pygame.draw.line(surface, hsv_to_rgb(y / max(1, bar.h - 1), 1.0, 1.0),
                             (bar.x, bar.y + y), (bar.right - 1, bar.y + y))
        pygame.draw.rect(surface, EDGE, bar, 1)
        knob = (square.x + round(self.s * (square.w - 1)), square.y + round((1 - self.v) * (square.h - 1)))
        pygame.draw.circle(surface, (255, 255, 255), knob, 7, 2)
        pygame.draw.circle(surface, (0, 0, 0), knob, 9, 1)
        marker_y = bar.y + round(self.h * (bar.h - 1))
        pygame.draw.rect(surface, (255, 255, 255), pygame.Rect(bar.x - 4, marker_y - 3, bar.w + 8, 6), 2)
        hex_rect = self.hex_rect()
        pygame.draw.rect(surface, (22, 30, 46), hex_rect, border_radius=6)
        pygame.draw.rect(surface, ACCENT if self.focus else EDGE, hex_rect, 2, border_radius=6)
        label = get_font(22).render(self.text + ('|' if self.focus else ''), True, TEXT)
        surface.blit(label, label.get_rect(midleft=(hex_rect.x + 10, hex_rect.centery)))
        pygame.draw.rect(surface, self.color, self.preview_rect(), border_radius=6)
        pygame.draw.rect(surface, EDGE, self.preview_rect(), 1, border_radius=6)
