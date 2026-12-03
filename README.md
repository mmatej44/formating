# Formats – file manager with a radial conversion menu

Formats is a file manager for Windows. Right-click a file to open a ring of formats you can convert it to. Formats are grouped by type: video, audio, images, documents, data, and archives.

## Getting started

1. **Extract the ZIP file first** (right-click → *Extract All…*). The app cannot run directly from a ZIP file.
2. Double-click **`start.bat`** in the extracted folder.
   - If Windows displays “Windows protected your PC,” click *More info* → *Run anyway*. This message appears because the file was downloaded from the internet.
3. On the **first launch**, the app sets itself up. An internet connection is required; it downloads about 70 MB and may take a few minutes:
   - If Python is not installed, the app offers to install it. Type `Y` and press Enter to continue.
   - The app then downloads the required libraries, including Pillow, PyMuPDF, and ffmpeg.
4. The app opens in its own window using Chrome or Edge. Closing the window exits the app.

Later launches are faster. To create a desktop shortcut, run **`Create desktop shortcut.bat`**.

If something goes wrong, delete the `.venv` folder from the app directory and run `start.bat` again.

## Using the app

- **Right-click a file** to open the radial format menu. Point roughly toward a format and click; you do not need to aim precisely. The center of the ring explains what the conversion will do.
- Quick actions below the ring let you open, show, rename, copy, cut, or delete files.
- Click the center of the ring to open the file.
- Converted files are saved **beside the original**. Existing files are never overwritten (`video.mp3`, `video (1).mp3`, and so on). Progress appears in the lower-right corner, where you can also cancel a conversion.
- **Select multiple files** with Ctrl/Shift-click or by dragging in an empty area, then right-click. The menu shows formats supported by every selected file. Images and PDFs can be **combined into one PDF**.
- **Right-click an empty area** to create a folder, paste, refresh, or open the folder in File Explorer.
- The radial menu also supports the keyboard: use the arrow keys, Enter, Esc, or the first letter of a format.

## Supported conversions

| File type | Conversions |
|---|---|
| **Video** (mp4, mkv, avi, mov, webm, wmv, …) | MP4, MKV, WEBM, MOV, AVI, WMV, animated GIF, smaller 720p MP4, mute video · **audio only**: MP3, M4A, WAV, FLAC, OGG, OPUS · JPG frame, PNG frames (1 per second) |
| **Audio** (mp3, wav, flac, ogg, m4a, opus, wma, …) | MP3, M4A, WAV, FLAC, OGG, OPUS, WMA, AIFF, waveform image (PNG) |
| **Images** (jpg, png, webp, gif, bmp, tiff, heic, avif, ico, …) | PNG, JPG, WEBP, AVIF, GIF, BMP, TIFF, ICO, PDF · GIF can also be converted to MP4/WEBM |
| **SVG** | PNG, JPG, WEBP, ICO, PDF |
| **PDF** | PNG / JPG / WEBP (each page), TXT, HTML, DOCX (using Word) |
| **Word** (docx, doc, rtf, odt) | PDF, HTML, Markdown, TXT, ODT, RTF, DOCX |
| **Text / Markdown / HTML** | PDF, DOCX, HTML, TXT, MD |
| **Spreadsheets** (xlsx, xls, ods, csv, tsv, json) | XLSX, CSV, TSV, JSON, HTML, PDF (using Excel), ODS |
| **Presentations** (pptx, ppt, odp) | PDF, PNG (each slide), PPTX using PowerPoint |
| **E-books** (epub, xps, fb2, mobi, cbz) | PDF, TXT, HTML, PNG |
| **Folders** | ZIP |
| **Archives** (zip, tar, tar.gz, …) | Extract |

Conversions that use Word, Excel, or PowerPoint require Microsoft Office to be installed; those options are hidden when Office is unavailable. DOCX to PDF also works without Word, with simpler formatting.

## Keyboard shortcuts

| Key | Action |
|---|---|
| Enter / double-click | Open |
| Backspace, Alt+↑ | Go up one folder |
| Alt+← / Alt+→ | Back / forward |
| F2 | Rename |
| Delete | Move to Recycle Bin |
| Ctrl+C / Ctrl+X / Ctrl+V | Copy / cut / paste |
| Ctrl+A | Select all |
| Ctrl+Shift+N | New folder |
| Ctrl+L | Enter a path |
| Ctrl+F | Search this folder |
| F5 | Refresh |
| Shift+F10 / Menu key | Open the conversion menu for the selected file |

## Project structure

- `main.py` starts the local server and opens the app window.
- `core/` contains the Python backend:
  - `server.py` serves HTTP on `127.0.0.1` and uses a random token for protection.
  - `registry.py` defines available format conversions.
  - `images.py`, `media.py` (ffmpeg), `docs.py`, `data.py`, `office.py`, and `archive.py` handle conversions.
  - `jobs.py` manages the background conversion queue; `files.py` handles files and previews.
- `web/` contains the frontend (HTML, CSS, and vanilla JavaScript). The radial menu is in `web/radial.js`.

Useful notes:

- `python main.py --no-window` starts only the server and prints its address.
- Logs and the preview cache are stored in `%LOCALAPPDATA%\FormatsApp\`.
- Deleted files are moved to the Recycle Bin, where they can be restored.
