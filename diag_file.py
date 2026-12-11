# -----------------------------------------------------------------------------
# [FIX] Diagnose: prüft eine Audiodatei phasenweise in überwachten Kindprozessen.
# Bricht jede Phase bei zu viel RAM oder Zeit ab, das System kann dabei nicht einfrieren.
# Aufruf: python diag_file.py "C:\\pfad\\datei.mp3" [RAM-Prozent=25] [Sekunden=300]
# (Anführungszeichen empfohlen; Leerzeichen im Pfad werden sonst automatisch zusammengesetzt)
# -----------------------------------------------------------------------------
import os
import subprocess
import sys
import time

import psutil

STAGES = [
    ("1 Header (Dauer)", "import sys, fileprocessor as f; print('Dauer s:', f.probe_duration(sys.argv[1]))"),
    ("2 Decode (FFmpeg)",
     "import sys, fileprocessor as f\n"
     "n = 0\n"
     "for b in f._pcm_blocks(sys.argv[1], 44100): n += len(b)\n"
     "print('Dauer s:', round(n / 44100))"),
    ("3 pygame mixer.load",
     "import os, sys\n"
     "os.environ['SDL_AUDIODRIVER'] = 'dummy'\n"
     "import pygame\n"
     "pygame.mixer.init()\n"
     "pygame.mixer.music.load(sys.argv[1])\n"
     "print('geladen')"),
    ("4 Komplette Analyse",
     "import sys, fileprocessor as f\n"
     "p = object.__new__(f.FileProcessor)\n"
     "p.sr = 44100\n"
     "d = p._analyze(sys.argv[1])\n"
     "print('Frames:', d['log_spectrogram'].shape, 'Beats:', len(d['beat_times']))"),
]


def tree_rss(proc):
    try:
        total = proc.memory_info().rss
        for child in proc.children(recursive=True):
            total += child.memory_info().rss
        return total
    except psutil.Error:
        return 0


def kill_tree(proc):
    try:
        for child in proc.children(recursive=True):
            child.kill()
        proc.kill()
    except psutil.Error:
        pass


def run_stage(code, path, mem_limit, timeout):
    child = subprocess.Popen([sys.executable, "-c", code, path], stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, errors="replace")
    proc = psutil.Process(child.pid)
    start, peak, verdict = time.monotonic(), 0, "OK"
    while child.poll() is None:
        peak = max(peak, tree_rss(proc))
        if peak > mem_limit:
            verdict = "ABGEBROCHEN: RAM-Limit"
        elif time.monotonic() - start > timeout:
            verdict = "ABGEBROCHEN: Zeit-Limit"
        if verdict != "OK":
            kill_tree(proc)
            break
        time.sleep(0.2)
    out = child.communicate()[0].strip()
    if verdict == "OK" and child.returncode != 0:
        verdict = f"FEHLER (Exit {child.returncode})"
    return verdict, peak, time.monotonic() - start, out


def split_args(args):
    """Joins unquoted path pieces (spaces in the file name) until a file exists."""
    for i in range(1, len(args) + 1):
        candidate = " ".join(args[:i])
        if os.path.isfile(candidate):
            return candidate, args[i:]
    raise SystemExit(f"Datei nicht gefunden: {' '.join(args)}")


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    path, rest = split_args(sys.argv[1:])
    pct = float(rest[0]) if len(rest) > 0 else 25.0
    timeout = float(rest[1]) if len(rest) > 1 else 300.0
    limit = psutil.virtual_memory().total * pct / 100
    print(f"Datei: {path}")
    print(f"Limit pro Phase: {int(limit) >> 20} MB ({pct:g}% RAM), {timeout:g} s")
    for name, code in STAGES:
        verdict, peak, seconds, out = run_stage(code, path, limit, timeout)
        print(f"\n[{name}] {verdict} | Peak {peak >> 20} MB | {seconds:.1f} s")
        if out:
            print("   " + "\n   ".join(out.splitlines()[-6:]))
        if verdict != "OK":
            print("\n=> Hier frisst/hängt es." if verdict.startswith("ABGEBROCHEN")
                  else "\n=> Hier schlägt es fehl (Datei defekt oder Fehler).")
            break


if __name__ == "__main__":
    main()
