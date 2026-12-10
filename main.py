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
import colorsys
from collections import deque
import time
import tkinter as tk
from tkinter import filedialog

# -----------------------------------------------------------------------------
# import dependence
# -----------------------------------------------------------------------------
from audio import AudioDeviceManager, AudioProcessor            # live input
from fileprocessor import FileProcessor, collect_audio_files    # files + playlist
from mui import SettingsManager, UIManager, ScreenshotManager   # UI helpers
from visual_assets import LogoLibrary
from logo_ui import LogoEditor
from track_labels import TrackLabels, TrackLabelEditor
from particle import Particle                                   # beat explosion
from exporter import ExportManager                              # mp4 export
# -----------------------------------------------------------------------------
# 5. Main Visualizer Class - class HotVisualizer in main.py (this file!)
# -----------------------------------------------------------------------------
FONT_NAMES = "segoeui,arial,malgungothic,msgothic,microsoftyahei,notosanscjk,dejavusans"


class HotVisualizer:
    def __init__(self, width=1200, height=800, start_paths=None):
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
            "Synthwave Grid Classic",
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
        self._seen_serial = 0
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

    def logo_button_rect(self):
        return pygame.Rect(self.screen_width - 112, 45, 100, 30)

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

    def track_button_rect(self):
        return pygame.Rect(self.screen_width - 112, 82, 100, 30)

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

    def _visual_data(self, fft_data, beat=False):
        """Shared visual-only smoothing; never changes the audio analysis pipeline."""
        data = np.asarray(fft_data, dtype=float).ravel()
        data = np.clip(np.nan_to_num(data, nan=0, posinf=100, neginf=0), 0, 120)
        now = time.perf_counter()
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
        now = time.perf_counter()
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
        now = time.perf_counter()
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
        """Your sun + audio mountains + moving perspective grid, carefully refined.
        V5 refresh: the whole scenery vibrates with the bass and bold foreground
        swells roll in front of the street. Sun, stripes and road stay the heroes."""
        levels, bass, mids, highs, pulse = self._visual_data(fft_data, beat_detected)
        w, h = self.screen_width, self.screen_height
        # Bass vibration lives in the sky: the sun pulses with the bass while the
        # ground, street and grid stay dead steady (no messy moving floor).
        shake = min(1.0, bass * 0.75 + pulse * 0.55)
        sun_dx = math.sin(self.time * 0.31) * shake * h * 0.011
        sun_dy = math.cos(self.time * 0.43) * shake * h * 0.008
        cx, horizon = w // 2, int(h * 0.56)
        pal = self.palettes[self.color_palette_index]
        themes = {
            'fire': ((255, 225, 120), (255, 65, 125), (242, 52, 160), (100, 199, 255)),
            'electric': ((145, 255, 234), (50, 109, 246), (66, 195, 255), (170, 120, 255)),
            'ocean': ((172, 255, 231), (35, 154, 195), (27, 194, 191), (87, 158, 234)),
            'rainbow': ((255, 221, 123), (245, 85, 167), (160, 87, 255), (66, 218, 237)),
            'neon': ((255, 190, 237), (158, 67, 242), (222, 72, 255), (89, 228, 245)),
        }
        top, bottom, grid, ridge = themes[pal]
        radius = max(12, int(h * (0.15 + bass * 0.025 + pulse * 0.005)) // 4 * 4)
        sun_x = cx + int(sun_dx)
        sun_y = int(h * 0.37 + sun_dy)
        cache = getattr(self, '_synth_suns', None)
        if cache is None:
            cache = self._synth_suns = {}
        key = (radius, pal)
        if key not in cache:
            if len(cache) >= 12:
                cache.pop(next(iter(cache)))
            sun = pygame.Surface((radius * 2 + 2, radius * 2 + 2), pygame.SRCALPHA)
            for y in range(radius * 2):
                u = y / (radius * 2)
                color = tuple(int(a * (1 - u) + b * u) for a, b in zip(top, bottom))
                half = int(math.sqrt(max(0, radius ** 2 - (y - radius) ** 2)))
                pygame.draw.line(sun, color, (radius - half, y), (radius + half, y))
            for stripe in range(6):
                y = int(radius * (0.98 + stripe * 0.155))
                pygame.draw.rect(sun, (0, 0, 0, 0), (0, y, radius * 2 + 2, max(2, int(radius * (0.014 + stripe * 0.014)))))
            cache[key] = sun
        # Thin orbital halo, not a frame; the original striped sun remains the hero.
        halo_color = tuple(int(c * 0.22) for c in bottom)
        pygame.draw.circle(self.screen, halo_color, (sun_x, sun_y), radius + max(5, h // 80), 1)
        self.screen.blit(cache[key], (sun_x - radius, sun_y - radius))
        self._visual_logo((sun_x, sun_y), radius * 0.83)
        # Two ridgelines give depth while still being driven by the frequency data.
        for layer in range(2):
            points = []
            for i in range(96):
                u = i / 95
                amp = levels[i if layer else 95 - i]
                profile = 0.25 + 0.75 * abs(2 * u - 1) ** 0.65
                y = horizon - h * ((0.035 if layer == 0 else 0.015) + amp * (0.15 if layer == 0 else 0.11) * profile)
                points.append((int(u * w), int(y)))
            fill = (17, 18, 35) if layer == 0 else (10, 10, 22)
            pygame.draw.polygon(self.screen, fill, [(0, horizon)] + points + [(w, horizon)])
            color = tuple(int(c * (0.35 if layer == 0 else 0.80)) for c in ridge)
            pygame.draw.aalines(self.screen, color, False, points)
        # Stable vanishing point + scrolling nonlinear cross-lines: the original idea.
        pygame.draw.line(self.screen, tuple(int(c * 0.65) for c in grid), (0, horizon), (w, horizon), 1)
        for i in range(-16, 17):
            end_x = cx + i * w / 11
            pygame.draw.aaline(self.screen, tuple(int(c * (0.32 + mids * 0.4)) for c in grid),
                               (cx + i * w / 130, horizon), (int(end_x), h))
        phase = (self.time * 0.010) % 1
        for i in range(19):
            z = (i + phase) / 19
            y = horizon + int(z ** 2.5 * (h - horizon))
            color = tuple(int(c * (0.14 + z * 0.65 + pulse * 0.06)) for c in grid)
            pygame.draw.line(self.screen, color, (0, y), (w, y), max(1, int(z * h / 450)))
        # Quiet central runway highlights perspective without covering the mountains.
        for sign in (-1, 1):
            pygame.draw.aaline(self.screen, tuple(int(c * 0.75) for c in ridge),
                               (cx + sign * w * 0.015, horizon), (cx + sign * w * 0.22, h))
        # Three foreground swells close to the viewer: they swing out hard on bass
        # and sit well in front of the street that runs into the sunset.
        for layer, (base_y, swing_gain, speed, width) in enumerate((
                (h * 0.775, 0.050, 0.030, max(2, h // 430)),
                (h * 0.865, 0.078, 0.042, max(2, h // 370)),
                (h * 0.955, 0.105, 0.055, max(3, h // 300)))):
            points = []
            for i in range(129):
                u = i / 128
                swing = (bass * 1.25 + pulse * 0.5) * h * swing_gain
                wave = (math.sin(u * math.tau * (1.4 + layer * 0.55) + self.time * speed + layer * 1.7) * 0.62
                        + math.sin(u * math.tau * (2.3 + layer) - self.time * speed * 1.6) * 0.38)
                y = base_y - wave * swing - levels[min(95, int(u * 95))] * h * 0.02
                points.append((int(u * w), int(y)))
            color = tuple(min(255, int(c * (0.42 + layer * 0.26 + pulse * 0.10))) for c in ridge)
            lower = [(x, y + h * (0.012 + layer * 0.007)) for x, y in points]
            pygame.draw.polygon(self.screen, tuple(int(c * 0.35) for c in color), points + lower[::-1])
            self._visual_stroke(points, color, width)

    def draw_mode_6_synthwave_classic(self, fft_data, beat_detected=False):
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

    def draw_mode_7_cyber_plexus(self, fft_data, beat_detected=False):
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

    def draw_mode_8_mirrored_equalizer(self, fft_data, beat_detected=False):
        """The approved equalizer reflected around its baseline: one spectrum in
        two mirrored directions, shared peak-hold caps and a glowing logo emblem.
        State is local to this method; audio, playlist and export stay untouched.
        """
        width, height = self.screen_width, self.screen_height
        bands = 64
        now = time.perf_counter()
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

    def draw_mode_9_joy_waves(self, fft_data, beat_detected=False):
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
        pos = fp.get_position()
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
            self.screen.blit(fps_surface, (self.screen_width - 120, 10))

        fp = self.file_processor
        if fp.loading:
            loading_surf = self.font.render("Analysiere Audio...", True, (255, 255, 0))
            loading_rect = loading_surf.get_rect(center=(self.screen_width / 2, self.screen_height / 2))
            self.screen.blit(loading_surf, loading_rect)

        if not self.ui.show_settings and not self.ui.show_device_menu:
            controls1 = "TAB: Settings | SPACE: Mode | C: Colors | S: Screenshot | F: Fullscreen | H: Clean | G: Logo | T: Titel | ESC: Exit"
            text1 = pygame.font.Font(None, 20).render(controls1, True, (200, 200, 200))
            self.screen.blit(text1, (10, self.screen_height - 45))

            if self.audio_mode == 'live':
                controls2 = "MODE: Live | A: Load files | D: Devices | Q/W: Beat Sens."
            else:
                state = fp.playback_state.capitalize() if fp.is_analyzed else "Loading..."
                i, n = fp.playlist_info()
                chap = "on" if self.auto_chapter else "off"
                controls2 = (f"FILE {i}/{n} ({state}) | L: Live | A/Shift+A: Load/Add | P: Play/Pause | K: Stop | "
                             f"N/B: Next/Prev | M: Chapter look ({chap}) | R: Export")
            text2 = pygame.font.Font(None, 20).render(controls2, True, (200, 200, 200))
            self.screen.blit(text2, (10, self.screen_height - 25))

        if not self.export_manager.is_recording:
            button = self.logo_button_rect()
            pygame.draw.rect(self.screen, (35, 48, 65), button, border_radius=5)
            label = self.get_font(17).render("Logo ...", True, (150, 235, 225))
            self.screen.blit(label, label.get_rect(center=button.center))
            if self.audio_mode == "file" and fp.is_analyzed and not fp.loading:
                button = self.track_button_rect()
                pygame.draw.rect(self.screen, (35, 48, 65), button, border_radius=5)
                label = self.get_font(17).render("Titel ...", True, (150, 235, 225))
                self.screen.blit(label, label.get_rect(center=button.center))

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
        panel = pygame.Surface((min(620, w), 190))
        panel.fill((25, 25, 40))
        width, height = self.export_sizes()[0]
        lines = ["MP4-Export: Auflösung wählen",
                 f"1: Aktuelle Größe ({width} x {height})",
                 "2: Full HD (1920 x 1080)",
                 "Pfeile / 1 / 2: wählen | Enter: starten | Esc: abbrechen"]
        for i, line in enumerate(lines):
            selected = i == self.export_selection + 1
            color = (255, 210, 80) if selected else (230, 230, 240)
            text = self.get_font(20 if i == 3 else 24).render(line, True, color)
            panel.blit(text, (16, 14 + i * 40))
        self.screen.blit(panel, ((w - panel.get_width()) // 2, (h - panel.get_height()) // 2))

    def set_render_target(self, surface):
        """Native export rendering; the OS window remains the preview, not the encoder source."""
        self.screen = surface
        self.screen_width, self.screen_height = surface.get_size()
        self.ui.screen = surface
        self.init_matrix()
        self.init_plexus()

    def start_export(self, size=None):
        fp = self.file_processor
        ex = self.export_manager
        if self.audio_mode != "file" or not fp.is_analyzed or fp.loading:
            self.notify("Export nur im File-Modus mit geladenem Track (A drücken).")
            return
        if self.ui.show_settings or self.ui.show_device_menu:
            self.ui.show_settings = self.ui.show_device_menu = False
        size = size or self.display_screen.get_size()
        try:
            target = pygame.Surface(size).convert() if size != self.display_screen.get_size() else self.display_screen
        except (pygame.error, MemoryError) as e:
            self.notify(f"Exportfläche konnte nicht angelegt werden: {e}")
            return
        if not ex.start(*size):
            self.notify(ex.status)
            return
        self.show_export_menu = False
        if target is not self.screen:
            self.set_render_target(target)
        fp.restart_track()   # export always starts at 0:00 of the current song
        self.notify("Export läuft: ab jetzt wird die Playlist bis zum Ende aufgenommen (E/R = stoppen)")

    def stop_export(self, natural_end=False):
        if self.export_manager.is_recording:
            self.export_manager.stop(natural_end)
            if self.screen is not self.display_screen:
                self.set_render_target(self.display_screen)

    def grab_export_frame(self):
        ex, fp = self.export_manager, self.file_processor
        if not ex.is_recording:
            return
        if self.screen.get_size() != ex.size:
            self.notify("Fenstergröße geändert - Export gestoppt")
            self.stop_export()
            return
        n = ex.frames_due(fp.get_position())
        if n > 0:
            grab = getattr(pygame.image, 'tobytes', None) or pygame.image.tostring
            ex.write(grab(self.screen, 'RGB'), n)

    # ------------------------------------------------------------------ main loop
    def run(self):
        running = True
        fullscreen = False
        fp = self.file_processor
        ex = self.export_manager

        draw_modes = [
            self.draw_mode_0_circular_bars,
            self.draw_mode_1_radial_equalizer,
            self.draw_mode_2_frequency_spiral,
            self.draw_mode_3_beat_explosion,
            self.draw_mode_4_matrix_rain,
            self.draw_mode_5_synthwave_grid,
            self.draw_mode_6_synthwave_classic,
            self.draw_mode_7_cyber_plexus,
            self.draw_mode_8_mirrored_equalizer,
            self.draw_mode_9_joy_waves,
        ]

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
                      not self.clean_mode and not recording and self.logo_button_rect().collidepoint(event.pos)):
                    self.open_logo_editor()
                elif (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and
                      not self.clean_mode and not recording and self.track_button_rect().collidepoint(event.pos)):
                    self.open_track_editor()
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
                            self.start_export(self.export_sizes()[self.export_selection])
                        continue
                    if key == pygame.K_ESCAPE:
                        if menu_open: self.ui.show_settings = self.ui.show_device_menu = False
                        else: running = False
                    elif key == pygame.K_TAB: self.ui.show_settings = not self.ui.show_settings; self.ui.show_device_menu = False
                    elif key == pygame.K_d and self.audio_mode == "live":
                        if not self.ui.show_device_menu:
                            self.device_manager.devices = self.device_manager.get_audio_devices()
                            self.ui.selected_menu_item = 0
                        self.ui.show_device_menu = not self.ui.show_device_menu
                        self.ui.show_settings = False
                    elif key == pygame.K_r:
                        if recording: self.stop_export()
                        else: self.request_export()
                    elif key == pygame.K_e: self.stop_export()
                    elif key == pygame.K_SPACE and not menu_open: self.mode = (self.mode + 1) % len(self.mode_names)
                    elif key == pygame.K_c and not menu_open: self.color_palette_index = (self.color_palette_index + 1) % len(self.palettes)
                    elif key == pygame.K_g:
                        self.open_logo_editor()
                    elif key == pygame.K_t:
                        self.open_track_editor()
                    elif key == pygame.K_h: self.clean_mode = not self.clean_mode
                    elif key == pygame.K_m:
                        self.auto_chapter = not self.auto_chapter
                        self.notify("Kapitel-Look: " + ("an (jeder Song bekommt einen neuen Look)" if self.auto_chapter else "aus"))
                    elif key == pygame.K_f:
                        if recording: self.notify("Vollbild-Wechsel während des Exports nicht möglich.")
                        else:
                            fullscreen = not fullscreen
                            self.screen = pygame.display.set_mode((0, 0) if fullscreen else (1200, 800), pygame.FULLSCREEN if fullscreen else 0)
                            self.display_screen = self.screen
                            self.screen_width, self.screen_height = self.screen.get_size()
                            self.ui.screen = self.screen
                            self.init_matrix()
                            self.init_plexus()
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
                        self.stop_export()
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
                if fp.track_serial != self._seen_serial:
                    self._seen_serial = fp.track_serial
                    if ex.is_recording and fp.is_analyzed:
                        title, artist = self.get_track_labels()
                        label = f"{artist} - {title}" if artist else title
                        ex.begin_track(fp.file_path, fp.duration, label)
                if ex.is_recording and fp.ended_all:
                    self.stop_export(natural_end=True)

            # ---- draw: visuals + title (these two end up in the export)
            self.screen.fill((10, 10, 20))
            draw_modes[self.mode](fft_data, beat_detected)
            self.update_particles()
            self.draw_title_overlay()

            self.grab_export_frame()   # <- video frame = visuals + title only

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

            if self.screen is not self.display_screen:
                pygame.transform.smoothscale(self.screen, self.display_screen.get_size(), self.display_screen)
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


if __name__ == "__main__":
    # python main.py                      -> start in live mode
    # python main.py song1.mp3 folder/    -> start directly with a playlist
    visualizer = HotVisualizer(start_paths=sys.argv[1:] or None)
    visualizer.run()
