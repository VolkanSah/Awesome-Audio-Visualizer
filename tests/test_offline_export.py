import re
import shutil
import subprocess
import time
import wave
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

from exporter import ExportManager
from fileprocessor import lookup


def _ffmpeg():
    path = shutil.which('ffmpeg')
    if path:
        return path
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        pytest.skip('FFmpeg needed')


def test_lookup_picks_column_and_beat_by_time():
    spectrogram = np.eye(5, dtype=np.float16)[:, np.arange(10) % 5]   # column k is hot at bin k % 5
    data = {'log_spectrogram': spectrogram, 'duration': 10.0, 'beat_times': [5.0, 6.0]}
    fft, beat, cursor = lookup(data, 3.5, 0)
    assert int(np.argmax(fft)) == 3 and fft.max() == 100 and fft.min() == 0
    assert not beat and cursor == 0
    fft, beat, cursor = lookup(data, 5.0, 0)
    assert beat and cursor == 1
    fft, beat, cursor = lookup(data, 5.0, cursor)
    assert not beat and cursor == 1
    fft, beat, cursor = lookup(data, 99.0, cursor)   # clamped to the last column
    assert int(np.argmax(fft)) == 4 and beat and cursor == 2


def test_frame_range_follows_the_audio_timeline(tmp_path):
    ex = ExportManager(out_dir=str(tmp_path))
    ex.is_recording = True
    ex.begin_track('a.wav', 1.01, 'A')
    assert ex.track_frame_range() == (0, 60)
    ex.frames = 60
    ex.begin_track('b.wav', 1.01, 'B')
    first, stop = ex.track_frame_range()
    assert (first, stop) == (60, 121)          # no frame is lost or doubled at the boundary
    assert ex.frame_time(61) == pytest.approx(61 / 60 - 1.01)


def test_offline_timeline_gives_video_as_long_as_audio(tmp_path):
    ffmpeg = _ffmpeg()
    durations = (1.01, 0.77)
    paths = []
    for i, seconds in enumerate(durations):
        path = tmp_path / f't{i}.wav'
        with wave.open(str(path), 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
            w.writeframes((np.sin(np.arange(int(44100 * seconds)) * 0.05) * 9000).astype('<i2').tobytes())
        paths.append(path)
    ex = ExportManager(out_dir=str(tmp_path), ffmpeg_path=ffmpeg)
    assert ex.start(64, 36)
    frame = np.zeros((36, 64, 3), dtype=np.uint8).tobytes()
    for path, seconds in zip(paths, durations):
        ex.begin_track(str(path), seconds, path.stem)
        first, stop = ex.track_frame_range()
        for _ in range(first, stop):
            ex.write(frame, 1)
    ex.stop(natural_end=True)
    ex.wait()
    assert ex.last_output, ex.status
    info = subprocess.run([ffmpeg, '-i', ex.last_output, '-map', '0:v', '-f', 'null', '-'],
                          capture_output=True, text=True).stderr
    frames = int(re.findall(r'frame=\s*(\d+)', info)[-1])
    assert frames == int(sum(durations) * 60)
    assert 'Chapter #0:1' in info


@pytest.fixture
def app(monkeypatch):
    import pygame
    import main
    monkeypatch.setattr(main, 'AudioDeviceManager', lambda: SimpleNamespace(
        get_default_device=lambda: None, devices=[], close=Mock()))
    monkeypatch.setattr(main, 'AudioProcessor', lambda *_: SimpleNamespace(
        last_error='', close=Mock(), device_index=None))
    instance = main.HotVisualizer()
    yield instance
    pygame.quit()


def test_real_offline_export_of_two_songs(app, tmp_path):
    pytest.importorskip('librosa')
    ffmpeg = _ffmpeg()
    paths = []
    for i, seconds in enumerate((1.0, 0.7)):
        path = tmp_path / f'song{i}.wav'
        t = np.arange(int(44100 * seconds)) / 44100
        with wave.open(str(path), 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
            w.writeframes((np.sin(2 * np.pi * 220 * (i + 1) * t) * 12000).astype('<i2').tobytes())
        paths.append(str(path))
    fp = app.file_processor
    fp.playlist = paths
    fp.index = 0
    fp.load_for_export(fp.analysis_for(paths[0]))
    app.audio_mode = 'file'
    app.export_manager = ExportManager(out_dir=str(tmp_path), ffmpeg_path=ffmpeg)
    assert app.start_export((320, 180))
    app.export_manager.wait()
    assert app.export_manager.last_output, app.export_manager.status
    assert app.screen is app.display_screen
    assert app._virtual_now is None
    info = subprocess.run([ffmpeg, '-i', app.export_manager.last_output, '-map', '0:v', '-f', 'null', '-'],
                          capture_output=True, text=True).stderr
    assert int(re.findall(r'frame=\s*(\d+)', info)[-1]) == int(1.7 * 60)
    deadline = time.time() + 20
    while fp.loading and time.time() < deadline:
        time.sleep(0.05)
