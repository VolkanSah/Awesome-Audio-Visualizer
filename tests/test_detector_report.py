import json
import detector


def test_report_adds_live_inputs_without_changing_existing_fields(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(detector, 'find_ffmpeg', lambda: None)
    legacy = {'microphones': [], 'all_audio_inputs': [], 'detection_method': None, 'error': None}
    live = {'devices': [dict(index=3, name='Line In', channels=2, sample_rate=48000)],
            'default_input_index': 3, 'error': None}
    monkeypatch.setattr(detector, 'get_audio_devices', lambda: legacy)
    monkeypatch.setattr(detector, 'get_live_audio_config', lambda: live)
    assert detector.run_system_check()
    report = json.loads((tmp_path / 'system_report.json').read_text())
    assert report['audio_devices'] == legacy
    assert report['ffmpeg'] == {'path': None, 'status': 'not_found'}
    assert report['live_capture'] == live
