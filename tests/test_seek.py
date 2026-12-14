from unittest.mock import Mock

import pygame
import pytest

import fileprocessor


def make(state='playing'):
    processor = object.__new__(fileprocessor.FileProcessor)
    processor.is_analyzed, processor.loading, processor.duration = True, False, 100.0
    processor.playback_state, processor.beat_times, processor.beat_index = state, [1.0, 5.0, 9.0, 30.0], 0
    processor.ended_all, processor.error_msg, processor._pos_offset = True, '', 0.0
    return processor


@pytest.fixture
def music(monkeypatch):
    mock = Mock()
    mock.get_busy.return_value = True
    monkeypatch.setattr(pygame.mixer, 'music', mock)
    return mock


def test_seek_plays_from_position_and_remembers_the_offset(music):
    processor = make()
    assert processor.seek(10.0)
    music.play.assert_called_once_with(start=10.0)
    assert processor._pos_offset == 10.0
    assert processor.beat_index == 3                # beats before 10 s are skipped
    assert processor.playback_state == 'playing' and not processor.ended_all


def test_position_includes_the_seek_offset(music):
    processor = make()
    processor.seek(10.0)
    music.get_pos.return_value = 2500
    assert processor.get_position() == pytest.approx(12.5)


def test_seek_keeps_a_paused_player_paused(music):
    processor = make('paused')
    assert processor.seek(20.0)
    music.pause.assert_called_once_with()
    assert processor.playback_state == 'paused'


def test_seek_is_clamped_to_the_track(music):
    processor = make()
    processor.seek(500.0)
    assert music.play.call_args.kwargs['start'] == pytest.approx(99.9)
    processor.seek(-5.0)
    assert music.play.call_args.kwargs['start'] == 0.0


def test_seek_failure_reports_and_does_not_leave_the_player_silent(music):
    processor = make()
    music.play.side_effect = pygame.error('no seek for this format')
    music.get_busy.return_value = False
    processor._play_from_start = Mock()
    assert not processor.seek(10.0)
    assert 'no seek' in processor.error_msg
    processor._play_from_start.assert_called_once_with()


def test_seek_needs_an_analysed_track(music):
    processor = make()
    processor.is_analyzed = False
    assert not processor.seek(10.0)
    music.play.assert_not_called()
