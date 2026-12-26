# MixLab — Loop Studio (Project Handoff)

## 1. Overview
**MixLab** is a single-file, zero-dependency HTML/CSS/JS web DAW inspired by the loop-painting workflow of Sony ACID Xpress and the visual polish of Logic Pro, PreSonus Studio One, and Cakewalk. It is designed for both classroom/lab use (Windows/Mac/Chromebook) and home/mobile use, with portable self-contained project files.

- **Entry file:** `index.html` (single-file prototype; all CSS, JS, SVG icons, and inline `AudioWorkletProcessor` live in one file)
- **Target hosting:** Local dev server (`localhost`) or static HTTPS (e.g. GitHub Pages). Opening via `file://` works in fallback mode, but `https://` or `localhost` is required for `AudioWorklet`, persistent folder access, and Google Drive OAuth.

---

## 2. Architecture & Implemented Features

### Real-Time Audio Engine
- **Primary Engine (`RT`):** Inline `AudioWorkletProcessor` (`mixlab-track-processor`) loaded via Blob URL during startup (`ensureAudioEngine()`, without calling `resume()` before a user gesture). Each track runs its own `AudioWorkletNode` driven by a shared `bpm` k-rate `AudioParam` and a 2-slot overlapping Hann-windowed WSOLA processor (`G = 2048`, `H = 1024`, normalized cross-correlation search) for artifact-free real-time pitch-preserving time-stretching and pitch-shifting.
- **Fallback Engine (`FB`):** Automatically engages if `AudioWorklet` is unavailable (e.g., `file://`). Uses immediate `playbackRate` adjustment during BPM sweeps with a 60 ms debounced WSOLA buffer hot-swap (`renderWsolaBuffer`, LRU-cached).
- **Synced Audition Preview:** Uses the shared JS WSOLA stretcher so previewed loops match both project BPM and project key without pitch distortion.
- **Acidized WAV Parser:** Binary RIFF `acid` chunk parser reading loop vs. one-shot flags, root note, beat count, and native BPM.
- **Master Bus & Per-Track FX:** Per-track High-Pass Filter, 3-band EQ, Delay, Pan, Volume, Mute/Solo, and track Delete (`×`), routed into a Master Bus `DynamicsCompressorNode` with peak-hold stereo LED meters and double-click/tap `0.0 dB` reset.
- **Offline Export:** 16-bit stereo WAV export applying track volume, pan, complete per-track FX (including delay), project-key transposition, WSOLA loop time-stretching, left-edge trim offsets (`offsetBeats`), ACID event fades/crossfades, and per-clip pitch shifts.

### Timeline & Editing Workflow
- **HTML5 Canvas Timeline:** Alternating bar shading, matte studio-gold Loop Cycle bar with draggable start/end handles, 512-bin Peak+RMS clip-hue-tinted waveforms synced to `offsetBeats` and attenuated by fade envelopes, subtle vertical repeat seams, and classic ACID-style downward V-notches carved into the **top outer edge** of looped clips.
- **ACID Edge-Dragging & Cursors:** Custom 24×24 SVG cursors (`↔]` for right-edge loop extend/trim, `[↔` for left-edge trim with true `offsetBeats` phase shift) active in both Select and Paint modes, with crisp edge-highlight bars.
- **Sony ACID Event Fading & Auto Crossfades:** Drag the upper-corner fade handle tabs on any clip (`CURSOR_ACID_FADE_IN` / `CURSOR_ACID_FADE_OUT`, hold `Shift` to snap to grid) to shape shaded cut-away fade-in/fade-out envelopes with live beat/second tooltip feedback. Right-click a fade handle, fade region, or event to choose among all 5 classic ACID curve types (**Fast**, **Linear**, **Slow**, **Smooth**, **Sharp**) with inline curve previews or reset to 0. Toggle automatic smooth overlap crossfades via the **X-Fade** button in the sub-bar (manual fades are never overwritten). Sample-accurate fade DSP runs identically across AudioWorklet, Fallback (`setValueCurveAtTime`), and Offline WAV Export, and persists in Undo/Redo and `.mixlab` project files.
- **Track Automation Envelopes (`V` Volume / `P` Pan):** Toggle per-track Volume (`#5b9cf5`) and Pan (`#e06363`) breakpoint lines from track header `V`/`P` buttons or keyboard shortcuts `V`/`P`. Double-click an envelope line to insert breakpoints, drag nodes smoothly (hold `Shift` to snap), double-click or right-click a node to remove/reset it. Applied live during playback/seek (`setTargetAtTime` smoothing) and rendered sample-accurately during Offline WAV Export. Persisted in Undo/Redo and `.mixlab` project files.
- **ACID Explorer Workflow:** Single-click auditions a loop continuously when **Auto** (Auto-Preview toggle) is enabled; click anywhere outside loop rows (or `Esc`/Play/Stop) to stop. **Double-click** adds an empty track underneath the last track above (paint to draw loops); **drag-and-drop** onto the timeline or track headers creates both the track and event at the dropped beat with a live ghost preview.
- **Sample-Clock Playhead & Shortcuts:** Playhead derives delta time from `AudioContext.currentTime`; `seekPlayhead()` cleanly resets WSOLA grains on click, RTZ, or `Home`. Event editing includes **Split at Playhead (`S`)**, **Duplicate (`Ctrl/Cmd+D`)**, **Zoom to Fit**, and `Ctrl/Alt + Wheel` horizontal zoom. Shortcuts: `Space` (play/pause), `L` (loop toggle), `V`/`P` (volume/pan envelopes), `B` (browser toggle), `1`/`2`/`3` (tools), `+`/`-`/`Shift`±12/`0` (clip pitch), `Delete`/`Backspace` (delete clip), `Ctrl/Cmd+Z` / `Ctrl/Cmd+Shift+Z` / `Ctrl/Cmd+Y` (undo/redo), `Ctrl/Cmd+S` (save `.mixlab`).
- **Undo / Redo Stack:** Full arrangement command history (100 steps) covering clip paint, move, left/right trim, erase, delete, pitch shift, add loop from Explorer, and delete track. Accessible via sub-bar `↶`/`↷` buttons, File menu, and keyboard shortcuts.
- **Per-Clip Pitch Shifting:** Click a clip to select it, then use `+`/`=` (`+1 st`), `-` (`-1 st`), `Shift` + `+/-` (`±12 st`), `0` (reset), or the on-screen Clip Inspector controls in the timeline sub-bar.
- **Built-In Demo Content:** 6 synthesized Acidized WAV loops in `Demo Loops` + a 4-track **Load Demo Song** action (Explorer, File menu, and empty-timeline overlay).

### UI/UX & Theme System
- **54px Top Control Bar:** Decluttered layout with clickable project rename badge, custom **File**, **Snap**, and **Project Key** popovers, recessed LCD (`tabular-nums`, vertical-drag & double-click/tap inline BPM editor, Tap Tempo), clickable Engine Status pill (`RT WORKLET` / `FALLBACK`), Transport, Browser toggle (`B`), and Light/Dark toggle.
- **Custom DAW Controls:** 26px SVG rotary pan knobs (bipolar arc, center detent, double-click/tap reset), machined horizontal track volume faders, 116px Master Bus channel strip (double-click/tap reset to `0.0 dB`), and draggable splitters for the Explorer dock.
- **Light & Dark Studio Themes:** CSS custom properties (`data-theme="light"` / `"dark"`, persisted in `localStorage` as `mixlab_theme`) synced live with the timeline and meter canvases via `getCanvasPalette()`.

### Responsive Phone & Tablet Touch Mode
- **Unified Pointer Events:** Timeline, knobs, faders, LCD BPM drag, and splitters use Pointer Events (`pointerdown`/`move`/`up`/`cancel`).
- **Native Touch Scrolling:** `100dvh` app shell, `touch-action: pan-x pan-y` on the timeline in Select mode (default on touch devices), and synchronized vertical scrolling between track headers and timeline.
- **Compact Layout:** Auto-adapts at `≤ 900px` and `≤ 640px` (also manually toggleable via **File → Touch / Compact Mode**). Includes a slide-over Master Bus drawer, slide-up Explorer bottom sheet, `+` Tap-to-Add loop buttons, mobile `<input type="file">` picker, and first-tap `AudioContext` unlock.

### Persistence & Portability
- **IndexedDB Folder Persistence:** Persists `FileSystemDirectoryHandle` references from `showDirectoryPicker()` in IndexedDB (`mixlab_folders_db`), automatically remounting folders with granted permission on startup and offering one-click **Reconnect** / **Forget (`×`)** controls for folders awaiting permission. Deduplicates files on re-mount and preserves `webkitRelativePath` hierarchy in fallback folder imports.
- **`.mixlab` Portable Bundles:** Pure-JS uncompressed ZIP (STORE mode) packing `project.json` + only the unique WAV files used in the arrangement. Supports download (`Ctrl/Cmd+S`), file-open, and drag-and-drop onto the window.
- **Google Drive Integration:** GIS OAuth (`drive.file` scope) + Drive API v3 resumable uploads (`uploadType=resumable`, tagged with `appProperties: { mixlabProject: 'true' }`), with HTTP status checks and automatic 401 token reset. OAuth Client ID is configured via the Drive Settings modal and stored in `localStorage`.

---

## 3. Running Locally
```bash
cd C:\Users\master\Documents\Codex\MixLab
python -m http.server 8000
```
Then open `http://localhost:8000/` in a modern browser.
