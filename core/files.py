"""File-system helpers: folder listing, quick places, drives, file operations, thumbnails."""
from __future__ import annotations

import ctypes
import hashlib
import io
import os
import shutil
import stat
import string
import subprocess
import tempfile
import threading
import winreg
from ctypes import wintypes
from pathlib import Path

from .common import Ctx, norm_ext, unique_path

APP_DIR = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "FormatsApp"
THUMB_DIR = APP_DIR / "thumbs"


class ApiError(Exception):
    pass


# ------------------------------------------------------------- places ----

_SHELL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
QUICK = [
    ("Desktop", "Desktop", "desktop"),
    ("Downloads", "{374DE290-123F-4565-9164-39C4925E467B}", "download"),
    ("Documents", "Personal", "docs"),
    ("Pictures", "My Pictures", "pictures"),
    ("Music", "My Music", "music"),
    ("Videos", "My Video", "video"),
]


def _shell_folder(value: str) -> str | None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _SHELL_KEY) as k:
            v, _ = winreg.QueryValueEx(k, value)
        p = os.path.expandvars(v)
        return p if os.path.isdir(p) else None
    except OSError:
        return None


def _drive_label(root: str) -> str:
    buf = ctypes.create_unicode_buffer(261)
    ok = ctypes.windll.kernel32.GetVolumeInformationW(root, buf, 261, None, None, None, None, 0)
    return buf.value if ok else ""


def drives() -> list[dict]:
    mask = ctypes.windll.kernel32.GetLogicalDrives()
    out = []
    for i, letter in enumerate(string.ascii_uppercase):
        if not mask & (1 << i):
            continue
        root = f"{letter}:\\"
        dtype = ctypes.windll.kernel32.GetDriveTypeW(root)  # 2 removable, 3 fixed, 4 network, 5 cdrom
        try:
            usage = shutil.disk_usage(root)
            total, free = usage.total, usage.free
        except OSError:
            if dtype in (2, 5):
                continue  # empty card reader / DVD drive
            total = free = 0
        label = _drive_label(root) or {2: "Removable drive", 4: "Network drive", 5: "DVD"}.get(dtype, "Local drive")
        out.append({"name": f"{label} ({letter}:)", "path": root, "total": total, "free": free,
                    "type": {2: "usb", 4: "net", 5: "cd"}.get(dtype, "disk")})
    return out


def places() -> dict:
    home = os.path.expanduser("~")
    quick = [{"name": "Home", "path": home, "icon": "home"}]
    for name, key, icon in QUICK:
        p = _shell_folder(key)
        if p:
            quick.append({"name": name, "path": p, "icon": icon})
    return {"home": home, "quick": quick, "drives": drives()}


# ------------------------------------------------------------ listing ----

FILE_ATTRIBUTE_HIDDEN = 0x2
FILE_ATTRIBUTE_SYSTEM = 0x4


def crumbs(path: str) -> list[dict]:
    out = [{"name": "This PC", "path": ""}]
    if not path:
        return out
    p = Path(path)
    parts = list(reversed([p, *p.parents]))
    for q in parts:
        s = str(q)
        name = q.name or s.rstrip("\\")
        out.append({"name": name, "path": s})
    return out


def list_dir(path: str, show_hidden: bool = False) -> dict:
    if not path:
        items = [{"name": d["name"], "path": d["path"], "dir": True, "drive": True, "size": d["total"],
                  "free": d["free"], "mtime": 0, "ext": "", "hidden": False, "dtype": d["type"]} for d in drives()]
        return {"path": "", "parent": None, "crumbs": crumbs(""), "items": items}
    path = os.path.abspath(path)
    if not os.path.isdir(path):
        raise ApiError("Folder does not exist.")
    items = []
    try:
        with os.scandir(path) as it:
            for e in it:
                try:
                    st = e.stat(follow_symlinks=True)
                    attrs = getattr(st, "st_file_attributes", 0)
                except OSError:
                    continue
                hidden = bool(attrs & FILE_ATTRIBUTE_HIDDEN) or e.name.startswith(".")
                if attrs & FILE_ATTRIBUTE_HIDDEN and attrs & FILE_ATTRIBUTE_SYSTEM and not show_hidden:
                    continue
                if hidden and not show_hidden:
                    continue
                is_dir = stat.S_ISDIR(st.st_mode)
                items.append({
                    "name": e.name, "path": e.path, "dir": is_dir,
                    "size": 0 if is_dir else st.st_size, "mtime": st.st_mtime,
                    "ext": "" if is_dir else norm_ext(e.name), "hidden": hidden,
                })
    except PermissionError:
        raise ApiError("You do not have access to this folder.")
    except OSError as e:
        raise ApiError(f"Cannot open folder: {e.strerror or e}")
    parent = os.path.dirname(path)
    if parent == path:
        parent = ""
    return {"path": path, "parent": parent, "crumbs": crumbs(path), "items": items}


# ----------------------------------------------------- file operations ----

_BAD_CHARS = set('<>:"/\\|?*')


def check_name(name: str) -> str:
    name = (name or "").strip().rstrip(".")
    if not name or name in (".", "..") or any(c in _BAD_CHARS or ord(c) < 32 for c in name):
        raise ApiError('Invalid name. It cannot contain these characters: < > : " / \\ | ? *')
    return name


def open_path(path: str):
    if not os.path.exists(path):
        raise ApiError("File does not exist.")
    os.startfile(path)


def reveal(path: str):
    """Open Explorer with the item selected."""
    subprocess.Popen(f'explorer /select,"{os.path.normpath(path)}"')


def explore(path: str):
    """Open a folder in Explorer."""
    if not os.path.isdir(path):
        raise ApiError("Folder does not exist.")
    subprocess.Popen(["explorer", os.path.normpath(path)])


def mkdir(parent: str, name: str) -> str:
    target = os.path.join(parent, check_name(name))
    if os.path.exists(target):
        raise ApiError("An item with this name already exists.")
    os.makedirs(target)
    return target


def rename(path: str, name: str) -> str:
    target = os.path.join(os.path.dirname(path), check_name(name))
    if os.path.normcase(target) != os.path.normcase(path) and os.path.exists(target):
        raise ApiError("An item with this name already exists.")
    try:
        os.rename(path, target)
    except PermissionError:
        raise ApiError("Cannot rename the file. Is it open in another app?")
    return target


class _SHFILEOPSTRUCTW(ctypes.Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT), ("pFrom", wintypes.LPCWSTR),
        ("pTo", wintypes.LPCWSTR), ("fFlags", ctypes.c_uint16), ("fAnyOperationsAborted", wintypes.BOOL),
        ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR),
    ]


def recycle(paths: list[str]):
    """Move files to the Recycle Bin (can be restored)."""
    paths = [os.path.abspath(p) for p in paths if os.path.exists(p)]
    if not paths:
        return
    op = _SHFILEOPSTRUCTW()
    op.wFunc = 3  # FO_DELETE
    op.pFrom = "\0".join(paths) + "\0\0"
    op.fFlags = 0x40 | 0x10 | 0x4 | 0x400  # ALLOWUNDO | NOCONFIRMATION | SILENT | NOERRORUI
    res = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    if res != 0 or op.fAnyOperationsAborted:
        raise ApiError("Some items could not be deleted. Are they open in another app?")


def paste(paths: list[str], dest: str, mode: str, ctx: Ctx) -> list[str]:
    """Copy or move files into dest. Name clashes get ' (1)' suffixes."""
    if not os.path.isdir(dest):
        raise ApiError("The destination folder does not exist.")
    outs = []
    n = len(paths)
    for i, src in enumerate(paths):
        ctx.check()
        src = os.path.abspath(src)
        name = os.path.basename(src.rstrip("\\/"))
        ctx.progress(i / n, f"{'Moving' if mode == 'move' else 'Copying'} {name}")
        if os.path.isdir(src) and os.path.commonpath([src, os.path.abspath(dest)]) == src:
            raise ApiError("A folder cannot be pasted into itself.")
        if mode == "move" and os.path.normcase(os.path.dirname(src)) == os.path.normcase(os.path.abspath(dest)):
            continue
        target = unique_path(os.path.join(dest, name), os.path.isdir(src))
        if mode == "move":
            shutil.move(src, target)
        elif os.path.isdir(src):
            shutil.copytree(src, target)
        else:
            shutil.copy2(src, target)
        outs.append(target)
    return outs


# ---------------------------------------------------------- thumbnails ----

THUMB_IMAGE = {"jpg", "png", "webp", "gif", "bmp", "tiff", "ico", "heic", "avif", "tga", "jp2", "dib"}
THUMB_DOC = {"pdf", "svg", "epub", "xps", "oxps", "cbz", "fb2", "mobi"}
THUMB_VIDEO = {"mp4", "mkv", "avi", "mov", "webm", "wmv", "flv", "m4v", "mpg", "3gp", "mts", "m2ts", "ogv", "f4v"}
THUMB_AUDIO = {"mp3", "flac", "m4a", "ogg", "opus", "wma"}

_thumb_sem = threading.Semaphore(3)


def _make_thumb(path: str, ext: str, size: int) -> bytes | None:
    from PIL import Image, ImageOps

    from . import media

    if ext in THUMB_IMAGE:
        with Image.open(path) as im:
            im.draft("RGB", (size, size))
            im.seek(0)
            im = ImageOps.exif_transpose(im) or im
            im.thumbnail((size, size))
            im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P", "PA") else "RGB")
            buf = io.BytesIO()
            im.save(buf, "WEBP", quality=80)
            return buf.getvalue()
    if ext in THUMB_DOC:
        import pymupdf

        doc = pymupdf.open(path)
        try:
            if doc.needs_pass or doc.page_count == 0:
                return None
            page = doc[0]
            zoom = size / max(page.rect.width, page.rect.height, 1)
            pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=ext == "svg")
            return pix.tobytes("png")
        finally:
            doc.close()
    if ext in THUMB_VIDEO:
        return media.video_thumb(path, size)
    if ext in THUMB_AUDIO:
        return media.audio_cover(path, size)
    return None


def thumbnail(path: str, size: int = 256) -> tuple[bytes, str] | None:
    ext = norm_ext(path)
    if ext not in THUMB_IMAGE | THUMB_DOC | THUMB_VIDEO | THUMB_AUDIO:
        return None
    try:
        st = os.stat(path)
    except OSError:
        return None
    key = hashlib.sha1(f"{path}|{st.st_mtime_ns}|{st.st_size}|{size}".encode("utf-8", "replace")).hexdigest()
    cache = THUMB_DIR / key[:2] / key
    miss = cache.with_suffix(".none")
    if cache.exists():
        data = cache.read_bytes()
    elif miss.exists():
        return None
    else:
        with _thumb_sem:
            try:
                data = _make_thumb(path, ext, size)
            except Exception:
                data = None
        cache.parent.mkdir(parents=True, exist_ok=True)
        if not data:
            miss.touch()
            return None
        cache.write_bytes(data)
    if data[:4] == b"RIFF":
        mime = "image/webp"
    elif data[:4] == b"\x89PNG":
        mime = "image/png"
    else:
        mime = "image/jpeg"
    return data, mime
