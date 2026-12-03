"""Document conversions: PDF / e-books (PyMuPDF), Word (mammoth), Markdown, text, HTML."""
from __future__ import annotations

import html as htmlmod
import io
import os
import re
from html.parser import HTMLParser

import pymupdf
from PIL import Image, ImageOps

from .common import ConvertError, Ctx, norm_ext, read_text, split_name, write_text
from .images import flatten, pix_to_pil, save_still

PAGE_DPI = 150

HTML_PAGE = """<!doctype html>
<html lang="cs">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
body {{ font-family: "Segoe UI", Calibri, Arial, sans-serif; max-width: 860px; margin: 40px auto;
       padding: 0 24px; line-height: 1.6; color: #1f2328; background: #fff; }}
h1, h2, h3 {{ line-height: 1.25; }}
img {{ max-width: 100%; }}
table {{ border-collapse: collapse; margin: 1em 0; }}
th, td {{ border: 1px solid #d0d7de; padding: 6px 10px; text-align: left; vertical-align: top; }}
th {{ background: #f6f8fa; }}
pre, code {{ font-family: Consolas, monospace; font-size: 0.92em; }}
pre {{ background: #f6f8fa; padding: 12px; border-radius: 6px; overflow: auto; white-space: pre-wrap; }}
blockquote {{ margin: 0; padding-left: 1em; border-left: 4px solid #d0d7de; color: #57606a; }}
.page {{ position: relative; margin: 0 auto 24px; }}
{extra}
</style>
</head>
<body>
{body}
</body>
</html>
"""


def html_page(title: str, body: str, extra_css: str = "") -> str:
    return HTML_PAGE.format(title=htmlmod.escape(title), body=body, extra=extra_css)


# ------------------------------------------------------- HTML -> PDF ----

def _pdf_fonts(archive: pymupdf.Archive) -> str:
    """Use Windows fonts so Czech characters render nicely in generated PDFs."""
    fonts = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    families = [("calibri.ttf", "calibrib.ttf", "calibrii.ttf", "calibriz.ttf"),
                ("arial.ttf", "arialbd.ttf", "ariali.ttf", "arialbi.ttf")]
    css = ""
    for reg, bold, ital, both in families:
        if all(os.path.exists(os.path.join(fonts, f)) for f in (reg, bold, ital, both)):
            archive.add(fonts)
            css += (f"@font-face {{font-family: DocFont; src: url({reg});}}\n"
                    f"@font-face {{font-family: DocFont; src: url({bold}); font-weight: bold;}}\n"
                    f"@font-face {{font-family: DocFont; src: url({ital}); font-style: italic;}}\n"
                    f"@font-face {{font-family: DocFont; src: url({both}); font-weight: bold; font-style: italic;}}\n")
            if os.path.exists(os.path.join(fonts, "consola.ttf")):
                css += "@font-face {font-family: DocMono; src: url(consola.ttf);}\n"
            break
    return css


PDF_CSS = """
body { font-family: DocFont, sans-serif; font-size: 11pt; line-height: 1.4; color: #111; }
h1 { font-size: 20pt; margin: 0 0 8pt 0; } h2 { font-size: 16pt; margin: 12pt 0 6pt 0; }
h3 { font-size: 13pt; margin: 10pt 0 4pt 0; }
p { margin: 0 0 7pt 0; }
table { border-collapse: collapse; margin: 6pt 0; }
th, td { border: 0.5pt solid #888; padding: 3pt 5pt; }
th { background-color: #eee; }
pre, code { font-family: DocMono, monospace; font-size: 9.5pt; }
pre { white-space: pre-wrap; background-color: #f3f3f3; padding: 6pt; }
pre.plain { background-color: transparent; padding: 0; font-size: 10pt; }
blockquote { margin-left: 12pt; color: #444; }
img { max-width: 100%; }
"""


def html_to_pdf(body: str, dst: str, ctx: Ctx, base_dir: str | None = None):
    archive = pymupdf.Archive()
    if base_dir and os.path.isdir(base_dir):
        archive.add(base_dir)
    css = _pdf_fonts(archive) + PDF_CSS
    story = pymupdf.Story(html=body, user_css=css, archive=archive)
    buf = io.BytesIO()
    writer = pymupdf.DocumentWriter(buf)
    mediabox = pymupdf.paper_rect("a4")
    where = mediabox + (56, 56, -56, -56)
    more, pages = True, 0
    while more:
        ctx.check()
        dev = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(dev)
        writer.end_page()
        pages += 1
        ctx.progress(None, f"Laying out page {pages}")
        if pages > 5000:
            break
    writer.close()
    # Embed only the glyphs that are used (whole Windows fonts would add megabytes).
    ctx.progress(None, "Reducing font sizes")
    doc = pymupdf.open("pdf", buf.getvalue())
    try:
        doc.subset_fonts()
    except Exception:
        pass
    doc.save(dst, garbage=4, deflate=True)
    doc.close()


_BODY_RE = re.compile(r"<body[^>]*>(.*)</body>", re.S | re.I)


def _strip_html_doc(text: str) -> str:
    """Keep only the <body> of a full HTML document (styles in <head> confuse the PDF engine)."""
    m = _BODY_RE.search(text)
    return m.group(1) if m else text


class _TextExtractor(HTMLParser):
    BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article",
             "header", "footer", "pre", "blockquote", "table", "ul", "ol"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head"):
            self.skip += 1
        elif tag in self.BLOCK:
            self.parts.append("\n")
        if tag == "li":
            self.parts.append("• ")
        elif tag in ("td", "th"):
            self.parts.append("\t")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head"):
            self.skip = max(0, self.skip - 1)
        elif tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def html_to_text(text: str) -> str:
    p = _TextExtractor()
    p.feed(text)
    out = "".join(p.parts)
    out = re.sub(r"[ \t]+\n", "\n", out)
    out = re.sub(r"\n{3,}", "\n\n", out)
    return out.strip() + "\n"


# ------------------------------------------------- PDF / e-books ----

def _open_doc(src: str) -> pymupdf.Document:
    try:
        doc = pymupdf.open(src)
    except Exception as e:
        raise ConvertError(f"Cannot open document: {e}") from e
    if doc.needs_pass:
        raise ConvertError("The document is password-protected.")
    if doc.page_count == 0:
        raise ConvertError("The document has no pages.")
    return doc


def doc_to_images(src: str, ctx: Ctx, fmt: str) -> list[str]:
    doc = _open_doc(src)
    n = doc.page_count
    stem = split_name(src)[0]
    folder = None
    if n == 1:
        single = ctx.out_file(src, fmt)
    else:
        folder = ctx.out_folder(os.path.dirname(src), f"{stem} ({fmt.upper()})")
    digits = max(2, len(str(n)))
    for i, page in enumerate(doc):
        ctx.check()
        ctx.progress(i / n, f"Page {i + 1} of {n}")
        pix = page.get_pixmap(dpi=PAGE_DPI, alpha=False)
        path = single if folder is None else os.path.join(folder, f"{stem}-{i + 1:0{digits}d}.{fmt}")
        if fmt == "png":
            pix.save(path)
        else:
            save_still(pix_to_pil(pix), path, fmt)
    doc.close()
    return [folder or single]


def doc_to_text(src: str, ctx: Ctx, fmt: str) -> list[str]:
    doc = _open_doc(src)
    n = doc.page_count
    parts = []
    for i, page in enumerate(doc):
        ctx.check()
        ctx.progress(i / n, f"Reading text from page {i + 1} of {n}")
        parts.append(page.get_text("text" if fmt == "txt" else "html"))
    doc.close()
    dst = ctx.out_file(src, fmt)
    if fmt == "txt":
        text = "\n\n".join(p.strip("\n") for p in parts).strip()
        if not text:
            raise ConvertError("The document contains no text. It may be a scan.")
        write_text(dst, text + "\n", bom=True)
    else:
        body = "\n".join(f'<section class="page">{p}</section>' for p in parts)
        write_text(dst, html_page(split_name(src)[0], body, "body{max-width:none}"))
    return [dst]


def doc_to_pdf(src: str, ctx: Ctx) -> list[str]:
    ctx.progress(None, "Converting to PDF")
    doc = _open_doc(src)
    pdf = pymupdf.open("pdf", doc.convert_to_pdf())
    dst = ctx.out_file(src, "pdf")
    pdf.save(dst, garbage=3, deflate=True)
    return [dst]


# ------------------------------------------------------ Word (docx) ----

def _docx_html(src: str) -> str:
    import mammoth

    with open(src, "rb") as f:
        return mammoth.convert_to_html(f).value


def docx_convert(src: str, ctx: Ctx, fmt: str) -> list[str]:
    import mammoth

    ctx.progress(None, "Reading Word document")
    title = split_name(src)[0]
    dst = ctx.out_file(src, fmt)
    if fmt == "html":
        write_text(dst, html_page(title, _docx_html(src)))
    elif fmt == "md":
        with open(src, "rb") as f:
            write_text(dst, mammoth.convert_to_markdown(f).value)
    elif fmt == "txt":
        with open(src, "rb") as f:
            write_text(dst, mammoth.extract_raw_text(f).value, bom=True)
    elif fmt == "pdf":
        html_to_pdf(_docx_html(src), dst, ctx)
    return [dst]


# ------------------------------------------- Markdown / text / HTML ----

def md_to_html(text: str) -> str:
    import markdown

    return markdown.markdown(text, extensions=["extra", "sane_lists"])


def _source_html(src: str) -> str:
    """Body HTML for a .md / .txt / .html source."""
    ext = norm_ext(src)
    text = read_text(src)
    if ext == "md":
        return md_to_html(text)
    if ext == "html":
        return _strip_html_doc(text)
    return f'<pre class="plain">{htmlmod.escape(text)}</pre>'


def text_convert(src: str, ctx: Ctx, fmt: str) -> list[str]:
    """Conversions for .txt, .md and .html sources."""
    ctx.progress(None, "Converting text")
    ext = norm_ext(src)
    title = split_name(src)[0]
    dst = ctx.out_file(src, fmt)
    if fmt == "html":
        write_text(dst, html_page(title, _source_html(src)))
    elif fmt == "pdf":
        html_to_pdf(_source_html(src), dst, ctx, base_dir=os.path.dirname(src))
    elif fmt == "txt":
        write_text(dst, html_to_text(_source_html(src)), bom=True)
    elif fmt == "docx":
        text = read_text(src)
        if ext == "md":
            md_to_docx(text, dst)
        else:
            plain_to_docx(text, dst)
    elif fmt == "md":
        write_text(dst, read_text(src))
    return [dst]


def plain_to_docx(text: str, dst: str):
    from docx import Document

    doc = Document()
    for line in text.splitlines():
        doc.add_paragraph(line)
    doc.save(dst)


_INLINE = re.compile(r"(\*\*[^*]+\*\*|__[^_]+__|`[^`]+`|\*[^*\s][^*]*\*|(?<!\w)_[^_]+_(?!\w))")


def _add_inline(par, text: str):
    text = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    for part in _INLINE.split(text):
        if not part:
            continue
        if part[:2] in ("**", "__") and len(part) > 4:
            par.add_run(part[2:-2]).bold = True
        elif part[0] == "`" and len(part) > 2:
            par.add_run(part[1:-1]).font.name = "Consolas"
        elif part[0] in "*_" and len(part) > 2:
            par.add_run(part[1:-1]).italic = True
        else:
            par.add_run(part)


def md_to_docx(text: str, dst: str):
    """Small Markdown -> Word converter: headings, lists, quotes, code blocks, tables, bold/italic."""
    from docx import Document
    from docx.shared import Pt

    doc = Document()
    para: list[str] = []
    table: list[list[str]] = []
    code: list[str] | None = None

    def flush_para():
        if para:
            _add_inline(doc.add_paragraph(), " ".join(s.strip() for s in para))
            para.clear()

    def flush_table():
        rows = [r for r in table if not all(re.fullmatch(r":?-{2,}:?", c.strip()) for c in r if c.strip())]
        table.clear()
        if not rows:
            return
        cols = max(len(r) for r in rows)
        t = doc.add_table(rows=len(rows), cols=cols)
        t.style = "Table Grid"
        for i, r in enumerate(rows):
            for j, c in enumerate(r):
                cell = t.cell(i, j)
                cell.text = ""
                _add_inline(cell.paragraphs[0], c.strip())
                if i == 0:
                    for run in cell.paragraphs[0].runs:
                        run.bold = True

    for raw in text.splitlines():
        line = raw.rstrip()
        if code is not None:
            if line.strip().startswith("```"):
                run = doc.add_paragraph().add_run("\n".join(code))
                run.font.name = "Consolas"
                run.font.size = Pt(9.5)
                code = None
            else:
                code.append(raw)
            continue
        if line.strip().startswith("```"):
            flush_para(); flush_table()
            code = []
            continue
        if line.strip().startswith("|"):
            flush_para()
            table.append(line.strip().strip("|").split("|"))
            continue
        if table:
            flush_table()
        if not line.strip():
            flush_para()
            continue
        if m := re.match(r"^(#{1,6})\s+(.*)", line):
            flush_para()
            doc.add_heading(m[2].strip("# "), level=len(m[1]))
        elif re.match(r"^\s*(-{3,}|\*{3,}|_{3,})\s*$", line):
            flush_para()
        elif m := re.match(r"^\s*[-*+]\s+(.*)", line):
            flush_para()
            _add_inline(doc.add_paragraph(style="List Bullet"), m[1])
        elif m := re.match(r"^\s*\d+[.)]\s+(.*)", line):
            flush_para()
            _add_inline(doc.add_paragraph(style="List Number"), m[1])
        elif m := re.match(r"^>\s?(.*)", line):
            flush_para()
            _add_inline(doc.add_paragraph(style="Quote"), m[1])
        else:
            para.append(line)
    if code:
        doc.add_paragraph().add_run("\n".join(code)).font.name = "Consolas"
    flush_para()
    flush_table()
    doc.save(dst)


# --------------------------------------------------- merge into PDF ----

def merge_to_pdf(paths: list[str], ctx: Ctx) -> list[str]:
    out = pymupdf.open()
    n = len(paths)
    for i, p in enumerate(paths):
        ctx.check()
        ctx.progress(i / n, f"Adding {os.path.basename(p)}")
        ext = norm_ext(p)
        if ext in ("pdf", "epub", "xps", "oxps", "fb2", "mobi", "cbz", "svg"):
            src = _open_doc(p)
            if not src.is_pdf:
                src = pymupdf.open("pdf", src.convert_to_pdf())
            out.insert_pdf(src)
            continue
        try:
            with Image.open(p) as im:
                im.seek(0)
                im = ImageOps.exif_transpose(im) or im
                w, h = im.size
                import io

                buf = io.BytesIO()
                if ext == "png" or im.mode in ("RGBA", "LA", "P", "1"):
                    flatten(im).save(buf, "PNG")
                else:
                    flatten(im).save(buf, "JPEG", quality=92)
        except Exception as e:
            raise ConvertError(f"{os.path.basename(p)}: cannot load image ({e})") from e
        page_w = 595 if h >= w else 842  # A4 width, portrait or landscape
        page = out.new_page(width=page_w, height=page_w * h / w)
        page.insert_image(page.rect, stream=buf.getvalue())
    folder = os.path.dirname(paths[0])
    dst = ctx.reserve(os.path.join(folder, "Combined.pdf"))
    out.save(dst, garbage=3, deflate=True)
    return [dst]
