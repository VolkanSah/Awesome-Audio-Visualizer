import time

import pytest

psutil = pytest.importorskip("psutil")
import guard as guard_module


@pytest.fixture
def fresh(monkeypatch):
    monkeypatch.setattr(guard_module, "HARD_EXIT", False)
    monkeypatch.setattr(guard_module, "POLL", 0.05)
    return guard_module.ResourceGuard()


def test_memory_growth_trips_guard(fresh, monkeypatch):
    monkeypatch.setattr(guard_module, "memory_limit_bytes", lambda total: 100 * 1024 * 1024)
    hoard = []
    with pytest.raises(guard_module.ResourceLimit, match="Speicherlimit"):
        with fresh.watch():
            for _ in range(200):
                hoard.append(bytearray(32 * 1024 * 1024))
                for page in range(0, len(hoard[-1]), 4096):
                    hoard[-1][page] = 1
                time.sleep(0.05)
                fresh.check()


def test_stall_trips_guard(fresh, monkeypatch):
    monkeypatch.setattr(guard_module, "STALL_SECONDS", 0.3)
    with pytest.raises(guard_module.ResourceLimit, match="Keine Reaktion"):
        with fresh.watch():
            time.sleep(1.0)
            fresh.check()


def test_normal_work_is_not_interrupted(fresh):
    with fresh.watch():
        for _ in range(10):
            time.sleep(0.02)
            fresh.check()


def test_throttle_matches_target(monkeypatch):
    monkeypatch.setattr(guard_module, "CPU_PCT", 50)
    started = time.perf_counter()
    time.sleep(0.2)
    guard_module.ResourceGuard.throttle(started)
    assert 0.38 < time.perf_counter() - started < 0.6


def test_only_registered_children_are_killed(fresh):
    import subprocess
    import sys
    sleeper = [sys.executable, "-c", "import time; time.sleep(60)"]
    analysis = subprocess.Popen(sleeper)
    export = subprocess.Popen(sleeper)
    try:
        fresh.register(analysis.pid)
        fresh._kill_analysis_children()
        analysis.wait(timeout=10)
        assert analysis.poll() is not None
        assert export.poll() is None      # the export encoder is never touched
    finally:
        export.kill()
        analysis.kill()
        export.wait()


def test_limit_settings(monkeypatch):
    assert guard_module.normalize_limit("auto") == "auto"
    assert guard_module.normalize_limit(50) == 50.0
    assert guard_module.normalize_limit("25%") == 25.0
    assert guard_module.normalize_limit(5) == "auto"
    assert guard_module.normalize_limit("kaputt") == "auto"
    gib = 1024 ** 3
    monkeypatch.setattr(guard_module, "RAM_LIMIT", "auto")
    assert guard_module.memory_limit_bytes(4 * gib) == int(1.5 * gib)
    assert guard_module.memory_limit_bytes(8 * gib) == 2 * gib
    assert guard_module.memory_limit_bytes(16 * gib) == 4 * gib
    monkeypatch.setattr(guard_module, "RAM_LIMIT", 50.0)
    assert guard_module.memory_limit_bytes(8 * gib) == 4 * gib
