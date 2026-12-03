"""Audio and video conversions through ffmpeg (bundled by the imageio-ffmpeg package)."""
from __future__ import annotations

import os
import re
import subprocess
import tempfile

from .common import NO_WINDOW, ConvertError, Ctx, split_name

GIF_MAX_SECONDS = 30

_ffmpeg: str | None = None


def ffmpeg_exe() -> str:
    global _ffmpeg
    if _ffmpeg is None:
        import imageio_ffmpeg

        _ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    return _ffmpeg


_probe_cache: dict[tuple, dict] = {}


def probe(path: str) -> dict:
    """Duration and first video/audio codec, parsed from `ffmpeg -i` output."""
    st = os.stat(path)
    key = (path, st.st_mtime_ns, st.st_size)
    if key in _probe_cache:
        return _probe_cache[key]
    r = subprocess.run([ffmpeg_exe(), "-hide_banner", "-nostdin", "-i", path],
                       capture_output=True, creationflags=NO_WINDOW, timeout=60)
    err = r.stderr.decode("utf-8", "replace")
    info = {"duration": 0.0, "video": None, "audio": None, "width": 0, "height": 0}
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", err)
    if m:
        info["duration"] = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])
    for line in err.splitlines():
        m = re.search(r"Stream #[^:]+:\d+.*?: (Video|Audio): ([\w-]+)", line)
        if not m:
            continue
        if m[1] == "Video":
            if info["video"] or "attached pic" in line:
                continue
            info["video"] = m[2]
            d = re.search(r", (\d{2,5})x(\d{2,5})[ ,\[]", line + " ")
            if d:
                info["width"], info["height"] = int(d[1]), int(d[2])
        elif not info["audio"]:
            info["audio"] = m[2]
    if len(_probe_cache) > 500:
        _probe_cache.clear()
    _probe_cache[key] = info
    return info


def _ffmpeg_error(log: str) -> str:
    lines = [ln.strip() for ln in log.splitlines() if ln.strip()]
    for ln in reversed(lines):
        low = ln.lower()
        if "invalid data found" in low:
            return "The file is corrupted or uses an unsupported format."
        if "does not contain any stream" in low or "matches no streams" in low:
            return "The file does not contain the required audio or video stream."
    useful = [ln for ln in lines if not ln.startswith(("Press [q]", "frame=", "size="))]
    return "ffmpeg: " + (" | ".join(useful[-2:])[:400] if useful else "unknown error")


def run_ffmpeg(ctx: Ctx, in_args: list[str], out_args: list[str], dst: str,
               duration: float = 0.0, label: str = "Converting"):
    cmd = [ffmpeg_exe(), "-hide_banner", "-nostdin", "-y", *in_args, *out_args,
           "-progress", "pipe:1", "-nostats", dst]
    ctx.check()
    ctx.progress(0.0 if duration > 0 else None, label)
    with tempfile.TemporaryFile() as errf:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=errf, stdin=subprocess.DEVNULL,
                             creationflags=NO_WINDOW)
        ctx.proc = p
        try:
            assert p.stdout is not None
            for raw in p.stdout:
                if ctx.cancelled:
                    p.kill()
                    break
                line = raw.decode("ascii", "ignore").strip()
                if duration > 0 and line.startswith("out_time_us="):
                    try:
                        us = int(line.split("=", 1)[1])
                    except ValueError:
                        continue
                    ctx.progress(max(0.0, min(0.999, us / 1e6 / duration)), label)
            p.wait()
        finally:
            ctx.proc = None
        ctx.check()
        if p.returncode != 0:
            errf.seek(0)
            raise ConvertError(_ffmpeg_error(errf.read().decode("utf-8", "replace")))


# ---------------------------------------------------------------- audio ----

AUDIO_ENC = {
    "mp3": ["-c:a", "libmp3lame", "-q:a", "2"],
    "m4a": ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"],
    "wav": ["-c:a", "pcm_s16le"],
    "flac": ["-c:a", "flac"],
    "ogg": ["-c:a", "libvorbis", "-q:a", "5"],
    "opus": ["-c:a", "libopus", "-b:a", "128k"],
    "wma": ["-c:a", "wmav2", "-b:a", "192k"],
    "aiff": ["-c:a", "pcm_s16be"],
}
# Audio codecs that can be copied into the target container without re-encoding.
AUDIO_COPY = {"mp3": {"mp3"}, "m4a": {"aac", "alac"}, "flac": {"flac"}, "opus": {"opus"}, "ogg": {"vorbis"}}


def convert_audio(src: str, ctx: Ctx, fmt: str, from_video: bool = False) -> list[str]:
    info = probe(src)
    if not info["audio"]:
        raise ConvertError("The file contains no audio stream.")
    dst = ctx.out_file(src, fmt)
    copy = from_video and info["audio"] in AUDIO_COPY.get(fmt, ())
    codec = ["-c:a", "copy"] if copy else AUDIO_ENC[fmt]
    label = "Extracting audio" if from_video else "Converting audio"
    run_ffmpeg(ctx, ["-i", src], ["-map", "0:a:0", "-vn", "-sn", "-dn", *codec], dst, info["duration"], label)
    return [dst]


def audio_waveform(src: str, ctx: Ctx) -> list[str]:
    info = probe(src)
    if not info["audio"]:
        raise ConvertError("The file contains no audio stream.")
    dst = ctx.out_file(src, "png", " (vlna)")
    graph = "aformat=channel_layouts=mono,showwavespic=s=1800x400:colors=0x8b5cf6"
    run_ffmpeg(ctx, ["-i", src], ["-filter_complex", graph, "-frames:v", "1", "-update", "1"], dst, 0,
               "Creating waveform")
    return [dst]


# ---------------------------------------------------------------- video ----

EVEN = "scale=trunc(iw/2)*2:trunc(ih/2)*2"
H264 = ["-c:v", "libx264", "-preset", "medium", "-crf", "22", "-pix_fmt", "yuv420p"]
AAC = ["-c:a", "aac", "-b:a", "160k"]
VIDEO_ENC = {
    "mp4": H264 + AAC + ["-movflags", "+faststart"],
    "mov": H264 + AAC + ["-movflags", "+faststart"],
    "mkv": H264 + AAC,
    "webm": ["-c:v", "libvpx-vp9", "-crf", "33", "-b:v", "0", "-row-mt", "1", "-deadline", "good",
             "-cpu-used", "4", "-pix_fmt", "yuv420p", "-c:a", "libopus", "-b:a", "128k"],
    "avi": ["-c:v", "libxvid", "-q:v", "4", "-pix_fmt", "yuv420p", "-c:a", "libmp3lame", "-q:a", "4"],
    "wmv": ["-c:v", "wmv2", "-b:v", "4M", "-c:a", "wmav2", "-b:a", "192k"],
}


def _remux_args(info: dict, fmt: str) -> list[str] | None:
    """Arguments for a lossless re-pack into another container, if the codecs allow it."""
    v, a = info["video"], info["audio"]
    if fmt == "mkv":
        return ["-map", "0:v", "-map", "0:a?", "-map", "0:s?", "-c", "copy"]
    if fmt in ("mp4", "mov") and v in ("h264", "hevc") and a in (None, "aac", "mp3"):
        args = ["-map", "0:v:0", "-map", "0:a?", "-c", "copy", "-sn", "-dn", "-movflags", "+faststart"]
        if v == "hevc":
            args += ["-tag:v", "hvc1"]
        return args
    if fmt == "webm" and v in ("vp8", "vp9", "av1") and a in (None, "opus", "vorbis"):
        return ["-map", "0:v:0", "-map", "0:a?", "-c", "copy", "-sn", "-dn"]
    return None


def convert_video(src: str, ctx: Ctx, fmt: str) -> list[str]:
    info = probe(src)
    if not info["video"]:
        raise ConvertError("The file contains no video stream.")
    dst = ctx.out_file(src, fmt)
    remux = _remux_args(info, fmt)
    if remux:
        try:
            run_ffmpeg(ctx, ["-i", src], remux, dst, info["duration"], "Remuxing without quality loss")
            return [dst]
        except ConvertError:
            pass  # fall back to full re-encode
    out = ["-map", "0:v:0", "-map", "0:a?", "-sn", "-dn", "-vf", EVEN, *VIDEO_ENC[fmt]]
    run_ffmpeg(ctx, ["-i", src], out, dst, info["duration"], "Encoding video")
    return [dst]


def video_to_gif(src: str, ctx: Ctx) -> list[str]:
    info = probe(src)
    if not info["video"]:
        raise ConvertError("The file contains no video stream.")
    dst = ctx.out_file(src, "gif")
    dur = min(info["duration"] or GIF_MAX_SECONDS, GIF_MAX_SECONDS)
    vf = ("fps=12,scale='min(480,iw)':-2:flags=lanczos,split[a][b];"
          "[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4")
    run_ffmpeg(ctx, ["-t", str(GIF_MAX_SECONDS), "-i", src], ["-vf", vf, "-loop", "0", "-an"], dst, dur,
               "Creating GIF")
    return [dst]


def video_small(src: str, ctx: Ctx) -> list[str]:
    info = probe(src)
    if not info["video"]:
        raise ConvertError("The file contains no video stream.")
    dst = ctx.out_file(src, "mp4", " (smaller)")
    # Shorter side at most 720 px, both sides even.
    vf = ("scale='if(gte(iw,ih),-2,min(720,trunc(iw/2)*2))'"
          ":'if(gte(iw,ih),min(720,trunc(ih/2)*2),-2)'")
    out = ["-map", "0:v:0", "-map", "0:a?", "-sn", "-dn", "-vf", vf,
           "-c:v", "libx264", "-preset", "medium", "-crf", "27", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart"]
    run_ffmpeg(ctx, ["-i", src], out, dst, info["duration"], "Resizing video")
    return [dst]


def video_mute(src: str, ctx: Ctx) -> list[str]:
    info = probe(src)
    ext = split_name(src)[1] or "mp4"
    dst = ctx.out_file(src, ext, " (muted)")
    try:
        run_ffmpeg(ctx, ["-i", src], ["-map", "0", "-map", "-0:a", "-c", "copy"], dst, info["duration"],
                   "Removing audio")
    except ConvertError:
        run_ffmpeg(ctx, ["-i", src], ["-map", "0:v:0", "-c", "copy", "-an"], dst, info["duration"],
                   "Removing audio")
    return [dst]


def video_frame(src: str, ctx: Ctx) -> list[str]:
    info = probe(src)
    if not info["video"]:
        raise ConvertError("The file contains no video stream.")
    t = info["duration"] * 0.1 if info["duration"] > 2 else 0
    dst = ctx.out_file(src, "jpg", " (frame)")
    run_ffmpeg(ctx, ["-ss", f"{t:.2f}", "-i", src], ["-frames:v", "1", "-q:v", "2", "-update", "1"], dst, 0,
               "Saving frame")
    return [dst]


def video_frames(src: str, ctx: Ctx) -> list[str]:
    info = probe(src)
    if not info["video"]:
        raise ConvertError("The file contains no video stream.")
    stem = split_name(src)[0]
    folder = ctx.out_folder(os.path.dirname(src), f"{stem} (frames)")
    pattern = os.path.join(folder, stem.replace("%", "%%") + "-%04d.png")
    dur = min(info["duration"], 300)
    run_ffmpeg(ctx, ["-i", src], ["-vf", "fps=1", "-frames:v", "300"], pattern, dur, "Saving frames (1 per second)")
    return [folder]


# ------------------------------------------------------------ thumbnails ----

def _jpeg_pipe(args: list[str], timeout: float = 20) -> bytes | None:
    cmd = [ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-nostdin", *args,
           "-f", "image2pipe", "-c:v", "mjpeg", "-q:v", "4", "-"]
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout, creationflags=NO_WINDOW)
    except subprocess.TimeoutExpired:
        return None
    return r.stdout if r.returncode == 0 and r.stdout else None


def video_thumb(path: str, size: int) -> bytes | None:
    vf = f"scale={size}:{size}:force_original_aspect_ratio=decrease"
    for t in ("1", "0"):
        data = _jpeg_pipe(["-ss", t, "-i", path, "-frames:v", "1", "-vf", vf])
        if data:
            return data
    return None


def audio_cover(path: str, size: int) -> bytes | None:
    vf = f"scale={size}:{size}:force_original_aspect_ratio=decrease"
    return _jpeg_pipe(["-i", path, "-map", "0:v:0", "-frames:v", "1", "-vf", vf])
