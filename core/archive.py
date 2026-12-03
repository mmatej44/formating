"""ZIP a folder, extract archives."""
from __future__ import annotations

import os
import tarfile
import zipfile

from .common import ConvertError, Ctx, norm_ext, split_name


def zip_folder(src: str, ctx: Ctx) -> list[str]:
    src = os.path.abspath(src.rstrip("\\/"))
    parent, name = os.path.split(src)
    ctx.progress(None, "Scanning folder")
    files, empty_dirs = [], []
    for root, dirs, fnames in os.walk(src):
        if not dirs and not fnames:
            empty_dirs.append(root)
        files += [os.path.join(root, f) for f in fnames]
    dst = ctx.reserve(os.path.join(parent, f"{name}.zip"))
    n = max(1, len(files))
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for i, f in enumerate(files):
            ctx.check()
            if os.path.abspath(f) == dst:
                continue
            ctx.progress(i / n, f"Archiving {i + 1} of {len(files)}")
            try:
                z.write(f, os.path.join(name, os.path.relpath(f, src)))
            except (PermissionError, OSError):
                pass  # skip locked files
        for d in empty_dirs:
            z.write(d, os.path.join(name, os.path.relpath(d, src)) + "/")
    return [dst]


def extract(src: str, ctx: Ctx) -> list[str]:
    stem = split_name(src)[0]
    folder = ctx.out_folder(os.path.dirname(src), stem)
    ext = norm_ext(src)
    try:
        if ext == "zip":
            with zipfile.ZipFile(src) as z:
                members = z.infolist()
                for i, m in enumerate(members):
                    ctx.check()
                    ctx.progress(i / max(1, len(members)), f"Rozbaluji {i + 1} z {len(members)}")
                    z.extract(m, folder)
        else:
            with tarfile.open(src) as t:
                members = t.getmembers()
                for i, m in enumerate(members):
                    ctx.check()
                    ctx.progress(i / max(1, len(members)), f"Rozbaluji {i + 1} z {len(members)}")
                    t.extract(m, folder, filter="data")
    except (zipfile.BadZipFile, tarfile.TarError) as e:
        raise ConvertError(f"The archive is corrupted: {e}") from e
    except RuntimeError as e:  # encrypted zip
        raise ConvertError("The archive is password-protected.") from e
    return [folder]
