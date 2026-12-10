"""Normal startup needs no subcommands and reuses the existing detector."""
import runpy
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest
import decoder
import detector


def test_automatic_setup_reuses_detector(monkeypatch):
    scan = Mock(return_value=True)
    summary = Mock()
    monkeypatch.setattr(detector, 'run_system_check', scan)
    monkeypatch.setattr(detector, 'print_summary', summary)
    assert decoder.run_automatic_setup()
    scan.assert_called_once_with()
    summary.assert_called_once_with()


def test_no_argument_start_runs_scan(monkeypatch):
    scan = Mock(return_value=True)
    summary = Mock()
    monkeypatch.setattr(detector, 'run_system_check', scan)
    monkeypatch.setattr(detector, 'print_summary', summary)
    monkeypatch.setattr(sys, 'argv', ['decoder.py'])
    runpy.run_path(str(Path(decoder.__file__)), run_name='__main__')
    scan.assert_called_once_with()
    summary.assert_called_once_with()


def test_failed_setup_returns_error_exit_code(monkeypatch):
    monkeypatch.setattr(detector, 'run_system_check', Mock(return_value=False))
    summary = Mock()
    monkeypatch.setattr(detector, 'print_summary', summary)
    monkeypatch.setattr(sys, 'argv', ['decoder.py'])
    with pytest.raises(SystemExit) as error:
        runpy.run_path(str(Path(decoder.__file__)), run_name='__main__')
    assert error.value.code == 1
    summary.assert_not_called()
