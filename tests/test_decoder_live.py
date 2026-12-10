from unittest.mock import Mock

import decoder


def test_line_in_and_mic_kept_outputs_excluded():
    pa = Mock()
    devices = [
        dict(index=0, name='Speakers', maxInputChannels=0, defaultSampleRate=48000),
        dict(index=1, name='Microphone', maxInputChannels=1, defaultSampleRate=44100, hostApi=0),
        dict(index=2, name='Line In', maxInputChannels=2, defaultSampleRate=48000, hostApi=1),
    ]
    pa.get_device_count.return_value = len(devices)
    pa.get_device_info_by_index.side_effect = lambda i: devices[i]
    pa.get_default_input_device_info.return_value = devices[2]
    result = decoder.get_live_audio_config(pa)
    assert [d['name'] for d in result['devices']] == ['Microphone', 'Line In']
    assert result['default_input_index'] == 2
    assert result['devices'][1]['sample_rate'] == 48000
    assert result['error'] is None
    pa.terminate.assert_not_called()  # caller owns the instance


def test_no_input_is_not_success():
    pa = Mock()
    pa.get_device_count.return_value = 0
    pa.get_default_input_device_info.side_effect = OSError('No input')
    result = decoder.get_live_audio_config(pa)
    assert result['default_input_index'] is None
    assert result['devices'] == []
    assert result['error']
