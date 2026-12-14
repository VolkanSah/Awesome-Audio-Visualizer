# Status: was bisher geschah

## Übergabe an die KI

10.12.2026: Volkan Sah übergibt Awesome-Audio-Visualizer v1.1.0 (eigener Code,
Stand GitHub) an die KI. Ausgangslage: fertiger Live-Visualizer mit Playlist,
Beat-Erkennung, neun Draws und Grundexport. Das feste Regelwerk des Codes
(Audio, Playlist, Export-Sperren) bleibt Grundlage für alles, was folgt.

## Was zusammen entstand (10.12.2026)

Reihenfolge der Arbeit:

1. Export und Grundlagen: native 1080p-Auswahl beim File-Export, FFmpeg-Mux mit
   Originalaudio und MP4-Kapiteln, automatische Systemerkennung in decoder.py,
   Live-Eingänge aufgeräumt. Kapitel und Playlist blieben unverändert.
2. Beat Explosion wurde zum 64-Band-Equalizer (abgenommen, seither unverändert).
3. Visual Suite: acht Draws überarbeitet, fünf Farbpaletten, Synthwave Grid als
   eigener Charakter-Draw.
4. Logo-UI: genau ein Bild auswählen, runder Zuschnitt mit Zoom und Verschieben,
   gespeichert und wiederhergestellt beim Start. Transparente PNGs bleiben
   transparent.
5. Titel und Mitwirkende: pro Lied editierbar, für Anzeige und MP4-Kapitel.
   Audio und Tags werden nie angefasst.
6. Draw-Refresh: Waveform Tunnel und Liquid Core raus, Radial und Mirrored
   Equalizer neu (Geschwister des Equalizers), Frequency Spiral neu gemischt,
   Cyber Plexus tanzt nach Beat, Joy-Waves schlagen aus.
7. Abschluss: dein Synthwave Grid bleibt als einzige Synthwave (Original des
   Autors, mit Logo-Unterstützung auf der Sonne), Doku als GitHub-Pages-Site,
   README nur technisch, diese status.md.
8. Feinschliff nach dem Praxistest: MP4/M4A-Dateien laden (nur die Tonspur wird
   verarbeitet), optionaler Hintergrund hinter allen Visuals, scharfe
   Exportqualitaet (H.264 crf 15), unverzerrte Vorschau beim Export
   (Letterbox statt Stauchen), dazu die Logo-Quetschung endgueltig geklaert:
   das Logo war nie verzerrt, nur die 16:9-auf-3:2-Vorschau.
9. Design-Runde: eigenes Hintergrund-Menue (X) mit Bild, Overlay-Farbe und
   Intensitaet in Prozent, Hintergrundfarbe ohne Bild (Default bleibt das
   dunkle Blau) und Reset; eine eigene Farbe fuer alle Visuals (Shift+C, mit
   Reset auf die fuenf Paletten); Titel und Mitwirkende ausblendbar (Shift+T);
   Logo ein-/ausblendbar (U). Die Tasten-Doku dazu an den echten Code
   angeglichen (SPACE = naechster Modus, B = zurueck im File-Modus, A = laden).

## Aufteilung

Überwiegend UI und Visual Design, ja: zehn Draws, zwei Pygame-Editoren
(Logo, Titel), Bedienoberfläche, Vorschau-Seite und Dazu technische
Grundlagen, die unsichtbar tragen: 1080p-Export-Pipeline, FFmpeg-Mux,
Kapitelschreiben, Decoder-Erkennung, 105 automatisierte Tests.
Nicht angefasst: Playlist-Logik und die Draw-Modi. Die Audio-Analyse wurde am
11.12.2026 auf Streaming umgebaut (Punkt 11), der Export am 13.12.2026 auf
Offline-Rendering (Punkt 12).

## Prüfung

- 133 automatisierte Tests (pytest, headless, inklusive echtem 1080p-MP4-Decode), vom Autor unter Windows grün (Stand 11.12.2026)
- Circular Bars, Beat Explosion und Matrix Rain per AST gegen den Ursprungsstand
  geprüft, unverändert
- Synthwave Grid inhaltsgleich mit dem Original des Autors, plus Logo
- Logo-Kreis im dekodierten MP4 gemessen: rund (193 x 192 px), keine Verzerrung
- Windows-Test durch den Autor: 85-min-MP3 analysiert (Peak 1317 MB, 54 s),
  Export lief. Der Offline-Export (13.12.2026) ist noch nicht auf echter
  Hardware getestet; kein FPS-Benchmark, kein Live-Test mit echtem System-Ton

## Offene Idee

- Mehr Farbthemes für Taste C
- Große Pygame-Bedienoberfläche (Transport, Playlist, Export)
- Draws in eigenen Ordner mit Autoload
- Mehrsprachige Doku, wenn das Tool ganz fertig ist
- Mehrsprachige UI: Grundlage steht (Punkt 13), die älteren Texte in main.py, mui.py,
  logo_ui.py, track_labels.py, exporter.py usw. müssen noch durch t() laufen
- Einstellungsseite mit Reitern (Menü und Dialoge decken das meiste schon ab)
- Song-Editor: pro Lied Titel, Titel im Video an/aus, eigenes Hintergrundbild samt Tuning
- Wireframe-Studio: aus Bildern ein Wireframe in frei wählbaren Farben, audio-reaktiv
- Logo als schattiertes Solar-Wasserzeichen hinter der Synthwave-Sonne

10. Release-Aufbereitung v1.2.0: README in die eigene Fassung des Autors
    ueberfuehrt (Typos, Code-Fences und veraltete Stellen bereinigt,
    Projektstruktur um background_ui.py und den aktuellen Stand ergaenzt),
    requirements.txt vervollstaendigt, zwei Wallpapers unter
    assets/wallpapers/ fuer den Space.

11. 11.12.2026, mit Claude: Absturz bei großen Dateien geklärt. Die 85-min-MP3
    war nicht kaputt: die Analyse lud alles auf einmal, und vor allem
    librosas Tempo-Schätzung (beat_track) braucht ca. 10 KB RAM pro Frame
    (über 4 GB, System fror ein). Analyse gestreamt (FFmpeg-Blöcke, STFT in
    Chunks, float16, Beat-Tracking ab 8 min in Segmenten). guard.py (neu):
    RAM- und Stillstand-Wächter, CPU-Drossel, Header- und Defekt-Prüfung,
    Limit 3 h. diag_file.py (neu) prüft eine Datei phasenweise ohne Risiko.
    Ergebnis: 1317 MB Peak statt über 4 GB.
12. 13.12.2026, mit Claude: Offline-Export. Beim HD-Export fiel die UI auf
    15-23 FPS, der Exporter duplizierte Bilder und las die Position doppelt:
    Ton und Beats liefen nicht synchron. Jetzt zeigt Frame n exakt Sekunde
    n/60 aus der Analyse, ohne Wiedergabe und ohne Echtzeitdruck. Fenster
    bleibt klein mit Fortschritt (ESC bricht ab, das Video bis dahin bleibt),
    Queue 8 statt 180 Frames (ca. 1,1 GB weniger RAM), x264 veryfast mit tune
    animation. Der Guard zählt und beendet den Export-Encoder nicht mehr.
    RAM_LIMIT oben in main.py: "auto", 25 oder 50 Prozent.
13. 14.12.2026, mit Claude: UI-Umbau, Stufe 1. Shortcut-Menü (einklappbar, H blendet
    aus) statt der drei Buttons, Musikbalken mit Zeit und Vorspulen, ESC erst
    Vollbild dann zu, Colour Picker mit Hex, Hintergrund mit Ausschnitt-Editor und
    Tuning (Helligkeit, Kontrast, Sättigung, Farbton). Hintergrundbild-Bug:
    Windows blockierte das Überschreiben von bg-source.png, jetzt neuer Dateiname
    pro Bild und Fehler werden angezeigt. Sprachen: i18n.py, lang/en.json und
    tr.json (Türkisch ist ein Entwurf), -en / --lang, Menüeintrag "Sprache",
    tools/check_lang.py. Neue Dateien: ui_kit.py, actions.py, image_tune.py, i18n.py.
    Noch nicht auf echter Hardware getestet.
