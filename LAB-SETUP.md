# MixLab — Standalone Windows Lab Setup (`Z:\Loops`)

Since every PC in your lab already has **`Z:\Loops`** mapped, this setup puts **one** copy of MixLab on your NAS (read-only for students) and **one** **MixLab** icon on every PC's Public Desktop (`C:\Users\Public\Desktop`).

Students simply sit down, double-click **MixLab**, and it launches straight into the DAW with:
- Full **`RT WORKLET`** real-time pitch & tempo engine (runs locally on `http://127.0.0.1:8000` — zero SSL certs or security warnings).
- Clean app window (no browser tabs, URL bar, or black console window).
- All **56,000 loops in `Z:\Loops`** locked and instantly searchable (plus the 55 CC0 starter loops).
- Full persistence across ephemeral student sign-outs.

---

## 4-Step Setup

### 1. Copy MixLab to your NAS
Copy this folder to a shared folder on `Z:\` — for example **`Z:\MixLab\`** — and set permissions so:
- **Teacher account:** Read & Write
- **Student accounts:** Read-only

*(Do **not** copy any `.acd-zip` test projects or old local `mixlab_config.json` / `mixlab_index_cache.json` files.)*

### 2. *(Optional)* Add portable Python if lab PCs don't have Python 3
If Python 3 isn't installed on student PCs:
1. Download the official **Windows embeddable package (64-bit)** `.zip` (~10 MB) from <https://www.python.org/downloads/windows/>.
2. Extract it into **`Z:\MixLab\python\`** (so `Z:\MixLab\python\pythonw.exe` exists).

`Launch MixLab.vbs` and `Rebuild Loop Index.bat` automatically prefer `Z:\MixLab\python\`, so you never need to install Python on each PC.

### 3. Build the loop index once (Teacher PC)
From your teacher account (with write access to `Z:\MixLab\`):
1. Double-click **`Rebuild Loop Index.bat`**.
   - If `mixlab_config.json` doesn't exist yet, it creates one automatically locked to **`Z:\Loops`**.
   - It scans `Z:\Loops` once and saves **`mixlab_index_cache.json`**.
2. Wait for `[OK] Done!`.

In locked student mode (`"locked": true`), student PCs **always trust** this pre-built cache and never waste time re-scanning the NAS on startup.

### 4. Drop the icon on each lab PC
On each student PC:
1. Open **`Z:\MixLab\`**.
2. Right-click **`Install Lab Shortcut.bat`** → **Run as administrator**.
3. A **MixLab** icon is placed in **`C:\Users\Public\Desktop\`** (visible to all student accounts and survives ephemeral sign-out).

---

## Day-to-Day Maintenance
- **Added new loops to `Z:\Loops`?** Run **`Rebuild Loop Index.bat`** once on your teacher PC — every student PC picks up the updated index automatically next launch.
- **Updated `index.html`?** Replace it once in `Z:\MixLab\` — every student PC gets the new version immediately.
- **Students working at home:** Post **`https://kiwispin.github.io/MixLab/`** in Google Classroom. They get the 55 CC0 Starter Loops automatically and can open any `.mixlab` project they saved to Google Drive (since `.mixlab` files bundle the audio used in their song).
- **Want to add extra folders** (e.g. `Z:\SoundFX`)? Add another entry under `"roots"` in `Z:\MixLab\mixlab_config.json` and run **`Rebuild Loop Index.bat`**.
