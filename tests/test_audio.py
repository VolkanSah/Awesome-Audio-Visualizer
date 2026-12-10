import numpy as np
import pytest
import audio


class FakeStream:
    def __init__(self, channels=1):
        self.active = True
        self.closed = False
        self.channels = channels

    def is_active(self):
        return self.active

    def stop_stream(self):
        self.active = False

    def close(self):
        self.closed = True

    def read(self, count, **kwargs):
        return np.full(count * self.channels, 20000, dtype=np.int16).tobytes()


class FakePortAudio:
    def __init__(self):
        self.accept = {(44100, 1)}
        self.streams = []
        self.terminated = False
        self.no_default = False

    def get_device_count(self):
        return 8

    def get_device_info_by_index(self, index):
        return dict(index=index, name='Test microphone', maxInputChannels=2 if index == 7 else 0,
                    defaultSampleRate=48000)

    def get_default_input_device_info(self):
        if self.no_default:
            raise OSError('No default input')
        return self.get_device_info_by_index(7)

    def is_format_supported(self, rate, **kwargs):
        if (rate, kwargs['input_channels']) not in self.accept:
            raise ValueError('Unsupported format')
        return True

    def open(self, **kwargs):
        self.open_args = kwargs
        stream = FakeStream(kwargs['channels'])
        self.streams.append(stream)
        return stream

    def terminate(self):
        self.terminated = True


@pytest.fixture
def pa(monkeypatch):
    instance = FakePortAudio()
    monkeypatch.setattr(audio.pyaudio, 'PyAudio', lambda: instance)
    return instance


def test_live_read_no_nameerror_and_no_int16_overflow(pa):
    processor = audio.AudioProcessor()
    fft, beat, level, peak = processor.get_all_audio_data()
    assert len(fft) == 1024
    assert np.isfinite(fft).all()
    assert level == pytest.approx(20000 / 327.67)
    assert peak == level
    assert processor.last_error == ''


def test_native_rate_and_stereo_fallback(pa):
    pa.accept = {(48000, 2)}
    processor = audio.AudioProcessor()
    assert processor.is_active
    assert (processor.rate, processor.channels) == (48000, 2)
    fft, _, level, _ = processor.get_all_audio_data()
    assert len(fft) == 1024
    assert level == pytest.approx(20000 / 327.67)


def test_inactive_stream_is_also_closed_on_restart(pa):
    processor = audio.AudioProcessor()
    old = processor.stream
    old.active = False
    assert processor.start_stream()
    assert old.closed
    assert processor.stream is not old


def test_stop_restart_close(pa):
    processor = audio.AudioProcessor()
    processor.stop()
    processor.stop()
    assert processor.stream is None
    assert not processor.is_active
    assert processor.start_stream()
    processor.close()
    assert pa.terminated


def test_missing_mic_reports_recoverable_error(pa):
    pa.no_default = True
    processor = audio.AudioProcessor()
    assert not processor.is_active
    assert 'Mikrofonzugriff' in processor.last_error
    assert not processor.get_all_audio_data()[0].any()
    pa.no_default = False
    assert processor.start_stream()
    assert processor.last_error == ''


def test_bad_format_does_not_open_stream(pa):
    pa.accept.clear()
    processor = audio.AudioProcessor()
    assert not processor.is_active
    assert 'Samplerate' in processor.last_error
    assert not pa.streams


def test_read_failure_sets_error_and_closes(pa):
    processor = audio.AudioProcessor()
    stream = processor.stream
    def fail(*args, **kwargs):
        raise OSError('Device unplugged')
    stream.read = fail
    assert not processor.get_all_audio_data()[0].any()
    assert 'Device unplugged' in processor.last_error
    assert stream.closed
    assert not processor.is_active


def test_default_fallback_uses_actual_device_index(pa):
    pa.no_default = True
    manager = audio.AudioDeviceManager()
    assert manager.get_default_device() == 7
