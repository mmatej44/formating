"""Image conversions (Pillow) and SVG rendering (PyMuPDF)."""
from __future__ import annotations

import pymupdf
from PIL import Image, ImageOps, features

from .common import ConvertError, Ctx, norm_ext

try:  # iPhone photos (HEIC)
    import pillow_heif

    pillow_heif.register_heif_opener()
except Exception:  # pragma: no cover
    pass

Image.MAX_IMAGE_PIXELS = 300_000_000

try:
    AVIF = bool(features.check("avif"))
except Exception:
    AVIF = False

PIL_FMT = {
    "jpg": "JPEG", "png": "PNG", "webp": "WEBP", "gif": "GIF", "bmp": "BMP",
    "tiff": "TIFF", "ico": "ICO", "pdf": "PDF", "avif": "AVIF",
}


def has_alpha(im: Image.Image) -> bool:
    return im.mode in ("RGBA", "LA", "PA", "RGBa") or (im.mode == "P" and "transparency" in im.info)


def flatten(im: Image.Image, bg=(255, 255, 255)) -> Image.Image:
    """Remove transparency by putting the image on a white background."""
    if has_alpha(im):
        im = im.convert("RGBA")
        base = Image.new("RGB", im.size, bg)
        base.paste(im, mask=im.getchannel("A"))
        return base
    return im if im.mode == "RGB" else im.convert("RGB")


def rgb_or_rgba(im: Image.Image) -> Image.Image:
    want = "RGBA" if has_alpha(im) else "RGB"
    return im if im.mode == want else im.convert(want)


def pix_to_pil(pix: pymupdf.Pixmap) -> Image.Image:
    if pix.n not in (3, 4):
        pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
    mode = "RGBA" if pix.alpha else "RGB"
    return Image.frombytes(mode, (pix.width, pix.height), pix.samples)


def save_still(im: Image.Image, dst: str, fmt: str):
    if fmt == "jpg":
        flatten(im).save(dst, "JPEG", quality=92, optimize=True)
    elif fmt == "png":
        if im.mode not in ("1", "L", "LA", "P", "RGB", "RGBA", "I", "I;16"):
            im = rgb_or_rgba(im)
        im.save(dst, "PNG")
    elif fmt == "webp":
        rgb_or_rgba(im).save(dst, "WEBP", quality=90, method=4)
    elif fmt == "avif":
        rgb_or_rgba(im).save(dst, "AVIF", quality=80)
    elif fmt == "gif":
        rgb_or_rgba(im).save(dst, "GIF")
    elif fmt == "bmp":
        flatten(im).save(dst, "BMP")
    elif fmt == "tiff":
        if im.mode not in ("1", "L", "LA", "RGB", "RGBA", "CMYK", "I;16"):
            im = rgb_or_rgba(im)
        im.save(dst, "TIFF", compression="tiff_lzw")
    elif fmt == "ico":
        im = im.convert("RGBA")
        side = max(im.size)
        square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        square.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
        sizes = [s for s in (16, 24, 32, 48, 64, 128, 256) if s <= side] or [side]
        square.save(dst, "ICO", sizes=[(s, s) for s in sizes])
    elif fmt == "pdf":
        flatten(im).save(dst, "PDF", resolution=150)
    else:
        raise ConvertError(f"Nepodporovaný formát: {fmt}")


def _frames(im: Image.Image):
    frames, durations = [], []
    for i in range(getattr(im, "n_frames", 1)):
        im.seek(i)
        frames.append(im.convert("RGBA"))
        durations.append(im.info.get("duration", 100) or 100)
    return frames, durations


def convert_image(src: str, ctx: Ctx, fmt: str) -> list[str]:
    ctx.progress(None, "Načítám obrázek")
    try:
        im = Image.open(src)
    except Exception as e:
        raise ConvertError("Obrázek nejde otevřít – soubor je poškozený nebo to není podporovaný obrázek.") from e
    dst = ctx.out_file(src, fmt)
    n_frames = getattr(im, "n_frames", 1)
    with im:
        if n_frames > 1 and fmt in ("gif", "webp"):  # keep the animation
            ctx.progress(None, "Převádím animaci")
            frames, durations = _frames(im)
            kw = dict(save_all=True, append_images=frames[1:], duration=durations,
                      loop=im.info.get("loop", 0))
            if fmt == "gif":
                kw["disposal"] = 2
            else:
                kw["quality"] = 90
            frames[0].save(dst, PIL_FMT[fmt], **kw)
        elif n_frames > 1 and fmt in ("pdf", "tiff") and norm_ext(src) == "tiff":  # multi-page scan
            pages = []
            for i in range(n_frames):
                im.seek(i)
                pages.append(flatten(im.copy()) if fmt == "pdf" else rgb_or_rgba(im.copy()))
            kw = {"resolution": 150} if fmt == "pdf" else {"compression": "tiff_lzw"}
            pages[0].save(dst, PIL_FMT[fmt], save_all=True, append_images=pages[1:], **kw)
        else:
            im.seek(0)
            im.load()
            still = ImageOps.exif_transpose(im) or im
            ctx.progress(None, f"Ukládám {fmt.upper()}")
            save_still(still, dst, fmt)
    return [dst]


def render_svg(src: str) -> Image.Image:
    doc = pymupdf.open(src)
    try:
        page = doc[0]
        r = page.rect
        zoom = min(16.0, max(1.0, 1600 / max(r.width, r.height, 1)))
        pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=True)
        return pix_to_pil(pix)
    finally:
        doc.close()


def convert_svg(src: str, ctx: Ctx, fmt: str) -> list[str]:
    ctx.progress(None, "Vykresluji SVG")
    dst = ctx.out_file(src, fmt)
    if fmt == "pdf":
        doc = pymupdf.open(src)
        pdf = pymupdf.open("pdf", doc.convert_to_pdf())
        pdf.save(dst, garbage=3, deflate=True)
        return [dst]
    save_still(render_svg(src), dst, fmt)
    return [dst]
