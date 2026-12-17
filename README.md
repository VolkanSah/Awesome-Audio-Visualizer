# 🎧 Awesome-Audio-Visualizer
#### v. 1.3.1 (DE/EN/TR)

![AAV](aav.png)
###### AI compatible - tested, works!
> German version, sorry.. soon multi lingua.. i craft always in german first.
>
Welcome to Awesome-Audio-Visualizer, an open-source tool that transforms audio into stunning visual effects.
Born from passion, this project delivers a customizable and scalable visualizer that works for personal music, videos, and live streams.

This repo carries the current build. Full docs, screenshots and the guide live in [docs/](docs/index.html), ready for GitHub Pages. Project history and handover notes: [status.md](status.md).

### Demo exports
https://youtube.com/playlist?list=PLdSt-m4ZJQzk&si=yAC0kkFj4qhheD8N

---

<details><summary>Why this project?</summary>

Most existing visualizers are either closed-source or offer limited customization. My goal was to build a tool that is easy to use yet powerful enough to unleash your creativity.
With this project, you can give your music a visual soul. Future updates will include more unique effects, a **K-Pop artifact** is promised! 😉

### Creative Freedom & Simple City Design

Most visualization projects force artists to fight proprietary codebases. Our **Simple City** design is the antidote. We built Awesome-Audio-Visualizer to be the most accessible, high-performance canvas for your creativity.

### Unleash Your Creativity with Draw-Mode Elements

The project's **modular architecture** makes it incredibly easy for anyone, from seasoned developers to artists leveraging **AI assistance**, to create stunning new visualization effects or patterns.

The complexity of system integration is handled by the **`detector.py`** and core modules, leaving you free to focus solely on the aesthetics.

### How to Create Your Own Visualizer Mode:

The logic is simple and contained:

1.  **Isolated Functionality:** Every effect is isolated in its own method, following the simple naming convention: `draw_mode_N_name(self, fft_data, beat_detected=False)`.
2.  **Focus on the Core:** You only need to focus on how the core **audio data input** (`fft_data`, a NumPy array of frequency amplitudes) translates into **visual output** (Pygame drawing commands on `self.screen`).
3.  **AI Integration:** Your favorite AI can instantly generate new visual patterns because the required input/output specifications are clear and minimal. The AI doesn't need to touch the complicated audio, UI, or export logic.

This design ensures that the path to **unleashing creativity is short and direct**, making this project the superior choice for visual artists who value **performance over complexity**.

</details>

---

<details><summary>🌟 Features </summary>

### Visual Effects

The visualizer includes **nine unique visual modes** that dynamically react to audio input:

* **Circular Bars**: audio frequencies as radial bars expanding from a central point.
* **Radial Equalizer**: the segmented spectrum wound radially around the logo hub, with peak hold.
* **Frequency Spiral**: segmented spectrum arms spiraling around a pulsing beat core.
* **Beat Explosion**: frameless segmented spectrum with peak hold. The approved equalizer.
* **Matrix Rain**: falling symbols in the spirit of *The Matrix*, intensity follows the sound.
* **Synthwave Grid**: the author's original: pulsing retro sun, frequency mountains, moving 3D grid, now with logo support on the sun.
* **Cyber Plexus**: node swarm that dances to the beat and forms a rotating constellation.
* **Mirrored Equalizer**: the segmented spectrum reflected around its glowing baseline.
* **3D Joy-Waves**: perspective wave ridges that swing out hard on bass and beat.

Built so you can easily create your own modes without much knowledge. Show your favorite AI the structure and let it modify them.
For the pros: have fun! I'm open to cool ideas, as long as this project stays **open source** and doesn't turn into bloated garbage.

### Color Palettes

Each visualization mode supports five customizable color palettes:

* `fire` 🔥
* `electric` ⚡
* `ocean` 🌊
* `rainbow` 🌈
* `neon` ✨

### Audio Control

Two input modes supported:

* **Live Mode**: processes real-time audio input from a connected microphone or standard device.
* **File Mode**: plays and analyzes local audio files (MP3, WAV, OGG, FLAC) and video files (MP4, M4A) as a playlist. From video containers only the audio track is taken and processed. Background pre-analysis of the next track means no gap between songs. Tags or file names supply title and artist.

#### 🎬 Chapters & Clean View

* **Chapter look**: every song is a chapter: when the next song starts, the visual mode and color palette switch automatically. Exported MP4s get one chapter per song.
* **Clean view**: hides all data (FPS, meters, beats, help text). Only the visualization and the song title + artist remain.

### Logo

One logo, picked once, kept forever. The Pygame editor loads a single image (PNG, JPG, WEBP, BMP), shows a circular preview with drag and zoom (1x to 8x) and stores an own copy plus the crop in `assets/logos/`. Transparent PNGs stay transparent. The selected crop fills the motif instead of shrinking the whole image. Old V3 logo folders are not scanned anymore. `U` shows or hides the logo, also during export.

### Track Titles and Contributors

Title and contributor text can be edited per song. The custom text feeds the on-screen overlay and the MP4 chapter names; `Shift+T` hides or shows that overlay entirely. Audio files and their tags are never modified. Settings live in `assets/track-labels.json`.

### Background

One optional background image sits behind all visuals, inside the export too. Its own menu (key `X`) picks or removes the image, sets the dim overlay color and its intensity in percent, and chooses the plain backdrop color used when no image is set. The same menu resets everything, `Shift+X` toggles the image on and off. Images are stored as an own copy in `assets/backgrounds/`. Two bundled wallpapers live in `assets/wallpapers/`.

### Colors

Five built-in palettes on key `C`. `Shift+C` opens a swatch picker for one custom color that themes every visual; "Standard" returns to the palettes. The choices persist in `assets/design.json`.

### 🎥 Export (one MP4: video + original audio + chapters)

* The exporter renders frames offscreen at native resolution (up to 1920 x 1080), grabs them **before** any UI overlay is drawn, so the video contains only visuals + title text.
* The export renders **offline**: frame `n` shows second `n/60` of the song, taken straight from the analysis. No playback runs during the export, so video and audio are in sync by construction and every one of the 60 frames per second is a real image, however slow the machine is. It takes longer than the song; the window only shows a small preview and the progress.
* Audio is muxed from the **original file(s)**, never re-recorded.
* Every song becomes an MP4 chapter (visible in VLC, mpv, ...).
* Result: `exports/visualizer_<timestamp>.mp4` (an `ffmpeg_*.log` is kept only if something fails).
* `ESC` cancels the export and keeps the video rendered so far. Set everything (mode, palette, logo, background, titles) before you start. With chapter look on, the mode and palette change with every song.

</details>

---

<details><summary>🔧 Technical Overview</summary>

### Rendering pipeline

`main.py` owns the Pygame loop. Each `draw_mode_X` method reads only the FFT array and paints on `self.screen`, so visual code stays isolated from audio, playlist and export logic. Shared helpers (`_visual_data`, `_visual_stroke`, `_visual_ring`, `_visual_logo`) smooth spectrum data and keep the drawing vocabulary consistent. Internal state of every draw method (peak hold, caches, histories) is bounded and local.

### Export pipeline

`exporter.py` (`ExportManager`) feeds raw frames into FFmpeg through a small queue (8 frames). The offline loop in `main.py` asks it which frames belong to the current song (`track_frame_range`) and renders each one at its exact time `frame / 60`. Spectrum and beat come from the analysis (`fileprocessor.lookup`, the same rule playback uses), and the visual smoothing runs on a virtual video clock instead of the wall clock. Every song opens a chapter (custom or tag labels). At the end the original audio of all songs is concatenated and muxed with the video, together with the chapter metadata. The native render surface is created at export resolution, the OS window stays a letterboxed preview so nothing gets stretched. Video encoding is H.264 (`libx264`, preset veryfast, tune animation, crf 15) for crisp edges on the line art.

### File mode

`fileprocessor.py` handles playlist, the analysis, gapless prefetch of the next track and playback via `pygame.mixer.music`. The analysis is streamed: FFmpeg decodes in blocks, the STFT runs per chunk and the spectrogram is stored as `float16`, so RAM grows by about 0.4 GB per hour of audio instead of several GB. Beat tracking runs in 4 to 8 minute segments above 8 minutes (librosa's tempo estimate needs about 10 KB per frame). Files over 3 hours are rejected. Title/artist come from `mutagen` tags with a filename fallback (`Artist - Title.mp3`). `track_labels.py` overrides both for display and chapters without touching the audio data.

### Languages

German is built in. Any other language is one file in `lang/`: the German text on the left, the translation on the right, empty means "not translated yet" and shows the German text. To add a language run `python tools/check_lang.py --template fr`, fill in `lang/fr.json` and restart; it shows up in the menu entry "Sprache" automatically. English and Turkish cover the new menu and dialogs first, the older texts follow. The Turkish file is a draft and should be checked by a native speaker.

### Resource guard

`guard.py` watches the analysis: RAM growth (limit `RAM_LIMIT` at the top of `main.py`: `"auto"`, `25` or `50` percent of the system RAM, use `50` on an old laptop), at least 8 percent of the system RAM stays free, a stalled analysis is detected after 90 seconds, and the CPU share is throttled (`CPU_PCT`). Only analysis processes are counted or stopped, never the export encoder. `diag_file.py` checks a single file phase by phase in monitored child processes.

### Live mode

`audio.py` opens the input stream via PortAudio/PyAudio and feeds the same FFT path as file mode. `decoder.py` centralizes device enumeration and format checks, `detector.py` writes `system_report.json` (FFmpeg and audio paths) including live capture capability.

### Local state

Runtime user data is excluded from git: `assets/logos/logo-source.png`, `assets/logos/logo.json`, `assets/track-labels.json`, `assets/backgrounds/bg-source.png`, `assets/backgrounds/bg.json`, `assets/design.json`, `exports/`, `system_report.json`.

</details>

---

<details><summary> 📂 Project Structure </summary>

The project is modular for better organization and maintainability:

* [`main.py`](main.py): Core logic and **`HotVisualizer`** class handling rendering and user interaction.
* [`audio.py`](audio.py): Audio processing and live audio stream handling via **`AudioDeviceManager`** and **`AudioProcessor`**.
* [`fileprocessor.py`](fileprocessor.py): Playlist, analysis, title/artist tags and playback with the **`FileProcessor`** class.
* [`visual_assets.py`](visual_assets.py): **`LogoLibrary`**, **`BackgroundLibrary`** and **`DesignSettings`**: logo, background image and design choices, each with an owned copy plus json state.
* [`logo_ui.py`](logo_ui.py): **`LogoEditor`**: Pygame picker/crop UI for the single logo.
* [`background_ui.py`](background_ui.py): **`BackgroundMenu`** and **`ColorPicker`**: background dialog (image, overlay color and intensity, backdrop color) and the custom color swatches.
* [`track_labels.py`](track_labels.py): **`TrackLabels`** / **`TrackLabelEditor`**: per-song display labels for overlay and chapters.
* [`mui.py`](mui.py): UI-related logic: settings, menus, screenshot functionality via **`SettingsManager`**, **`UIManager`**, **`ScreenshotManager`**.
* [`particle.py`](particle.py): Defines the **`Particle`** class for the Beat Explosion mode.
* [`detector.py`](detector.py): Generates **`system_report.json`** with the FFmpeg and audio paths needed on your OS. Run it once at first start.
* [`ui_kit.py`](ui_kit.py): small UI parts: slider, colour picker (square, hue bar, hex field).
* [`actions.py`](actions.py): the collapsible shortcut menu (**`ShortcutPanel`**).
* [`image_tune.py`](image_tune.py): brightness, contrast, saturation and hue on images (numpy only).
* [`i18n.py`](i18n.py): languages. German text is the key, `lang/<code>.json` translates it; [`tools/check_lang.py`](tools/check_lang.py) checks coverage.
* [`guard.py`](guard.py): **`ResourceGuard`**: RAM and stall watchdog plus CPU throttle for the file analysis.
* [`diag_file.py`](diag_file.py): checks one audio file phase by phase in monitored child processes.
* [`exporter.py`](exporter.py): **`ExportManager`**: takes the offline-rendered frames, concatenates the original audio of all played songs, writes chapters and muxes everything into one MP4 via FFmpeg.
* [`decoder.py`](decoder.py): FFmpeg helpers (`merge_video_audio`, `extract_audio`, device list). Also usable standalone: `python decoder.py merge video.mp4 audio.mp3`.
* [`tests/`](tests/): automated test suite (pytest, headless).

</details>

---

### ⚙️ Requirements

Install the required dependencies via `pip`:

```bash
pip install -r requirements.txt
# or: pip install pygame numpy pyaudio librosa mutagen soundfile imageio-ffmpeg psutil
```

### Detailed Dependencies:

  * `pygame`: Graphics and window management.
  * `numpy`: Fast Fourier Transform (FFT) and array operations.
  * `pyaudio`: Live audio input handling.
  * `librosa`: Advanced audio analysis functions.
  * `mutagen`: *(optional)* reads title/artist tags from MP3/FLAC/OGG.
  * `soundfile`: *(optional)* pulled in by librosa, not used by the analysis itself anymore.
  * `psutil`: RAM watchdog for the file analysis. Without it only the CPU throttle stays active.
  * `imageio-ffmpeg`: *(optional)* ships an FFmpeg binary that is picked up automatically when no system FFmpeg is found.
  * **FFmpeg**: needed for the file analysis and for export. Run `detector.py` once, have `ffmpeg` in your PATH, or rely on `imageio-ffmpeg`.

#### **Note about `pyaudio`:**

Installation may fail on some systems. Alternative steps:

**Windows:**

```bash
pip install pipwin
pipwin install pyaudio
```

**Linux/Ubuntu:**

```bash
sudo apt-get install portaudio19-dev
pip install pyaudio
```

**macOS:**

```bash
brew install portaudio
pip install pyaudio
```

If issues persist, use:

```bash
pip install sounddevice
```

### Run

First time use [`detector.py`](detector.py) once to generate `system_report.json` with the FFmpeg and audio paths, then just start with `python3 main.py` and have fun.

---

<details><summary>Why Pygame?</summary>

 #### Performance That Actually Works!
This project showcases the **true power of Pygame** for modern desktop applications:
- **60+ FPS** smooth visuals (while most audio visualizers crawl at 24-30 FPS)
- **Native performance** without Electron bloat, memory leaks and startup delays
- **Real-time responsiveness** that web-based tools simply can't deliver
- **Pure Python power** - no JavaScript framework chaos needed!

**Pygame isn't just for retro games!** It's the superior framework for high-performance visual applications, scientific tools, and creative projects.

> **For real developers who value performance over convenience.**
> While others struggle with Electron memory issues, we deliver buttery-smooth 60+ FPS experiences. Feel the difference! 💪

</details>

---

<details><summary>Roadmap</summary>

- [x] 2-3 years ago: Crafted a live-only visualizer. Friends wanted more features. Okay, if I find the time, I'll build it.
- [x] 1 year later: F***, the exporter didn't work? I didn't need it myself, but... still shit.
- [x] Another year later: Saw people on GitHub actually liked the project. Had to fix it.
- [x] Refused to settle for stupid, broken workarounds.
- [x] A few months later: Aha, had an idea! Wanted it raw and rock-solid. Teamed up with Claude AI and we fixed it together. Pure old-school code now - no overhyped Electron shit!
- [x] It's alive! (It was alive before, too, but we only used it in Live Mode with our own private visuals. Sorry!)
- [x] Okay, okay - officially released!
- [x] Played around with gemini-4-argon-high to see if it understands the code and can craft new visualizer modes.
- [x] Simple and fast :D Zero Electron bloat + solid 60 FPS (perfect for live music halls, clubs, and big screens behind your turntables :D).
- [x] Native Full HD (1920 x 1080) video export with chapters and original audio. 4K and live capture support still coming. ( Ai agent Inivated, cause basics stands)

</details>

<details><summary>Changelog</summary>

**14.12.2026**
- Menu: every shortcut is a clickable entry in a collapsible side menu (`H` hides it like before). It replaces the three buttons and the hint lines. Entries that do not apply (file only, no song loaded) are greyed out.
- Music bar with elapsed and total time. Click or drag to jump in the song (not during an export).
- `ESC` leaves fullscreen first, a second `ESC` closes.
- Colour picker with saturation square, hue bar and hex field (`#RRGGBB`), for the custom colour, the dim colour and the backdrop colour. The quick swatches stay.
- Background: crop editor (drag to move, wheel to zoom) and tuning (brightness, contrast, saturation, hue). Replacing an image works again: every image gets a new file name, so Windows cannot block the overwrite, and errors are shown in the dialog instead of being swallowed.
- Languages: German is the base, other languages are `lang/<code>.json` (English and Turkish included, new texts only for now). `python main.py -en` (or `--lang tr`) for one start, the menu entry "Sprache" switches and remembers. `python tools/check_lang.py` shows missing translations, `--template fr` creates a new language file.

**13.12.2026**
- Offline export: frame `n` shows second `n/60` straight from the analysis. Exact sync with the audio, 60 real frames per second, no jump of the window to Full HD, queue of 8 frames instead of 180 (about 1.1 GB less RAM).
- The resource guard no longer counts or stops the export encoder, only analysis processes.
- `RAM_LIMIT` at the top of `main.py`: `"auto"`, `25` or `50` (percent of the system RAM).
- Export encoding: x264 preset veryfast with tune animation.

**11.12.2026** (with Claude)
- Large files: streamed analysis. An 85 minute MP3 needs 1.3 GB at its peak (before: over 4 GB, the system froze).
- Beat tracking in segments above 8 minutes, the tempo estimate of librosa was the real RAM hog.
- `guard.py`: RAM and stall watchdog, CPU throttle, header and corruption checks, files over 3 hours are rejected.
- `diag_file.py`: checks a file phase by phase without risking the system.
- 133 automated tests.

</details>

---


### **Custom Visuals (AI-Ready Architecture):**
Feature for you all: Want your own custom effects? Just feed `main.py` to your favorite AI and tell it:
> *"Look at the `draw_mode_x` section in `main.py`. Write a new `draw_mode` effect for me. DO NOT touch the rest of the code or any other files!"*

It will understand the structure immediately. Just keep it on a short leash - AI is stupid sometimes.
> have fun 😸

---

Usefull? -> [Record MySoundCard](https://github.com/VolkanSah/Record-MySoundCard)
