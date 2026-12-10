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


def test_actual_synthwave_logo_survives_full_hd_mp4(tmp_path):
    import pygame
    import main
    from visual_assets import LogoLibrary
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        try:
            import imageio_ffmpeg
            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        except ImportError:
            pytest.skip('FFmpeg needed for actual logo export test')
    pygame.init()
    pygame.display.set_mode((1920, 1080))
    try:
        image = pygame.Surface((300, 100), pygame.SRCALPHA)
        image.fill((240, 20, 20))
        image.fill((10, 240, 75), (200, 0, 100, 100))
        pygame.image.save(image, tmp_path / 'logo.png')
        app = main.HotVisualizer.__new__(main.HotVisualizer)
        app.screen_width, app.screen_height = 1920, 1080
        app.screen = pygame.display.get_surface()
        app.time, app.mode = 60, 5
        app.palettes = ['fire', 'electric', 'ocean', 'rainbow', 'neon']
        app.color_palette_index = 0
        app.logos = LogoLibrary(tmp_path)
        assert app.logos.apply(image, {"cx": 5 / 6, "cy": .5, "zoom": 1}, "logo.png")
        app.screen.fill((10, 10, 20))
        app.draw_mode_5_synthwave_grid(np.ones(1024) * 50, True)
        audio_path = tmp_path / 'silence.wav'
        with wave.open(str(audio_path), 'wb') as output:
            output.setnchannels(1)
            output.setsampwidth(2)
            output.setframerate(44100)
            output.writeframes(np.zeros(11025, dtype='<i2').tobytes())
        exporter = ExportManager(out_dir=str(tmp_path), ffmpeg_path=ffmpeg)
        assert exporter.start(1920, 1080)
        exporter.begin_track(str(audio_path), 0.25, 'Synthwave with logo')
        exporter.write(pygame.image.tobytes(app.screen, 'RGB'), 15)
        exporter.stop(natural_end=True)
        exporter.wait()
        assert exporter.last_output, exporter.status
        decoded = subprocess.run([ffmpeg, '-i', exporter.last_output, '-map', '0:v:0',
                                  '-frames:v', '1', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                                 capture_output=True, timeout=30)
        assert decoded.returncode == 0
        frame = np.frombuffer(decoded.stdout, dtype=np.uint8).reshape(1080, 1920, 3)
        # the classic synthwave sun (with logo) sits at 0.55h minus 40px
        assert frame[int(1080 * 0.55) - 40, 960].tolist() == pytest.approx([10, 240, 75], abs=12)
    finally:
        pygame.quit()
