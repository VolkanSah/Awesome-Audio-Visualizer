# -----------------------------------------------------------------------------
#  Awesome-Audio-Visualizer 1.1.0 by Volkan Sah
#  License:      AGPL-3.0-or-later (siehe LICENSE)
# -----------------------------------------------------------------------------
# Einklappbares Aktionsmenü: jeder Shortcut als Eintrag zum Anklicken. H blendet es aus.
# File: actions.py
# -----------------------------------------------------------------------------
import pygame

from i18n import n_, t
from ui_kit import ACCENT, EDGE, MUTED, TEXT

# (id, Taste, Text, Voraussetzung) -- Voraussetzung: 'any', 'file' (Datei-Modus), 'analyzed' (Titel geladen)
ACTION_GROUPS = [
    (n_('Wiedergabe'), [('load', 'A', n_('Laden ...'), 'any'), ('add', 'Shift+A', n_('Hinzufügen ...'), 'file'),
                    ('play', 'P', n_('Play / Pause'), 'file'), ('stop', 'K', n_('Stopp'), 'file'),
                    ('next', 'N', n_('Nächster Titel'), 'file'), ('prev', 'B', n_('Voriger Titel'), 'file'),
                    ('live', 'L', n_('Live-Modus'), 'file')]),
    (n_('Look'), [('mode', 'Space', n_('Visual wechseln'), 'any'), ('palette', 'C', n_('Palette wechseln'), 'any'),
              ('color', 'Shift+C', n_('Eigene Farbe ...'), 'any'), ('chapter', 'M', n_('Kapitel-Look'), 'file')]),
    (n_('Bild & Text'), [('logo', 'G', n_('Logo ...'), 'any'), ('logo_toggle', 'U', n_('Logo an/aus'), 'any'),
                     ('background', 'X', n_('Hintergrund ...'), 'any'), ('bg_toggle', 'Shift+X', n_('Hintergrund an/aus'), 'any'),
                     ('titles', 'T', n_('Titel bearbeiten ...'), 'analyzed'), ('titles_toggle', 'Shift+T', n_('Titel an/aus'), 'any')]),
    (n_('Anzeige'), [('fullscreen', 'F', n_('Vollbild'), 'any'), ('clean', 'H', n_('Menü ausblenden'), 'any'),
                 ('fps', 'I', n_('FPS anzeigen'), 'any'), ('info', 'O', n_('Audio-Info'), 'any'),
                 ('shot', 'S', n_('Screenshot'), 'any'), ('settings', 'Tab', n_('Geräte / Einstellungen'), 'any')]),
    (n_('Export'), [('export', 'R', n_('MP4-Export ...'), 'analyzed')]),
    (n_('Sprache'), [('language', '', n_('Sprache'), 'any')]),
]
ACTION_IDS = [entry[0] for _, entries in ACTION_GROUPS for entry in entries]


class ShortcutPanel:
    WIDTH, ROW, HEAD, TOP = 250, 24, 30, 38

    def __init__(self, get_font, is_open=True):
        self.get_font = get_font
        self.is_open = is_open
        self.scroll = 0
        self._background = (None, None)

    # ---- geometry
    def panel_rect(self, screen_size, reserve_bottom=70):
        width, height = screen_size
        return pygame.Rect(width - self.WIDTH - 10, 10, self.WIDTH, max(120, height - 20 - reserve_bottom))

    def collapsed_rect(self, screen_size):
        return pygame.Rect(screen_size[0] - 100, 10, 90, 30)

    def _content_height(self):
        return sum(self.HEAD + len(entries) * self.ROW for _, entries in ACTION_GROUPS)

    def _max_scroll(self, panel):
        return max(0, self._content_height() - (panel.h - self.TOP - 8))

    def rows(self, screen_size):
        """[(rect, action_id, key, text)] in screen coordinates (scroll applied); headers have action_id None."""
        panel = self.panel_rect(screen_size)
        y = panel.y + self.TOP - self.scroll
        result = []
        for group, entries in ACTION_GROUPS:
            result.append((pygame.Rect(panel.x + 10, y, panel.w - 20, self.HEAD), None, '', group))
            y += self.HEAD
            for action_id, key, text, _ in entries:
                result.append((pygame.Rect(panel.x + 6, y, panel.w - 12, self.ROW), action_id, key, text))
                y += self.ROW
        return result

    def visible_area(self, screen_size):
        panel = self.panel_rect(screen_size)
        return pygame.Rect(panel.x, panel.y + self.TOP, panel.w, panel.h - self.TOP - 6)

    # ---- interaction
    def contains(self, pos, screen_size):
        if self.is_open:
            return self.panel_rect(screen_size).collidepoint(pos)
        return self.collapsed_rect(screen_size).collidepoint(pos)

    def click(self, pos, screen_size, enabled):
        """-> 'toggle', an action id, or None. `enabled(requirement)` -> bool."""
        if not self.is_open:
            return 'toggle' if self.collapsed_rect(screen_size).collidepoint(pos) else None
        panel = self.panel_rect(screen_size)
        if pygame.Rect(panel.x, panel.y, panel.w, self.TOP).collidepoint(pos):
            return 'toggle'
        if not self.visible_area(screen_size).collidepoint(pos):
            return None
        requirement = {entry[0]: entry[3] for _, entries in ACTION_GROUPS for entry in entries}
        for rect, action_id, _, _ in self.rows(screen_size):
            if action_id and rect.collidepoint(pos):
                return action_id if enabled(requirement[action_id]) else None
        return None

    def wheel(self, pos, dy, screen_size):
        if not (self.is_open and self.panel_rect(screen_size).collidepoint(pos)):
            return False
        panel = self.panel_rect(screen_size)
        self.scroll = max(0, min(self._max_scroll(panel), self.scroll - dy * self.ROW * 2))
        return True

    # ---- drawing
    def _backdrop(self, size):
        if self._background[0] != size:
            surface = pygame.Surface(size, pygame.SRCALPHA)
            pygame.draw.rect(surface, (14, 20, 32, 215), surface.get_rect(), border_radius=12)
            pygame.draw.rect(surface, (40, 54, 76, 255), surface.get_rect(), 1, border_radius=12)
            self._background = (size, surface)
        return self._background[1]

    @staticmethod
    def _arrow(surface, center, pointing_right, color):
        x, y = center
        points = [(x - 4, y - 6), (x - 4, y + 6), (x + 5, y)] if pointing_right else [(x + 4, y - 6), (x + 4, y + 6), (x - 5, y)]
        pygame.draw.polygon(surface, color, points)

    def draw(self, surface, enabled, labels=None):
        screen_size = surface.get_size()
        mouse = pygame.mouse.get_pos()
        if not self.is_open:
            rect = self.collapsed_rect(screen_size)
            pygame.draw.rect(surface, (52, 70, 96) if rect.collidepoint(mouse) else (28, 38, 56), rect, border_radius=6)
            self._arrow(surface, (rect.x + 16, rect.centery), False, ACCENT)
            label = self.get_font(18).render(t('Menü'), True, TEXT)
            surface.blit(label, label.get_rect(midleft=(rect.x + 30, rect.centery)))
            return
        panel = self.panel_rect(screen_size)
        surface.blit(self._backdrop(panel.size), panel)
        title = self.get_font(20).render(t('Menü'), True, ACCENT)
        surface.blit(title, (panel.x + 16, panel.y + 8))
        self._arrow(surface, (panel.right - 20, panel.y + 19), True, MUTED)
        requirement = {entry[0]: entry[3] for _, entries in ACTION_GROUPS for entry in entries}
        surface.set_clip(self.visible_area(screen_size))
        for rect, action_id, key, text in self.rows(screen_size):
            if action_id is None:
                header = self.get_font(15).render(t(text).upper(), True, ACCENT)
                surface.blit(header, (rect.x, rect.bottom - header.get_height() - 3))
                continue
            usable = enabled(requirement[action_id])
            if usable and rect.collidepoint(mouse):
                pygame.draw.rect(surface, (52, 70, 96), rect, border_radius=5)
            shown = (labels or {}).get(action_id) or t(text)
            label = self.get_font(18).render(shown, True, TEXT if usable else (100, 110, 128))
            surface.blit(label, (rect.x + 8, rect.centery - label.get_height() // 2))
            if key:
                chip = self.get_font(15).render(key, True, MUTED if usable else (80, 90, 108))
                surface.blit(chip, chip.get_rect(midright=(rect.right - 8, rect.centery)))
        surface.set_clip(None)
