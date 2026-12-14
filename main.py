# -----------------------------------------------------------------------------
#  Awesome-Audio-Visualizer 1.1.0 by Volkan Sah
#  Datei:        main.py
#  Beschreibung: Hauptlogik und HotVisualizer-Klasse (Rendering, Steuerung)
# -----------------------------------------------------------------------------
#  Copyright (c) 2024-2026 Volkan Sah
#  License:      AGPL-3.0-or-later (siehe LICENSE)
#  https://github.com/VolkanSah/Awesome-Audio-Visualizer
# -----------------------------------------------------------------------------
import pygame
import os
import sys
import numpy as np
import math
import random
import re
import colorsys
from collections import deque
import time
import threading
import tkinter as tk
from tkinter import filedialog

# -----------------------------------------------------------------------------
# import dependence
# -----------------------------------------------------------------------------
from audio import AudioDeviceManager, AudioProcessor            # live input
from fileprocessor import FileProcessor, collect_audio_files, lookup   # files + playlist
import guard as guard_module                                   # RAM/CPU protection
from mui import SettingsManager, UIManager, ScreenshotManager   # UI helpers
from visual_assets import LogoLibrary, BackgroundLibrary, DesignSettings, load_logo_image
from background_ui import BackgroundMenu, ColorPicker
from actions import ShortcutPanel                              # clickable shortcut menu
import i18n                                                    # languages (German is the base)
from i18n import t
from logo_ui import LogoEditor
from track_labels import TrackLabels, TrackLabelEditor
from particle import Particle                                   # beat explosion
from exporter import ExportManager                              # mp4 export
# -----------------------------------------------------------------------------
# 5. Main Visualizer Class - class HotVisualizer in main.py (this file!)
# -----------------------------------------------------------------------------
FONT_NAMES = "segoeui,arial,malgungothic,msgothic,microsoftyahei,notosanscjk,dejavusans"

# [FIX] RAM-Grenze für die Datei-Analyse: "auto" (empfohlen), 25 oder 50 (Prozent vom System-RAM).
# Alter Laptop mit wenig RAM: 50. Der Schutz "mindestens 8 % System-RAM frei" gilt immer.
RAM_LIMIT = "auto"

# [FIX] Sync: Fenster-Vorschau beim Export nur alle N Frames (das Video bekommt jedes Frame)
EXPORT_PREVIEW_EVERY = 6


class HotVisualizer:
    def __init__(self, width=1200, height=800, start_paths=None, language=None):
        guard_module.configure(RAM_LIMIT)
        pygame.init()
        self.screen_width = width
        self.screen_height = height
        self.screen = pygame.display.set_mode((self.screen_width, self.screen_height))
        pygame.display.set_caption("🔥 AWESOME AUDIO VISUALIZER 🔥")
        self.display_screen = self.screen
        self.clock = pygame.time.Clock()
        self.font = pygame.font.Font(None, 36)

        # Initialize managers
        self.device_manager = AudioDeviceManager()
        self.settings = SettingsManager()
        self.ui = UIManager(self.screen, self.font)
        self.screenshot_manager = ScreenshotManager()
        self.export_manager = ExportManager()
        self.logos = LogoLibrary()
        self.logo_editor = LogoEditor(self.logos)
        self.track_labels = TrackLabels()
        self.track_editor = TrackLabelEditor(self.track_labels)
        self.backgrounds = BackgroundLibrary()
        self.design = DesignSettings()
        self._language_note = ''
        if language and not i18n.set_language(language):
            self._language_note = f"Sprache '{language}' nicht gefunden (lang/{language}.json)."
            language = None
        if not language:
            i18n.set_language(self.design.language)
        self.panel = ShortcutPanel(self.get_font, self.design.menu_open)
        self.fullscreen = False
        self._seek_drag = False
        self._seek_fraction = 0.0

        # Visualizer State
        self.time = 0
        self.beat_flash = 0
        self.particles = []
        self.mode = 0
        self.mode_names = [
            "Circular Bars",
            "Radial Equalizer",
            "Frequency Spiral",
            "Beat Explosion",
            "Matrix Rain",
            "Synthwave Grid",
            "Cyber Plexus",
            "Mirrored Equalizer",
            "3D Joy-Waves"
        ]
        self.color_palette_index = 0
        self.palettes = ["fire", "electric", "ocean", "rainbow", "neon"]

        # Effects state
        self.fps_history = deque(maxlen=60)
        self.matrix_drops = []
        self.plexus_nodes = []
        self.wave_history = deque(maxlen=35)
        self.init_matrix()
        self.init_plexus()

        # AUDIO-MODUS-STATUS
        self.audio_mode = "live"
        self.audio_processor = AudioProcessor(self.device_manager.get_default_device())
        self.file_processor = FileProcessor()

        # Playlist / chapters / clean view
        self.clean_mode = False        # H: only visuals + song title/artist
        self.auto_chapter = True       # M: every song gets its own look
        self._seen_index = -1
        self.cur_level = 0
        self.cur_peak = 0
        self._font_cache = {}
        self._title_key = None
        self._title_surfs = None
        self.notice = ""
        self.notice_until = 0
        self._last_export_status = ""
        self._last_audio_error = ""
        self.show_export_menu = False
        self.export_selection = 0
        self._virtual_now = None       # export: video time instead of the wall clock
        self._export_pos = None        # export: second inside the current song
        self._export_abort = False
        if self._language_note:
            self.notify(self._language_note, 8)

        if start_paths:
            self.load_paths(start_paths, append=False)

    # ------------------------------------------------------------------ helpers
    def notify(self, text, seconds=5):
        self.notice = text
        self.notice_until = time.time() + seconds
        print(text)

    def get_font(self, size, bold=False):
        key = (size, bold)
        if key not in self._font_cache:
            self._font_cache[key] = pygame.font.SysFont(FONT_NAMES, size, bold=bold)
        return self._font_cache[key]

    def load_paths(self, paths, append):
        files = collect_audio_files(paths)
        if not files:
            self.notify("Keine Audiodateien gefunden (mp3, wav, ogg, flac).")
            return
        fp = self.file_processor
        if self.audio_mode == "live":
            self.audio_processor.stop()
            self.audio_mode = "file"
        if append and fp.playlist:
            fp.add_to_playlist(files)
            self.notify(f"{len(files)} Titel zur Playlist hinzugefügt ({len(fp.playlist)} gesamt)")
        else:
            if fp.set_playlist(files, autoplay=True):
                self._seen_index = -1
                self.notify(f"Playlist: {len(files)} Titel")
            else:
                self.notify("Bitte warten, es wird noch geladen ...")

    def ask_files(self):
        root = tk.Tk()
        root.withdraw()
        root.attributes('-topmost', True)
        try:
            return root.tk.splitlist(filedialog.askopenfilenames(
                parent=root, title="Audio auswählen (mehrere möglich)",
                filetypes=[("Audio Files", "*.mp3 *.wav *.ogg *.flac")]))
        finally:
            root.destroy()

    def ask_logo_file(self):
        root = tk.Tk()
        root.withdraw()
        root.attributes('-topmost', True)
        try:
            return filedialog.askopenfilename(
                parent=root, title="Ein Logo auswählen",
                filetypes=[("Bilder", "*.png *.jpg *.jpeg *.webp *.bmp"), ("Alle Dateien", "*.*")])
        finally:
            root.destroy()

    def open_logo_editor(self):
        if self.export_manager.is_recording:
            self.notify("Logo bitte vor dem Export bearbeiten (E = Export stoppen).")
            return
        self.ui.show_settings = self.ui.show_device_menu = False
        self.show_export_menu = False
        self.logo_editor.open()

    @staticmethod
    def read_text_clipboard():
        root = tk.Tk()
        root.withdraw()
        try:
            return root.clipboard_get()
        finally:
            root.destroy()

    def get_track_labels(self):
        fp = self.file_processor
        return self.track_labels.get(fp.file_path, fp.title, fp.artist)

    def open_background_menu(self):
        BackgroundMenu(self.display_screen, self.backgrounds, self.ask_logo_file,
                       self.get_font, lambda: self.export_manager.is_recording).run()

    def open_color_picker(self):
        ColorPicker(self.display_screen, self.design, self.get_font).run()

    def toggle_titles(self):
        self.design.show_titles = not self.design.show_titles
        self.design.save()
        self.notify("Titel + Mitwirkende: " + ("sichtbar" if self.design.show_titles else "ausgeblendet."))

    def open_track_editor(self):
        if self.export_manager.is_recording:
            self.notify("Titel bitte vor dem Export bearbeiten (E = Export stoppen).")
            return
        fp = self.file_processor
        if self.audio_mode != "file" or not fp.is_analyzed or fp.loading:
            self.notify("Zuerst einen Titel laden (A).")
            return
        self.ui.show_settings = self.ui.show_device_menu = False
        self.show_export_menu = False
        self.logo_editor.opened = False
        self.track_editor.open(fp.file_path, fp.title, fp.artist)

    # ------------------------------------------------------------------ menu, timeline, language
    def _action_enabled(self, requirement):
        fp = self.file_processor
        if requirement == 'file':
            return self.audio_mode == 'file'
        if requirement == 'analyzed':
            return self.audio_mode == 'file' and fp.is_analyzed and not fp.loading
        return True

    def _post_key(self, key):
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key, mod=0, unicode=''))

    def run_action(self, action_id):
        """The same functions as the keyboard shortcuts, reachable by mouse."""
        keys = {'load': pygame.K_a, 'play': pygame.K_p, 'stop': pygame.K_k, 'next': pygame.K_n,
                'prev': pygame.K_b, 'live': pygame.K_l, 'mode': pygame.K_SPACE, 'palette': pygame.K_c,
                'chapter': pygame.K_m, 'logo_toggle': pygame.K_u, 'fullscreen': pygame.K_f,
                'clean': pygame.K_h, 'fps': pygame.K_i, 'info': pygame.K_o, 'shot': pygame.K_s,
                'settings': pygame.K_TAB}
        if action_id in keys:
            self._post_key(keys[action_id])
        elif action_id == 'add':
            files = self.ask_files()
            if files:
                self.load_paths(files, append=self.audio_mode == "file")
        elif action_id == 'color':
            self.open_color_picker()
        elif action_id == 'logo':
            self.open_logo_editor()
        elif action_id == 'background':
            self.open_background_menu()
        elif action_id == 'bg_toggle':
            self.backgrounds.set_enabled(not self.backgrounds.enabled)
            self.notify(t("Hintergrund an.") if self.backgrounds.enabled else t("Hintergrund aus."))
        elif action_id == 'titles':
            self.open_track_editor()
        elif action_id == 'titles_toggle':
            self.toggle_titles()
        elif action_id == 'export':
            self.request_export()
        elif action_id == 'language':
            self.cycle_language()

    def _handle_panel_click(self, pos):
        size = self.display_screen.get_size()
        if not self.panel.contains(pos, size):
            return False
        result = self.panel.click(pos, size, self._action_enabled)
        if result == 'toggle':
            self.panel.is_open = self.design.menu_open = not self.panel.is_open
            self.design.save()
        elif result:
            self.run_action(result)
        return True

    def cycle_language(self):
        code = i18n.next_language()
        if i18n.set_language(code):
            self.design.language = code
            self.design.save()
            names = dict(i18n.available())
            self.notify(t("Sprache: {name}", name=names.get(code, code)))

    def timeline_rect(self):
        return pygame.Rect(20, self.screen_height - 30, self.screen_width - 40, 12)

    def _timeline_available(self):
        fp = self.file_processor
        return (self.audio_mode == "file" and fp.is_analyzed and not fp.loading and fp.duration > 0
                and not self.clean_mode and not self.export_manager.is_recording)

    def _timeline_fraction(self, x):
        rect = self.timeline_rect()
        return min(1.0, max(0.0, (x - rect.x) / max(1, rect.w)))

    def _timeline_event(self, event):
        """Click or drag on the music bar jumps in the song (released = seek)."""
        if not self._timeline_available():
            return False
        fp = self.file_processor
        if (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
                and self.timeline_rect().inflate(0, 26).collidepoint(event.pos)):
            self._seek_drag = True
            self._seek_fraction = self._timeline_fraction(event.pos[0])
            return True
        if event.type == pygame.MOUSEMOTION and self._seek_drag:
            self._seek_fraction = self._timeline_fraction(event.pos[0])
            return True
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self._seek_drag:
            self._seek_drag = False
            if not fp.seek(self._seek_fraction * fp.duration):
                self.notify(fp.pop_error() or t("Vorspulen nicht möglich."))
            return True
        return False

    @staticmethod
    def format_time(seconds):
        seconds = max(0, int(seconds))
        hours, rest = divmod(seconds, 3600)
        return f"{hours}:{rest // 60:02d}:{rest % 60:02d}" if hours else f"{rest // 60}:{rest % 60:02d}"

    def draw_timeline(self):
        fp = self.file_processor
        rect = self.timeline_rect()
        position = fp.get_position() or 0.0
        fraction = self._seek_fraction if self._seek_drag else min(1.0, position / max(0.001, fp.duration))
        pygame.draw.rect(self.screen, (40, 48, 64), rect, border_radius=6)
        filled = pygame.Rect(rect.x, rect.y, round(rect.w * fraction), rect.h)
        pygame.draw.rect(self.screen, (80, 220, 200), filled, border_radius=6)
        pygame.draw.circle(self.screen, (235, 245, 250), (rect.x + filled.w, rect.centery), 9)
        shown = fraction * fp.duration if self._seek_drag else position
        font = self.get_font(18)
        self.screen.blit(font.render(self.format_time(shown), True, (220, 228, 240)), (rect.x, rect.y - 24))
        total = font.render(self.format_time(fp.duration), True, (170, 185, 205))
        self.screen.blit(total, total.get_rect(topright=(rect.right, rect.y - 24)))

    def set_fullscreen(self, on):
        self.fullscreen = bool(on)
        self.screen = pygame.display.set_mode((0, 0) if self.fullscreen else (1200, 800),
                                              pygame.FULLSCREEN if self.fullscreen else 0)
        self.display_screen = self.screen
        self.screen_width, self.screen_height = self.screen.get_size()
        self.ui.screen = self.screen
        self.init_matrix()
        self.init_plexus()

    def init_matrix(self):
        self.matrix_drops.clear()
        for x in range(0, self.screen_width, 20):
            self.matrix_drops.append({
                'x': x, 'y': random.randint(-500, 0),
                'speed': random.uniform(2, 8),
                'chars': [chr(random.randint(33, 126)) for _ in range(20)]
            })

    def init_plexus(self):
        self.plexus_nodes = [{
            'x': random.uniform(0, self.screen_width),
            'y': random.uniform(0, self.screen_height),
            'vx': random.uniform(-1.5, 1.5),
            'vy': random.uniform(-1.5, 1.5),
            'band': i % 60
        } for i in range(70)]

    def get_freq_bands(self, fft_data):
        """Teilt die FFT-Daten in Bass, Mitten und Höhen (normiert 0.0 bis 1.0) auf."""
        if len(fft_data) == 0:
            return 0.0, 0.0, 0.0
        bass = min(1.0, float(np.mean(fft_data[:10])) / 120.0) if len(fft_data) >= 10 else 0.0
        mids = min(1.0, float(np.mean(fft_data[10:60])) / 100.0) if len(fft_data) >= 60 else 0.0
        highs = min(1.0, float(np.mean(fft_data[60:150])) / 80.0) if len(fft_data) >= 150 else 0.0
        return bass, mids, highs

    def get_color(self, intensity, palette_name):
        intensity = max(0.0, min(1.0, float(intensity)))
        custom = getattr(getattr(self, 'design', None), 'custom_color', None)
        if custom is not None:
            r, g, b = custom
            if intensity < 0.5:
                factor = 0.25 + intensity   # dark shade up to the base color
                return tuple(min(255, max(0, round(c * factor * 1.35))) for c in custom)
            factor = (intensity - 0.5) * 2
            return tuple(min(255, round(c + (255 - c) * factor)) for c in (r, g, b))
        if palette_name == "fire":
            if intensity < 0.3: r = int(255 * intensity / 0.3); return (r, 0, 0)
            elif intensity < 0.6: g = int(255 * (intensity - 0.3) / 0.3); return (255, g, 0)
            else: b = int(255 * (intensity - 0.6) / 0.4); return (255, 255, b)
        elif palette_name in ["electric", "ocean", "rainbow", "neon"]:
            h = {"electric": 0.6 - intensity * 0.15, "ocean": 0.5 + intensity * 0.1,
                 "rainbow": intensity, "neon": 0.8 - intensity * 0.3}[palette_name]
            s = {"ocean": 1.0 - intensity * 0.3}.get(palette_name, 1.0)
            v = {"ocean": 0.3 + intensity * 0.7}.get(palette_name, 1.0)
            rgb = colorsys.hsv_to_rgb(h, s, v)
            return tuple(int(c * 255) for c in rgb)
        return (255, 255, 255)

    def _now(self):
        """Wall clock live, video time (frame / fps) during the offline export."""
        virtual = getattr(self, '_virtual_now', None)
        return time.perf_counter() if virtual is None else virtual

    def _visual_data(self, fft_data, beat=False):
        """Shared visual-only smoothing; never changes the audio analysis pipeline."""
        data = np.asarray(fft_data, dtype=float).ravel()
        data = np.clip(np.nan_to_num(data, nan=0, posinf=100, neginf=0), 0, 120)
        now = self._now()
        states = getattr(self, '_visual_states', None)
        if states is None:
            states = self._visual_states = {}
        key = getattr(self, 'mode', -1)
        if key not in states:
            states[key] = {'levels': np.zeros(96), 'last': now, 'pulse': 0.0}
        state = states[key]
        dt = min(0.1, max(1 / 240, now - state['last']))
        state['last'] = now
        target = np.zeros(96)
        if data.size:
            positions = np.geomspace(2, data.size + 1, 96) - 1
            target = np.clip(np.interp(positions, np.arange(data.size), data) / 100, 0, 1)
        levels = state['levels']
        levels += (target - levels) * (1 - np.exp(-dt / np.where(target > levels, 0.045, 0.20)))
        state['pulse'] = 1.0 if beat else state['pulse'] * math.exp(-dt * 6)
        return levels, float(np.mean(levels[:24])), float(np.mean(levels[24:64])), float(np.mean(levels[64:])), state['pulse']

    def _visual_stroke(self, points, color, width=2, closed=False):
        if len(points) < 2:
            return
        pts = [(int(x), int(y)) for x, y in points]
        halo = tuple(min(255, base + c // 10) for c, base in zip(color, (10, 10, 20)))
        pygame.draw.lines(self.screen, halo, closed, pts, max(1, width + 4))
        pygame.draw.lines(self.screen, color, closed, pts, max(1, width))
        if width <= 2:
            pygame.draw.aalines(self.screen, color, closed, pts)

    def _visual_logo(self, center, radius):
        library = getattr(self, 'logos', None)
        return library.draw(self.screen, center, radius) if library is not None else False

    def _visual_ring(self, center, radius, color, width=2):
        radius = max(2, int(radius))
        center = tuple(map(int, center))
        halo = tuple(min(255, base + c // 12) for c, base in zip(color, (10, 10, 20)))
        pygame.draw.circle(self.screen, halo, center, radius + 2, max(1, width + 4))
        pygame.draw.circle(self.screen, color, center, radius, min(radius, max(1, width)))


    # ---------------------------------------- draw_mode_x section ---------------------------------------------
    def draw_mode_0_circular_bars(self, fft_data, beat_detected=False):
        levels, bass, mids, highs, pulse = self._visual_data(fft_data, beat_detected)
        w, h = self.screen_width, self.screen_height
        cx, cy = w * 0.5, h * 0.46
        radius = h * (0.15 + bass * 0.025 + pulse * 0.006)
        pal = self.palettes[self.color_palette_index]
        mirrored = np.concatenate((levels[::2], levels[::2][::-1]))
        for i, amp in enumerate(mirrored):
            angle = i / len(mirrored) * math.tau - math.pi / 2
            inner = radius + h * 0.014
            outer = inner + (amp ** 1.5) * h * 0.20
            color = self.get_color(0.30 + amp * 0.68, pal)
            a = (cx + math.cos(angle) * inner, cy + math.sin(angle) * inner)
            b = (cx + math.cos(angle) * outer, cy + math.sin(angle) * outer)
            self._visual_stroke([a, b], color, max(2, int(h / 260)))
            if amp > 0.08:
                cap = outer + h * 0.009
                pygame.draw.circle(self.screen, tuple(min(255, c + 35) for c in color),
                                   (int(cx + math.cos(angle) * cap), int(cy + math.sin(angle) * cap)), max(1, h // 450))
        self._visual_ring((cx, cy), radius, self.get_color(0.65 + pulse * 0.25, pal))
        self._visual_ring((cx, cy), radius * 0.91, self.get_color(0.25, pal), 1)
        self._visual_logo((cx, cy), radius * 0.87)

    def draw_mode_1_radial_equalizer(self, fft_data, beat_detected=False):
        """Sibling of the approved equalizer: same frameless segments, smoothing
        and peak-hold caps, wound radially around a logo hub instead of a chart.
        State is local to this method; audio, playlist and export stay untouched.
        """
        width, height = self.screen_width, self.screen_height
        bands = 64
        now = self._now()
        state = getattr(self, '_radial_eq_state', None)
        if state is None or state['size'] != (width, height):
            state = self._radial_eq_state = {
                'size': (width, height), 'last_time': now,
                'levels': np.zeros(bands), 'peaks': np.zeros(bands),
                'hold': np.zeros(bands), 'velocity': np.zeros(bands), 'pulse': 0.0,
            }
        dt = min(0.1, max(1.0 / 240, now - state['last_time']))
        state['last_time'] = now
        spectrum = np.asarray(fft_data, dtype=float).ravel()
        spectrum = np.clip(np.nan_to_num(spectrum, nan=0.0, posinf=100.0, neginf=0.0), 0, 120)
        target = np.zeros(bands)
        if spectrum.size:
            edges = np.geomspace(2, spectrum.size + 1, bands + 1) - 1
            bins = np.arange(spectrum.size)
            for i in range(bands):
                first = min(spectrum.size - 1, int(edges[i]))
                last = min(spectrum.size, max(first + 1, int(edges[i + 1])))
                band = spectrum[first:last]
                value = (0.65 * np.mean(band) + 0.35 * np.max(band))
                if edges[i + 1] - edges[i] < 1:
                    value = np.interp((edges[i] + edges[i + 1]) * 0.5, bins, spectrum)
                target[i] = value / 100.0
        target = np.clip(target, 0, 1) ** 1.35
        levels = state['levels']
        response = np.where(target > levels, 0.035, 0.22)
        levels += (target - levels) * (1 - np.exp(-dt / response))
        peaks, hold, velocity = state['peaks'], state['hold'], state['velocity']
        rising = levels >= peaks
        hold[:] = np.where(rising, 0.24, np.maximum(0, hold - dt))
        velocity[:] = np.where(rising, 0, velocity + dt * 0.85)
        peaks[:] = np.where(rising, levels, np.maximum(levels, peaks - np.where(hold > 0, 0, velocity * dt)))
        state['pulse'] = 1.0 if beat_detected else state['pulse'] * math.exp(-dt * 7)
        pulse = state['pulse']

        cx, cy = width * 0.5, height * 0.46
        palette = self.palettes[self.color_palette_index]
        inner = height * (0.17 + pulse * 0.012)
        max_len = height * 0.29
        step = max(4, int(height * 0.0095))
        segment = max(3, step - max(1, step // 5))
        cap = max(2, step // 3)
        cap_color = self.get_color(0.95, palette)
        cap_color = tuple(min(255, int(c * 0.65 + 89)) for c in cap_color)
        for i, level in enumerate(levels):
            length = level * max_len
            if length < height * 0.004 and peaks[i] < 0.012:
                continue
            angle = i / bands * math.tau - math.pi / 2
            cos_a, sin_a = math.cos(angle), math.sin(angle)
            for offset in range(0, int(length), step):
                fraction = offset / max_len
                color = self.get_color(0.28 + fraction * 0.72, palette)
                brightness = 0.72 + fraction * 0.24 + pulse * 0.04
                color = tuple(int(c * brightness) for c in color)
                r0 = inner + offset
                r1 = r0 + min(segment, length - offset)
                self._visual_stroke([(cx + cos_a * r0, cy + sin_a * r0),
                                     (cx + cos_a * r1, cy + sin_a * r1)], color, max(3, int(height / 220)))
            if peaks[i] > 0.012:
                tip = inner + peaks[i] * max_len + cap
                pygame.draw.circle(self.screen, cap_color,
                                   (int(cx + cos_a * tip), int(cy + sin_a * tip)), cap)
        self._visual_ring((cx, cy), inner - height * 0.008, self.get_color(0.62 + pulse * 0.25, palette))
        self._visual_logo((cx, cy), (inner - height * 0.008) * 0.88)

    def draw_mode_2_frequency_spiral(self, fft_data, beat_detected=False):
        """Mix of Beat Explosion and Spiral: segmented spectrum arms wind around
        a pulsing beat core, replacing the former smooth stroke spiral."""
        levels, bass, mids, highs, pulse = self._visual_data(fft_data, beat_detected)
        w, h = self.screen_width, self.screen_height
        cx, cy = w * 0.5, h * 0.46
        pal = self.palettes[self.color_palette_index]
        step = max(3, int(h * 0.0075))
        segment = max(2, step - max(1, step // 4))
        for arm in range(3):
            spine = []
            for i in range(72):
                u = i / 71
                angle = u * math.tau * 2.35 + arm * math.tau / 3 + self.time * 0.009
                spine.append((cx + math.cos(angle) * h * (0.10 + u * 0.335 + pulse * 0.008 * u),
                              cy + math.sin(angle) * h * (0.10 + u * 0.335 + pulse * 0.008 * u)))
            pygame.draw.aalines(self.screen, tuple(int(c * 0.42) for c in self.get_color(0.35, pal)), False, spine)
            for i in range(56):
                u = i / 55
                amp = levels[min(95, int(u * 95))]
                angle = u * math.tau * 2.35 + arm * math.tau / 3 + self.time * 0.009
                r0 = h * (0.10 + u * 0.335 + pulse * 0.008 * u)
                length = h * (0.018 + amp * 0.085 + pulse * 0.012)
                cos_a, sin_a = math.cos(angle), math.sin(angle)
                for offset in range(0, int(length), step):
                    fraction = offset / max(1.0, length)
                    color = self.get_color(0.30 + u * 0.55 + fraction * 0.12, pal)
                    self._visual_stroke([(cx + cos_a * (r0 + offset), cy + sin_a * (r0 + offset)),
                                         (cx + cos_a * (r0 + offset + min(segment, length - offset)),
                                          cy + sin_a * (r0 + offset + min(segment, length - offset)))],
                                        color, max(2, h // 340))
                if amp > 0.22 and i % 2 == 0:
                    tip = (cx + cos_a * (r0 + length + h * 0.006), cy + sin_a * (r0 + length + h * 0.006))
                    pygame.draw.circle(self.screen, self.get_color(0.95, pal), tuple(map(int, tip)), max(1, h // 500))
        core = h * (0.085 + bass * 0.012 + pulse * 0.018)
        self._visual_ring((cx, cy), core, self.get_color(0.72 + pulse * 0.25, pal))
        if pulse > 0.02:
            burst = core * (1.35 + (1 - pulse) * 1.1)
            ring_color = self.get_color(0.55 + pulse * 0.4, pal)
            self._visual_ring((cx, cy), burst,
                              tuple(int(c * (0.25 + pulse * 0.75)) for c in ring_color), max(1, h // 500))
        self._visual_logo((cx, cy), core * 0.86)

    def draw_mode_3_beat_explosion(self, fft_data, beat_detected=False):
        """Frameless, segmented spectrum with peak hold; no particles or white flashes.

        Keeps the existing mode interface and all five palettes. State is local to
        this draw method, so audio analysis, playlists and export stay untouched.
        """
        width, height = self.screen_width, self.screen_height
        bands = 64
        now = self._now()
        state = getattr(self, '_equalizer_state', None)
        if state is None or state['size'] != (width, height):
            state = self._equalizer_state = {
                'size': (width, height), 'last_time': now,
                'levels': np.zeros(bands), 'peaks': np.zeros(bands),
                'hold': np.zeros(bands), 'velocity': np.zeros(bands), 'pulse': 0.0,
                'glow': pygame.Surface((max(1, width // 4), max(1, height // 4)), pygame.SRCALPHA),
                'glow_full': pygame.Surface((width, height), pygame.SRCALPHA),
            }
        dt = min(0.1, max(1.0 / 240, now - state['last_time']))
        state['last_time'] = now

        spectrum = np.asarray(fft_data, dtype=float).ravel()
        spectrum = np.clip(np.nan_to_num(spectrum, nan=0.0, posinf=100.0, neginf=0.0), 0, 120)
        target = np.zeros(bands)
        if spectrum.size:
            # Log-spaced FFT bins give bass/mids room instead of using only the
            # first 100 bins. Works with the existing file AND live FFT arrays.
            edges = np.geomspace(2, spectrum.size + 1, bands + 1) - 1
            bins = np.arange(spectrum.size)
            for i in range(bands):
                first = min(spectrum.size - 1, int(edges[i]))
                last = min(spectrum.size, max(first + 1, int(edges[i + 1])))
                band = spectrum[first:last]
                value = (0.65 * np.mean(band) + 0.35 * np.max(band))
                if edges[i + 1] - edges[i] < 1:
                    value = np.interp((edges[i] + edges[i + 1]) * 0.5, bins, spectrum)
                target[i] = value / 100.0
        target = np.clip(target, 0, 1) ** 1.35
        levels = state['levels']
        response = np.where(target > levels, 0.035, 0.22)
        levels += (target - levels) * (1 - np.exp(-dt / response))

        peaks, hold, velocity = state['peaks'], state['hold'], state['velocity']
        rising = levels >= peaks
        hold[:] = np.where(rising, 0.24, np.maximum(0, hold - dt))
        velocity[:] = np.where(rising, 0, velocity + dt * 0.85)
        peaks[:] = np.where(rising, levels, np.maximum(levels, peaks - np.where(hold > 0, 0, velocity * dt)))
        state['pulse'] = 1.0 if beat_detected else state['pulse'] * math.exp(-dt * 7)
        pulse = state['pulse']

        margin = int(width * 0.075)
        chart_width = width - 2 * margin
        baseline = int(height * 0.71)
        max_height = max(1, int(height * 0.52))
        pitch = chart_width / bands
        bar_width = max(2, int(pitch * 0.73))
        step = max(4, int(height * 0.008))
        segment_height = max(2, step - max(1, step // 4))
        palette = self.palettes[self.color_palette_index]
        glow = state['glow']
        glow.fill((0, 0, 0, 0))
        gx, gy = glow.get_width() / width, glow.get_height() / height
        for i, level in enumerate(levels):
            if level < 0.006:
                continue
            x = margin + int((i + 0.5) * pitch - bar_width / 2)
            bar_height = max(1, int(level * max_height))
            color = self.get_color(0.45 + level * 0.45, palette)
            pygame.draw.rect(glow, (*color, int(30 + pulse * 22)),
                             (int((x - pitch * 0.25) * gx), int((baseline - bar_height) * gy),
                              max(1, int(pitch * 1.2 * gx)), max(1, int((bar_height + 10) * gy))))
        pygame.transform.smoothscale(glow, (width, height), state['glow_full'])
        self.screen.blit(state['glow_full'], (0, 0))

        # Compute the vertical gradient once per frame, not once per bar.
        colors, reflections = [], []
        for offset in range(0, max_height, step):
            fraction = offset / max_height
            raw = self.get_color(0.28 + fraction * 0.72, palette)
            brightness = 0.72 + fraction * 0.24 + pulse * 0.04
            color = tuple(int(c * brightness) for c in raw)
            colors.append(color)
            fade = 0.18 * max(0, 1 - offset / (height * 0.075)) ** 2
            reflections.append(tuple(min(255, base + int(c * fade))
                                     for c, base in zip(color, (10, 10, 20))))
        cap_color = self.get_color(0.95, palette)
        cap_color = tuple(min(255, int(c * 0.65 + 89)) for c in cap_color)
        for i, level in enumerate(levels):
            x = margin + int((i + 0.5) * pitch - bar_width / 2)
            bar_height = int(level * max_height)
            for j, offset in enumerate(range(0, bar_height, step)):
                segment = min(segment_height, bar_height - offset)
                pygame.draw.rect(self.screen, colors[j], (x, baseline - offset - segment, bar_width, segment))
                # A short fading reflection leaves space for the file title.
                if offset < height * 0.075:
                    pygame.draw.rect(self.screen, reflections[j], (x, baseline + 6 + offset, bar_width, segment))
            if peaks[i] > 0.012:
                cap_y = baseline - int(peaks[i] * max_height) - max(2, step // 3)
                pygame.draw.rect(self.screen, cap_color, (x, cap_y, bar_width, max(2, step // 3)))

    def draw_mode_4_matrix_rain(self, fft_data, beat_detected=False):
        levels, bass, mids, highs, pulse = self._visual_data(fft_data, beat_detected)
        w, h = self.screen_width, self.screen_height
        pal = self.palettes[self.color_palette_index]
        font_size = max(16, int(h * 0.022))
        cache = getattr(self, '_matrix_glyphs', None)
        if cache is None or cache['key'] != (font_size, pal):
            font = pygame.font.Font(None, font_size)
            color = self.get_color(0.78, pal)
            self._matrix_glyphs = cache = {'key': (font_size, pal), 'glyphs': {
                chr(code): font.render(chr(code), True, color) for code in range(33, 127)}}
        for column, drop in enumerate(self.matrix_drops):
            amp = levels[column % len(levels)]
            drop['y'] += drop['speed'] * (0.6 + bass + pulse * 0.35) * h / 800
            if drop['y'] > h + font_size * 20:
                drop['y'] = random.randint(-h // 2, -font_size)
                drop['speed'] = random.uniform(2, 8)
            if self.time % 11 == column % 11:
                drop['chars'][self.time // 11 % len(drop['chars'])] = chr(random.randint(33, 126))
            for j, char in enumerate(drop['chars'][:18]):
                y = drop['y'] - j * font_size
                if not 0 <= y < h:
                    continue
                glyph = cache['glyphs'][char]
                glyph.set_alpha(int((1 - j / 18) ** 1.5 * (85 + amp * 170)))
                self.screen.blit(glyph, (drop['x'], int(y)))
                if j == 0:
                    pygame.draw.rect(self.screen, (180, 225, 215), (drop['x'], int(y) + font_size - 3, max(2, font_size // 3), 2))

    def draw_mode_5_synthwave_grid(self, fft_data, beat_detected=False):
        """The author's original Synthwave Grid, kept authentic and extended
        with logo support on the pulsing retro sun."""
        bass, mids, _ = self.get_freq_bands(fft_data)
        pal = self.palettes[self.color_palette_index]
        cx, cy = self.screen_width // 2, int(self.screen_height * 0.55)

        # 1. Pulsierende Retro-Sonne
        sun_radius = int(90 + bass * 60 + (15 if beat_detected else 0))
        sun_color = self.get_color(0.8, pal)
        pygame.draw.circle(self.screen, sun_color, (cx, cy - 40), sun_radius)
        for i in range(1, 6):
            stripe_y = cy - 40 + int(sun_radius * (i / 6.0))
            pygame.draw.line(self.screen, (10, 10, 20), (cx - sun_radius, stripe_y), (cx + sun_radius, stripe_y), i * 2)

        # 2. Frequenz-Berge am Horizont
        points = [(0, cy)]
        num_peaks = 80
        for i in range(num_peaks):
            idx = int((i / num_peaks) * min(len(fft_data), 120))
            amp = fft_data[idx] if len(fft_data) > 0 else 0
            px = int((i / (num_peaks - 1)) * self.screen_width)
            center_mask = abs((i / num_peaks) - 0.5) * 2
            py = cy - int(amp * 1.2 * (0.3 + 0.7 * center_mask))
            points.append((px, py))
        points.append((self.screen_width, cy))
        pygame.draw.polygon(self.screen, (15, 15, 30), points)
        pygame.draw.lines(self.screen, self.get_color(0.9, pal), False, points[1:-1], 2)

        # 3. Bewegtes 3D-Grid am Boden
        grid_color = self.get_color(0.4 + mids * 0.5, pal)
        for i in range(-12, 13):
            end_x = cx + i * (self.screen_width // 6)
            pygame.draw.line(self.screen, grid_color, (cx + i * 15, cy), (end_x, self.screen_height), 1)

        speed = (self.time * 0.03) % 1.0
        for i in range(1, 15):
            z = (i + speed) / 15.0
            y = cy + int((z ** 2.5) * (self.screen_height - cy))
            if cy < y < self.screen_height:
                pygame.draw.line(self.screen, grid_color, (0, y), (self.screen_width, y), max(1, int(z * 3)))

        # 4. Logo auf der Sonne (nachladbar ueber die Logo-Oberflaeche)
        self._visual_logo((cx, cy - 40), sun_radius * 0.83)

    def draw_mode_6_cyber_plexus(self, fft_data, beat_detected=False):
        """The swarm now dances to the beat: every beat pulls the nodes toward a
        rotating constellation and flashes the mesh, between beats they drift free."""
        levels, bass, mids, highs, pulse = self._visual_data(fft_data, beat_detected)
        if not self.plexus_nodes:
            self.init_plexus()
        w, h = self.screen_width, self.screen_height
        pal = self.palettes[self.color_palette_index]
        reach = h * (0.18 + bass * 0.055)
        speed = 0.6 + bass * 1.7 + pulse * 0.5
        cx, cy = w * 0.5, h * 0.46
        # Beats and bass form the constellation, silence sets the swarm free again.
        form = min(1.0, pulse * 1.1 + bass * 0.55)
        count = max(1, len(self.plexus_nodes))
        for index, node in enumerate(self.plexus_nodes):
            ring = index % 3
            angle = index / count * math.tau * 3 + self.time * 0.0016 * (1.0 + ring * 0.35)
            target_r = h * (0.12 + ring * 0.115 + mids * 0.05)
            tx = cx + math.cos(angle) * target_r * 1.35
            ty = cy + math.sin(angle) * target_r
            node['x'] += (tx - node['x']) * 0.055 * form + node['vx'] * speed * w / 1200
            node['y'] += (ty - node['y']) * 0.055 * form + node['vy'] * speed * h / 800
            node['x'] %= w
            node['y'] %= h
        for i, a in enumerate(self.plexus_nodes):
            amp = levels[a['band'] % 96]
            jitter = pulse * h * 0.004
            pos = (int(a['x'] + math.sin(self.time * 0.21 + i) * jitter),
                   int(a['y'] + math.cos(self.time * 0.19 + i * 1.3) * jitter))
            for b in self.plexus_nodes[i + 1:]:
                distance = math.hypot(a['x'] - b['x'], a['y'] - b['y'])
                if distance < reach:
                    energy = (1 - distance / reach) * (0.25 + amp * 0.70 + pulse * 0.35)
                    color = self.get_color(0.4 + amp * 0.5, pal)
                    color = tuple(min(255, int(c * energy)) for c in color)
                    pygame.draw.aaline(self.screen, color, pos, (int(b['x']), int(b['y'])))
            color = self.get_color(0.55 + amp * 0.4, pal)
            r = max(2, int(h * (0.002 + amp * 0.003 + pulse * 0.0022)))
            pygame.draw.circle(self.screen, tuple(c // 5 for c in color), pos, r + 3)
            pygame.draw.circle(self.screen, color, pos, r)
            pygame.draw.circle(self.screen, (220, 235, 245), pos, 1)
        library = getattr(self, 'logos', None)
        if library is not None and library.enabled and library.image is not None:
            center = (w // 2, int(h * 0.46))
            radius = int(h * (0.085 + bass * 0.012))
            pygame.draw.circle(self.screen, (10, 10, 20), center, radius)
            self._visual_ring(center, radius, self.get_color(0.75, pal))
            self._visual_logo(center, radius * 0.92)

    def draw_mode_7_mirrored_equalizer(self, fft_data, beat_detected=False):
        """The approved equalizer reflected around its baseline: one spectrum in
        two mirrored directions, shared peak-hold caps and a glowing logo emblem.
        State is local to this method; audio, playlist and export stay untouched.
        """
        width, height = self.screen_width, self.screen_height
        bands = 64
        now = self._now()
        state = getattr(self, '_mirror_eq_state', None)
        if state is None or state['size'] != (width, height):
            state = self._mirror_eq_state = {
                'size': (width, height), 'last_time': now,
                'levels': np.zeros(bands), 'peaks': np.zeros(bands),
                'hold': np.zeros(bands), 'velocity': np.zeros(bands), 'pulse': 0.0,
            }
        dt = min(0.1, max(1.0 / 240, now - state['last_time']))
        state['last_time'] = now
        spectrum = np.asarray(fft_data, dtype=float).ravel()
        spectrum = np.clip(np.nan_to_num(spectrum, nan=0.0, posinf=100.0, neginf=0.0), 0, 120)
        target = np.zeros(bands)
        if spectrum.size:
            edges = np.geomspace(2, spectrum.size + 1, bands + 1) - 1
            bins = np.arange(spectrum.size)
            for i in range(bands):
                first = min(spectrum.size - 1, int(edges[i]))
                last = min(spectrum.size, max(first + 1, int(edges[i + 1])))
                band = spectrum[first:last]
                value = (0.65 * np.mean(band) + 0.35 * np.max(band))
                if edges[i + 1] - edges[i] < 1:
                    value = np.interp((edges[i] + edges[i + 1]) * 0.5, bins, spectrum)
                target[i] = value / 100.0
        target = np.clip(target, 0, 1) ** 1.35
        levels = state['levels']
        response = np.where(target > levels, 0.035, 0.22)
        levels += (target - levels) * (1 - np.exp(-dt / response))
        peaks, hold, velocity = state['peaks'], state['hold'], state['velocity']
        rising = levels >= peaks
        hold[:] = np.where(rising, 0.24, np.maximum(0, hold - dt))
        velocity[:] = np.where(rising, 0, velocity + dt * 0.85)
        peaks[:] = np.where(rising, levels, np.maximum(levels, peaks - np.where(hold > 0, 0, velocity * dt)))
        state['pulse'] = 1.0 if beat_detected else state['pulse'] * math.exp(-dt * 7)
        pulse = state['pulse']

        margin = int(width * 0.075)
        chart_width = width - 2 * margin
        baseline = int(height * 0.5)
        max_height = max(1, int(height * 0.30))
        pitch = chart_width / bands
        bar_width = max(2, int(pitch * 0.73))
        step = max(4, int(height * 0.008))
        segment_height = max(2, step - max(1, step // 4))
        palette = self.palettes[self.color_palette_index]
        colors = []
        for offset in range(0, max_height, step):
            fraction = offset / max_height
            raw = self.get_color(0.28 + fraction * 0.72, palette)
            brightness = 0.72 + fraction * 0.24 + pulse * 0.04
            colors.append(tuple(int(c * brightness) for c in raw))
        cap_color = self.get_color(0.95, palette)
        cap_color = tuple(min(255, int(c * 0.65 + 89)) for c in cap_color)
        cap_height = max(2, step // 3)
        for i, level in enumerate(levels):
            x = margin + int((i + 0.5) * pitch - bar_width / 2)
            bar_height = int(level * max_height)
            for j, offset in enumerate(range(0, bar_height, step)):
                segment = min(segment_height, bar_height - offset)
                pygame.draw.rect(self.screen, colors[j], (x, baseline - offset - segment, bar_width, segment))
                pygame.draw.rect(self.screen, colors[j], (x, baseline + offset, bar_width, segment))
            if peaks[i] > 0.012:
                peak_y = int(peaks[i] * max_height) + cap_height
                pygame.draw.rect(self.screen, cap_color, (x, baseline - peak_y, bar_width, cap_height))
                pygame.draw.rect(self.screen, cap_color, (x, baseline + peak_y - cap_height, bar_width, cap_height))
        line_color = self.get_color(0.55 + pulse * 0.35, palette)
        pygame.draw.line(self.screen, line_color, (margin, baseline), (width - margin, baseline), max(1, height // 640))
        center = (width // 2, baseline)
        radius = int(height * (0.075 + pulse * 0.012))
        pygame.draw.circle(self.screen, (10, 10, 20), center, radius)
        self._visual_ring(center, radius, self.get_color(0.75, palette))
        self._visual_logo(center, radius * 0.92)

    def draw_mode_8_joy_waves(self, fft_data, beat_detected=False):
        """The ordered joy ridges now really swing out: larger crests, per-row
        phase drift and bass-driven overshoot instead of a tidy staircase."""
        levels, bass, mids, highs, pulse = self._visual_data(fft_data, beat_detected)
        w, h = self.screen_width, self.screen_height
        self.wave_history.append(levels.copy() * np.hanning(len(levels)))
        pal = self.palettes[self.color_palette_index]
        history = list(self.wave_history)
        for row, wave in enumerate(history):
            depth = row / max(1, len(history) - 1)
            span = w * (0.42 + depth * 0.28)
            left = (w - span) / 2
            baseline = h * (0.22 + depth * 0.52)
            points = []
            for i, amp in enumerate(wave):
                u = i / (len(wave) - 1)
                ripple = math.sin(u * 11 + row * 0.47 + self.time * 0.032) * amp * h * 0.032
                swing = (math.sin(u * math.tau * (1.2 + row * 0.11) + self.time * 0.021 + row * 0.63)
                         * (bass * 0.8 + pulse * 0.7) * h * (0.035 + depth * 0.03))
                y = baseline - amp * h * (0.17 + depth * 0.22) - ripple - swing
                points.append((left + u * span, y))
            pygame.draw.polygon(self.screen, (10, 10, 20),
                                [(left, baseline + h * 0.025)] + points + [(left + span, baseline + h * 0.025)])
            color = self.get_color(0.35 + depth * 0.58, pal)
            color = tuple(int(c * (0.30 + depth * 0.70)) for c in color)
            if depth > 0.86:
                self._visual_stroke(points, color, max(1, h // 540))
            else:
                pygame.draw.aalines(self.screen, color, False, points)

    def update_particles(self):
        self.particles = [p for p in self.particles if p.update()]
        for particle in self.particles:
            particle.draw(self.screen)

    # ------------------------------------------------------------------ overlays
    def draw_title_overlay(self):
        """Song title + artist. Drawn BEFORE the export frame is grabbed, so it
        is part of the exported video. Nothing else is."""
        if not getattr(getattr(self, 'design', None), 'show_titles', True):
            return
        fp = self.file_processor
        if self.audio_mode != "file" or not fp.is_analyzed:
            return
        title, artist = self.get_track_labels()
        if not (title or artist):
            return
        size = max(24, self.screen_height // 22)
        key = (title, artist, size)
        if key != self._title_key:
            big, small = self.get_font(size, True), self.get_font(int(size * 0.7))
            def make(font, text, color):
                return (font.render(text, True, color), font.render(text, True, (0, 0, 0))) if text else None
            self._title_surfs = (make(big, title, (255, 255, 255)),
                                 make(small, artist, (200, 200, 210)))
            self._title_key = key
        pos = self._export_pos if getattr(self, '_export_pos', None) is not None else fp.get_position()
        alpha = int(255 * min(1.0, (pos if pos is not None else 1.0) / 1.0))  # 1s fade-in
        y = self.screen_height - int(self.screen_height * 0.12) - size * 2
        for surfs in self._title_surfs:
            if not surfs:
                continue
            main_s, shadow_s = surfs
            x = (self.screen_width - main_s.get_width()) // 2
            shadow_s.set_alpha(alpha // 2)
            main_s.set_alpha(alpha)
            self.screen.blit(shadow_s, (x + 2, y + 2))
            self.screen.blit(main_s, (x, y))
            y += main_s.get_height() + 4

    def draw_status_overlays(self):
        """REC indicator and notices. Drawn AFTER the export frame -> not in the video."""
        ex = self.export_manager
        if ex.status != self._last_export_status:
            self._last_export_status = ex.status
            if ex.status:
                self.notify(ex.status, 8)
        y = 10
        if ex.is_recording:
            secs = ex.frames / ex.fps
            if (self.time // 30) % 2 == 0:
                pygame.draw.circle(self.screen, (255, 40, 40), (self.screen_width // 2 - 60, y + 12), 9)
            txt = self.font.render(f"REC {int(secs // 60):02d}:{int(secs % 60):02d}", True, (255, 80, 80))
            self.screen.blit(txt, (self.screen_width // 2 - 45, y))
            y += 38
        elif ex.is_finalizing:
            txt = self.font.render("Export wird fertiggestellt ...", True, (255, 200, 80))
            self.screen.blit(txt, (self.screen_width // 2 - txt.get_width() // 2, y))
            y += 38
        if self.notice and time.time() < self.notice_until:
            txt = self.get_font(24).render(self.notice, True, (255, 255, 255))
            bg = pygame.Surface((txt.get_width() + 20, txt.get_height() + 10)); bg.set_alpha(160)
            self.screen.blit(bg, (self.screen_width // 2 - bg.get_width() // 2, y))
            self.screen.blit(txt, (self.screen_width // 2 - txt.get_width() // 2, y + 5))

    def draw_ui(self, audio_processor):
        current_fps = self.clock.get_fps()
        self.fps_history.append(current_fps)
        avg_fps = np.mean(self.fps_history) if self.fps_history else 0

        mode_text = f"Mode: {self.mode_names[self.mode]} | Palette: {self.palettes[self.color_palette_index]}"
        text = self.font.render(mode_text, True, (255, 255, 255))
        self.screen.blit(text, (10, 10))

        if self.settings.show_audio_info and audio_processor:
            beats, bpm = audio_processor.get_beat_stats()
            if self.audio_mode == "live":
                level, peak, sensitivity = audio_processor.current_level, audio_processor.peak_level, audio_processor.beat_sensitivity
            else:  # File Mode (values come from the main loop, no second read)
                level, peak, sensitivity = self.cur_level, self.cur_peak, 0.0
            self.ui.draw_audio_level_meter(level, peak, 10, 50)
            self.ui.draw_beat_info(beats, bpm, sensitivity, 10, 90)

        if self.settings.show_fps:
            fps_text = f"FPS: {avg_fps:.1f}"
            fps_surface = self.font.render(fps_text, True, (255, 255, 0))
            self.screen.blit(fps_surface, (10, self.screen_height - 96))

        fp = self.file_processor
        if fp.loading:
            loading_surf = self.font.render("Analysiere Audio...", True, (255, 255, 0))
            loading_rect = loading_surf.get_rect(center=(self.screen_width / 2, self.screen_height / 2))
            self.screen.blit(loading_surf, loading_rect)

        if not self.ui.show_settings and not self.ui.show_device_menu:
            if self.audio_mode == 'live':
                status = t("Live-Modus | Q/W: Beat-Empfindlichkeit")
            else:
                state = fp.playback_state.capitalize() if fp.is_analyzed else t("Lädt ...")
                i, n = fp.playlist_info()
                status = f"{t('Datei')} {i}/{n} ({state})"
            self.screen.blit(self.get_font(18).render(status, True, (200, 200, 200)), (10, self.screen_height - 70))
            if self._timeline_available():
                self.draw_timeline()

        if not self.export_manager.is_recording:
            names = dict(i18n.available())
            self.panel.draw(self.screen, self._action_enabled,
                            {'language': f"{t('Sprache')}: {names.get(i18n.current(), i18n.current())}"})

    # ------------------------------------------------------------------ export
    def export_sizes(self):
        return [self.display_screen.get_size(), (1920, 1080)]

    def request_export(self):
        if self.export_manager.is_finalizing:
            self.notify("Export wird noch fertiggestellt ...")
            return
        fp = self.file_processor
        if self.audio_mode != "file" or not fp.is_analyzed or fp.loading:
            self.notify("Export nur im File-Modus mit geladenem Track (A drücken).")
            return
        self.ui.show_settings = self.ui.show_device_menu = False
        self.export_selection = 0
        self.show_export_menu = True

    def draw_export_menu(self):
        if not self.show_export_menu:
            return
        w, h = self.display_screen.get_size()
        panel = pygame.Surface((min(620, w), 230))
        panel.fill((25, 25, 40))
        width, height = self.export_sizes()[0]
        lines = ["MP4-Export: Auflösung wählen",
                 f"1: Aktuelle Größe ({width} x {height})",
                 "2: Full HD (1920 x 1080)",
                 "Pfeile / 1 / 2: wählen | Enter: starten | Esc: abbrechen",
                 "Offline-Rendering: exakter Sync, dauert länger als der Song"]
        for i, line in enumerate(lines):
            selected = i == self.export_selection + 1
            color = (255, 210, 80) if selected else (230, 230, 240)
            text = self.get_font(20 if i >= 3 else 24).render(line, True, color)
            panel.blit(text, (16, 14 + i * 40))
        self.screen.blit(panel, ((w - panel.get_width()) // 2, (h - panel.get_height()) // 2))

    def set_render_target(self, surface):
        """Native export rendering; the OS window remains the preview, not the encoder source."""
        self.screen = surface
        self.screen_width, self.screen_height = surface.get_size()
        self.ui.screen = surface
        self.init_matrix()
        self.init_plexus()

    def _draw_modes(self):
        return [
            self.draw_mode_0_circular_bars,
            self.draw_mode_1_radial_equalizer,
            self.draw_mode_2_frequency_spiral,
            self.draw_mode_3_beat_explosion,
            self.draw_mode_4_matrix_rain,
            self.draw_mode_5_synthwave_grid,
            self.draw_mode_6_cyber_plexus,
            self.draw_mode_7_mirrored_equalizer,
            self.draw_mode_8_joy_waves,
        ]

    # [FIX] Sync/RAM: Offline-Export. Frame g zeigt exakt Sekunde g/60 des Songs, direkt aus der
    # Analyse. Keine Wiedergabe, kein Echtzeitdruck, keine Duplikate.
    def start_export(self, size=None):
        fp, ex = self.file_processor, self.export_manager
        if self.audio_mode != "file" or not fp.is_analyzed or fp.loading or not fp.playlist:
            self.notify("Export nur im File-Modus mit geladenem Track (A drücken).")
            return False
        window = self.display_screen
        size = tuple(size or window.get_size())
        try:
            target = pygame.Surface(size).convert() if size != window.get_size() else window
        except (pygame.error, MemoryError) as e:
            self.notify(f"Exportfläche konnte nicht angelegt werden: {e}")
            return False
        if not ex.start(*size):
            self.notify(ex.status)
            return False
        self.show_export_menu = False
        self.ui.show_settings = self.ui.show_device_menu = False
        start_index = fp.index
        tracks = list(fp.playlist[start_index:])
        saved_mode, saved_palette = self.mode, self.color_palette_index
        finished = errored = False
        try:
            fp.stop()                   # the mixer stays silent during the export
            self._export_abort = False
            self._visual_states = {}
            if target is not self.screen:
                self.set_render_target(target)
            finished = self._render_export(tracks)
        except Exception as e:          # a bug must not take the app down, the partial video is kept
            errored = True
            print(f"Export-Fehler: {e}")
            self.notify(f"Export-Fehler: {e}", 10)
        finally:
            self._virtual_now = None
            self._export_pos = None
            self._visual_states = {}
            ex.stop(natural_end=finished)
            if self.screen is not window:
                self.set_render_target(window)
            self.mode, self.color_palette_index = saved_mode, saved_palette
            fp.play_index(start_index, autoplay=False)   # back to the song the export started from
            self._seen_index = start_index
        if not finished and not errored and not ex.failed:
            self.notify("Export abgebrochen: das Video bis hierher wird gespeichert.", 8)
        return finished

    def _render_export(self, tracks):
        fp, ex = self.file_processor, self.export_manager
        grab = getattr(pygame.image, 'tobytes', None) or pygame.image.tostring
        modes = self._draw_modes()
        started = time.perf_counter()
        for number, path in enumerate(tracks, 1):
            name = os.path.basename(path)
            data, error = self._analyze_for_export(path, number, len(tracks))
            if self._export_abort:
                return False
            if data is None:
                self.notify(f"Übersprungen ({name}): {error}", 8)
                continue
            fp.load_for_export(data)
            if number > 1 and self.auto_chapter:
                self.mode = (self.mode + 1) % len(self.mode_names)
                self.color_palette_index = (self.color_palette_index + 1) % len(self.palettes)
            title, artist = self.get_track_labels()
            ex.begin_track(path, data['duration'], f"{artist} - {title}" if artist else title)
            first, stop = ex.track_frame_range()
            cursor = 0
            for frame in range(first, stop):
                self._export_pos = max(0.0, ex.frame_time(frame))
                self._virtual_now = frame / ex.fps
                fft, beat, cursor = lookup(data, self._export_pos, cursor)
                self._render_export_frame(modes, fft, beat)
                ex.write(grab(self.screen, 'RGB'), 1)
                self.time += 1
                if (frame - first) % EXPORT_PREVIEW_EVERY == 0:
                    if self._pump_export_events() or ex.failed:
                        return False
                    elapsed = max(time.perf_counter() - started, 1e-6)
                    seconds = ex.frames / ex.fps
                    done = (frame - first + 1) / max(1, stop - first)
                    self._show_export_progress([
                        f"Export Titel {number}/{len(tracks)}: {name[:48]}",
                        f"Titel {done:4.0%}  |  Video {int(seconds // 60):02d}:{int(seconds % 60):02d}"
                        f"  |  {seconds / elapsed:.2f}x Echtzeit",
                        "ESC = abbrechen (das Video bis hierher wird gespeichert)"])
        return True

    def _render_export_frame(self, modes, fft, beat):
        self.screen.fill(tuple(self.backgrounds.bg_color))
        self.backgrounds.draw(self.screen)
        modes[self.mode](fft, beat)
        self.update_particles()
        self.draw_title_overlay()

    def _analyze_for_export(self, path, number, total):
        """Runs the analysis in a worker thread so the window keeps answering. -> (data, error)"""
        fp = self.file_processor
        result = {}

        def task():
            try:
                result['data'] = fp.analysis_for(path, reuse_current=True)
            except Exception as e:
                result['error'] = e

        worker = threading.Thread(target=task, daemon=True)
        worker.start()
        while worker.is_alive():
            self._pump_export_events()
            self._show_export_progress([f"Titel {number}/{total}: Analyse läuft ...",
                                        os.path.basename(path)[:60],
                                        "ESC = abbrechen (greift nach der Analyse)"], preview=False)
            time.sleep(0.1)
        return result.get('data'), result.get('error')

    def _pump_export_events(self):
        """True once the user wants out (ESC/E/R or the window was closed)."""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.event.post(pygame.event.Event(pygame.QUIT))   # the main loop quits afterwards
                self._export_abort = True
            elif event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_e, pygame.K_r):
                self._export_abort = True
        return self._export_abort

    def _show_export_progress(self, lines, preview=True):
        window = self.display_screen
        if preview and self.screen is not window:
            self.present_preview()
        font = self.get_font(24)
        surfaces = [font.render(line, True, (235, 235, 245)) for line in lines]
        box = pygame.Surface((max(s.get_width() for s in surfaces) + 30,
                              sum(s.get_height() + 6 for s in surfaces) + 18))
        box.set_alpha(210)
        box.fill((20, 22, 34))
        window.blit(box, (10, 10))
        y = 19
        for surface in surfaces:
            window.blit(surface, (25, y))
            y += surface.get_height() + 6
        pygame.display.flip()

    def present_preview(self):
        """Letterbox the native export frame into the window. Circles stay
        circles: the 16:9 frame is never stretched onto the 3:2 window."""
        win_w, win_h = self.display_screen.get_size()
        src_w, src_h = self.screen.get_size()
        scale = min(win_w / max(1, src_w), win_h / max(1, src_h))
        size = (max(1, round(src_w * scale)), max(1, round(src_h * scale)))
        frame = pygame.transform.smoothscale(self.screen, size)
        self.display_screen.fill((0, 0, 0))
        self.display_screen.blit(frame, frame.get_rect(center=(win_w // 2, win_h // 2)))

    # ------------------------------------------------------------------ main loop
    def run(self):
        running = True
        fp = self.file_processor
        ex = self.export_manager

        draw_modes = self._draw_modes()

        print("🔥 AWESOME AUDIO VISUALIZER STARTED! 🔥")

        while running:
            menu_open = self.ui.show_settings or self.ui.show_device_menu
            recording = ex.is_recording
            for event in pygame.event.get():
                recording = ex.is_recording
                menu_open = self.ui.show_settings or self.ui.show_device_menu
                if event.type == pygame.QUIT:
                    running = False
                elif self.track_editor.opened:
                    action = self.track_editor.handle_event(event, self.display_screen.get_size(), self.read_text_clipboard)
                    if action == "applied":
                        self.notify("Titel und Mitwirkende für Anzeige/Export gespeichert.")
                elif self.logo_editor.opened:
                    action = self.logo_editor.handle_event(event, self.display_screen.get_size(), self.ask_logo_file)
                    if action in ("applied", "disabled"):
                        self.notify("Logo gespeichert." if action == "applied" else "Logo ausgeblendet.")
                elif (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and
                      not self.clean_mode and not recording and self._handle_panel_click(event.pos)):
                    pass
                elif (event.type == pygame.MOUSEWHEEL and not self.clean_mode and
                      self.panel.wheel(pygame.mouse.get_pos(), event.y, self.display_screen.get_size())):
                    pass
                elif self._timeline_event(event):
                    pass
                elif event.type == pygame.DROPFILE:
                    if not recording:
                        self.load_paths([event.file], append=bool(fp.playlist) and self.audio_mode == "file")
                elif event.type == pygame.KEYDOWN:
                    key = event.key
                    shift = bool(pygame.key.get_mods() & pygame.KMOD_SHIFT)
                    if self.show_export_menu:
                        if key in (pygame.K_ESCAPE, pygame.K_r, pygame.K_e):
                            self.show_export_menu = False
                        elif key in (pygame.K_1, pygame.K_KP1, pygame.K_UP, pygame.K_LEFT):
                            self.export_selection = 0
                        elif key in (pygame.K_2, pygame.K_KP2, pygame.K_DOWN, pygame.K_RIGHT):
                            self.export_selection = 1
                        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                            self.show_export_menu = False
                            self.start_export(self.export_sizes()[self.export_selection])
                        continue
                    if key == pygame.K_ESCAPE:
                        if menu_open: self.ui.show_settings = self.ui.show_device_menu = False
                        elif self.fullscreen: self.set_fullscreen(False)     # first ESC: leave fullscreen
                        else: running = False
                    elif key == pygame.K_TAB: self.ui.show_settings = not self.ui.show_settings; self.ui.show_device_menu = False
                    elif key == pygame.K_d and self.audio_mode == "live":
                        if not self.ui.show_device_menu:
                            self.device_manager.devices = self.device_manager.get_audio_devices()
                            self.ui.selected_menu_item = 0
                        self.ui.show_device_menu = not self.ui.show_device_menu
                        self.ui.show_settings = False
                    elif key == pygame.K_r: self.request_export()
                    elif key == pygame.K_SPACE and not menu_open: self.mode = (self.mode + 1) % len(self.mode_names)
                    elif key == pygame.K_c and not menu_open and shift: self.open_color_picker()
                    elif key == pygame.K_c and not menu_open: self.color_palette_index = (self.color_palette_index + 1) % len(self.palettes)
                    elif key == pygame.K_g:
                        self.open_logo_editor()
                    elif key == pygame.K_t and shift:
                        self.toggle_titles()
                    elif key == pygame.K_t:
                        self.open_track_editor()
                    elif key == pygame.K_u:
                        if self.logos.image is None:
                            self.notify("Kein Logo gesetzt (G = Logo waehlen).")
                        elif self.logos.enabled:
                            self.logos.disable()
                            self.notify("Logo ausgeblendet.")
                        else:
                            self.logos.enable()
                            self.notify("Logo sichtbar.")
                    elif key == pygame.K_x and shift:
                        self.backgrounds.set_enabled(not self.backgrounds.enabled)
                        self.notify("Hintergrund an." if self.backgrounds.enabled else "Hintergrund aus.")
                    elif key == pygame.K_x:
                        if recording: self.notify("Hintergrund-Menue bitte vor dem Export nutzen (E = Export stoppen).")
                        else: self.open_background_menu()
                    elif key == pygame.K_h: self.clean_mode = not self.clean_mode
                    elif key == pygame.K_m:
                        self.auto_chapter = not self.auto_chapter
                        self.notify("Kapitel-Look: " + ("an (jeder Song bekommt einen neuen Look)" if self.auto_chapter else "aus"))
                    elif key == pygame.K_f:
                        if recording: self.notify("Vollbild-Wechsel während des Exports nicht möglich.")
                        else: self.set_fullscreen(not self.fullscreen)
                    elif key == pygame.K_s: self.screenshot_manager.capture_and_save(self.screen)
                    elif key in (pygame.K_q, pygame.K_w) and self.audio_mode == "live":
                        change = -0.1 if key == pygame.K_q else 0.1
                        self.audio_processor.beat_sensitivity = np.clip(self.audio_processor.beat_sensitivity + change, 0.5, 3.0)
                    elif key == pygame.K_i: self.settings.show_fps = not self.settings.show_fps
                    elif key == pygame.K_o: self.settings.show_audio_info = not self.settings.show_audio_info
                    elif key == pygame.K_l:
                        if recording: self.notify("Während des Exports nicht möglich (E = Export stoppen).")
                        else:
                            fp.stop()
                            self.audio_mode = "live"
                            self.audio_processor.start_stream()
                            print("Switched to Live Mode.")
                    elif key == pygame.K_a:
                        if recording: self.notify("Während des Exports nicht möglich (E = Export stoppen).")
                        elif not fp.loading:
                            files = self.ask_files()
                            if files:
                                self.load_paths(files, append=shift and self.audio_mode == "file")
                    elif key == pygame.K_p and self.audio_mode == "file": fp.toggle_play_pause()
                    elif key == pygame.K_k and self.audio_mode == "file":
                        fp.stop()
                    elif key == pygame.K_n and self.audio_mode == "file":
                        if recording: self.notify("Überspringen während des Exports nicht möglich.")
                        elif not fp.next_track(): self.notify("Das war der letzte Titel.")
                    elif key == pygame.K_b and self.audio_mode == "file":
                        if recording: self.notify("Zurückspringen während des Exports nicht möglich.")
                        else: fp.prev_track()
                    elif self.ui.show_device_menu:
                        if key == pygame.K_UP: self.ui.selected_menu_item = max(0, self.ui.selected_menu_item - 1)
                        elif key == pygame.K_DOWN: self.ui.selected_menu_item = max(0, min(len(self.device_manager.devices) - 1, self.ui.selected_menu_item + 1))
                        elif key == pygame.K_RETURN:
                            if 0 <= self.ui.selected_menu_item < len(self.device_manager.devices):
                                new_idx = self.device_manager.devices[self.ui.selected_menu_item]['index']
                                self.audio_processor.change_device(new_idx); self.ui.show_device_menu = False

            # ---- audio source
            if self.audio_mode == "live":
                fft_data, beat_detected, _, _ = self.audio_processor.get_all_audio_data()
                if self.audio_processor.last_error != self._last_audio_error:
                    self._last_audio_error = self.audio_processor.last_error
                    if self._last_audio_error:
                        self.notify(self._last_audio_error, 12)
                active_processor = self.audio_processor
            else:
                fp.update()
                err = fp.pop_error()
                if err: self.notify(err, 8)
                fft_data, beat_detected, self.cur_level, self.cur_peak = fp.get_all_audio_data()
                active_processor = fp

                # chapter handling: a track (re)started at 0:00
                if fp.index != self._seen_index:
                    if self._seen_index != -1 and self.auto_chapter and fp.index >= 0:
                        self.mode = (self.mode + 1) % len(self.mode_names)
                        self.color_palette_index = (self.color_palette_index + 1) % len(self.palettes)
                    self._seen_index = fp.index

            # ---- draw: visuals + title
            self.screen.fill(tuple(self.backgrounds.bg_color))
            self.backgrounds.draw(self.screen)
            draw_modes[self.mode](fft_data, beat_detected)
            self.update_particles()
            self.draw_title_overlay()

            # ---- draw: everything below is for YOUR eyes only
            if not self.clean_mode:
                self.draw_ui(active_processor)
            current_device_idx = self.audio_processor.device_index if self.audio_processor else -1
            self.ui.draw_device_menu(self.device_manager.devices, current_device_idx, 50, 50)
            self.ui.draw_settings_overlay(self.settings, self.audio_processor)
            self.draw_status_overlays()
            self.draw_export_menu()
            self.logo_editor.draw(self.screen)
            self.track_editor.draw(self.screen)

            pygame.display.flip()
            self.clock.tick(60)
            self.time += 1

        # ---- shutdown: finish a running export first, so no file is lost
        if ex.is_recording:
            ex.stop()
        ex.wait()
        self.audio_processor.close()
        fp.stop()
        self.device_manager.close()
        pygame.quit()
        sys.exit()


def parse_cli(argv):
    """-> (language or None, paths). Accepts -en, -tr, --lang en and --lang=en."""
    language, paths, i = None, [], 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--lang" and i + 1 < len(argv):
            language, i = argv[i + 1], i + 1
        elif arg.startswith("--lang="):
            language = arg[7:]
        elif re.fullmatch(r"-[A-Za-z]{2,3}", arg) and not os.path.exists(arg):
            language = arg[1:]
        else:
            paths.append(arg)
        i += 1
    return language, paths


if __name__ == "__main__":
    # python main.py                      -> start in live mode
    # python main.py song1.mp3 folder/    -> start directly with a playlist
    # python main.py -en                  -> English for this start (-tr, --lang tr ...), the menu remembers your choice
    language, paths = parse_cli(sys.argv[1:])
    visualizer = HotVisualizer(start_paths=paths or None, language=language)
    visualizer.run()
