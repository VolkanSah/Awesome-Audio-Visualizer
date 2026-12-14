"""Design menus in the style of the logo editor: the background dialog (image,
crop, tuning, dim overlay, backdrop colour, reset), the colour picker and the
crop editor. Pure Pygame, same look as the other in-app menus."""
import os

import pygame

from i18n import t
from ui_kit import ACCENT, EDGE, MUTED, PANEL, TEXT, ColorPickerWidget, Slider, to_hex
from visual_assets import load_logo_image

PICKER_SWATCHES = [(255, 99, 71), (255, 140, 66), (250, 200, 80), (250, 235, 110),
                   (140, 230, 120), (80, 220, 170), (90, 200, 255), (110, 140, 255),
                   (160, 110, 255), (220, 110, 235), (255, 110, 170), (255, 255, 255),
                   (200, 200, 210), (130, 140, 160), (70, 80, 100), (30, 34, 46)]
OVERLAY_SWATCHES = [(232, 232, 240), (255, 107, 107), (255, 179, 71), (250, 224, 95),
                    (112, 224, 140), (96, 200, 255), (140, 120, 255), (235, 110, 200),
                    (8, 10, 18), (0, 0, 0), (30, 34, 46), (70, 80, 100)]
BACKDROP_SWATCHES = [(10, 10, 20), (16, 24, 38), (24, 16, 40), (10, 28, 28),
                     (30, 12, 12), (44, 44, 52), (0, 0, 0), (235, 235, 235)]
DANGER = (255, 140, 120)


def _mix(color, toward, amount):
    return tuple(round(c + (t_ - c) * amount) for c, t_ in zip(color, toward))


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

    def handle_event(self, event):
        """Subclass hook: True = the event was consumed."""
        return False

    def run(self):
        clock = pygame.time.Clock()
        while self.running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False
                elif self.handle_event(event):
                    continue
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

    # ---- shared drawing
    def _frame(self, panel):
        self.screen.fill((6, 8, 14))
        pygame.draw.rect(self.screen, PANEL, panel, border_radius=14)
        pygame.draw.rect(self.screen, EDGE, panel, 1, border_radius=14)
        title = self.get_font(28).render(self.title, True, ACCENT)
        self.screen.blit(title, title.get_rect(midtop=(panel.centerx, panel.y + 22)))

    def _button(self, rect, label, hover, enabled=True, color=None):
        fill = (52, 70, 96) if hover and enabled else (32, 44, 62)
        pygame.draw.rect(self.screen, fill, rect, border_radius=6)
        text_color = (230, 238, 248) if enabled else (110, 120, 138)
        text = self.get_font(20).render(label, True, color or text_color)
        self.screen.blit(text, text.get_rect(center=rect.center))


class ColorDialog(_Dialog):
    """Colour picker with hex field and quick swatches.
    After run(): .result is the chosen colour, None if cancelled; .default_chosen = 'Standard'."""

    def __init__(self, surface, get_font, title, color, swatches=PICKER_SWATCHES,
                 allow_default=False, hint=''):
        super().__init__(surface, get_font, title)
        self.swatches = swatches
        self.allow_default = allow_default
        self.hint = hint
        self.result = None
        self.default_chosen = False
        panel = self.panel_rect()
        self.picker = ColorPickerWidget(pygame.Rect(panel.x + 40, panel.y + 96, 440, 340), color)

    def _swatch_cells(self, panel):
        size, gap, cols = 48, 10, 4
        left = panel.right - 40 - (cols * size + (cols - 1) * gap)
        return [(pygame.Rect(left + (i % cols) * (size + gap), panel.y + 96 + (i // cols) * (size + gap), size, size), c)
                for i, c in enumerate(self.swatches)]

    def _buttons(self, panel):
        y = panel.bottom - 66
        items = [(pygame.Rect(panel.right - 40 - 160, y, 160, 42), 'apply', t('Übernehmen')),
                 (pygame.Rect(panel.right - 40 - 160 - 16 - 130, y, 130, 42), 'cancel', t('Abbrechen'))]
        if self.allow_default:
            items.append((pygame.Rect(panel.x + 40, y, 240, 42), 'default', t('Standard (5 Paletten)')))
        return items

    def _apply(self):
        self.result = self.picker.color
        self.running = False

    def handle_event(self, event):
        panel = self.panel_rect()
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.running = False
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                if self.picker.focus:
                    self.picker.commit_hex()
                else:
                    self._apply()
            elif self.picker.focus:
                self.picker.handle_event(event)
            else:
                return False
            return True
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for rect, color in self._swatch_cells(panel):
                if rect.collidepoint(event.pos):
                    self.picker.set_color(color)
                    return True
            for rect, action, _ in self._buttons(panel):
                if rect.collidepoint(event.pos):
                    if action == 'apply':
                        self._apply()
                    elif action == 'default':
                        self.default_chosen = True
                        self.running = False
                    else:
                        self.running = False
                    return True
        if event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEMOTION, pygame.MOUSEBUTTONUP):
            self.picker.handle_event(event)
            return True
        return False

    def draw(self):
        panel = self.panel_rect()
        self._frame(panel)
        if self.hint:
            hint = self.get_font(18).render(self.hint, True, MUTED)
            self.screen.blit(hint, hint.get_rect(center=(panel.centerx, panel.y + 66)))
        self.picker.draw(self.screen, self.get_font)
        hover = pygame.mouse.get_pos()
        for rect, color in self._swatch_cells(panel):
            pygame.draw.rect(self.screen, color, rect, border_radius=8)
            pygame.draw.rect(self.screen, ACCENT if color == self.picker.color else EDGE, rect, 2, border_radius=8)
            if rect.collidepoint(hover):
                pygame.draw.rect(self.screen, _mix(color, (255, 255, 255), 0.35), rect.inflate(6, 6), 2, border_radius=10)
        for rect, _, label in self._buttons(panel):
            self._button(rect, label, rect.collidepoint(hover))


class ColorPicker:
    """Colour for all visuals (design.custom_color); 'Standard' returns to the built-in palettes."""

    def __init__(self, surface, design, get_font):
        self.surface = surface
        self.design = design
        self.get_font = get_font

    def run(self):
        dialog = ColorDialog(self.surface, self.get_font, t('Eigene Farbe'),
                             self.design.custom_color or (90, 200, 255), allow_default=True,
                             hint=t('Eine Farbe für alle Visuals. Hex: #RRGGBB eintippen. ESC = abbrechen.'))
        dialog.run()
        if dialog.default_chosen:
            self.design.custom_color = None
        elif dialog.result is not None:
            self.design.custom_color = dialog.result
        else:
            return
        self.design.save()


class BackgroundCropEditor(_Dialog):
    """Move and zoom the background inside a 16:9 frame (drag = move, wheel or +/- = zoom)."""

    def __init__(self, surface, backgrounds, get_font):
        super().__init__(surface, get_font, t('Hintergrund: Ausschnitt'))
        self.backgrounds = backgrounds
        self.crop = dict(backgrounds.crop)
        self.drag_from = None

    def frame_rect(self, panel):
        width = min(panel.w - 80, 720)
        return pygame.Rect(panel.centerx - width // 2, panel.y + 84, width, width * 9 // 16)

    def _view_fraction(self, frame):
        source_w, source_h = self.backgrounds.source.get_size()
        scale = max(frame.w / source_w, frame.h / source_h) * self.crop['zoom']
        return min(1.0, frame.w / scale / source_w), min(1.0, frame.h / scale / source_h)

    def _buttons(self, panel):
        y = panel.bottom - 66
        return [(pygame.Rect(panel.x + 40, y, 60, 42), 'minus', '-'),
                (pygame.Rect(panel.x + 108, y, 60, 42), 'plus', '+'),
                (pygame.Rect(panel.x + 176, y, 200, 42), 'reset', t('Zurücksetzen')),
                (pygame.Rect(panel.right - 40 - 160 - 16 - 130, y, 130, 42), 'cancel', t('Abbrechen')),
                (pygame.Rect(panel.right - 40 - 160, y, 160, 42), 'apply', t('Übernehmen'))]

    def _zoom(self, factor):
        self.crop['zoom'] = max(1.0, min(5.0, self.crop['zoom'] * factor))

    def handle_event(self, event):
        panel = self.panel_rect()
        frame = self.frame_rect(panel)
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self._finish(True)
            return True
        if event.type == pygame.MOUSEWHEEL:
            self._zoom(1.1 ** event.y)
            return True
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if frame.collidepoint(event.pos):
                self.drag_from = event.pos
                return True
            for rect, action, _ in self._buttons(panel):
                if rect.collidepoint(event.pos):
                    if action == 'minus':
                        self._zoom(1 / 1.15)
                    elif action == 'plus':
                        self._zoom(1.15)
                    elif action == 'reset':
                        self.crop = {'zoom': 1.0, 'cx': 0.5, 'cy': 0.5}
                    else:
                        self._finish(action == 'apply')
                    return True
        if event.type == pygame.MOUSEMOTION and self.drag_from is not None:
            fraction_w, fraction_h = self._view_fraction(frame)
            dx, dy = event.pos[0] - self.drag_from[0], event.pos[1] - self.drag_from[1]
            self.crop['cx'] = min(1.0, max(0.0, self.crop['cx'] - dx / frame.w * fraction_w))
            self.crop['cy'] = min(1.0, max(0.0, self.crop['cy'] - dy / frame.h * fraction_h))
            self.drag_from = event.pos
            return True
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.drag_from = None
            return True
        return False

    def _finish(self, apply):
        if apply:
            self.backgrounds.set_crop(**self.crop)
        self.running = False

    def draw(self):
        panel = self.panel_rect()
        self._frame(panel)
        frame = self.frame_rect(panel)
        image = self.backgrounds.render(frame.size, crop=self.crop, overlay=False)
        self.screen.blit(image, frame)
        pygame.draw.rect(self.screen, EDGE, frame, 1)
        hint = self.get_font(18).render(t('Ziehen = verschieben, Mausrad oder +/- = zoomen'), True, MUTED)
        self.screen.blit(hint, hint.get_rect(center=(panel.centerx, frame.bottom + 22)))
        hover = pygame.mouse.get_pos()
        for rect, _, label in self._buttons(panel):
            self._button(rect, label, rect.collidepoint(hover))


class BackgroundMenu(_Dialog):
    """Background: image, crop, tuning sliders, dim overlay (colour + strength),
    backdrop colour without image, and a full reset. Errors are shown, never swallowed."""

    SLIDERS = (('overlay', 'Abdunkeln', 0, 100), ('brightness', 'Helligkeit', -100, 100),
               ('contrast', 'Kontrast', -100, 100), ('saturation', 'Sättigung', -100, 100),
               ('hue', 'Farbton', -180, 180))

    def __init__(self, surface, backgrounds, ask_file, get_font, is_recording=None):
        super().__init__(surface, get_font, t('Hintergrund'))
        self.backgrounds = backgrounds
        self.ask_file = ask_file
        self.is_recording = is_recording or (lambda: False)
        self.message = ''
        self.sliders = {}
        self._dragging = None
        self._sync_sliders()

    def panel_rect(self):
        width, height = self.screen.get_size()
        w = min(900, width - 40)
        h = min(660, height - 40)
        return pygame.Rect((width - w) // 2, (height - h) // 2, w, h)

    def _values(self):
        values = dict(self.backgrounds.tune)
        values['overlay'] = self.backgrounds.overlay_percent
        return values

    def _sync_sliders(self):
        panel = self.panel_rect()
        values = self._values()
        self.sliders = {}
        for index, (key, _, low, high) in enumerate(self.SLIDERS):
            rect = pygame.Rect(panel.x + 170, panel.y + 480 + index * 30, 230, 20)
            self.sliders[key] = Slider(rect, low, high, values[key])

    def _preview_rect(self, panel):
        width = panel.w // 2 - 45
        return pygame.Rect(panel.x + 30, panel.y + 80, width, width * 9 // 16)

    def _buttons(self, panel):
        x, y, step = panel.right - 310, panel.y + 80, 46
        source = self.backgrounds.source is not None
        recording = self.is_recording()
        rows = [('pick', t('Bild wählen ...'), not recording),
                ('remove', t('Bild entfernen'), source and not recording),
                ('crop', t('Ausschnitt ...'), source),
                ('toggle', t('Hintergrund: ') + (t('an') if self.backgrounds.enabled else t('aus')), source),
                ('reset_tune', t('Anpassung zurücksetzen'), source),
                ('reset', t('Alles zurücksetzen'), True),
                ('done', t('Fertig'), True)]
        return [(pygame.Rect(x, y + i * step, 280, 38), action, label, enabled)
                for i, (action, label, enabled) in enumerate(rows)]

    def _color_rows(self, panel):
        return [(pygame.Rect(panel.x + 30, panel.y + 360, 395, 34), 'overlay_color', t('Abdunkel-Farbe'), self.backgrounds.overlay_color),
                (pygame.Rect(panel.x + 30, panel.y + 402, 395, 34), 'bg_color', t('Hintergrundfarbe (ohne Bild)'), self.backgrounds.bg_color)]

    def _pick_color(self, title, color, swatches):
        dialog = ColorDialog(self.screen, self.get_font, title, color, swatches=swatches,
                             hint=t('Hex: #RRGGBB eintippen. ESC = abbrechen.'))
        dialog.run()
        return dialog.result

    def handle_event(self, event):
        panel = self.panel_rect()
        for key, slider in self.sliders.items():
            if slider.handle_event(event):
                value = slider.value
                if key == 'overlay':
                    self.backgrounds.set_overlay(percent=value, persist=False)
                else:
                    self.backgrounds.set_tune(persist=False, **{key: value})
                self._dragging = key
            if event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self._dragging:
                self.backgrounds.save()
                self._dragging = None
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for rect, action, label, enabled in self._buttons(panel):
                if rect.collidepoint(event.pos):
                    if enabled:
                        self.activate(action)
                    return True
            for rect, action, label, color in self._color_rows(panel):
                if rect.collidepoint(event.pos):
                    self.activate(action)
                    return True
        return event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONUP)

    def activate(self, action):
        library = self.backgrounds
        self.message = ''
        if action == 'pick':
            path = self.ask_file()
            if not path:
                return
            try:
                source = load_logo_image(path)
            except (pygame.error, OSError, ValueError) as exc:
                self.message = t('Bild konnte nicht geladen werden: {fehler}', fehler=exc)
                return
            if not library.apply(source, name=os.path.basename(path)):
                self.message = t('Bild konnte nicht gespeichert werden: {fehler}', fehler=library.error)
        elif action == 'remove':
            library.remove_image()
        elif action == 'crop':
            BackgroundCropEditor(self.screen, library, self.get_font).run()
        elif action == 'toggle':
            library.set_enabled(not library.enabled)
        elif action == 'reset_tune':
            library.reset_tune()
        elif action == 'reset':
            if not library.reset():
                self.message = library.error
        elif action == 'overlay_color':
            color = self._pick_color(t('Abdunkel-Farbe'), library.overlay_color, OVERLAY_SWATCHES)
            if color:
                library.set_overlay(color=color)
        elif action == 'bg_color':
            color = self._pick_color(t('Hintergrundfarbe'), library.bg_color, BACKDROP_SWATCHES)
            if color:
                library.set_bg_color(color)
        elif action == 'done':
            self.running = False
        self._sync_sliders()

    def draw(self):
        panel = self.panel_rect()
        self._frame(panel)
        hover = pygame.mouse.get_pos()
        library = self.backgrounds
        preview = self._preview_rect(panel)
        canvas = pygame.Surface(preview.size)
        canvas.fill(tuple(library.bg_color))
        library.draw(canvas)
        self.screen.blit(canvas, preview)
        pygame.draw.rect(self.screen, EDGE, preview, 1)
        name = library.name if library.source is not None else t('Kein Bild gesetzt')
        label = self.get_font(18).render(name[:60], True, MUTED)
        self.screen.blit(label, (preview.x, preview.bottom + 10))
        for rect, _, text, color in self._color_rows(panel):
            self._button(rect, text, rect.collidepoint(hover))
            chip = pygame.Rect(rect.right - 54, rect.y + 6, 44, rect.h - 12)
            pygame.draw.rect(self.screen, color, chip, border_radius=4)
            pygame.draw.rect(self.screen, EDGE, chip, 1, border_radius=4)
        for rect, _, text, enabled in self._buttons(panel):
            self._button(rect, text, rect.collidepoint(hover), enabled)
        header = self.get_font(20).render(t('Bild anpassen'), True, ACCENT)
        self.screen.blit(header, (panel.x + 30, panel.y + 448))
        values = self._values()
        for key, caption, low, high in self.SLIDERS:
            slider = self.sliders[key]
            text = self.get_font(18).render(t(caption), True, TEXT)
            self.screen.blit(text, (panel.x + 30, slider.rect.y))
            slider.draw(self.screen)
            number = self.get_font(18).render(f'{slider.value}' + ('%' if key == 'overlay' else ''), True, MUTED)
            self.screen.blit(number, (slider.rect.right + 16, slider.rect.y))
        if self.is_recording():
            note = self.get_font(18).render(t('Während des Exports kein Bildwechsel.'), True, MUTED)
            self.screen.blit(note, (panel.right - 310, panel.y + 80 + 7 * 46 + 8))
        if self.message:
            text = self.get_font(18).render(self.message[:110], True, DANGER)
            self.screen.blit(text, (panel.x + 30, panel.bottom - 30))
