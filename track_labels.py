# Awesome-Audio-Visualizer -- presentation labels, never edits audio/tag files.
# Copyright (c) 2024-2026 Volkan Sah -- AGPL-3.0-or-later, see LICENSE.
from pathlib import Path
import json
import os
import tempfile

import pygame


class TrackLabels:
    def __init__(self, path=None):
        self.path = Path(path) if path is not None else Path(__file__).resolve().parent / 'assets' / 'track-labels.json'
        self.tracks = {}
        self.error = ''
        try:
            if self.path.exists():
                data = json.loads(self.path.read_text(encoding='utf-8'))
                tracks = data.get('tracks', {})
                if not isinstance(tracks, dict):
                    raise ValueError('Ungültige Titel-Einstellungen.')
                self.tracks = {key: value for key, value in tracks.items()
                               if isinstance(key, str) and isinstance(value, dict)
                               and isinstance(value.get('title'), str) and isinstance(value.get('artist'), str)}
        except (OSError, ValueError, AttributeError) as exc:
            self.error = str(exc)

    @staticmethod
    def key(path):
        return os.path.normcase(os.path.abspath(os.fspath(path)))

    def get(self, path, title='', artist=''):
        values = self.tracks.get(self.key(path)) if path else None
        return (values['title'], values['artist']) if values is not None else (title, artist)

    def save(self, path, title, artist):
        temporary = None
        try:
            title = ' '.join(str(title).split()).strip()
            artist = ' '.join(str(artist).split()).strip()
            if not title:
                raise ValueError('Bitte einen Titel eingeben.')
            if len(title) > 300 or len(artist) > 300:
                raise ValueError('Maximal 300 Zeichen pro Feld.')
            tracks = dict(self.tracks)
            tracks[self.key(path)] = {'title': title, 'artist': artist}
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile('w', dir=self.path.parent, encoding='utf-8',
                                             prefix='.track-labels-', suffix='.json', delete=False) as output:
                temporary = output.name
                json.dump({'version': 1, 'tracks': tracks}, output, indent=2, ensure_ascii=False)
            os.replace(temporary, self.path)
            self.tracks, self.error = tracks, ''
            return True
        except (OSError, ValueError, TypeError) as exc:
            self.error = str(exc)
            return False
        finally:
            if temporary and os.path.exists(temporary):
                os.unlink(temporary)


class TrackLabelEditor:
    def __init__(self, store):
        self.store = store
        self.opened = False
        self.fields = ['', '']
        self.original = ('', '')
        self.path = None
        self.active = 0
        self.cursor = 0
        self.selected = False
        self.error = ''
        self._fonts = {}
        self._repeat = (0, 0)

    def open(self, path, title, artist):
        self.path = path  # Capture this track, even if automatic playback advances.
        self.original = (title, artist)
        self.fields = list(self.store.get(path, title, artist))
        self.active, self.cursor, self.selected = 0, len(self.fields[0]), False
        self.error = self.store.error
        self._repeat = pygame.key.get_repeat()
        pygame.key.set_repeat(400, 35)
        pygame.key.start_text_input()
        self.opened = True

    def close(self):
        if self.opened:
            pygame.key.stop_text_input()
            pygame.key.set_repeat(*self._repeat)
        self.opened = False

    def layout(self, size):
        panel = pygame.Rect(0, 0, min(720, size[0] - 24), min(390, size[1] - 24))
        panel.center = (size[0] // 2, size[1] // 2)
        fields = [pygame.Rect(panel.left + 24, panel.top + y, panel.width - 48, 44) for y in (100, 184)]
        width = (panel.width - 64) // 3
        buttons = {key: pygame.Rect(panel.left + 24 + i * (width + 8), panel.bottom - 54, width, 34)
                   for i, key in enumerate(('original', 'cancel', 'apply'))}
        return panel, fields, buttons

    def replace(self, text):
        text = ''.join(c if c.isprintable() else ' ' for c in str(text))
        old = '' if self.selected else self.fields[self.active]
        position = 0 if self.selected else self.cursor
        text = text[:max(0, 300 - len(old))]
        self.fields[self.active] = old[:position] + text + old[position:]
        self.cursor = position + len(text)
        self.selected = False

    def apply(self):
        if self.store.save(self.path, *self.fields):
            self.close()
            return 'applied'
        self.error = self.store.error
        return None

    def handle_event(self, event, size, clipboard=lambda: ''):
        if not self.opened:
            return None
        panel, fields, buttons = self.layout(size)
        if event.type == pygame.TEXTINPUT:
            self.replace(event.text)
        elif event.type == pygame.KEYDOWN:
            key = event.key
            ctrl = bool(getattr(event, 'mod', pygame.key.get_mods()) & pygame.KMOD_CTRL)
            if key == pygame.K_ESCAPE:
                self.close()
                return 'cancelled'
            if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                return self.apply()
            if key == pygame.K_TAB:
                self.active = 1 - self.active
                self.cursor, self.selected = len(self.fields[self.active]), False
            elif ctrl and key == pygame.K_a:
                self.selected = True
            elif ctrl and key == pygame.K_v:
                try:
                    self.replace(clipboard())
                except Exception as exc:
                    self.error = f'Einfügen nicht möglich: {exc}'
            elif key in (pygame.K_BACKSPACE, pygame.K_DELETE):
                value = self.fields[self.active]
                if self.selected:
                    self.fields[self.active], self.cursor = '', 0
                elif key == pygame.K_BACKSPACE and self.cursor:
                    self.fields[self.active] = value[:self.cursor - 1] + value[self.cursor:]
                    self.cursor -= 1
                elif key == pygame.K_DELETE:
                    self.fields[self.active] = value[:self.cursor] + value[self.cursor + 1:]
                self.selected = False
            elif key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_HOME, pygame.K_END):
                length = len(self.fields[self.active])
                self.cursor = {pygame.K_LEFT: max(0, self.cursor - 1), pygame.K_RIGHT: min(length, self.cursor + 1),
                               pygame.K_HOME: 0, pygame.K_END: length}[key]
                self.selected = False
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, field in enumerate(fields):
                if field.collidepoint(event.pos):
                    self.active, self.cursor, self.selected = i, len(self.fields[i]), False
                    pygame.key.set_text_input_rect(field)
                    return None
            if buttons['apply'].collidepoint(event.pos):
                return self.apply()
            if buttons['cancel'].collidepoint(event.pos):
                self.close()
                return 'cancelled'
            if buttons['original'].collidepoint(event.pos):
                self.fields = list(self.original)
                self.cursor, self.selected = len(self.fields[self.active]), False
                self.error = ''
        return None

    def font(self, size):
        if size not in self._fonts:
            self._fonts[size] = pygame.font.SysFont('segoeui,dejavusans,arial', size)
        return self._fonts[size]

    def draw(self, screen):
        if not self.opened:
            return
        panel, fields, buttons = self.layout(screen.get_size())
        shade = pygame.Surface(screen.get_size(), pygame.SRCALPHA)
        shade.fill((0, 0, 0, 175))
        screen.blit(shade, (0, 0))
        pygame.draw.rect(screen, (19, 21, 35), panel, border_radius=14)
        pygame.draw.rect(screen, (65, 85, 109), panel, 1, border_radius=14)
        def text(value, pos, size=18, color=(220, 230, 243)):
            screen.blit(self.font(size).render(value, True, color), pos)
        text('Titel & Mitwirkende', (panel.left + 24, panel.top + 16), 24)
        text(Path(self.path).name[:72], (panel.left + 24, panel.top + 53), 15, (145, 163, 183))
        for i, (label, rect) in enumerate(zip(('Liedertitel', 'Mitwirkende / Artist'), fields)):
            text(label, (rect.left, rect.top - 25), 17)
            pygame.draw.rect(screen, (29, 35, 51), rect, border_radius=6)
            pygame.draw.rect(screen, (106, 228, 215) if i == self.active else (63, 77, 97), rect, 1, border_radius=6)
            old_clip = screen.get_clip()
            screen.set_clip(rect.inflate(-16, -6))
            font = self.font(21)
            prefix = font.size(self.fields[i][:self.cursor])[0] if i == self.active else 0
            scroll = max(0, prefix - rect.width + 28)
            x = rect.left + 10 - scroll
            if self.selected and i == self.active:
                pygame.draw.rect(screen, (46, 104, 122), (x, rect.top + 6, font.size(self.fields[i])[0], rect.height - 12))
            text(self.fields[i], (x, rect.top + 8), 21)
            if i == self.active and (pygame.time.get_ticks() // 500) % 2 == 0:
                pygame.draw.line(screen, (173, 245, 229), (x + prefix, rect.top + 9), (x + prefix, rect.bottom - 9), 1)
            screen.set_clip(old_clip)
        text((self.error or 'Anzeige + MP4-Kapitel. Die Audiodatei bleibt unverändert.')[:78],
             (panel.left + 24, panel.top + 250), 16, (255, 160, 140) if self.error else (155, 183, 195))
        text('Tab: Feld wechseln  ·  Ctrl+A: alles markieren  ·  Ctrl+V: einfügen',
             (panel.left + 24, panel.top + 281), 15, (145, 163, 183))
        for key, label in [('original', 'Aus Datei'), ('cancel', 'Abbrechen'), ('apply', 'Übernehmen')]:
            rect = buttons[key]
            pygame.draw.rect(screen, (32, 107, 106) if key == 'apply' else (38, 44, 63), rect, border_radius=6)
            rendered = self.font(18).render(label, True, (240, 243, 252))
            screen.blit(rendered, rendered.get_rect(center=rect.center))
