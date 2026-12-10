"""Optional real FFmpeg smoke test; no app runtime dependency is added."""
import shutil
import subprocess
import wave

import numpy as np
import pytest

from exporter import ExportManager


def test_real_full_hd_mp4_with_audio_and_chapter(tmp_path):
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        try:
            import imageio_ffmpeg
            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        except ImportError:
            pytest.skip('Install FFmpeg or imageio-ffmpeg for this integration test')
    audio_path = tmp_path / 'tone.wav'
    sample_rate = 44100
    duration = 0.25
    samples = (np.sin(np.arange(int(sample_rate * duration)) * 2 * np.pi * 440 / sample_rate)
               * 16000).astype('<i2')
    with wave.open(str(audio_path), 'wb') as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(sample_rate)
        output.writeframes(samples.tobytes())
    exporter = ExportManager(out_dir=str(tmp_path), ffmpeg_path=ffmpeg)
    assert exporter.start(1920, 1080)
    exporter.begin_track(str(audio_path), duration, 'Full HD smoke test')
    frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    frame[:, :, 0] = np.arange(1920, dtype=np.uint16) % 256
    exporter.write(frame.tobytes(), 15)  # 0.25 seconds at the existing 60 FPS
    exporter.stop(natural_end=True)
    exporter.wait()
    assert exporter.last_output, exporter.status
    decoded = subprocess.run(
        [ffmpeg, '-i', exporter.last_output, '-map', '0:v:0', '-frames:v', '1',
         '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, timeout=30)
    assert decoded.returncode == 0
    assert len(decoded.stdout) == 1920 * 1080 * 3
    info = decoded.stderr.decode('utf-8', errors='replace')
    assert '1920x1080' in info
    assert 'Audio: aac' in info
    assert 'Chapter #0:0' in info
    assert 'Full HD smoke test' in info
