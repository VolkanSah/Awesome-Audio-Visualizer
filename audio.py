# -----------------------------------------------------------------------------
#  Awesome-Audio-Visualizer 1.1.0 by Volkan Sah
#  1. Audio Component:  class AudioDeviceManager, AudioProcessor 
#  File: audio.py
# -----------------------------------------------------------------------------
#  Copyright (c) 2024-2025 Volkan Sah
#  License:      AGPL-3.0-or-later (siehe LICENSE)
#  https://github.com/VolkanSah/Awesome-Audio-Visualizer
# -----------------------------------------------------------------------------
import pyaudio
import numpy as np
import time

from collections import deque
from decoder import get_live_audio_config, get_live_input_format

class AudioDeviceManager:
    def __init__(self):
        self.p = pyaudio.PyAudio()
        self.devices = self.get_audio_devices()

    def get_audio_devices(self):
        """Fetches all available audio input devices."""
        return get_live_audio_config(self.p)['devices']

    def get_default_device(self):
        """Returns a current capture index, not an index from a different backend."""
        return get_live_audio_config(self.p)['default_input_index']

    def close(self):
        self.p.terminate()

class AudioProcessor:
    def __init__(self, device_index=None, chunk_size=2048, format=pyaudio.paInt16, channels=1, rate=44100):
        self.chunk_size = chunk_size
        self.format = format
        self.channels = channels
        self.rate = rate
        self.device_index = device_index
        self.last_error = ""
        
        self.p = pyaudio.PyAudio()
        self.stream = None
        self.is_active = False
        
        # Audio analysis state
        self.fft_history = deque(maxlen=10)
        self.bass_history = deque(maxlen=5)
        self.beat_sensitivity = 1.5
        
        # UI stats
        self.current_level = 0
        self.peak_level = 0
        self.beats_detected = 0
        self.last_beat_time = 0
        
        self.start_stream()

    def start_stream(self):
        """Starts or restarts the audio stream."""
        self.stop()
        self.last_error = ""
        try:
            info = get_live_input_format(
                self.p, self.device_index, self.format, self.rate, self.channels)
            self.device_index = info['index']
            self.rate, self.channels = info['rate'], info['channels']
            self.stream = self.p.open(
                format=self.format,
                channels=self.channels,
                rate=self.rate,
                input=True,
                input_device_index=self.device_index,
                frames_per_buffer=self.chunk_size
            )
            self.fft_history.clear()
            self.bass_history.clear()
            self.is_active = True
            print(f"Audio stream: {info['name']} ({self.rate} Hz, {self.channels} ch)")
        except Exception as e:
            self.stop()
            self.last_error = (f"Live-Audio konnte nicht gestartet werden: {e}. "
                               "D: Eingang wählen, L: erneut versuchen. "
                               "Windows: Mikrofonzugriff für Desktop-Apps prüfen.")
            print(self.last_error)
        return self.is_active

    def change_device(self, device_index):
        """Changes the audio input device."""
        self.device_index = device_index
        return self.start_stream()

    def get_all_audio_data(self):
        if not self.is_active or not self.stream:
            return np.zeros(self.chunk_size // 2), False, 0, 0
        
        try:
            data = self.stream.read(self.chunk_size, exception_on_overflow=False)
            # Convert BEFORE squaring (int16 multiplication otherwise overflows).
            dtype, scale = {
                pyaudio.paInt16: (np.int16, 1.0),
                pyaudio.paInt32: (np.int32, 32768.0 / 2147483648.0),
                pyaudio.paFloat32: (np.float32, 32768.0),
                pyaudio.paInt8: (np.int8, 256.0),
                pyaudio.paUInt8: (np.uint8, 256.0),
            }.get(self.format, (None, None))
            if dtype is None:
                raise ValueError("Nicht unterstütztes Analyseformat (z.B. 24-bit); bitte Int16 nutzen.")
            samples = np.frombuffer(data, dtype=dtype).astype(np.float64)
            if self.format == pyaudio.paUInt8:
                samples -= 128
            audio_data = (samples * scale).reshape(-1, self.channels).mean(axis=1)
            if len(audio_data) != self.chunk_size:
                raise ValueError("Unvollständiger Audio-Block vom Eingabegerät.")
            
            windowed_data = audio_data * np.hanning(len(audio_data))
            fft_raw = np.abs(np.fft.fft(windowed_data))[:self.chunk_size // 2]
            fft_data = np.log10(fft_raw + 1) * 10
            
            self.fft_history.append(fft_data)
            smoothed_fft = np.mean(self.fft_history, axis=0) if self.fft_history else fft_data
            
            bass_end_index = int(250 * self.chunk_size / self.rate)
            bass_energy = np.sum(fft_raw[:bass_end_index])
            self.bass_history.append(bass_energy)
            
            is_beat = False
            if len(self.bass_history) > 2:
                avg_bass = np.mean(list(self.bass_history)[:-1])
                is_beat = bass_energy > avg_bass * self.beat_sensitivity
            
            current_time = time.time()
            if is_beat and (current_time - self.last_beat_time) > 0.1:
                self.beats_detected += 1
                self.last_beat_time = current_time
            
            rms = np.sqrt(np.mean(audio_data**2))
            self.current_level = min(100, rms / 327.67)
            
            if self.current_level > self.peak_level:
                self.peak_level = self.current_level
            else:
                self.peak_level *= 0.98
                
            return smoothed_fft, is_beat, self.current_level, self.peak_level
            
        except (OSError, ValueError) as e:
            self.stop()
            self.last_error = f"Live-Audio unterbrochen: {e}. D: Eingang wählen, L: erneut versuchen."
            print(self.last_error)
            return np.zeros(self.chunk_size // 2), False, 0, 0

    def get_beat_stats(self):
        return self.beats_detected, 0 # BPM calculation can be improved

    def stop(self):
        """Closes the audio stream."""
        stream, self.stream = self.stream, None
        self.is_active = False
        self.current_level = self.peak_level = 0
        if stream is not None:
            try:
                if stream.is_active():
                    stream.stop_stream()
            except OSError:
                pass
            finally:
                try:
                    stream.close()
                except OSError:
                    pass

    def close(self):
        """Final shutdown; stop() alone allows a later switch back to live input."""
        self.stop()
        self.p.terminate()
