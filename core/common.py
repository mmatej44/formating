"""Shared helpers: job context, errors, output paths, text decoding."""
from __future__ import annotations

import codecs
import os
import shutil
import subprocess
import threading

NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

MULTI_EXT = (".tar.gz", ".tar.bz2", ".tar.xz")

# Extensions that mean the same format.
ALIAS = {
    "jpeg": "jpg", "jfif": "jpg", "jpe": "jpg",
    "tif": "tiff", "htm": "html", "markdown": "md",
    "aif": "aiff", "oga": "ogg", "heif": "heic",
    "mpeg": "mpg", "tgz": "tar.gz", "xlsm": "xlsx",
}


class Cancelled(Exception):
    pass


class ConvertError(Exception):
    """Error with a message that can be shown to the user."""


class Ctx:
    """Given to every converter: progress reporting, cancellation and output bookkeeping.

    Every output path is created through this object so that a failed or cancelled
    job can delete its half-written results.
    """

    def __init__(self, on_progress=None):
        self._on_progress = on_progress or (lambda frac, msg: None)
        self.cancelled = False
        self.proc: subprocess.Popen | None = None
        self.created: list[str] = []

    def progress(self, frac=None, msg=None):
        self._on_progress(frac, msg)

    def check(self):
        if self.cancelled:
            raise Cancelled()

    def cancel(self):
        self.cancelled = True
        p = self.proc
        if p is not None and p.poll() is None:
            try:
                p.kill()
            except OSError:
                pass

    # --- outputs -----------------------------------------------------------
    def out_file(self, src: str, ext: str, suffix: str = "") -> str:
        stem, _ = split_name(src)
        return self.reserve(os.path.join(os.path.dirname(src), f"{stem}{suffix}.{ext}"))

    def out_folder(self, parent: str, name: str) -> str:
        return self.reserve(os.path.join(parent, name), is_dir=True)

    def reserve(self, path: str, is_dir: bool = False) -> str:
        """Pick a free name (adds ' (1)', ' (2)' ...) and create it right away."""
        with _reserve_lock:
            path = unique_path(path, is_dir)
            if is_dir:
                os.makedirs(path)
            else:
                open(path, "xb").close()
        self.created.append(path)
        return path

    def cleanup(self):
        for p in reversed(self.created):
            try:
                if os.path.isdir(p):
                    shutil.rmtree(p, ignore_errors=True)
                elif os.path.exists(p):
                    os.remove(p)
            except OSError:
                pass


_reserve_lock = threading.Lock()


def split_name(path: str) -> tuple[str, str]:
    """'C:/a/movie.MP4' -> ('movie', 'mp4'); handles .tar.gz."""
    name = os.path.basename(path.rstrip("\\/"))
    low = name.lower()
    for m in MULTI_EXT:
        if low.endswith(m) and len(name) > len(m):
            return name[: -len(m)], m[1:]
    stem, ext = os.path.splitext(name)
    if not stem:
        return name, ""
    return stem, ext[1:].lower()


def norm_ext(path: str) -> str:
    ext = split_name(path)[1]
    return ALIAS.get(ext, ext)


def unique_path(path: str, is_dir: bool = False) -> str:
    if not os.path.exists(path):
        return path
    if is_dir:
        base, ext = path, ""
    else:
        folder, name = os.path.split(path)
        stem, ext = split_name(name)
        base, ext = os.path.join(folder, stem), (f".{ext}" if ext else "")
    i = 1
    while os.path.exists(f"{base} ({i}){ext}"):
        i += 1
    return f"{base} ({i}){ext}"


def read_text(path: str) -> str:
    with open(path, "rb") as f:
        data = f.read()
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return data.decode("utf-16")
    for enc in ("utf-8-sig", "cp1250"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            pass
    return data.decode("latin-1")


def write_text(path: str, text: str, bom: bool = False):
    with open(path, "w", encoding="utf-8-sig" if bom else "utf-8", newline="") as f:
        f.write(text)


def safe_filename(name: str) -> str:
    bad = '<>:"/\\|?*'
    name = "".join("_" if c in bad or ord(c) < 32 else c for c in name).strip().rstrip(".")
    return name or "list"
