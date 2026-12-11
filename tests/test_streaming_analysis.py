import numpy as np
import pytest

import fileprocessor as fp


def _reference_frames(y, n_fft=2048, hop=512):
    padded = np.pad(y, n_fft // 2, mode='reflect')
    count = 1 + (len(padded) - n_fft) // hop
    idx = np.arange(n_fft)[None, :] + hop * np.arange(count)[:, None]
    return padded[idx]


@pytest.mark.parametrize("length", [700, 5000, 2048 * 3 + 1, 1_200_511])
@pytest.mark.parametrize("block", [777, 44100])
def test_segments_match_whole_signal_stft_frames(length, block):
    y = np.random.default_rng(1).standard_normal(length).astype(np.float32)
    reference = _reference_frames(y)
    rebuilt = np.zeros_like(reference)
    seen = 0
    for first, seg in fp._stft_segments(y[i:i + block] for i in range(0, length, block)):
        count = (len(seg) - 2048) // 512 + 1
        idx = np.arange(2048)[None, :] + 512 * np.arange(count)[:, None]
        rebuilt[first:first + count] = seg[idx]
        seen += count
        assert first % fp.SPEC_STEP == 0
    assert seen == len(reference) == 1 + length // 512
    assert np.array_equal(rebuilt, reference)


def test_pcm_blocks_decodes_mono_float32_at_target_rate(tmp_path):
    import wave
    path = tmp_path / "tone.wav"
    t = np.arange(22050) / 22050
    pcm = (np.sin(2 * np.pi * 440 * t) * 20000).astype('<i2')
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(22050)
        w.writeframes(pcm.tobytes())
    blocks = list(fp._pcm_blocks(str(path), 44100, seconds=0.25))
    assert all(b.dtype == np.float32 for b in blocks)
    assert abs(sum(len(b) for b in blocks) - 44100) < 2048


def test_parse_duration():
    assert fp._parse_duration("  Duration: 01:02:03.50, start: 0.0") == pytest.approx(3723.5)
    assert fp._parse_duration("Duration: N/A, bitrate: N/A") is None


def test_onset_envelope_matches_librosa():
    librosa = pytest.importorskip("librosa")
    mel = (np.random.default_rng(2).standard_normal((5000, 128)) * 20).astype(np.float16)
    expected = librosa.onset.onset_strength(S=mel.T.astype(np.float32), sr=44100, hop_length=fp.HOP)
    assert np.allclose(fp._onset_envelope(mel, block=777), expected, atol=1e-4)


def _bare_processor():
    processor = object.__new__(fp.FileProcessor)
    processor.sr = 44100
    return processor


def _wav(path, seconds):
    import wave
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
        w.writeframes(np.zeros(44100 * seconds, dtype='<i2').tobytes())
    return str(path)


def test_too_long_file_is_rejected_before_decoding(tmp_path, monkeypatch):
    monkeypatch.setattr(fp, "MAX_SECONDS", 1)
    with pytest.raises(ValueError, match="zu lang"):
        _bare_processor()._analyze(_wav(tmp_path / "long.wav", 3))


def test_header_that_lies_aborts(tmp_path, monkeypatch):
    monkeypatch.setattr(fp, "probe_duration", lambda p: 0.2)
    with pytest.raises(ValueError, match="defekt"):
        _bare_processor()._analyze(_wav(tmp_path / "lie.wav", 90))


def test_garbage_file_aborts_fast(tmp_path):
    bad = tmp_path / "bad.mp3"
    bad.write_bytes(np.random.default_rng(3).bytes(300_000))
    with pytest.raises((RuntimeError, ValueError)):
        _bare_processor()._analyze(str(bad))


class _FakeLibrosa:
    def __init__(self):
        self.calls = []
        self.beat = self
        self.frames_to_time = lambda frames, sr, hop_length: np.asarray(frames) * hop_length / sr

    def beat_track(self, onset_envelope, sr, hop_length):
        self.calls.append(len(onset_envelope))
        return 120.0, np.array([0, len(onset_envelope) - 1])


def test_short_track_is_tracked_in_one_piece(monkeypatch):
    fake = _FakeLibrosa()
    monkeypatch.setattr(fp, "librosa", fake)
    env = np.zeros(fp.BEAT_SINGLE_MAX, dtype=np.float32)
    fp._beat_times(env, 44100)
    assert fake.calls == [len(env)]


def test_long_track_is_segmented_with_bounded_size(monkeypatch):
    fake = _FakeLibrosa()
    monkeypatch.setattr(fp, "librosa", fake)
    env = np.zeros(440_000, dtype=np.float32)
    times = fp._beat_times(env, 44100)
    assert sum(fake.calls) == len(env)
    assert max(fake.calls) <= fp.BEAT_SINGLE_MAX
    assert len(fake.calls) > 1
    assert np.all(np.diff(times) > 0)
