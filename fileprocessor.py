# -----------------------------------------------------------------------------
#  Awesome-Audio-Visualizer 1.1.0 by Volkan Sah
#  Copyright (c) 2024-2025 Volkan Sah
#  License:      AGPL-3.0-or-later (siehe LICENSE)
#  https://github.com/VolkanSah/Awesome-Audio-Visualizer
# -----------------------------------------------------------------------------
# 2. Audio FileProcessor: class FileProcessor  (playlist capable)
# File: fileprocessor.py
# -----------------------------------------------------------------------------
import bisect
import os
import re
import subprocess
import tempfile
import threading
import time

import numpy as np
import pygame
import librosa

from guard import guard

AUDIO_EXTS = ('.mp3', '.wav', '.ogg', '.flac', '.mp4', '.m4a')
NATIVE_EXTS = ('.mp3', '.wav', '.ogg', '.flac')  # playable by pygame directly

# [FIX] RAM: Analyse streamt in Chunks statt die ganze Datei auf einmal zu laden
N_FFT = 2048
HOP = 512              # beat tracker resolution (librosa default)
SPEC_STEP = 2          # every 2nd frame -> spectrogram hop 1024, as before
CHUNK_FRAMES = 2048    # even: keeps the SPEC_STEP raster aligned across chunks
READ_SECONDS = 10
DB_RANGE = 80.0
# [FIX] Schutz: ~0.4 GB RAM pro Stunde Audio. Länger = ablehnen statt System einfrieren.
MAX_SECONDS = 3 * 3600
MAX_DECODE_ERROR_BYTES = 32 * 1024   # FFmpeg-stderr; gute Datei = 0, stark beschädigt >> 20 KB
PROBE_TIMEOUT = 30
# [FIX] RAM: librosas Tempo-Schätzung (Tempogramm) braucht ~10 KB pro Frame -> 85 min = >4 GB
BEAT_SINGLE_MAX = int(8 * 60 * 44100 / HOP)    # bis 8 min wie bisher in einem Stück
BEAT_SEGMENT_FRAMES = int(4 * 60 * 44100 / HOP)


def media_file(path):
    """Playable audio file for any media input. Video containers (mp4/m4a)
    keep only their audio track, decoded once to a cached wav via FFmpeg."""
    if os.path.splitext(path)[1].lower() in NATIVE_EXTS:
        return path
    from decoder import extract_audio
    return extract_audio(path)



def _hms(seconds):
    seconds = int(seconds)
    return f"{seconds // 3600}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}"


# [FIX] Schutz: liest nur den Header, kein Audio
def _parse_duration(text):
    m = re.search(r'Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)', text)
    if not m:
        return None
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def probe_duration(path):
    """Seconds according to the container header, or None if it has none."""
    from decoder import resolve_ffmpeg
    try:
        result = subprocess.run([resolve_ffmpeg(), '-hide_banner', '-nostdin', '-i', path],
                                capture_output=True, text=True, errors='replace',
                                timeout=PROBE_TIMEOUT,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except subprocess.TimeoutExpired:
        raise RuntimeError("Datei defekt: Header nicht lesbar (Timeout)")
    return _parse_duration(result.stderr)


# [FIX] RAM: FFmpeg-Pipe liefert Mono-Blöcke, konstanter Speicher
def _pcm_blocks(path, sr, seconds=READ_SECONDS):
    """Streams any audio file as mono float32 blocks at `sr`. Memory stays
    constant no matter how long the file is."""
    from decoder import resolve_ffmpeg
    cmd = [resolve_ffmpeg(), '-v', 'error', '-nostdin', '-threads', '2', '-i', path, '-vn',
           '-ac', '1', '-ar', str(sr), '-f', 'f32le', 'pipe:1']
    block_bytes = int(sr * seconds) * 4
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0) | getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0)
    with tempfile.TemporaryFile() as err:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=err, creationflags=flags,
                                preexec_fn=(lambda: os.nice(10)) if os.name == 'posix' else None)
        guard.register(proc.pid)
        try:
            while True:
                raw = proc.stdout.read(block_bytes)
                if not raw:
                    break
                guard.check()
                if os.fstat(err.fileno()).st_size > MAX_DECODE_ERROR_BYTES:
                    raise RuntimeError("Datei defekt: zu viele Decode-Fehler")
                block = np.frombuffer(raw, dtype=np.float32, count=len(raw) // 4)
                if not np.isfinite(block).all():
                    block = np.nan_to_num(block, nan=0.0, posinf=0.0, neginf=0.0)
                yield block
            if proc.wait() != 0:
                err.seek(0)
                msg = err.read().decode('utf-8', 'replace').strip()[:200]
                raise RuntimeError(f"Datei defekt oder nicht lesbar: {msg}")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            proc.stdout.close()
            guard.unregister(proc.pid)


# [FIX] RAM: Chunk-Segmente, bitgleich zur Ganzsignal-STFT (center=True)
def _stft_segments(blocks, n_fft=N_FFT, hop=HOP, frames=CHUNK_FRAMES):
    """Yields (first_frame, segment) so that a center=False STFT of each
    segment equals the matching frames of a center=True (reflect-padded) STFT
    of the whole signal."""
    pad = n_fft // 2
    span = (frames - 1) * hop + n_fft
    buf = np.empty(0, dtype=np.float32)
    first_frame = 0
    started = False
    total = 0
    for block in blocks:
        total += len(block)
        buf = np.concatenate((buf, block))
        if not started:
            if len(buf) <= pad:
                continue
            buf = np.concatenate((buf[pad:0:-1], buf))
            started = True
        while len(buf) >= span:
            yield first_frame, buf[:span]
            buf = buf[frames * hop:]
            first_frame += frames
    if total < 2:
        raise ValueError("Audio ist leer")
    if started:
        buf = np.concatenate((buf, buf[-2:-pad - 2:-1]))
    else:
        buf = np.pad(buf, pad, mode='reflect')
    n = (len(buf) - n_fft) // hop + 1
    if n >= 1:
        yield first_frame, buf[:(n - 1) * hop + n_fft]


# [FIX] RAM: wie librosa.onset.onset_strength(S=mel_db.T, lag=1, max_size=1), aber blockweise
def _onset_envelope(mel_db, block=65536):
    n = len(mel_db)
    env = np.zeros(n, dtype=np.float32)
    pad = 1 + N_FFT // (2 * HOP)
    for a in range(0, max(n - pad, 0), block):
        b = min(a + block, n - pad)
        diff = mel_db[a + 1:b + 1].astype(np.float32) - mel_db[a:b].astype(np.float32)
        env[a + pad:b + pad] = np.maximum(diff, 0.0).mean(axis=1)
    return env


# [FIX] RAM: Beat-Tracking in 4-8-min-Segmenten, kurze Songs unverändert in einem Stück
def _beat_times(onset_env, sr):
    count = max(1, len(onset_env) // BEAT_SEGMENT_FRAMES) if len(onset_env) > BEAT_SINGLE_MAX else 1
    bounds = np.linspace(0, len(onset_env), count + 1).astype(int)
    beats = []
    for start, stop in zip(bounds[:-1], bounds[1:]):
        guard.check()
        _, frames = librosa.beat.beat_track(onset_envelope=onset_env[start:stop], sr=sr, hop_length=HOP)
        beats.append(np.asarray(frames, dtype=int) + start)
    return librosa.frames_to_time(np.concatenate(beats), sr=sr, hop_length=HOP)


# [FIX] RAM: Zusammenfügen ohne Peak aus Teilen + Ergebnis
def _join(parts):
    """Concatenates along axis 0 while releasing every part as it is copied
    (np.concatenate would hold parts and result at the same time)."""
    out = np.empty((sum(len(p) for p in parts),) + parts[0].shape[1:], dtype=parts[0].dtype)
    pos = 0
    while parts:
        part = parts.pop(0)
        out[pos:pos + len(part)] = part
        pos += len(part)
        del part
    return out


# [FIX] Sync: eine Regel für Wiedergabe und Offline-Export (Spalte + Beat zur Zeit t)
def lookup(data, t, beat_cursor):
    """Spectrum column and beat flag for second `t` of an analysed track.
    Returns (fft_data 0..100, is_beat, new_beat_cursor)."""
    spectrogram = data['log_spectrogram']
    frame = int(t * spectrogram.shape[1] / data['duration'])
    frame = min(max(0, frame), spectrogram.shape[1] - 1)
    fft_data = spectrogram[:, frame]
    fft_data = np.interp(fft_data, (fft_data.min(), fft_data.max()), (0, 100))
    beats = data['beat_times']
    is_beat = False
    if beat_cursor < len(beats) and t >= beats[beat_cursor]:
        is_beat = True
        beat_cursor += 1
    return fft_data, is_beat, beat_cursor


def collect_audio_files(paths):
    """Expands files and folders into a sorted list of playable audio files."""
    result = []
    for p in paths:
        if os.path.isdir(p):
            for root, _, files in os.walk(p):
                for name in sorted(files):
                    if name.lower().endswith(AUDIO_EXTS):
                        result.append(os.path.join(root, name))
        elif os.path.isfile(p) and p.lower().endswith(AUDIO_EXTS):
            result.append(p)
    return result


def read_tags(path):
    """Returns (title, artist). Uses mutagen if installed, else the file name
    ('Artist - Title.mp3' is understood)."""
    title = artist = ""
    try:
        import mutagen
        tags = mutagen.File(path, easy=True)
        if tags:
            title = (tags.get('title') or [''])[0]
            artist = (tags.get('artist') or [''])[0]
    except Exception:
        pass
    if not title:
        stem = os.path.splitext(os.path.basename(path))[0]
        if ' - ' in stem:
            a, t = stem.split(' - ', 1)
            artist = artist or a.strip()
            title = t.strip()
        else:
            title = stem
    return title.strip(), artist.strip()


class FileProcessor:
    def __init__(self):
        pygame.mixer.init()
        # playlist
        self.playlist = []
        self.index = -1
        # current track
        self.file_path = None
        self.title = ""
        self.artist = ""
        self.log_spectrogram = None
        self.beat_times = []
        self.duration = 0
        self.sr = 44100
        # state
        self.is_analyzed = False
        self.loading = False
        self.load_failed = False
        self.error_msg = ""
        self._pos_offset = 0.0           # [FIX] Vorspulen: get_pos() zählt ab dem Startpunkt
        self.playback_state = 'stopped'  # 'stopped', 'playing', 'paused'
        self.ended_all = False           # True when the last track ran out
        self.track_serial = 0            # +1 every time a track starts at 0:00
        self.beats_detected = 0
        self.beat_index = 0
        # background pre-analysis of the next track (no gap between songs)
        self._cache = {}
        self._cache_lock = threading.Lock()
        self._prefetch_path = None
        self._prefetch_thread = None

    # ------------------------------------------------------------ analysis
    # [FIX] RAM: ersetzt librosa.load + Ganzsignal-STFT (vorher bis ~6 GB bei 1 h)
    def _analyze(self, path):
        sr = self.sr
        header = probe_duration(path)
        if header is not None and header > MAX_SECONDS:
            raise ValueError(f"Datei zu lang ({_hms(header)}), Limit {_hms(MAX_SECONDS)}")
        cap = MAX_SECONDS * sr
        if header is not None:
            cap = min(cap, int((header * 1.05 + 30) * sr))
        source_path = media_file(path)
        with guard.watch():
            return self._analyze_stream(path, source_path, header, cap)

    def _analyze_stream(self, path, source_path, header, cap):
        sr = self.sr
        samples = [0]

        def blocks():
            source = _pcm_blocks(source_path, sr)
            try:
                for block in source:
                    samples[0] += len(block)
                    if samples[0] > cap:
                        raise ValueError("Datei defekt oder zu lang: mehr Audio als der Header meldet"
                                         if header is not None else
                                         f"Datei zu lang, Limit {_hms(MAX_SECONDS)}")
                    yield block
            finally:
                source.close()

        spec_parts, mel_parts = [], []
        for _, segment in _stft_segments(blocks()):
            started = time.perf_counter()
            guard.check()
            mag = np.abs(librosa.stft(segment, n_fft=N_FFT, hop_length=HOP, center=False))
            spec_db = librosa.amplitude_to_db(mag[:, ::SPEC_STEP], ref=1.0, top_db=None)
            spec_parts.append(np.ascontiguousarray(spec_db.T, dtype=np.float16))
            mel = librosa.feature.melspectrogram(S=mag ** 2, sr=sr, n_fft=N_FFT)
            mel_db = librosa.power_to_db(mel, ref=1.0, top_db=None)
            mel_parts.append(np.ascontiguousarray(mel_db.T, dtype=np.float16))
            del mag, spec_db, mel, mel_db
            guard.throttle(started)

        mel_db = _join(mel_parts)                      # (frames, 128) float16
        np.maximum(mel_db, np.float16(float(mel_db.max()) - DB_RANGE), out=mel_db)
        onset_env = _onset_envelope(mel_db)
        del mel_db
        beat_times = _beat_times(onset_env, sr)
        del onset_env
        guard.check()

        spec = _join(spec_parts)                       # (frames, bins) float16
        spec -= spec.max()
        np.maximum(spec, np.float16(-DB_RANGE), out=spec)

        title, artist = read_tags(path)
        return {'path': path, 'sr': sr, 'duration': samples[0] / sr, 'beat_times': beat_times,
                'log_spectrogram': spec.T, 'title': title, 'artist': artist}

    def _activate(self, data, autoplay):
        self.file_path = data['path']
        self.sr = data['sr']
        self.duration = data['duration']
        self.beat_times = data['beat_times']
        self.log_spectrogram = data['log_spectrogram']
        self.title = data['title']
        self.artist = data['artist']
        with guard.watch(stall=180):   # [FIX] Schutz: nativer MP3-Loader kann bei defekten Dateien blockieren
            pygame.mixer.music.load(media_file(data['path']))
        self.playback_state = 'stopped'
        self._pos_offset = 0.0
        self.is_analyzed = True
        self.loading = False
        if autoplay:
            self._play_from_start()
        self._start_prefetch()

    def _play_from_start(self):
        self.beat_index = 0
        self.beats_detected = 0
        self.ended_all = False
        self._pos_offset = 0.0
        pygame.mixer.music.play()
        self.playback_state = 'playing'
        self.track_serial += 1

    def _start_prefetch(self):
        nxt = self.index + 1
        if nxt >= len(self.playlist):
            return
        path = self.playlist[nxt]
        with self._cache_lock:
            if path in self._cache or self._prefetch_path == path:
                return
        self._prefetch_path = path

        def task():
            try:
                data = self._analyze(path)
                with self._cache_lock:
                    self._cache = {path: data}  # keep only one track in memory
            except Exception as e:
                print(f"Prefetch fehlgeschlagen ({os.path.basename(path)}): {e}")
            finally:
                self._prefetch_path = None

        self._prefetch_thread = threading.Thread(target=task, daemon=True)
        self._prefetch_thread.start()

    # ------------------------------------------------------------ playlist
    def set_playlist(self, paths, autoplay=True):
        """Replaces the playlist and starts the first track."""
        if self.loading:
            return False
        pygame.mixer.music.stop()
        self.playback_state = 'stopped'
        self.playlist = list(paths)
        with self._cache_lock:
            self._cache = {}
        return self.play_index(0, autoplay)

    def add_to_playlist(self, paths):
        old_len = len(self.playlist)
        self.playlist.extend(paths)
        if not self.playlist:
            return
        if old_len == 0:
            self.play_index(0, True)
        elif self.ended_all and not self.loading:   # list was finished -> continue
            self.play_index(old_len, True)
        elif not self.loading and self.index == old_len - 1:
            self._start_prefetch()

    def play_index(self, i, autoplay=True):
        if self.loading or not (0 <= i < len(self.playlist)):
            return False
        path = self.playlist[i]
        pygame.mixer.music.stop()
        self.playback_state = 'stopped'
        self.index = i
        self.is_analyzed = False
        self.load_failed = False
        self.loading = True

        def task():
            try:
                data = self.analysis_for(path)
                self._activate(data, autoplay)
            except Exception as e:
                self.error_msg = f"Fehler bei '{os.path.basename(path)}': {e}"
                print(self.error_msg)
                self.is_analyzed = False
                self.loading = False
                self.load_failed = True

        threading.Thread(target=task, daemon=True).start()
        return True

    # [FIX] Export: Analyse eines Titels ohne Wiedergabe
    def analysis_for(self, path, reuse_current=False):
        """Analysis of `path`: the loaded track, the prefetched one or a fresh run."""
        if reuse_current and self.is_analyzed and path == self.file_path and self.log_spectrogram is not None:
            return {'path': self.file_path, 'sr': self.sr, 'duration': self.duration,
                    'beat_times': self.beat_times, 'log_spectrogram': self.log_spectrogram,
                    'title': self.title, 'artist': self.artist}
        t = self._prefetch_thread
        if t is not None and self._prefetch_path == path and t.is_alive():
            t.join()                       # same track is being analysed already
        with self._cache_lock:
            data = self._cache.pop(path, None)
        if data is None:
            print(f"Lade und analysiere '{os.path.basename(path)}' ...")
            data = self._analyze(path)
        return data

    def load_for_export(self, data):
        """Makes `data` the current track for rendering; the mixer is not touched."""
        self.file_path = data['path']
        self.sr = data['sr']
        self.duration = data['duration']
        self.beat_times = data['beat_times']
        self.log_spectrogram = data['log_spectrogram']
        self.title = data['title']
        self.artist = data['artist']
        self.is_analyzed = True
        self.loading = False

    def next_track(self):
        if self.index + 1 < len(self.playlist):
            return self.play_index(self.index + 1, True)
        return False

    def prev_track(self):
        pos = self.get_position()
        if self.index <= 0 or (pos is not None and pos > 3.0):
            self.restart_track()
        else:
            self.play_index(self.index - 1, True)

    def restart_track(self):
        """Plays the current track from 0:00 (used by export)."""
        if not self.is_analyzed or self.loading:
            return
        pygame.mixer.music.stop()
        self._play_from_start()

    def update(self):
        """Call once per frame: handles track end -> next track."""
        if self.load_failed:
            self.load_failed = False
            if self.index + 1 < len(self.playlist):
                self.play_index(self.index + 1, True)
            else:
                self.playback_state = 'stopped'
                self.ended_all = True
            return
        if (self.playback_state == 'playing' and not self.loading
                and not pygame.mixer.music.get_busy()):
            self.playback_state = 'stopped'
            if self.index + 1 < len(self.playlist):
                self.play_index(self.index + 1, True)
            else:
                self.ended_all = True

    def pop_error(self):
        msg, self.error_msg = self.error_msg, ""
        return msg

    def playlist_info(self):
        return self.index + 1, len(self.playlist)

    # ------------------------------------------------------------ playback
    def toggle_play_pause(self):
        if not self.is_analyzed:
            return
        if self.playback_state == 'playing':
            pygame.mixer.music.pause()
            self.playback_state = 'paused'
        elif self.playback_state == 'paused':
            pygame.mixer.music.unpause()
            self.playback_state = 'playing'
        elif self.playback_state == 'stopped':
            self._play_from_start()

    def stop(self):
        """Stops playback (P starts the current track again from the start)."""
        if not self.is_analyzed:
            return
        pygame.mixer.music.stop()
        self.playback_state = 'stopped'
        self._pos_offset = 0.0

    def get_position(self):
        """Seconds since the track started (pause not counted) or None."""
        if self.playback_state in ('playing', 'paused') and self.is_analyzed:
            ms = pygame.mixer.music.get_pos()
            if ms >= 0:
                return min(ms / 1000.0 + self._pos_offset, self.duration)
        return None

    # [FIX] Vorspulen: Musikbalken in der UI
    def seek(self, seconds):
        """Jumps inside the current track. True on success; if the format cannot seek the
        track keeps playing from where it was (or restarts) and error_msg says why."""
        if not self.is_analyzed or self.loading or self.duration <= 0:
            return False
        seconds = min(max(0.0, float(seconds)), max(0.0, self.duration - 0.1))
        was_paused = self.playback_state == 'paused'
        try:
            pygame.mixer.music.play(start=seconds)
        except (pygame.error, NotImplementedError) as exc:
            self.error_msg = f"Vorspulen nicht möglich: {exc}"
            if not pygame.mixer.music.get_busy() and not was_paused:
                self._play_from_start()
            return False
        if was_paused:
            pygame.mixer.music.pause()
        self._pos_offset = seconds
        self.beat_index = bisect.bisect_left(self.beat_times, seconds)
        self.ended_all = False
        self.playback_state = 'paused' if was_paused else 'playing'
        return True

    def get_all_audio_data(self):
        if not self.is_analyzed or self.log_spectrogram is None:
            return np.zeros(1024), False, 0, 0
        if self.playback_state != 'playing' or self.duration == 0:
            return np.zeros(self.log_spectrogram.shape[0]), False, 0, 0

        current_time = max(pygame.mixer.music.get_pos(), 0) / 1000.0 + self._pos_offset
        data = {'log_spectrogram': self.log_spectrogram, 'duration': self.duration,
                'beat_times': self.beat_times}
        fft_data, is_beat, cursor = lookup(data, current_time, self.beat_index)
        if is_beat:
            self.beats_detected += 1
        self.beat_index = cursor
        return fft_data, is_beat, np.mean(fft_data), np.max(fft_data)

    def get_beat_stats(self):
        pos = self.get_position()
        if pos and pos > 0 and self.beats_detected > 0:
            bpm = self.beats_detected / (pos / 60)
        else:
            bpm = 0
        return self.beats_detected, int(bpm)
