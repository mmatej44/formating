"""Which formats a file can be converted to, and the function that does each conversion."""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import partial
from typing import Callable

from . import archive, data, docs, images, media, office
from .common import norm_ext


@dataclass
class Target:
    id: str
    label: str
    cat: str  # video | audio | image | document | data | archive
    desc: str
    fn: Callable  # fn(src, ctx) -> [output paths]   (merge targets: fn(paths, ctx))
    sub: str = ""
    multi: bool = False  # takes all selected files at once

    def public(self, **override) -> dict:
        d = {"id": self.id, "label": self.label, "cat": self.cat, "desc": self.desc, "sub": self.sub}
        d.update(override)
        return d


TARGETS: dict[str, Target] = {}


def _t(id, label, cat, desc, fn, sub="", multi=False):
    TARGETS[id] = Target(id, label, cat, desc, fn, sub, multi)


# ------------------------------------------------------------ formats ----

IMAGE_IN = {"jpg", "png", "webp", "gif", "bmp", "tiff", "ico", "heic", "avif", "tga", "ppm", "pcx", "jp2", "dib"}
IMAGE_OUT = [
    ("png", "Lossless image that preserves transparency"),
    ("jpg", "Smaller file, ideal for photos"),
    ("webp", "Modern web format with small file sizes"),
    ("avif", "Highly efficient modern image format"),
    ("gif", "Web image format that preserves animation"),
    ("bmp", "Uncompressed bitmap"),
    ("tiff", "For printing and archiving"),
    ("ico", "Windows icon (16–256 px)"),
]
if not images.AVIF:
    IMAGE_OUT = [x for x in IMAGE_OUT if x[0] != "avif"]

EBOOK_IN = {"epub", "xps", "oxps", "fb2", "mobi", "cbz"}
AUDIO_IN = {"mp3", "wav", "ogg", "flac", "aac", "m4a", "opus", "wma", "aiff", "amr", "ac3", "mka", "caf"}
AUDIO_OUT = [
    ("mp3", "The most widely supported audio format"),
    ("m4a", "AAC audio – Apple devices and phones"),
    ("wav", "Uncompressed audio"),
    ("flac", "Losslessly compressed audio"),
    ("ogg", "Open Ogg Vorbis format"),
    ("opus", "Modern, efficient audio format"),
    ("wma", "Windows Media Audio"),
    ("aiff", "Uncompressed audio (Apple)"),
]
VIDEO_IN = {"mp4", "mkv", "avi", "mov", "webm", "wmv", "flv", "m4v", "mpg", "3gp", "ts", "mts", "m2ts",
            "ogv", "vob", "f4v", "asf"}
VIDEO_OUT = [
    ("mp4", "Most widely compatible video (H.264)"),
    ("mkv", "Matroska – preserves all streams"),
    ("webm", "Web video (VP9)"),
    ("mov", "Apple / QuickTime video"),
    ("avi", "Legacy format (Xvid)"),
    ("wmv", "Windows Media Video"),
]
ARCHIVE_IN = {"zip", "tar", "tar.gz", "tar.bz2", "tar.xz"}

for f, d in IMAGE_OUT:
    _t(f"img:{f}", f.upper(), "image", d, partial(images.convert_image, fmt=f))
_t("img:pdf", "PDF", "document", "Image as a PDF document", partial(images.convert_image, fmt="pdf"))

for f in ("png", "jpg", "webp", "ico"):
    _t(f"svg:{f}", f.upper(), "image", f"Render vector as {f.upper()}", partial(images.convert_svg, fmt=f))
_t("svg:pdf", "PDF", "document", "Vector graphic as PDF", partial(images.convert_svg, fmt="pdf"))

for f in ("png", "jpg", "webp"):
    _t(f"doc:{f}", f.upper(), "image", f"Save each page as {f.upper()}",
       partial(docs.doc_to_images, fmt=f), sub="pages")
_t("doc:txt", "TXT", "document", "Extract plain text", partial(docs.doc_to_text, fmt="txt"))
_t("doc:html", "HTML", "document", "Web page with layout preserved", partial(docs.doc_to_text, fmt="html"))
_t("doc:pdf", "PDF", "document", "Convert to PDF document", docs.doc_to_pdf)

for f, d in (("pdf", "PDF document"), ("html", "Web page"), ("md", "Markdown"), ("txt", "Plain text")):
    _t(f"docx:{f}", f.upper(), "document", d, partial(docs.docx_convert, fmt=f))

for f, d in (("pdf", "PDF using Microsoft Word (preserves layout)"), ("docx", "Word document (DOCX)"),
             ("odt", "OpenDocument (LibreOffice)"), ("rtf", "Rich Text Format"),
             ("txt", "Plain text"), ("html", "Web page")):
    _t(f"word:{f}", f.upper(), "document", d, partial(office.word_convert, fmt=f),
       sub="Word" if f == "docx" else "")

for f, d in (("pdf", "PDF document"), ("html", "Web page"), ("docx", "Word document"),
             ("txt", "Plain text without formatting"), ("md", "Markdown")):
    _t(f"txt:{f}", f.upper(), "document", d, partial(docs.text_convert, fmt=f))

for f, d in (("xlsx", "Excel spreadsheet"), ("csv", "Comma-separated values"), ("tsv", "Tab-separated values"),
             ("json", "List of records in JSON"), ("html", "Spreadsheet as a web page")):
    _t(f"data:{f}", f.upper(), "data", d, partial(data.data_convert, fmt=f))

for f, d in (("pdf", "PDF using Microsoft Excel"), ("xlsx", "Modern Excel workbook"),
             ("csv", "Sheet as CSV (UTF-8)"), ("ods", "OpenDocument spreadsheet")):
    _t(f"excel:{f}", f.upper(), "document" if f == "pdf" else "data", d, partial(office.excel_convert, fmt=f))

_t("ppt:pdf", "PDF", "document", "Presentation as PDF", partial(office.powerpoint_convert, fmt="pdf"))
_t("ppt:pptx", "PPTX", "document", "Modern PowerPoint presentation", partial(office.powerpoint_convert, fmt="pptx"))
_t("ppt:png", "PNG", "image", "Each slide as an image (1920 px)",
   partial(office.powerpoint_convert, fmt="png"), sub="slides")

for f, d in AUDIO_OUT:
    _t(f"aud:{f}", f.upper(), "audio", d, partial(media.convert_audio, fmt=f))
    _t(f"vaud:{f}", f.upper(), "audio", f"Extract audio from video as {f.upper()}",
       partial(media.convert_audio, fmt=f, from_video=True))
_t("aud:wave", "PNG", "image", "Audio waveform image", media.audio_waveform, sub="waveform")

for f, d in VIDEO_OUT:
    _t(f"vid:{f}", f.upper(), "video", d, partial(media.convert_video, fmt=f))
_t("vid:gif", "GIF", "video", f"Animated GIF (first {media.GIF_MAX_SECONDS} s, 480 px)", media.video_to_gif,
   sub="animation")
_t("vid:small", "MP4", "video", "Resize video to 720p for a smaller file", media.video_small, sub="smaller")
_t("vid:mute", "VIDEO", "video", "Remove audio stream (without quality loss)", media.video_mute, sub="mute")
_t("vimg:jpg", "JPG", "image", "Save a single frame from the video", media.video_frame, sub="frame")
_t("vimg:png", "PNG", "image", "Video frames – 1 per second (max. 300)", media.video_frames, sub="frames")

_t("arc:zip", "ZIP", "archive", "Compress folder into a ZIP archive", archive.zip_folder)
_t("arc:extract", "Extract", "archive", "Extract archive into a new folder", archive.extract)

_t("merge:pdf", "PDF", "document", "Combine selected files into one PDF", docs.merge_to_pdf, sub="combine",
   multi=True)

MERGEABLE = IMAGE_IN | EBOOK_IN | {"pdf", "svg"}


# ------------------------------------------------------------ lookup ----

def _ids_for(path: str, deep: bool) -> list[str]:
    if os.path.isdir(path):
        drive_root = os.path.dirname(os.path.abspath(path)) == os.path.abspath(path)
        return [] if drive_root else ["arc:zip"]
    ext = norm_ext(path)
    word, excel, ppt = office.available("Word"), office.available("Excel"), office.available("PowerPoint")

    if ext in IMAGE_IN:
        ids = [f"img:{f}" for f, _ in IMAGE_OUT if f != ext] + ["img:pdf"]
        if ext == "gif":
            ids = ["vid:mp4", "vid:webm"] + ids
        return ids
    if ext == "svg":
        return ["svg:png", "svg:jpg", "svg:webp", "svg:ico", "svg:pdf"]
    if ext == "pdf":
        return ["doc:png", "doc:jpg", "doc:webp", "doc:txt", "doc:html"] + (["word:docx"] if word else [])
    if ext in EBOOK_IN:
        return ["doc:pdf", "doc:txt", "doc:html", "doc:png"]
    if ext == "docx":
        ids = ["word:pdf" if word else "docx:pdf", "docx:html", "docx:md", "docx:txt"]
        return ids + (["word:odt", "word:rtf"] if word else [])
    if ext in ("doc", "rtf", "odt") and word:
        return [f"word:{f}" for f in ("pdf", "docx", "odt", "rtf", "txt", "html") if f != ext]
    if ext in ("txt", "log"):
        return ["txt:pdf", "txt:docx", "txt:html", "txt:md"]
    if ext == "md":
        return ["txt:html", "txt:pdf", "txt:docx", "txt:txt"]
    if ext == "html":
        return ["txt:pdf", "txt:txt"] + (["word:docx"] if word else [])
    if ext in ("csv", "tsv"):
        return ["data:xlsx", "data:json", "data:html", "data:tsv" if ext == "csv" else "data:csv"]
    if ext == "xlsx":
        return ["data:csv", "data:json", "data:html"] + (["excel:pdf", "excel:ods"] if excel else [])
    if ext in ("xls", "ods") and excel:
        return ["excel:xlsx", "excel:csv", "excel:pdf"]
    if ext == "json":
        return ["data:csv", "data:xlsx", "data:html"]
    if ext in ("ppt", "pptx", "odp") and ppt:
        return ["ppt:pdf", "ppt:png"] + (["ppt:pptx"] if ext != "pptx" else [])
    if ext in AUDIO_IN:
        return [f"aud:{f}" for f, _ in AUDIO_OUT if f != ext and not (ext == "aac" and f == "m4a")] + ["aud:wave"]
    if ext in VIDEO_IN:
        has_audio = True
        if deep or ext == "ts":  # .ts may also be a TypeScript file
            try:
                info = media.probe(path)
            except Exception:
                return []
            if not info["video"]:
                return []
            has_audio = bool(info["audio"])
        ids = [f"vid:{f}" for f, _ in VIDEO_OUT if f != ext] + ["vid:gif", "vid:small"]
        if has_audio:
            ids += ["vid:mute"] + [f"vaud:{f}" for f in ("mp3", "m4a", "wav", "flac", "ogg", "opus")]
        return ids + ["vimg:jpg", "vimg:png"]
    if ext in ARCHIVE_IN:
        return ["arc:extract"]
    return []


def targets_for(paths: list[str]) -> list[dict]:
    if not paths:
        return []
    single = len(paths) == 1
    common: list[str] | None = None
    for p in paths:
        ids = _ids_for(p, deep=single)
        common = ids if common is None else [i for i in common if i in ids]
        if not common:
            break
    common = common or []
    if not single and all(not os.path.isdir(p) and norm_ext(p) in MERGEABLE for p in paths):
        common = ["merge:pdf"] + common

    first_ext = norm_ext(paths[0]).upper()
    out = []
    for tid in common:
        t = TARGETS[tid]
        if tid == "vid:mute":
            out.append(t.public(label=first_ext if single else "VIDEO"))
        else:
            out.append(t.public())
    return out
