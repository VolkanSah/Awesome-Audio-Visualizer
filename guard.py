# -----------------------------------------------------------------------------
#  Awesome-Audio-Visualizer 1.1.0 by Volkan Sah
#  License:      AGPL-3.0-or-later (siehe LICENSE)
# -----------------------------------------------------------------------------
# [FIX] Ressourcen-Schutz: RAM-/Stillstand-Wächter und CPU-Drossel für die Analyse (Export wird nie gezählt oder beendet)
# File: guard.py
# -----------------------------------------------------------------------------
import os
import threading
import time
from contextlib import contextmanager

try:
    import psutil
except ImportError:  # [NEW DEP: psutil] ohne psutil bleibt nur die CPU-Drossel aktiv
    psutil = None

RAM_LIMIT = "auto"     # "auto" oder Prozent vom System-RAM (25, 50 ...), gesetzt per configure()
AUTO_MIN_PCT = 25      # auto: mindestens dieser Anteil, bei wenig RAM mehr ...
AUTO_MAX_PCT = 50      # ... aber nie mehr als dieser Anteil
AUTO_MIN_BYTES = 1536 * 1024 ** 2
FREE_FLOOR_PCT = 8     # Abbruch, wenn systemweit weniger als dieser Anteil RAM frei ist
CPU_PCT = 70           # Ziel-Auslastung der Analyse (Arbeit/Pause im Wechsel), 100 = aus
STALL_SECONDS = 90     # kein Lebenszeichen der Analyse so lange = hängt
HARD_GRACE = 8         # so lange nach dem Abbruchsignal, dann Notausstieg
HARD_EXIT = True       # App beenden, wenn der Abbruch nicht greift (nativer Aufruf blockiert)
POLL = 0.5


def normalize_limit(setting):
    """'auto', 25, '50%' -> 'auto' or a percentage between 10 and 80."""
    if isinstance(setting, str):
        setting = setting.strip().rstrip('%').strip()
        if setting.lower() == 'auto':
            return 'auto'
    try:
        percent = float(setting)
    except (TypeError, ValueError):
        return 'auto'
    return percent if 10 <= percent <= 80 else 'auto'


def configure(setting):
    """Sets the RAM budget of the analysis; returns what is actually used."""
    global RAM_LIMIT
    RAM_LIMIT = normalize_limit(setting)
    return RAM_LIMIT


def memory_limit_bytes(total):
    if RAM_LIMIT == 'auto':
        return int(min(total * AUTO_MAX_PCT / 100, max(total * AUTO_MIN_PCT / 100, AUTO_MIN_BYTES)))
    return int(total * RAM_LIMIT / 100)


class ResourceLimit(RuntimeError):
    pass


class ResourceGuard:
    def __init__(self):
        self.reason = None
        self._lock = threading.Lock()
        self._depth = 0
        self._baseline = 0
        self._beat = 0.0
        self._stall = STALL_SECONDS
        self._breach_since = None
        self._thread = None
        self._warned = False
        self._pids = set()
        self._pid_lock = threading.Lock()

    def register(self, pid):
        """Marks a child process as part of the analysis (counted, may be killed).
        The export encoder is never registered, so it is never touched."""
        with self._pid_lock:
            self._pids.add(pid)

    def unregister(self, pid):
        with self._pid_lock:
            self._pids.discard(pid)

    @contextmanager
    def watch(self, stall=None):
        if psutil is None:
            if not self._warned:
                print("psutil fehlt: RAM-Schutz aus (pip install psutil)")
                self._warned = True
            yield
            return
        seconds = stall or STALL_SECONDS
        with self._lock:
            if self._depth == 0:
                self.reason = None
                self._breach_since = None
                self._baseline = self._used()
                self._stall = seconds
            else:
                self._stall = max(self._stall, seconds)
            self._depth += 1
            self._beat = time.monotonic()
            if self._thread is None:
                self._thread = threading.Thread(target=self._run, daemon=True)
                self._thread.start()
        try:
            yield
        finally:
            with self._lock:
                self._depth -= 1

    def check(self):
        self._beat = time.monotonic()
        if self.reason:
            raise ResourceLimit(self.reason)

    @staticmethod
    def throttle(started):
        if CPU_PCT < 100:
            time.sleep(max(0.0, (time.perf_counter() - started) * (100.0 / CPU_PCT - 1.0)))

    def _used(self):
        proc = psutil.Process()
        used = proc.memory_info().rss
        with self._pid_lock:
            pids = set(self._pids)
        for child in proc.children(recursive=True):
            if child.pid not in pids:
                continue
            try:
                used += child.memory_info().rss
            except psutil.Error:
                pass
        return used

    def _breach(self, baseline, stall):
        memory = psutil.virtual_memory()
        growth = self._used() - baseline
        limit = memory_limit_bytes(memory.total)
        if growth > limit:
            return f"Speicherlimit erreicht: +{growth >> 20} MB (max {limit >> 20} MB, Einstellung: {RAM_LIMIT})"
        if memory.available * 100 / memory.total < FREE_FLOOR_PCT:
            return f"System-RAM fast voll (unter {FREE_FLOOR_PCT}% frei)"
        if time.monotonic() - self._beat > stall:
            return f"Keine Reaktion seit {stall} s (Datei vermutlich defekt)"
        return None

    def _kill_analysis_children(self):
        with self._pid_lock:
            pids = set(self._pids)
        for child in psutil.Process().children(recursive=True):
            if child.pid not in pids:
                continue
            try:
                child.kill()
            except psutil.Error:
                pass

    def _run(self):
        while True:
            time.sleep(POLL)
            with self._lock:
                if self._depth == 0:
                    self._thread = None
                    return
                baseline, stall = self._baseline, self._stall
            reason = self._breach(baseline, stall)
            if not reason:
                self._breach_since = None
                continue
            now = time.monotonic()
            if self.reason is None:
                self.reason = reason
                self._kill_analysis_children()
            if self._breach_since is None:
                self._breach_since = now
            elif HARD_EXIT and now - self._breach_since > HARD_GRACE:
                print(f"NOTAUSSTIEG: {self.reason}", flush=True)
                os._exit(3)


guard = ResourceGuard()
