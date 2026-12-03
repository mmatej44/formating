"""Table data conversions: CSV / TSV, Excel (xlsx), JSON."""
from __future__ import annotations

import csv
import datetime as dt
import html as htmlmod
import io
import json
import os
import re

from .common import ConvertError, Ctx, norm_ext, read_text, safe_filename, split_name, write_text
from .docs import html_page

Sheet = tuple[str, list[list]]  # (name, rows)


# ------------------------------------------------------------ reading ----

def read_csv(src: str) -> tuple[list[list[str]], str]:
    text = read_text(src)
    try:
        dialect = csv.Sniffer().sniff(text[:20000], delimiters=",;\t|")
        delim = dialect.delimiter
    except csv.Error:
        delim = "\t" if norm_ext(src) == "tsv" else ","
    rows = [r for r in csv.reader(io.StringIO(text), delimiter=delim)]
    while rows and not any(c.strip() for c in rows[-1]):
        rows.pop()
    return rows, delim


def _plain(v):
    """Excel cell value -> JSON-friendly value."""
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer() and abs(v) < 1e15:
        return int(v)
    if isinstance(v, dt.datetime):
        return v.date().isoformat() if v.time() == dt.time(0) else v.isoformat(sep=" ")
    if isinstance(v, (dt.date, dt.time)):
        return v.isoformat()
    return v


def read_xlsx(src: str) -> list[Sheet]:
    import openpyxl

    try:
        wb = openpyxl.load_workbook(src, read_only=True, data_only=True)
    except Exception as e:
        raise ConvertError(f"Cannot open spreadsheet: {e}") from e
    sheets = []
    for ws in wb.worksheets:
        rows = [[_plain(v) for v in row] for row in ws.iter_rows(values_only=True)]
        while rows and all(v == "" for v in rows[-1]):
            rows.pop()
        width = max((max((i + 1 for i, v in enumerate(r) if v != ""), default=0) for r in rows), default=0)
        rows = [r[:width] + [""] * (width - len(r[:width])) for r in rows]
        if rows:
            sheets.append((ws.title, rows))
    wb.close()
    if not sheets:
        raise ConvertError("The spreadsheet is empty.")
    return sheets


def _flatten(obj, prefix="") -> dict:
    out = {}
    for k, v in obj.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(_flatten(v, key + "."))
        elif isinstance(v, list):
            out[key] = json.dumps(v, ensure_ascii=False)
        else:
            out[key] = v
    return out


def read_json_table(src: str) -> list[list]:
    try:
        data = json.loads(read_text(src))
    except json.JSONDecodeError as e:
        raise ConvertError(f"Invalid JSON: {e}") from e
    if isinstance(data, dict):
        lists = [v for v in data.values() if isinstance(v, list)]
        data = lists[0] if len(data) == 1 and lists else [data]
    if not isinstance(data, list) or not data:
        raise ConvertError("JSON must contain a list of records.")
    records = [_flatten(x) if isinstance(x, dict) else {"hodnota": x} for x in data]
    header: list[str] = []
    for r in records:
        for k in r:
            if k not in header:
                header.append(k)
    return [header] + [[("" if r.get(k) is None else r.get(k, "")) for k in header] for r in records]


def read_table(src: str) -> list[Sheet]:
    ext = norm_ext(src)
    name = split_name(src)[0]
    if ext in ("csv", "tsv"):
        return [(name, read_csv(src)[0])]
    if ext == "xlsx":
        return read_xlsx(src)
    if ext == "json":
        return [(name, read_json_table(src))]
    raise ConvertError("Unsupported data source.")


# ------------------------------------------------------------ writing ----

_INT = re.compile(r"-?(0|[1-9]\d{0,14})")
_FLOAT = re.compile(r"-?\d+\.\d+")
_FLOAT_COMMA = re.compile(r"-?\d+,\d+")


def _typed(v, decimal_comma: bool):
    if not isinstance(v, str):
        return v
    t = v.strip()
    if _INT.fullmatch(t):
        return int(t)
    if _FLOAT.fullmatch(t):
        return float(t)
    if decimal_comma and _FLOAT_COMMA.fullmatch(t):
        return float(t.replace(",", "."))
    return v


def _records(rows: list[list]) -> list[dict]:
    if not rows:
        return []
    header, seen = [], {}
    for i, h in enumerate(rows[0]):
        h = str(h).strip() or f"sloupec_{i + 1}"
        if h in seen:
            seen[h] += 1
            h = f"{h}_{seen[h]}"
        else:
            seen[h] = 1
        header.append(h)
    out = []
    for r in rows[1:]:
        rec = {}
        for i, v in enumerate(r):
            rec[header[i] if i < len(header) else f"sloupec_{i + 1}"] = v
        for h in header[len(r):]:
            rec[h] = ""
        out.append(rec)
    return out


def _write_xlsx(sheets: list[Sheet], dst: str, decimal_comma: bool):
    import openpyxl
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter

    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for name, rows in sheets:
        ws = wb.create_sheet(safe_filename(name)[:31])
        for r in rows:
            ws.append([_typed(v, decimal_comma) for v in r])
        if rows:
            for c in ws[1]:
                c.font = Font(bold=True)
            ws.freeze_panes = "A2"
            widths: dict[int, int] = {}
            for r in rows[:500]:
                for i, v in enumerate(r):
                    widths[i] = max(widths.get(i, 0), len(str(v)))
            for i, w in widths.items():
                ws.column_dimensions[get_column_letter(i + 1)].width = min(60, max(8, w + 2))
    wb.save(dst)


def _table_html(rows: list[list]) -> str:
    if not rows:
        return "<p>(empty)</p>"
    head = "".join(f"<th>{htmlmod.escape(str(v))}</th>" for v in rows[0])
    body = "\n".join("<tr>" + "".join(f"<td>{htmlmod.escape(str(v))}</td>" for v in r) + "</tr>" for r in rows[1:])
    return f"<table><thead><tr>{head}</tr></thead><tbody>\n{body}\n</tbody></table>"


def _write_csv(rows: list[list], dst: str, delim: str = ","):
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=delim, lineterminator="\r\n")
    for r in rows:
        w.writerow(["" if v is None else v for v in r])
    write_text(dst, buf.getvalue(), bom=True)


def data_convert(src: str, ctx: Ctx, fmt: str) -> list[str]:
    ctx.progress(None, "Reading data")
    sheets = read_table(src)
    decimal_comma = norm_ext(src) in ("csv", "tsv") and read_csv(src)[1] == ";"
    ctx.check()
    ctx.progress(None, f"Zapisuji {fmt.upper()}")
    title = split_name(src)[0]

    if fmt == "xlsx":
        dst = ctx.out_file(src, "xlsx")
        _write_xlsx(sheets, dst, decimal_comma)
        return [dst]

    if fmt == "json":
        dst = ctx.out_file(src, "json")
        if len(sheets) == 1:
            data = _records(sheets[0][1])
        else:
            data = {name: _records(rows) for name, rows in sheets}
        write_text(dst, json.dumps(data, ensure_ascii=False, indent=2, default=str) + "\n")
        return [dst]

    if fmt == "html":
        dst = ctx.out_file(src, "html")
        parts = []
        for name, rows in sheets:
            if len(sheets) > 1:
                parts.append(f"<h2>{htmlmod.escape(name)}</h2>")
            parts.append(_table_html(rows))
        write_text(dst, html_page(title, "\n".join(parts), "body{max-width:none}"))
        return [dst]

    if fmt in ("csv", "tsv"):
        delim = "\t" if fmt == "tsv" else ","
        if len(sheets) == 1:
            dst = ctx.out_file(src, fmt)
            _write_csv(sheets[0][1], dst, delim)
            return [dst]
        folder = ctx.out_folder(os.path.dirname(src), f"{title} ({fmt.upper()})")
        for name, rows in sheets:
            _write_csv(rows, os.path.join(folder, f"{safe_filename(name)}.{fmt}"), delim)
        return [folder]

    raise ConvertError(f"Unsupported format: {fmt}")
