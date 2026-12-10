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
Nicht angefasst: Audio-Analyse, Playlist-Logik und die Export-Sperren aus dem
Original. Draw und Farbe bleiben während der Aufnahme wechselbar, alles andere
gesperrt, damit keine Exportdatei gefährdet wird.

## Prüfung

- 108 automatisierte Tests (pytest, headless, inklusive echtem 1080p-MP4-Decode)
- Circular Bars, Beat Explosion und Matrix Rain per AST gegen den Ursprungsstand
  geprüft, unverändert
- Synthwave Grid inhaltsgleich mit dem Original des Autors, plus Logo
- Logo-Kreis im dekodierten MP4 gemessen: rund (193 x 192 px), keine Verzerrung
- Kein Windows-Hardwaretest, kein FPS-Benchmark, kein Live-Test mit echtem
  System-Ton (Eingang war Mikrofon/Line-in)

## Offene Idee

- Mehr Farbthemes für Taste C
- Große Pygame-Bedienoberfläche (Transport, Playlist, Export)
- Draws in eigenen Ordner mit Autoload
- Mehrsprachige Doku, wenn das Tool ganz fertig ist
- Logo als schattiertes Solar-Wasserzeichen hinter der Synthwave-Sonne

10. Release-Aufbereitung v1.2.0: README in die eigene Fassung des Autors
    ueberfuehrt (Typos, Code-Fences und veraltete Stellen bereinigt,
    Projektstruktur um background_ui.py und den aktuellen Stand ergaenzt),
    requirements.txt vervollstaendigt, zwei Wallpapers unter
    assets/wallpapers/ fuer den Space.
