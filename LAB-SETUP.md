# MixLab — Standalone Windows Lab Setup (`Z:\Loops` + `V:\Student Work`)

Your lab drive layout:
- **`Z:\Loops`** — Read-only loop library (all 56,000 loops — already mapped on every PC)
- **`V:\Student Work`** — Read/Write student drive (where students save `.mixlab` projects and exported MP3/WAV files)

This setup gives students **one** **MixLab** icon on every PC's Public Desktop (`C:\Users\Public\Desktop`) that launches straight into the DAW with:
- Full **`RT WORKLET`** real-time pitch & tempo engine (runs locally on `http://127.0.0.1:8000` — zero SSL certs or security warnings).
- Clean app window (no browser tabs, URL bar, or black console window).
- All **56,000 loops in `Z:\Loops`** locked and instantly searchable (plus the 55 CC0 starter loops).
- Full persistence across ephemeral student sign-outs.

---

## Step 1: Choose Where to Put the `MixLab` App Folder

Do **not** copy any `.acd-zip` test projects or old dev `mixlab_config.json` / `mixlab_index_cache.json` files.

### Option A — Local on Each PC *(Recommended: fastest & tamper-proof)*
Copy the `MixLab` folder to **`C:\Program Files\MixLab\`** (or **`C:\MixLab\`**) on each PC.
- Students automatically have **Read-only** access in `C:\Program Files\MixLab\`, so they can never modify or delete MixLab files.
- `mixlab_config.json` still reads loops straight from **`Z:\Loops`**.
- Students save their work to **`V:\Student Work\`**.
- Launch speed is instant (no Python startup latency over the network).

### Option B — One Shared Copy on `V:\Student Work` *(Single folder to update)*
Copy the `MixLab` folder to **`V:\Student Work\_MixLab\`**.

> **Important:** Because `V:\Student Work` is Read/Write for students, lock down the **`_MixLab`** subfolder permissions:
> - **Teacher / Admin:** Full Control
> - **Students:** **Read & Execute only** (disable inheritance on `_MixLab` so students cannot edit, rename, or delete `index.html`, `mixlab_config.json`, or `mixlab_index_cache.json`).

---

## Step 2: *(Optional)* Add Portable Python if Lab PCs Don't Have Python 3
If Python 3 isn't installed on student PCs:
1. Download the official **Windows embeddable package (64-bit)** `.zip` (~10 MB) from <https://www.python.org/downloads/windows/>.
2. Extract it into `<MixLab>\python\` (so `<MixLab>\python\pythonw.exe` exists).

`Launch MixLab.vbs` and `Rebuild Loop Index.bat` automatically prefer `<MixLab>\python\`, so you never need to install Python on each PC.

---

## Step 3: Build the `Z:\Loops` Index Cache Once (Teacher PC)
On your teacher PC (with write access to your `MixLab` folder):
1. Double-click **`Rebuild Loop Index.bat`**.
   - If `mixlab_config.json` doesn't exist yet, it creates one automatically locked to **`Z:\Loops`**.
   - It scans `Z:\Loops` once and saves **`mixlab_index_cache.json`**.
2. Wait for `[OK] Done!`.

*(If you chose **Option A** local copies, just copy `mixlab_config.json` and `mixlab_index_cache.json` once into each PC's `MixLab` folder so `Z:\Loops` is only scanned once total!)*

In locked student mode (`"locked": true`), student PCs **always trust** this pre-built cache and never waste time re-scanning the NAS on startup.

---

## Step 4: Drop the Desktop Icon on Each Lab PC
On each student PC:
1. Open your `MixLab` folder (`C:\Program Files\MixLab\` or `V:\Student Work\_MixLab\`).
2. Right-click **`Install Lab Shortcut.bat`** → **Run as administrator**.
3. A **MixLab** icon is placed in **`C:\Users\Public\Desktop\`** (visible to all student accounts and survives ephemeral sign-out).

---

## Day-to-Day Maintenance
- **Added new loops to `Z:\Loops`?** Run **`Rebuild Loop Index.bat`** once on your teacher PC.
  - Option B (`V:\Student Work\_MixLab\`): all PCs pick up the updated index immediately next launch.
  - Option A (`C:\Program Files\MixLab\`): copy the refreshed `mixlab_index_cache.json` to each PC.
- **Saving & homework:**
  - In class: students save `.mixlab` projects and export MP3/WAV files to **`V:\Student Work\`**.
  - At home: post **`https://kiwispin.github.io/MixLab/`** in Google Classroom. Students get the 55 CC0 Starter Loops automatically and can open any `.mixlab` project they took home on Google Drive (since `.mixlab` embeds the loops used in their song).
- **Want to add extra loop folders later?** Add another entry under `"roots"` in `mixlab_config.json` and run **`Rebuild Loop Index.bat`**.
