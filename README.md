# MixLab

A zero-install, browser-based ACID-style loop DAW built with vanilla HTML/CSS/JavaScript and the Web Audio API (`AudioWorklet` real-time pitch & tempo stretching with automatic fallback).

## Features
- **Loop-based timeline workflow** inspired by Sony/MAGIX ACID Pro — paint, trim, split, erase, reverse (`U`), mute, lock, pitch-shift (`+`/`-`/`0`), fade, auto-crossfade, volume/pan envelopes (`V`/`P`), and duplicate (`Alt+Drag` or `Ctrl+C`/`X`/`V`).
- **Real-time Audio Engine** — independent pitch & tempo stretching, loop audition sync, thickened stereo LED VU meters with decaying peak badges, and Track + Master **coreFX Suite** (Utility/EQ, Compressor, VolumeFormer, Chorus/Flanger, Delay, Limiter).
- **Project & Audio Formats** — save/open self-contained `.mixlab` ZIP projects (with embedded audio), import `.acd-zip` projects, and export stereo WAV or MP3 (via local `lame.min.js`).
- **Zero external runtime dependencies** — everything runs locally or from static HTTPS hosting (GitHub Pages).

## Running at Home / GitHub Pages
Open `index.html` over HTTPS (such as GitHub Pages) or any local static server. No Python server is required: MixLab automatically detects and lazily loads the bundled **CC0 1.0 Starter Loop Pack** (`loops/manifest.json`) across 6 categories:
- `01 Drums`
- `02 Grooves & FX`
- `03 Bass`
- `04 Melodies & Chords`
- `05 Pads & Ambient`
- `06 Vocals`

Loops stream on demand when previewed or dragged to the timeline (zero upfront bulk download).

## Running in a School Lab (Local / NAS Loop Library)
To give students instant zero-upload browsing of a large local or NAS loop library (50,000+ WAV/MP3/OGG/AIFF files):
1. Copy `mixlab_config.example.json` to `mixlab_config.json` and update `"path"` to point at your loop folder or mapped NAS share. Keep `"locked": true` so students cannot modify library paths.
2. Run `Start MixLab.bat` (or `python mixlab_server.py --port 8000`).
3. Students browse directly over LAN with header-only ACID metadata parsing, HTTP Range streaming, and disk-cached filename search (`mixlab_index_cache.json`).

## License & Audio Credits
The bundled audio loops in [`loops/`](loops/) are dedicated to the public domain under **CC0 1.0 Universal** (no attribution required, classroom- and commercial-safe). Full source credits are listed in [`loops/LICENSE-CC0.txt`](loops/LICENSE-CC0.txt).
