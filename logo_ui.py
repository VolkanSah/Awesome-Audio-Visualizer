# Awesome-Audio-Visualizer -- small Pygame editor for ONE logo.
# Copyright (c) 2024-2026 Volkan Sah -- AGPL-3.0-or-later, see LICENSE.
from pathlib import Path
import pygame
from visual_assets import load_logo_image, normalize_crop, crop_square, circular_image


class LogoEditor:
    def __init__(self, library):
        self.library = library
        self.opened = False
        self.source = None
        self.crop = {'zoom': 1., 'cx': .5, 'cy': .5}
        self.name = ''
        self.error = ''
        self.dragging = False
        self._last_pos = None
        self._preview_key = self._preview = None
        self._fonts = {}

    def open(self):
        self.source = self.library.source
        self.crop = dict(self.library.crop)
        self.name = self.library.name
        self.error = self.library.error
        self.dragging = False
        self._preview_key = None
        self.opened = True

    def layout(self, size):
        w, h = size
        panel = pygame.Rect(0, 0, min(660, w - 24), min(700, h - 24))
        panel.center = (w // 2, h // 2)
        side = max(64, min(420, panel.width - 64, panel.height - 250))
        preview = pygame.Rect(0, panel.top + 114, side, side)
        preview.centerx = panel.centerx
        buttons = {'choose': pygame.Rect(panel.left + 24, panel.top + 60, panel.width - 48, 36)}
        row_y = preview.bottom + 42
        for i, key in enumerate(('minus', 'reset', 'plus')):
            buttons[key] = pygame.Rect(panel.centerx - 137 + i * 94, row_y, 86, 30)
        button_w = (panel.width - 64) // 3
        for i, key in enumerate(('off', 'cancel', 'apply')):
            buttons[key] = pygame.Rect(panel.left + 24 + i * (button_w + 8), panel.bottom - 52, button_w, 34)
        return panel, preview, buttons

    def choose(self, path):
        if not path:
            return False
        try:
            source = load_logo_image(path)
            self.source = source
            self.crop = normalize_crop(source)
            self.name = Path(path).name
            self.error = ''
            return True
        except (pygame.error, OSError, ValueError) as exc:
            self.error = f'Bild nicht lesbar: {exc}'
            return False

    def zoom(self, factor):
        if self.source is not None:
            crop = dict(self.crop, zoom=self.crop['zoom'] * factor)
            self.crop = normalize_crop(self.source, crop)

    def _apply(self):
        if self.library.apply(self.source, self.crop, self.name):
            self.opened = False
            return 'applied'
        self.error = self.library.error
        return None

    def handle_event(self, event, size, choose_file):
        if not self.opened:
            return None
        panel, preview, buttons = self.layout(size)
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_ESCAPE, pygame.K_g):
                self.opened = False
                return 'cancelled'
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                return self._apply()
        elif event.type == pygame.MOUSEWHEEL:
            pos = getattr(event, 'pos', None) or pygame.mouse.get_pos()
            if preview.collidepoint(pos):
                self.zoom(1.12 ** max(-10, min(10, event.y)))
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                if buttons['choose'].collidepoint(event.pos):
                    try:
                        self.choose(choose_file())
                    except Exception as exc:
                        self.error = f'Dateiauswahl nicht verfügbar: {exc}'
                elif buttons['apply'].collidepoint(event.pos):
                    return self._apply()
                elif buttons['cancel'].collidepoint(event.pos):
                    self.opened = False
                    return 'cancelled'
                elif buttons['off'].collidepoint(event.pos):
                    if self.library.disable():
                        self.opened = False
                        return 'disabled'
                    self.error = self.library.error
                elif buttons['reset'].collidepoint(event.pos) and self.source is not None:
                    self.crop = normalize_crop(self.source)
                elif buttons['minus'].collidepoint(event.pos):
                    self.zoom(1 / 1.18)
                elif buttons['plus'].collidepoint(event.pos):
                    self.zoom(1.18)
                elif self.source is not None and preview.collidepoint(event.pos):
                    if pygame.Vector2(event.pos).distance_to(preview.center) <= preview.width / 2:
                        self.dragging, self._last_pos = True, event.pos
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.dragging = False
        elif event.type == pygame.WINDOWFOCUSLOST:
            self.dragging = False
        elif event.type == pygame.MOUSEMOTION and self.dragging:
            dx = event.pos[0] - self._last_pos[0]
            dy = event.pos[1] - self._last_pos[1]
            self._last_pos = event.pos
            iw, ih = self.source.get_size()
            side = min(iw, ih) / self.crop['zoom']
            crop = dict(self.crop, cx=self.crop['cx'] - dx * side / preview.width / iw,
                        cy=self.crop['cy'] - dy * side / preview.height / ih)
            self.crop = normalize_crop(self.source, crop)
        return None

    def _text(self, screen, text, pos, size=21, color=(222, 226, 240)):
        if size not in self._fonts:
            self._fonts[size] = pygame.font.SysFont('segoeui,dejavusans,arial', size)
        screen.blit(self._fonts[size].render(text, True, color), pos)

    def draw(self, screen):
        if not self.opened:
            return
        panel, preview, buttons = self.layout(screen.get_size())
        shade = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 175))
        screen.blit(shade, (0, 0))
        pygame.draw.rect(screen, (19, 21, 35), panel, border_radius=14)
        pygame.draw.rect(screen, (65, 85, 109), panel, 1, border_radius=14)
        self._text(screen, 'Ein Logo. Dein Bildausschnitt.', (panel.left + 24, panel.top + 18), 24)
        key = (id(self.source), tuple(self.crop.values()), preview.width)
        if key != self._preview_key:
            canvas = pygame.Surface(preview.size, pygame.SRCALPHA)
            for x in range(0, preview.width, 16):
                for y in range(0, preview.height, 16):
                    color = (36, 40, 53) if (x // 16 + y // 16) % 2 else (49, 53, 67)
                    pygame.draw.rect(canvas, color, (x, y, 16, 16))
            if self.source is not None:
                canvas.blit(crop_square(self.source, self.crop, preview.width), (0, 0))
            self._preview = circular_image(canvas)
            self._preview_key = key
        screen.blit(self._preview, preview)
        pygame.draw.ellipse(screen, (104, 226, 216), preview, 2)
        if self.source is None:
            self._text(screen, 'Bitte ein Bild auswählen', (preview.left + 12, preview.centery - 12), 20)
        labels = {'choose': 'Bild auswählen ...', 'minus': '−', 'reset': 'Reset', 'plus': '+',
                  'off': 'Logo aus', 'cancel': 'Abbrechen', 'apply': 'Übernehmen'}
        for name, rect in buttons.items():
            color = (32, 107, 106) if name == 'apply' else (38, 44, 63)
            pygame.draw.rect(screen, color, rect, border_radius=6)
            if 18 not in self._fonts:
                self._fonts[18] = pygame.font.SysFont('segoeui,dejavusans,arial', 18)
            text = self._fonts[18].render(labels[name], True, (240, 243, 252))
            screen.blit(text, text.get_rect(center=rect.center))
        self._text(screen, 'Ziehen: verschieben   ·   Mausrad oder +/−: zoomen',
                   (panel.left + 24, preview.bottom + 11), 17)
        status = self.error if self.error else (self.name or 'PNG, JPG/JPEG, WEBP oder BMP')
        self._text(screen, status[:75], (panel.left + 24, panel.bottom - 82), 16,
                   (255, 155, 135) if self.error else (161, 170, 193))
