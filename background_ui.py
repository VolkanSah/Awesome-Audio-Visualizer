"""Design menus in the style of the logo editor: the background dialog
(image, dim overlay color and intensity, backdrop color, reset) and the
visual color picker. Pure Pygame, same look as the other in-app menus."""
import os

import pygame

from visual_assets import load_logo_image

OVERLAY_SWATCHES = [(232, 232, 240), (255, 107, 107), (255, 179, 71), (250, 224, 95),
                    (112, 224, 140), (96, 200, 255), (140, 120, 255), (235, 110, 200)]
BACKDROP_SWATCHES = [(10, 10, 20), (16, 24, 38), (24, 16, 40), (10, 28, 28),
                     (30, 12, 12), (44, 44, 52), (0, 0, 0), (235, 235, 235)]
PICKER_SWATCHES = [(255, 99, 71), (255, 140, 66), (250, 200, 80), (250, 235, 110),
                   (140, 230, 120), (80, 220, 170), (90, 200, 255), (110, 140, 255),
                   (160, 110, 255), (220, 110, 235), (255, 110, 170), (255, 255, 255),
                   (200, 200, 210), (130, 140, 160), (70, 80, 100), (30, 34, 46)]


def _mix(color, toward, amount):
    return tuple(round(c + (t - c) * amount) for c, t in zip(color, toward))


class _Dialog:
    """Shared frame: dark panel, ESC closes, mouse driven."""

    def __init__(self, surface, get_font, title):
        self.screen = surface
        self.get_font = get_font
        self.title = title
        self.running = True

    def panel_rect(self):
        width, height = self.screen.get_size()
        w = min(860, width - 60)
        h = min(560, height - 60)
        return pygame.Rect((width - w) // 2, (height - h) // 2, w, h)

    def run(self):
        clock = pygame.time.Clock()
        while self.running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_RETURN):
                    self.running = False
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self.click(event.pos)
            self.draw()
            pygame.display.flip()
            clock.tick(30)

    def click(self, pos):
        pass

    def draw(self):
        pass


class BackgroundMenu(_Dialog):
    """Own menu for the background: image, dim overlay color and intensity
    in percent, backdrop color when no image is set, and a full reset."""

    def __init__(self, surface, backgrounds, ask_file, get_font, is_recording=None):
        super().__init__(surface, get_font, 'Hintergrund')
        self.backgrounds = backgrounds
        self.ask_file = ask_file
        self.is_recording = is_recording or (lambda: False)

    def _buttons(self, panel):
        x = panel.x + panel.w - 300
        y = panel.y + 78
        buttons = []
        for label, action in [('Bild waehlen ...', 'pick'), ('Bild entfernen', 'remove'),
                              ('Hintergrund: ' + ('aus' if self.backgrounds.enabled else 'an'), 'toggle')]:
            buttons.append((pygame.Rect(x, y, 270, 38), action, label))
            y += 48
        y += 14
        buttons.append((pygame.Rect(x, y, 270, 38), 'reset', 'Alles zuruecksetzen'))
        buttons.append((pygame.Rect(x, y + 48, 270, 38), 'done', 'Fertig (ESC)'))
        return buttons

    def _swatch_rows(self, panel):
        rows = []
        x = panel.x + 30
        size, gap = 34, 10
        rows.append(('overlay', pygame.Rect(x, panel.y + 292, size, size), OVERLAY_SWATCHES, x, size, gap))
        rows.append(('backdrop', pygame.Rect(x, panel.y + 412, size, size), BACKDROP_SWATCHES, x, size, gap))
        return rows

    def click(self, pos):
        panel = self.panel_rect()
        for rect, action, _ in self._buttons(panel):
            if rect.collidepoint(pos):
                self.activate(action)
                return
        for kind, first, colors, x, size, gap in self._swatch_rows(panel):
            for index, color in enumerate(colors):
                rect = pygame.Rect(x + index * (size + gap), first.y, size, size)
                if rect.collidepoint(pos):
                    if kind == 'overlay':
                        self.backgrounds.set_overlay(color=color)
                    else:
                        self.backgrounds.set_bg_color(color)
                    return
        minus = pygame.Rect(panel.x + 30, panel.y + 338, 38, 34)
        plus = pygame.Rect(panel.x + 268, panel.y + 338, 38, 34)
        if minus.collidepoint(pos):
            self.backgrounds.set_overlay(percent=self.backgrounds.overlay_percent - 5)
        elif plus.collidepoint(pos):
            self.backgrounds.set_overlay(percent=self.backgrounds.overlay_percent + 5)

    def activate(self, action):
        if action == 'done':
            self.running = False
        elif action == 'reset':
            self.backgrounds.reset()
        elif action == 'toggle':
            self.backgrounds.set_enabled(not self.backgrounds.enabled)
        elif action in ('pick', 'remove') and self.is_recording():
            return   # image changes stay locked while recording
        elif action == 'remove':
            self.backgrounds.reset()
        elif action == 'pick':
            path = self.ask_file()
            if not path:
                return
            try:
                source = load_logo_image(path)
            except (OSError, ValueError, pygame.error):
                return
            self.backgrounds.apply(source, name=os.path.basename(path))

    def draw(self):
        panel = self.panel_rect()
        self.screen.fill((6, 8, 14))
        pygame.draw.rect(self.screen, (14, 20, 32), panel, border_radius=14)
        pygame.draw.rect(self.screen, (40, 54, 76), panel, 1, border_radius=14)
        title = self.get_font(28).render(self.title, True, (120, 235, 225))
        self.screen.blit(title, (panel.x + 30, panel.y + 22))

        preview = pygame.Surface((panel.w // 2 - 45, 150))
        preview.fill(self.backgrounds.bg_color)
        self.backgrounds.draw(preview)
        hint = self.get_font(20).render('Vorschau', True, (200, 210, 225))
        preview.blit(hint, hint.get_rect(center=(preview.get_width() // 2, preview.get_height() // 2)))
        preview_rect = preview.get_rect(topleft=(panel.x + 30, panel.y + 78))
        self.screen.blit(preview, preview_rect)
        pygame.draw.rect(self.screen, (40, 54, 76), preview_rect, 1)

        name = self.backgrounds.name or 'Kein Bild'
        self.screen.blit(self.get_font(18).render(name, True, (150, 165, 190)), (panel.x + 30, panel.y + 236))

        for rect, action, label in self._buttons(panel):
            hover = rect.collidepoint(pygame.mouse.get_pos())
            pygame.draw.rect(self.screen, (52, 70, 96) if hover else (32, 44, 62), rect, border_radius=6)
            text = self.get_font(19).render(label, True, (230, 238, 248))
            self.screen.blit(text, text.get_rect(center=rect.center))

        label = self.get_font(17).render('Overlay-Farbe (Abdeckung)', True, (170, 185, 205))
        self.screen.blit(label, (panel.x + 30, panel.y + 266))
        for kind, first, colors, x, size, gap in self._swatch_rows(panel):
            if kind == 'overlay':
                current = tuple(self.backgrounds.overlay_color)
            else:
                current = tuple(self.backgrounds.bg_color)
                caption = self.get_font(17).render('Hintergrundfarbe (ohne Bild)', True, (170, 185, 205))
                self.screen.blit(caption, (panel.x + 30, first.y - 28))
            for index, color in enumerate(colors):
                rect = pygame.Rect(x + index * (size + gap), first.y, size, size)
                pygame.draw.rect(self.screen, color, rect, border_radius=5)
                if color == current:
                    pygame.draw.rect(self.screen, (120, 235, 225), rect.inflate(6, 6), 2, border_radius=7)

        minus = pygame.Rect(panel.x + 30, panel.y + 338, 38, 34)
        plus = pygame.Rect(panel.x + 268, panel.y + 338, 38, 34)
        for rect, text in ((minus, '-'), (plus, '+')):
            pygame.draw.rect(self.screen, (32, 44, 62), rect, border_radius=6)
            glyph = self.get_font(24).render(text, True, (230, 238, 248))
            self.screen.blit(glyph, glyph.get_rect(center=rect.center))
        value = self.get_font(20).render(f'Bild-Intensitaet  {self.backgrounds.overlay_percent} %', True, (230, 238, 248))
        self.screen.blit(value, value.get_rect(center=(panel.x + 188, minus.centery)))
        if self.is_recording():
            hint = self.get_font(16).render('Bild wechseln waehrend des Exports gesperrt.', True, (250, 205, 120))
            self.screen.blit(hint, hint.get_rect(midbottom=(panel.centerx, panel.bottom - 16)))


class ColorPicker(_Dialog):
    """Swatch grid for one custom visual color; 'Standard' returns to the
    built-in palettes."""

    def __init__(self, surface, design, get_font):
        super().__init__(surface, get_font, 'Eigene Farbe')
        self.design = design

    def _grid(self, panel):
        cols, size, gap = 8, 52, 12
        start = (panel.x + (panel.w - (cols * size + (cols - 1) * gap)) // 2, panel.y + 92)
        cells = []
        for index, color in enumerate(PICKER_SWATCHES):
            x = start[0] + (index % cols) * (size + gap)
            y = start[1] + (index // cols) * (size + gap)
            cells.append((pygame.Rect(x, y, size, size), color))
        return cells

    def _standard_rect(self, panel):
        return pygame.Rect(panel.x + panel.w // 2 - 130, panel.y + panel.h - 96, 260, 42)

    def click(self, pos):
        panel = self.panel_rect()
        for rect, color in self._grid(panel):
            if rect.collidepoint(pos):
                self.design.custom_color = color
                self.design.save()
                self.running = False
                return
        if self._standard_rect(panel).collidepoint(pos):
            self.design.custom_color = None
            self.design.save()
            self.running = False

    def draw(self):
        panel = self.panel_rect()
        self.screen.fill((6, 8, 14))
        pygame.draw.rect(self.screen, (14, 20, 32), panel, border_radius=14)
        pygame.draw.rect(self.screen, (40, 54, 76), panel, 1, border_radius=14)
        title = self.get_font(28).render(self.title, True, (120, 235, 225))
        self.screen.blit(title, title.get_rect(midtop=(panel.centerx, panel.y + 22)))
        hint = self.get_font(18).render('Eine Farbe fuer alle Visuals. ESC = abbrechen.', True, (170, 185, 205))
        self.screen.blit(hint, hint.get_rect(center=(panel.centerx, panel.y + 62)))
        hover = pygame.mouse.get_pos()
        for rect, color in self._grid(panel):
            pygame.draw.rect(self.screen, color, rect, border_radius=8)
            edge = (120, 235, 225) if self.design.custom_color == color else (40, 54, 76)
            pygame.draw.rect(self.screen, edge, rect, 2, border_radius=8)
            if rect.collidepoint(hover):
                pygame.draw.rect(self.screen, _mix(color, (255, 255, 255), 0.35), rect.inflate(6, 6), 2, border_radius=10)
        rect = self._standard_rect(panel)
        pygame.draw.rect(self.screen, (52, 70, 96) if rect.collidepoint(hover) else (32, 44, 62), rect, border_radius=6)
        label = self.get_font(20).render('Standard (5 Paletten)', True, (230, 238, 248))
        self.screen.blit(label, label.get_rect(center=rect.center))
