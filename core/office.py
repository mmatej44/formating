"""Conversions through installed Microsoft Office (Word, Excel, PowerPoint).

Office is driven over COM from a short PowerShell script, so no extra Python
packages are needed. Our own Office instance is only closed when no other
document is open in it, so documents the user has open are never touched.
"""
from __future__ import annotations

import base64
import os
import subprocess
import threading
import winreg

from .common import NO_WINDOW, ConvertError, Ctx, split_name

_lock = threading.Lock()
_available: dict[str, bool] = {}


def available(app: str) -> bool:
    if app not in _available:
        try:
            winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, f"{app}.Application\\CLSID"))
            _available[app] = True
        except OSError:
            _available[app] = False
    return _available[app]


_PRELUDE = r"""
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$src = $env:FMT_SRC; $dst = $env:FMT_DST; $code = [int]$env:FMT_CODE
$m = [Type]::Missing
$pw = 'fmt-no-password'
"""

WORD_PS = _PRELUDE + r"""
$app = $null; $doc = $null
try {
  $app = New-Object -ComObject Word.Application
  $app.Visible = $false
  $app.DisplayAlerts = 0
  # FileName, ConfirmConversions, ReadOnly, AddToRecent, PasswordDocument, PasswordTemplate,
  # Revert, WritePasswordDocument, WritePasswordTemplate, Format, Encoding, Visible
  $doc = $app.Documents.Open($src, $false, $true, $false, $pw, $pw, $m, $pw, $pw, $m, $m, $false)
  if ($code -eq 2) {
    $doc.SaveAs2($dst, 2, $false, '', $false, '', $false, $false, $false, $false, $false, 65001)
  } else {
    $doc.SaveAs2($dst, $code)
  }
} catch {
  [Console]::Error.WriteLine($_.Exception.Message); exit 1
} finally {
  if ($doc -ne $null) { try { $doc.Close(0) } catch {} }
  if ($app -ne $null) {
    try { if ($app.Documents.Count -eq 0) { $app.Quit(0) } } catch {}
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($app)
  }
}
"""

EXCEL_PS = _PRELUDE + r"""
$app = $null; $wb = $null
try {
  $app = New-Object -ComObject Excel.Application
  $app.Visible = $false
  $app.DisplayAlerts = $false
  # FileName, UpdateLinks, ReadOnly, Format, Password
  $wb = $app.Workbooks.Open($src, 0, $true, $m, $pw)
  if ($code -lt 0) { $wb.ExportAsFixedFormat(0, $dst) } else { $wb.SaveAs($dst, $code) }
} catch {
  [Console]::Error.WriteLine($_.Exception.Message); exit 1
} finally {
  if ($wb -ne $null) { try { $wb.Close($false) } catch {} }
  if ($app -ne $null) {
    try { if ($app.Workbooks.Count -eq 0) { $app.Quit() } } catch {}
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($app)
  }
}
"""

POWERPOINT_PS = _PRELUDE + r"""
$app = $null; $pres = $null
try {
  $app = New-Object -ComObject PowerPoint.Application
  # FileName, ReadOnly, Untitled, WithWindow
  $pres = $app.Presentations.Open($src, -1, 0, 0)
  if ($code -eq 0) {
    $w = 1920
    $h = [int]($w * $pres.PageSetup.SlideHeight / $pres.PageSetup.SlideWidth)
    $i = 1
    foreach ($s in $pres.Slides) {
      $name = '{0}-{1:D2}.png' -f $env:FMT_STEM, $i
      $s.Export((Join-Path $dst $name), 'PNG', $w, $h)
      $i++
    }
  } else {
    $pres.SaveAs($dst, $code)
  }
} catch {
  [Console]::Error.WriteLine($_.Exception.Message); exit 1
} finally {
  if ($pres -ne $null) { try { $pres.Close() } catch {} }
  if ($app -ne $null) {
    try { if ($app.Presentations.Count -eq 0) { $app.Quit() } } catch {}
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($app)
  }
}
"""

WORD_CODES = {"pdf": 17, "docx": 16, "rtf": 6, "odt": 23, "txt": 2, "html": 10}
EXCEL_CODES = {"pdf": -1, "xlsx": 51, "csv": 62, "ods": 60}
PPT_CODES = {"pdf": 32, "pptx": 24, "png": 0}


def _run(app: str, script: str, env_extra: dict, ctx: Ctx, timeout: int = 300):
    if not available(app):
        raise ConvertError(f"Microsoft {app} is not installed.")
    encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    env = dict(os.environ, **env_extra)
    cmd = ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
           "-EncodedCommand", encoded]
    ctx.progress(None, f"Waiting for {app}…")
    with _lock:
        ctx.check()
        ctx.progress(None, f"Converting with Microsoft {app}…")
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                             env=env, creationflags=NO_WINDOW)
        try:
            _, err = p.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            p.kill()
            raise ConvertError(f"{app} did not respond in time.")
    ctx.check()
    if p.returncode != 0:
        lines = [ln.strip() for ln in err.decode("utf-8", "replace").splitlines() if ln.strip()]
        raise ConvertError(f"{app}: " + (lines[-1] if lines else "conversion failed"))


def word_convert(src: str, ctx: Ctx, fmt: str) -> list[str]:
    dst = ctx.out_file(src, fmt)
    _run("Word", WORD_PS, {"FMT_SRC": os.path.abspath(src), "FMT_DST": dst, "FMT_CODE": str(WORD_CODES[fmt])}, ctx)
    return [dst]


def excel_convert(src: str, ctx: Ctx, fmt: str) -> list[str]:
    dst = ctx.out_file(src, fmt)
    _run("Excel", EXCEL_PS, {"FMT_SRC": os.path.abspath(src), "FMT_DST": dst, "FMT_CODE": str(EXCEL_CODES[fmt])}, ctx)
    return [dst]


def powerpoint_convert(src: str, ctx: Ctx, fmt: str) -> list[str]:
    stem = split_name(src)[0]
    if fmt == "png":
        dst = ctx.out_folder(os.path.dirname(src), f"{stem} (slides)")
    else:
        dst = ctx.out_file(src, fmt)
    env = {"FMT_SRC": os.path.abspath(src), "FMT_DST": dst, "FMT_CODE": str(PPT_CODES[fmt]), "FMT_STEM": stem}
    _run("PowerPoint", POWERPOINT_PS, env, ctx)
    return [dst]
