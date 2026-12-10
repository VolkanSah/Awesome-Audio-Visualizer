"""MP4/M4A input (audio only) and encoder quality settings."""
import shutil
import subprocess
import wave

import numpy as np
import pytest


def ffmpeg_binary():
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        try:
            import imageio_ffmpeg
            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        except ImportError:
            pytest.skip('Install FFmpeg or imageio-ffmpeg for this integration test')
    return ffmpeg


@pytest.fixture(scope='module')
def mp4_file(tmp_path_factory):
    directory = tmp_path_factory.mktemp('media')
    path = directory / 'clip.mp4'
    result = subprocess.run(
        [ffmpeg_binary(), '-y', '-loglevel', 'error', '-f', 'lavfi',
         '-i', 'sine=frequency=440:duration=0.5', '-c:a', 'aac', str(path)],
        capture_output=True, timeout=60)
    assert result.returncode == 0, result.stderr
    assert path.exists()
    return path


def test_collect_accepts_video_containers(tmp_path):
    from fileprocessor import AUDIO_EXTS, collect_audio_files
    assert '.mp4' in AUDIO_EXTS and '.m4a' in AUDIO_EXTS
    video = tmp_path / 'clip.mp4'
    video.write_bytes(b'placeholder')
    assert collect_audio_files([str(video)]) == [str(video)]


def test_extract_audio_keeps_only_the_sound(mp4_file, tmp_path):
    from decoder import extract_audio
    wav = extract_audio(str(mp4_file), str(tmp_path / 'out.wav'))
    with wave.open(wav, 'rb') as audio:
        assert audio.getframerate() == 44100
        assert audio.getnchannels() == 2
        assert audio.getnframes() > 0


def test_media_file_passes_native_and_extracts_video(mp4_file, tmp_path):
    from fileprocessor import media_file
    plain = tmp_path / 'tone.wav'
    sample_rate = 44100
    samples = (np.sin(np.arange(int(sample_rate * 0.25)) * 2 * np.pi * 440 / sample_rate) * 12000).astype('<i2')
    with wave.open(str(plain), 'wb') as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(sample_rate)
        output.writeframes(samples.tobytes())
    assert media_file(str(plain)) == str(plain)
    resolved = media_file(str(mp4_file))
    assert resolved.endswith('.wav')
    # second call reuses the cached wav
    assert media_file(str(mp4_file)) == resolved


def test_file_processor_analyses_mp4_audio(mp4_file):
    from fileprocessor import FileProcessor
    processor = FileProcessor()
    data = processor._analyze(str(mp4_file))
    assert data['path'] == str(mp4_file)
    assert data['duration'] > 0.2
    assert data['log_spectrogram'].size > 0


def test_export_encoder_uses_high_quality_settings(tmp_path, monkeypatch):
    import exporter as exporter_module
    captured = {}

    class FakeProc:
        stdin = None
        def poll(self):
            return None

    def fake_popen(cmd, **kwargs):
        captured['cmd'] = cmd
        return FakeProc()

    monkeypatch.setattr(exporter_module.subprocess, 'Popen', fake_popen)
    manager = exporter_module.ExportManager(out_dir=str(tmp_path), ffmpeg_path='ffmpeg')
    assert manager.start(1920, 1080)
    cmd = captured['cmd']
    assert 'libx264' in cmd
    assert cmd[cmd.index('-crf') + 1] == '15'
    assert cmd[cmd.index('-preset') + 1] == 'fast'
