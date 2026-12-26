#!/usr/bin/env python3
"""
MixLab Local / NAS Loop Library Server (Python 3 stdlib only).

Serves MixLab static files plus lightweight read-only browsing, header-only
ACID metadata inspection, HTTP Range audio streaming, and background filename
search across large local or NAS loop libraries (56,000+ files) without
browser uploads or upfront decoding.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import re
import struct
import threading
import time
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

APP_DIR = Path(__file__).resolve().parent
CONFIG_PATH = APP_DIR / "mixlab_config.json"
INDEX_CACHE_PATH = APP_DIR / "mixlab_index_cache.json"
INDEX_MAX_AGE_SEC = 24 * 3600
AUDIO_EXTS = {".wav", ".mp3", ".ogg", ".m4a", ".aif", ".aiff", ".flac"}
MIME_OVERRIDES = {
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".ogg": "audio/ogg",
    ".m4a": "audio/mp4",
    ".aif": "audio/aiff",
    ".aiff": "audio/aiff",
    ".flac": "audio/flac",
    ".js": "application/javascript; charset=utf-8",
    ".html": "text/html; charset=utf-8",
    ".json": "application/json; charset=utf-8",
}

_NATURAL_RE = re.compile(r"(\d+)")
_BPM_NAME_RE = re.compile(r"(?:^|[\s_\-.])([5-9]\d|1\d\d|2[0-3]\d)(?:[\s_\-.]|bpm|$)", re.IGNORECASE)
_ROOT_LOCK = threading.Lock()
_ACID_CACHE: dict[tuple[str, int, int], dict] = {}
_ACID_LOCK = threading.Lock()
_SEARCH_INDICES: dict[str, dict] = {}
_SEARCH_LOCK = threading.Lock()


def natural_key(text: str):
    return [int(p) if p.isdigit() else p.lower() for p in _NATURAL_RE.split(text)]


def guess_acid_from_name(name: str) -> dict:
    m = _BPM_NAME_RE.search(name)
    bpm = int(m.group(1)) if m else 120
    return {"type": "loop", "bpm": float(bpm), "beats": 4, "rootNote": -1}


def peek_wav_acid(filepath: str) -> dict:
    """Header-only RIFF WAV / ACID metadata peek (< 1 KB read, skips audio data)."""
    name = os.path.basename(filepath)
    fallback = guess_acid_from_name(name)
    ext = os.path.splitext(name)[1].lower()
    if ext != ".wav":
        return fallback

    try:
        st = os.stat(filepath)
    except OSError:
        return fallback

    cache_key = (filepath, st.st_mtime_ns, st.st_size)
    with _ACID_LOCK:
        cached = _ACID_CACHE.get(cache_key)
        if cached is not None:
            return cached

    result = dict(fallback)
    try:
        with open(filepath, "rb") as f:
            header = f.read(12)
            if len(header) < 12 or header[0:4] != b"RIFF" or header[8:12] != b"WAVE":
                return result

            pos = 12
            file_len = st.st_size
            byte_rate = 0
            data_size = 0
            acid_found = False
            acid_flags = 0
            acid_root = 0
            acid_beats = 0
            acid_tempo = 0.0

            chunks_seen = 0
            while pos + 8 <= file_len and chunks_seen < 64:
                f.seek(pos)
                ch = f.read(8)
                if len(ch) < 8:
                    break
                cid = ch[0:4]
                csz = struct.unpack("<I", ch[4:8])[0]
                if cid == b"fmt " and csz >= 12:
                    fmt = f.read(min(csz, 16))
                    if len(fmt) >= 12:
                        byte_rate = struct.unpack("<I", fmt[8:12])[0]
                elif cid == b"data":
                    data_size = csz
                elif cid == b"acid" and csz >= 24:
                    adata = f.read(24)
                    if len(adata) >= 24:
                        acid_found = True
                        acid_flags = struct.unpack("<I", adata[0:4])[0]
                        acid_root = struct.unpack("<H", adata[4:6])[0]
                        acid_beats = struct.unpack("<I", adata[12:16])[0]
                        acid_tempo = struct.unpack("<f", adata[20:24])[0]
                pos += 8 + csz + (csz & 1)
                chunks_seen += 1
                if acid_found and byte_rate > 0 and data_size > 0:
                    break

            dur_sec = (data_size / byte_rate) if (byte_rate > 0 and data_size > 0) else 0.0
            if acid_found:
                is_oneshot = bool(acid_flags & 1)
                has_root = bool(acid_flags & 2)
                root_note = (acid_root % 12) if (has_root and not is_oneshot) else -1
                beats = int(acid_beats) if (1 <= acid_beats <= 512) else 0
                if is_oneshot:
                    bpm = acid_tempo if (40.0 <= acid_tempo <= 260.0) else fallback["bpm"]
                    beats = beats if beats > 0 else (max(1, round(dur_sec * (bpm / 60.0))) if dur_sec > 0 else 4)
                    result = {"type": "oneshot", "bpm": round(bpm, 2), "beats": beats, "rootNote": -1}
                else:
                    if beats > 0 and dur_sec > 0.05:
                        calc_bpm = beats * 60.0 / dur_sec
                        bpm = calc_bpm if (40.0 <= calc_bpm <= 260.0) else (acid_tempo if 40.0 <= acid_tempo <= 260.0 else fallback["bpm"])
                    elif 40.0 <= acid_tempo <= 260.0:
                        bpm = acid_tempo
                        beats = max(1, round(dur_sec * (bpm / 60.0))) if dur_sec > 0 else 4
                    else:
                        bpm = fallback["bpm"]
                        beats = max(1, round(dur_sec * (bpm / 60.0))) if dur_sec > 0 else 4
                    result = {"type": "loop", "bpm": round(bpm, 2), "beats": beats, "rootNote": root_note}
            elif dur_sec > 0.05:
                bpm = fallback["bpm"]
                est_beats = max(1, round(dur_sec * (bpm / 60.0)))
                # Snap likely loop lengths to musical powers/multiples
                for cand in (1, 2, 4, 8, 16, 32, 64):
                    if abs(est_beats - cand) <= 0.15 * cand:
                        est_beats = cand
                        break
                result = {"type": "loop", "bpm": round(bpm, 2), "beats": int(est_beats), "rootNote": -1}
    except OSError:
        return result

    with _ACID_LOCK:
        if len(_ACID_CACHE) > 25000:
            _ACID_CACHE.clear()
        _ACID_CACHE[cache_key] = result
    return result


def slugify_id(name: str, existing: set[str]) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "lib"
    cand = base
    n = 2
    while cand in existing:
        cand = f"{base}-{n}"
        n += 1
    return cand


def load_config(cli_loops: str | None = None, cli_locked: bool = False) -> tuple[list[dict], bool]:
    roots: list[dict] = []
    locked = False
    if CONFIG_PATH.exists():
        try:
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                locked = bool(data.get("locked", False))
                if isinstance(data.get("roots"), list):
                    roots = [r for r in data["roots"] if isinstance(r, dict) and r.get("path")]
        except Exception as exc:
            print(f"[MixLab] Warning: failed to read {CONFIG_PATH}: {exc}")

    env_locked = os.environ.get("MIXLAB_LOCKED", "").strip().lower()
    if cli_locked or env_locked in ("1", "true", "yes", "on"):
        locked = True

    env_dir = cli_loops or os.environ.get("MIXLAB_LOOPS_DIR")
    if env_dir:
        norm_env = os.path.normpath(env_dir)
        if not any(os.path.normcase(os.path.normpath(r["path"])) == os.path.normcase(norm_env) for r in roots):
            ids = {r.get("id", "") for r in roots}
            name = os.path.basename(norm_env.rstrip("\\/")) or "Loops"
            roots.insert(0, {"id": slugify_id(name, ids), "name": name, "path": norm_env})
    return roots, locked


def save_config(roots: list[dict], locked: bool = False) -> None:
    payload = {
        "locked": bool(locked),
        "roots": [{"id": r["id"], "name": r["name"], "path": r["path"]} for r in roots],
    }
    CONFIG_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def load_index_cache(roots: list[dict], force_reindex: bool = False, trust_cache: bool = False) -> set[str]:
    """Hydrate _SEARCH_INDICES from mixlab_index_cache.json; return root ids needing refresh."""
    stale_ids: set[str] = {r["id"] for r in roots}
    if force_reindex or not INDEX_CACHE_PATH.exists():
        return stale_ids
    try:
        raw = json.loads(INDEX_CACHE_PATH.read_text(encoding="utf-8"))
        cached_roots = raw.get("roots", {}) if isinstance(raw, dict) else {}
    except Exception as exc:
        print(f"[MixLab] Warning: failed to read {INDEX_CACHE_PATH}: {exc}")
        return stale_ids

    now = time.time()
    for r in roots:
        rid = r["id"]
        entry = cached_roots.get(rid)
        if not isinstance(entry, dict):
            continue
        if os.path.normcase(os.path.normpath(str(entry.get("path", "")))) != os.path.normcase(os.path.normpath(r["path"])):
            continue
        raw_items = entry.get("items")
        if not isinstance(raw_items, list):
            continue
        items = []
        for row in raw_items:
            if isinstance(row, list) and len(row) >= 3:
                rel, fn, sz = str(row[0]), str(row[1]), int(row[2])
                items.append((rel, fn, rel.lower(), sz))
        updated = float(entry.get("updated", 0))
        with _SEARCH_LOCK:
            _SEARCH_INDICES[rid] = {
                "building": False,
                "ready": True,
                "items": items,
                "count": len(items),
                "updated": updated,
            }
        print(f"[MixLab] Loaded cached index for '{r['name']}' ({len(items)} files)")
        if trust_cache or (now - updated) < INDEX_MAX_AGE_SEC:
            stale_ids.discard(rid)
    return stale_ids


def save_index_cache() -> None:
    try:
        with _ROOT_LOCK:
            root_paths = {r["id"]: r["path"] for r in ROOTS}
        with _SEARCH_LOCK:
            out_roots = {}
            for rid, idx in _SEARCH_INDICES.items():
                if not idx.get("ready") or rid not in root_paths:
                    continue
                out_roots[rid] = {
                    "path": root_paths[rid],
                    "updated": idx.get("updated", time.time()),
                    "items": [[rel, fn, sz] for (rel, fn, _low, sz) in idx.get("items", [])],
                }
        tmp_path = INDEX_CACHE_PATH.with_suffix(".tmp")
        tmp_path.write_text(json.dumps({"version": 1, "roots": out_roots}), encoding="utf-8")
        os.replace(tmp_path, INDEX_CACHE_PATH)
    except Exception as exc:
        print(f"[MixLab] Warning: failed to write {INDEX_CACHE_PATH}: {exc}")


def get_root_by_id(root_id: str) -> dict | None:
    with _ROOT_LOCK:
        for r in ROOTS:
            if r["id"] == root_id:
                return dict(r)
    return None


def _ensure_abs_root(p: str) -> str:
    """Normalize a path and ensure bare drive/UNC roots end with a separator.

    On Windows, os.path.normpath('\\\\\\\\server\\\\share\\\\') strips the trailing
    backslash, leaving splitdrive(p) == ('\\\\\\\\server\\\\share', ''), which
    causes ntpath.commonpath() to raise ValueError('Can't mix absolute and
    relative paths') when compared with a child path.
    """
    p = os.path.normpath(p)
    drv, tail = os.path.splitdrive(p)
    if drv and not tail:
        return drv + os.sep
    return p


def get_autosave_path() -> Path:
    """Return fixed user autosave file path in Documents (fallback: Downloads)."""
    home = Path.home()
    docs = home / "Documents"
    base = docs if docs.is_dir() else (home / "Downloads")
    return base / "MixLab Autosave" / "autosave.json"


AUTOSAVE_MAX_BODY_BYTES = 32 * 1024 * 1024


def _write_autosave_file(data: dict) -> Path:
    target = get_autosave_path()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
    except OSError:
        # Fallback to Downloads if Documents is protected/read-only
        target = Path.home() / "Downloads" / "MixLab Autosave" / "autosave.json"
        target.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(data), encoding="utf-8")
    os.replace(tmp_path, target)
    return target


def _clear_autosave_files() -> list[str]:
    removed = []
    for base in (Path.home() / "Documents", Path.home() / "Downloads"):
        p = base / "MixLab Autosave" / "autosave.json"
        try:
            if p.is_file():
                p.unlink()
                removed.append(str(p))
        except OSError:
            pass
    return removed


def _find_existing_autosave_path() -> Path:
    candidates = [
        Path.home() / "Documents" / "MixLab Autosave" / "autosave.json",
        Path.home() / "Downloads" / "MixLab Autosave" / "autosave.json",
    ]
    for c in candidates:
        try:
            if c.is_file():
                return c
        except OSError:
            continue
    return get_autosave_path()


def safe_resolve(root_path: str, rel_path: str) -> Path | None:
    """Resolve rel_path strictly inside root_path, blocking traversal & escape symlinks.

    Handles Windows mapped network drives (e.g. Z:\\ -> \\\\server\\share) where
    os.path.realpath() can return bare UNC share roots without trailing slashes
    or mismatched drive vs UNC prefixes between root and child paths.
    """
    rel = (rel_path or "").replace("\\", "/").lstrip("/")
    if "\x00" in rel:
        return None
    parts = [p for p in rel.split("/") if p]
    if any(p in (".", "..") or ":" in p for p in parts):
        return None
    try:
        abs_root = _ensure_abs_root(os.path.abspath(root_path))
        abs_cand = _ensure_abs_root(os.path.join(abs_root, *parts)) if parts else abs_root
        common_abs = _ensure_abs_root(os.path.commonpath([abs_root, abs_cand]))
        if os.path.normcase(common_abs) != os.path.normcase(abs_root):
            return None

        real_root = _ensure_abs_root(os.path.realpath(abs_root))
        real_cand = _ensure_abs_root(os.path.realpath(abs_cand))
        drv_root = os.path.splitdrive(real_root)[0].lower()
        drv_cand = os.path.splitdrive(real_cand)[0].lower()
        if drv_root == drv_cand:
            common_real = _ensure_abs_root(os.path.commonpath([real_root, real_cand]))
            if os.path.normcase(common_real) != os.path.normcase(real_root):
                return None
            return Path(real_cand)
        if drv_root.startswith("\\\\") and drv_cand.startswith("\\\\"):
            # Both resolved to UNC paths on different servers/shares -> escape
            return None

        # Mapped drive / UNC prefix mismatch in realpath(): reject symlinks along path
        cur = abs_root
        for part in parts:
            cur = os.path.join(cur, part)
            if os.path.islink(cur):
                return None
        return Path(abs_cand)
    except (ValueError, OSError):
        return None


def dir_has_subdirs(path: Path) -> bool:
    try:
        with os.scandir(path) as it:
            for entry in it:
                try:
                    if entry.is_dir(follow_symlinks=False):
                        return True
                except OSError:
                    continue
    except OSError:
        return False
    return False


def build_search_index_sync(root: dict) -> int:
    root_id = root["id"]
    root_path = root["path"]
    t0 = time.time()
    items: list[tuple[str, str, str, int]] = []
    try:
        real_root = os.path.realpath(root_path)
        for dirpath, dirnames, filenames in os.walk(real_root):
            dirnames.sort(key=natural_key)
            for fn in filenames:
                ext = os.path.splitext(fn)[1].lower()
                if ext not in AUDIO_EXTS:
                    continue
                full = os.path.join(dirpath, fn)
                rel = os.path.relpath(full, real_root).replace("\\", "/")
                try:
                    sz = os.path.getsize(full)
                except OSError:
                    sz = 0
                items.append((rel, fn, rel.lower(), sz))
    except OSError as exc:
        print(f"[MixLab] Index warning for {root_id}: {exc}")
    with _SEARCH_LOCK:
        _SEARCH_INDICES[root_id] = {
            "building": False,
            "ready": True,
            "items": items,
            "count": len(items),
            "updated": time.time(),
        }
    elapsed = time.time() - t0
    print(f"[MixLab] Indexed {len(items)} audio files in '{root['name']}' ({root_path}) in {elapsed:.2f}s")
    return len(items)


def start_search_index_build(root: dict, force: bool = False) -> None:
    root_id = root["id"]
    with _SEARCH_LOCK:
        st = _SEARCH_INDICES.get(root_id)
        if st and (st.get("building") or (st.get("ready") and not force)):
            return
        if st and st.get("ready") and force:
            st["building"] = True
        else:
            _SEARCH_INDICES[root_id] = {"building": True, "ready": False, "items": [], "count": 0, "updated": time.time()}

    def worker():
        build_search_index_sync(root)
        save_index_cache()

    threading.Thread(target=worker, daemon=True).start()


def invalidate_search_index(root_id: str) -> None:
    with _SEARCH_LOCK:
        _SEARCH_INDICES.pop(root_id, None)
    save_index_cache()


ROOTS: list[dict] = []
LOCKED: bool = False


class MixLabHandler(SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(APP_DIR), **kwargs)

    def log_message(self, format, *args):
        # Quiet routine 200s for cleaner console output
        pass

    def guess_type(self, path):
        ext = os.path.splitext(path)[1].lower()
        if ext in MIME_OVERRIDES:
            return MIME_OVERRIDES[ext]
        t, _ = mimetypes.guess_type(path)
        return t or "application/octet-stream"

    def _send_json(self, obj, status=HTTPStatus.OK):
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _send_err_json(self, status: HTTPStatus, msg: str):
        self._send_json({"error": msg}, status=status)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path == "/api/roots":
            with _ROOT_LOCK:
                out = []
                for r in ROOTS:
                    exists = os.path.isdir(r["path"])
                    with _SEARCH_LOCK:
                        idx = _SEARCH_INDICES.get(r["id"])
                    out.append({
                        "id": r["id"],
                        "name": r["name"],
                        "path": r["path"],
                        "exists": exists,
                        "indexedCount": idx["count"] if idx else 0,
                        "indexing": bool(idx and idx.get("building")),
                    })
            return self._send_json({"available": True, "locked": LOCKED, "roots": out})

        if path == "/api/ls":
            root_id = (qs.get("root") or [""])[0]
            rel_path = unquote((qs.get("path") or [""])[0])
            limit = max(1, min(2000, int((qs.get("limit") or ["500"])[0] or 500)))
            offset = max(0, int((qs.get("offset") or ["0"])[0] or 0))
            root = get_root_by_id(root_id)
            if not root:
                return self._send_err_json(HTTPStatus.NOT_FOUND, "Unknown library root")
            target = safe_resolve(root["path"], rel_path)
            if not target or not target.is_dir():
                return self._send_err_json(HTTPStatus.NOT_FOUND, "Folder not found")

            clean_rel = rel_path.replace("\\", "/").strip("/")
            folders = []
            audio_names = []
            try:
                with os.scandir(target) as it:
                    for entry in it:
                        try:
                            if entry.is_dir(follow_symlinks=False):
                                sub_rel = f"{clean_rel}/{entry.name}" if clean_rel else entry.name
                                folders.append({
                                    "name": entry.name,
                                    "relPath": sub_rel,
                                    "hasSubdirs": dir_has_subdirs(Path(entry.path)),
                                })
                            elif entry.is_file(follow_symlinks=False):
                                ext = os.path.splitext(entry.name)[1].lower()
                                if ext in AUDIO_EXTS:
                                    audio_names.append((entry.name, entry.path))
                        except OSError:
                            continue
            except OSError as exc:
                return self._send_err_json(HTTPStatus.FORBIDDEN, str(exc))

            folders.sort(key=lambda d: natural_key(d["name"]))
            audio_names.sort(key=lambda p: natural_key(p[0]))
            total_files = len(audio_names)
            page = audio_names[offset: offset + limit]
            files = []
            for fn, fpath in page:
                try:
                    sz = os.path.getsize(fpath)
                except OSError:
                    sz = 0
                f_rel = f"{clean_rel}/{fn}" if clean_rel else fn
                files.append({
                    "name": fn,
                    "relPath": f_rel,
                    "size": sz,
                    "acid": peek_wav_acid(fpath),
                })
            return self._send_json({
                "root": root_id,
                "path": clean_rel,
                "folders": folders,
                "files": files,
                "totalFiles": total_files,
                "offset": offset,
                "limit": limit,
            })

        if path == "/api/search":
            root_id = (qs.get("root") or [""])[0]
            query = unquote((qs.get("q") or [""])[0]).strip().lower()
            limit = max(1, min(300, int((qs.get("limit") or ["120"])[0] or 120)))
            root = get_root_by_id(root_id)
            if not root:
                return self._send_err_json(HTTPStatus.NOT_FOUND, "Unknown library root")
            if len(query) < 2:
                return self._send_json({"root": root_id, "q": query, "files": [], "totalMatches": 0, "indexing": False})

            start_search_index_build(root)
            with _SEARCH_LOCK:
                idx = _SEARCH_INDICES.get(root_id)
                building = bool(idx and idx.get("building"))
                items = list(idx["items"]) if idx else []

            tokens = [t for t in query.split() if t]
            matches = []
            total_matches = 0
            real_root = os.path.realpath(root["path"])
            for rel, fn, low_rel, sz in items:
                if all(tok in low_rel for tok in tokens):
                    total_matches += 1
                    if len(matches) < limit:
                        full = os.path.join(real_root, *rel.split("/"))
                        parent = os.path.dirname(rel).replace("\\", "/")
                        matches.append({
                            "name": fn,
                            "relPath": rel,
                            "folder": parent,
                            "size": sz,
                            "acid": peek_wav_acid(full),
                        })

            return self._send_json({
                "root": root_id,
                "q": query,
                "files": matches,
                "totalMatches": total_matches,
                "indexing": building,
                "indexedCount": len(items),
            })

        if path == "/api/autosave":
            target = _find_existing_autosave_path()
            if not target.is_file():
                return self._send_json({"available": True, "exists": False, "path": str(target), "data": None})
            try:
                data = json.loads(target.read_text(encoding="utf-8"))
                if not isinstance(data, dict) or not isinstance(data.get("tracks"), list):
                    return self._send_json({"available": True, "exists": False, "path": str(target), "data": None})
                return self._send_json({"available": True, "exists": True, "path": str(target), "data": data})
            except Exception as exc:
                return self._send_err_json(HTTPStatus.INTERNAL_SERVER_ERROR, f"Failed to read autosave: {exc}")

        if path == "/api/audio":
            root_id = (qs.get("root") or [""])[0]
            rel_path = unquote((qs.get("path") or [""])[0])
            root = get_root_by_id(root_id)
            if not root:
                return self._send_err_json(HTTPStatus.NOT_FOUND, "Unknown library root")
            target = safe_resolve(root["path"], rel_path)
            if not target or not target.is_file():
                return self._send_err_json(HTTPStatus.NOT_FOUND, "Audio file not found")
            if target.suffix.lower() not in AUDIO_EXTS:
                return self._send_err_json(HTTPStatus.FORBIDDEN, "Unsupported file type")
            return self._stream_audio_file(target)

        return super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)

        # Autosave runs even when library paths are locked (writes to current user's Documents/Downloads)
        if parsed.path == "/api/autosave":
            length = int(self.headers.get("Content-Length") or "0")
            if length > AUTOSAVE_MAX_BODY_BYTES:
                return self._send_err_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "Autosave payload too large")
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
            except Exception:
                return self._send_err_json(HTTPStatus.BAD_REQUEST, "Invalid JSON")
            if not isinstance(body, dict):
                return self._send_err_json(HTTPStatus.BAD_REQUEST, "Expected JSON object")
            if body.get("action") == "clear":
                removed = _clear_autosave_files()
                return self._send_json({"ok": True, "cleared": True, "removed": removed, "path": str(get_autosave_path())})
            if not isinstance(body.get("tracks"), list):
                return self._send_err_json(HTTPStatus.BAD_REQUEST, "Missing tracks array")
            try:
                saved_to = _write_autosave_file(body)
                return self._send_json({"ok": True, "path": str(saved_to)})
            except OSError as exc:
                return self._send_err_json(HTTPStatus.INTERNAL_SERVER_ERROR, f"Could not write autosave: {exc}")

        if parsed.path != "/api/roots":
            return self._send_err_json(HTTPStatus.NOT_FOUND, "Not found")
        if LOCKED:
            return self._send_err_json(HTTPStatus.FORBIDDEN, "Library paths are locked by administrator")

        length = int(self.headers.get("Content-Length") or "0")
        raw = self.rfile.read(min(length, 65536)) if length > 0 else b"{}"
        try:
            body = json.loads(raw.decode("utf-8"))
        except Exception:
            return self._send_err_json(HTTPStatus.BAD_REQUEST, "Invalid JSON")

        action = body.get("action")
        if action == "remove":
            rid = body.get("id")
            with _ROOT_LOCK:
                ROOTS[:] = [r for r in ROOTS if r["id"] != rid]
                save_config(ROOTS, LOCKED)
                snapshot = list(ROOTS)
            invalidate_search_index(rid or "")
            return self._send_json({"ok": True, "roots": snapshot})

        raw_path = str(body.get("path") or "").strip().strip('"')
        if not raw_path:
            return self._send_err_json(HTTPStatus.BAD_REQUEST, "Folder path is required")
        norm_path = os.path.normpath(raw_path)
        if not os.path.isdir(norm_path):
            return self._send_err_json(HTTPStatus.BAD_REQUEST, f"Folder not found: {norm_path}")

        with _ROOT_LOCK:
            for existing in ROOTS:
                if os.path.normcase(os.path.normpath(existing["path"])) == os.path.normcase(norm_path):
                    start_search_index_build(existing)
                    return self._send_json({"ok": True, "added": existing, "roots": list(ROOTS)})
            ids = {r["id"] for r in ROOTS}
            name = str(body.get("name") or "").strip() or os.path.basename(norm_path.rstrip("\\/")) or norm_path
            new_root = {"id": slugify_id(name, ids), "name": name, "path": norm_path}
            ROOTS.append(new_root)
            save_config(ROOTS, LOCKED)
            snapshot = list(ROOTS)

        start_search_index_build(new_root)
        return self._send_json({"ok": True, "added": new_root, "roots": snapshot})

    def do_DELETE(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/autosave":
            removed = _clear_autosave_files()
            return self._send_json({"ok": True, "cleared": True, "removed": removed, "path": str(get_autosave_path())})
        return self._send_err_json(HTTPStatus.NOT_FOUND, "Not found")

    def _stream_audio_file(self, target: Path):
        try:
            file_size = target.stat().st_size
        except OSError:
            return self._send_err_json(HTTPStatus.NOT_FOUND, "Cannot stat file")

        ctype = MIME_OVERRIDES.get(target.suffix.lower(), "application/octet-stream")
        range_hdr = self.headers.get("Range")
        start, end = 0, file_size - 1
        status = HTTPStatus.OK

        if range_hdr and range_hdr.startswith("bytes="):
            spec = range_hdr[6:].split(",")[0].strip()
            parts = spec.split("-")
            try:
                if parts[0]:
                    start = int(parts[0])
                if len(parts) > 1 and parts[1]:
                    end = min(file_size - 1, int(parts[1]))
                if start >= file_size or start > end:
                    self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                    self.send_header("Content-Range", f"bytes */{file_size}")
                    self.end_headers()
                    return
                status = HTTPStatus.PARTIAL_CONTENT
            except ValueError:
                start, end, status = 0, file_size - 1, HTTPStatus.OK

        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "public, max-age=3600")
        if status == HTTPStatus.PARTIAL_CONTENT:
            self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
        self.end_headers()

        try:
            with open(target, "rb") as f:
                f.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = f.read(min(65536, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass


def main():
    parser = argparse.ArgumentParser(description="MixLab Local / NAS Loop Server")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Port (default 8000)")
    parser.add_argument("--loops", default=None, help="Optional extra loops folder path")
    parser.add_argument("--locked", action="store_true", help="Lock library paths (read-only student mode)")
    parser.add_argument("--reindex", action="store_true", help="Force rebuild of disk search index cache")
    parser.add_argument("--index-only", action="store_true", help="Build/refresh disk search index cache and exit")
    args = parser.parse_args()

    global ROOTS, LOCKED
    ROOTS, LOCKED = load_config(args.loops, args.locked)

    if args.index_only:
        print(f"[MixLab] Building loop index cache ({len(ROOTS)} root(s))...")
        for r in ROOTS:
            if os.path.isdir(r["path"]):
                build_search_index_sync(r)
            else:
                print(f"[MixLab] MISSING: '{r['name']}' -> {r['path']}")
        save_index_cache()
        print(f"[MixLab] Saved index cache to {INDEX_CACHE_PATH}")
        return

    trust_cache = LOCKED and not args.reindex
    stale_ids = load_index_cache(ROOTS, force_reindex=args.reindex, trust_cache=trust_cache)
    for r in ROOTS:
        if os.path.isdir(r["path"]) and r["id"] in stale_ids:
            start_search_index_build(r, force=args.reindex)

    server = ThreadingHTTPServer((args.host, args.port), MixLabHandler)
    print(f"MixLab server listening on http://{args.host}:{args.port}/ (locked={LOCKED})")
    for r in ROOTS:
        status = "OK" if os.path.isdir(r["path"]) else "MISSING"
        print(f"  Library [{r['id']}]: {r['path']} ({status})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down MixLab server.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
