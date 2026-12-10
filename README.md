# 🎧 Awesome-Audio-Visualizer
#### v. 1.2.0

![AAV](screenshots/screenshot_20261210_214108.png)
###### AI compatible - tested, works!
> German version, sorry.. soon multi lingua.. i craft always in german first.
>
Welcome to Awesome-Audio-Visualizer, an open-source tool that transforms audio into stunning visual effects.
Born from passion, this project delivers a customizable and scalable visualizer that works for personal music, videos, and live streams.

This repo carries the current build. Full docs, screenshots and the guide live in [docs/](docs/index.html), ready for GitHub Pages. Project history and handover notes: [status.md](status.md).

---

Demo Video with old patterns: https://youtu.be/zMVC19nWoFY
> see [docs/](docs/index.html) for screenshots of the new draws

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

* **Circular Bars** – audio frequencies as radial bars expanding from a central point.
* **Radial Equalizer** – the segmented spectrum wound radially around the logo hub, with peak hold.
* **Frequency Spiral** – segmented spectrum arms spiraling around a pulsing beat core.
* **Beat Explosion** – frameless segmented spectrum with peak hold. The approved equalizer.
* **Matrix Rain** – falling symbols in the spirit of *The Matrix*, intensity follows the sound.
* **Synthwave Grid** – the author's original: pulsing retro sun, frequency mountains, moving 3D grid, now with logo support on the sun.
* **Cyber Plexus** – node swarm that dances to the beat and forms a rotating constellation.
* **Mirrored Equalizer** – the segmented spectrum reflected around its glowing baseline.
* **3D Joy-Waves** – perspective wave ridges that swing out hard on bass and beat.

Built so you can easily create your own modes without much knowledge. Show your favorite AI the structure and let it modify them.
For the pros – have fun! I'm open to cool ideas, as long as this project stays **open source** and doesn't turn into bloated garbage.

### Color Palettes

Each visualization mode supports five customizable color palettes:

* `fire` 🔥
* `electric` ⚡
* `ocean` 🌊
* `rainbow` 🌈
* `neon` ✨

### Audio Control

Two input modes supported:

* **Live Mode** – processes real-time audio input from a connected microphone or standard device.
* **File Mode** – plays and analyzes local audio files (MP3, WAV, OGG, FLAC) and video files (MP4, M4A) as a playlist. From video containers only the audio track is taken and processed. Background pre-analysis of the next track means no gap between songs. Tags or file names supply title and artist.

#### 🎬 Chapters & Clean View

* **Chapter look** – every song is a chapter: when the next song starts, the visual mode and color palette switch automatically. Exported MP4s get one chapter per song.
* **Clean view** – hides all data (FPS, meters, beats, help text). Only the visualization and the song title + artist remain.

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
* Audio is muxed from the **original file(s)**, never re-recorded. Frame timing follows playback position, so video and audio stay in sync even if the machine renders slower or playback pauses.
* Every song becomes an MP4 chapter (visible in VLC, mpv, ...).
* Result: `exports/visualizer_<timestamp>.mp4` (an `ffmpeg_*.log` is kept only if something fails).
* While exporting, playlist navigation and fullscreen are locked to keep the file consistent. Draw mode and color palette stay switchable mid-recording, as do the logo toggle (`U`) and the background toggle (`Shift+X`).

</details>

---

<details><summary>🔧 Technical Overview</summary>

### Rendering pipeline

`main.py` owns the Pygame loop. Each `draw_mode_X` method reads only the FFT array and paints on `self.screen`, so visual code stays isolated from audio, playlist and export logic. Shared helpers (`_visual_data`, `_visual_stroke`, `_visual_ring`, `_visual_logo`) smooth spectrum data and keep the drawing vocabulary consistent. Internal state of every draw method (peak hold, caches, histories) is bounded and local.

### Export pipeline

`exporter.py` (`ExportManager`) writes raw frames while playback runs. When the player crosses a track boundary it reads title/contributor labels (custom or from tags) and opens a new chapter. On stop it concatenates the original audio of all played songs, muxes video + audio via FFmpeg and writes the chapter metadata. The native render surface is created at export resolution, the OS window stays a letterboxed preview so nothing gets stretched. Video encoding is H.264 (`libx264`, crf 15) tuned for crisp edges on the line art.

### File mode

`fileprocessor.py` handles playlist, background analysis (librosa: spectrogram, beats), gapless prefetch of the next track and playback via `pygame.mixer.music`. Title/artist come from `mutagen` tags with a filename fallback (`Artist - Title.mp3`). `track_labels.py` overrides both for display and chapters without touching the audio data.

### Live mode

`audio.py` opens the input stream via PortAudio/PyAudio and feeds the same FFT path as file mode. `decoder.py` centralizes device enumeration and format checks, `detector.py` writes `system_report.json` (FFmpeg and audio paths) including live capture capability.

### Local state

Runtime user data is excluded from git: `assets/logos/logo-source.png`, `assets/logos/logo.json`, `assets/track-labels.json`, `assets/backgrounds/bg-source.png`, `assets/backgrounds/bg.json`, `assets/design.json`, `exports/`, `system_report.json`.

</details>

---

<details><summary> 📂 Project Structure </summary>

The project is modular for better organization and maintainability:

* [`main.py`](main.py) – Core logic and **`HotVisualizer`** class handling rendering and user interaction.
* [`audio.py`](audio.py) – Audio processing and live audio stream handling via **`AudioDeviceManager`** and **`AudioProcessor`**.
* [`fileprocessor.py`](fileprocessor.py) – Playlist, analysis, title/artist tags and playback with the **`FileProcessor`** class.
* [`visual_assets.py`](visual_assets.py) – **`LogoLibrary`**, **`BackgroundLibrary`** and **`DesignSettings`**: logo, background image and design choices, each with an owned copy plus json state.
* [`logo_ui.py`](logo_ui.py) – **`LogoEditor`**: Pygame picker/crop UI for the single logo.
* [`background_ui.py`](background_ui.py) – **`BackgroundMenu`** and **`ColorPicker`**: background dialog (image, overlay color and intensity, backdrop color) and the custom color swatches.
* [`track_labels.py`](track_labels.py) – **`TrackLabels`** / **`TrackLabelEditor`**: per-song display labels for overlay and chapters.
* [`mui.py`](mui.py) – UI-related logic: settings, menus, screenshot functionality via **`SettingsManager`**, **`UIManager`**, **`ScreenshotManager`**.
* [`particle.py`](particle.py) – Defines the **`Particle`** class for the Beat Explosion mode.
* [`detector.py`](detector.py) – Generates **`system_report.json`** with the FFmpeg and audio paths needed on your OS. Run it once at first start.
* [`exporter.py`](exporter.py) – **`ExportManager`**: records frames, concatenates the original audio of all played songs, writes chapters and muxes everything into one MP4 via FFmpeg.
* [`decoder.py`](decoder.py) – FFmpeg helpers (`merge_video_audio`, `extract_audio`, device list). Also usable standalone: `python decoder.py merge video.mp4 audio.mp3`.
* [`tests/`](tests/) – automated test suite (pytest, headless).

</details>

---

### ⚙️ Requirements

Install the required dependencies via `pip`:

```bash
pip install -r requirements.txt
# or: pip install pygame numpy pyaudio librosa mutagen soundfile imageio-ffmpeg
```

### Detailed Dependencies:

  * `pygame` – Graphics and window management.
  * `numpy` – Fast Fourier Transform (FFT) and array operations.
  * `pyaudio` – Live audio input handling.
  * `librosa` – Advanced audio analysis functions.
  * `mutagen` – *(optional)* reads title/artist tags from MP3/FLAC/OGG.
  * `soundfile` – *(optional)* fast audio decoding for the analysis.
  * `imageio-ffmpeg` – *(optional)* ships an FFmpeg binary that is picked up automatically when no system FFmpeg is found.
  * **FFmpeg** – needed for export. Run `detector.py` once, have `ffmpeg` in your PATH, or rely on `imageio-ffmpeg`.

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

---


### **Custom Visuals (AI-Ready Architecture):**
Feature for you all: Want your own custom effects? Just feed `main.py` to your favorite AI and tell it:
> *"Look at the `draw_mode_x` section in `main.py`. Write a new `draw_mode` effect for me. DO NOT touch the rest of the code or any other files!"*

It will understand the structure immediately. Just keep it on a short leash - AI is stupid sometimes.
> have fun 😸

---
