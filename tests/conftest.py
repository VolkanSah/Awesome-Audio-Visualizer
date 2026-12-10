"""Headless tests. No microphone hardware is required; streams are test doubles."""
import os
import sys
import types
from pathlib import Path

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import pyaudio
except ModuleNotFoundError:
    pyaudio = types.ModuleType('pyaudio')
    for i, name in enumerate(('paInt16', 'paInt32', 'paFloat32', 'paInt8', 'paUInt8')):
        setattr(pyaudio, name, i)
    pyaudio.PyAudio = None
    sys.modules['pyaudio'] = pyaudio
