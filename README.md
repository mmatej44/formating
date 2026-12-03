# Formats – správce souborů s kruhovým převodem

Správce souborů pro Windows. Když na soubor klikneš **pravým tlačítkem**, kolem souboru se rozbalí kruh
se všemi formáty, do kterých ho jde převést. Formáty jsou seskupené podle typu (Video, Zvuk, Obrázek,
Dokument, Data, Archiv).

## Spuštění

1. **ZIP nejdřív rozbal** (pravé tlačítko → *Extrahovat vše…*). Spuštění přímo ze ZIPu nefunguje.
2. Ve složce dvakrát klikni na **`start.bat`**.
   - Pokud Windows ukáže modré okno „Systém Windows ochránil váš počítač“, klikni na
     *Další informace* → *Přesto spustit*. Je to jen proto, že soubor přišel z internetu.
3. Při **prvním spuštění** se aplikace sama připraví (je potřeba internet, asi 70 MB, pár minut):
   - když na počítači není Python, nabídne jeho instalaci – stačí napsat `A` a Enter,
   - pak stáhne potřebné knihovny (Pillow, PyMuPDF, ffmpeg…).
4. Aplikace se otevře ve vlastním okně (přes Chrome nebo Edge). Zavřením okna se ukončí.

Další spuštění už jsou rychlá. Pro zástupce na ploše spusť **`Vytvorit zastupce na plose.bat`**.

Když se něco pokazí, smaž ve složce aplikace složku `.venv` a spusť `start.bat` znovu.

## Ovládání

- **Pravé tlačítko na souboru** → kruh s formáty. Stačí ukázat myší *směrem* k formátu (nemusíš ho
  trefit přesně) a kliknout. Uprostřed kruhu se ukáže, co převod udělá.
- Pod kruhem jsou rychlé akce: otevřít, ukázat ve složce, přejmenovat, kopírovat, vyjmout, smazat.
- Klik doprostřed kruhu soubor otevře.
- Výsledek se uloží **vedle původního souboru** a nic se nepřepíše (`video.mp3`, `video (1).mp3`, …).
  Průběh vidíš vpravo dole a převod můžeš zrušit.
- **Víc souborů najednou:** Ctrl/Shift + klik nebo tažení myší v prázdném místě, pak pravé tlačítko.
  Nabídnou se formáty společné všem vybraným souborům. Obrázky a PDF jde **spojit do jednoho PDF**.
- **Pravé tlačítko do prázdna** → nová složka, vložit, obnovit, otevřít v Průzkumníku…
- V kruhu funguje i klávesnice: šipky, Enter, Esc nebo první písmeno formátu.

## Co jde převést

| Soubor | Převody |
|---|---|
| **Video** (mp4, mkv, avi, mov, webm, wmv, …) | MP4, MKV, WEBM, MOV, AVI, WMV, GIF animace, zmenšené MP4 (720p), video bez zvuku · **jen zvuk**: MP3, M4A, WAV, FLAC, OGG, OPUS · snímek JPG, snímky PNG (1 za sekundu) |
| **Zvuk** (mp3, wav, flac, ogg, m4a, opus, wma, …) | MP3, M4A, WAV, FLAC, OGG, OPUS, WMA, AIFF, obrázek zvukové vlny (PNG) |
| **Obrázky** (jpg, png, webp, gif, bmp, tiff, heic, avif, ico, …) | PNG, JPG, WEBP, AVIF, GIF, BMP, TIFF, ICO, PDF · GIF navíc na MP4/WEBM |
| **SVG** | PNG, JPG, WEBP, ICO, PDF |
| **PDF** | PNG / JPG / WEBP (každá stránka), TXT, HTML, DOCX (přes Word) |
| **Word** (docx, doc, rtf, odt) | PDF, HTML, Markdown, TXT, ODT, RTF, DOCX |
| **Text / Markdown / HTML** | PDF, DOCX, HTML, TXT, MD |
| **Tabulky** (xlsx, xls, ods, csv, tsv, json) | XLSX, CSV, TSV, JSON, HTML, PDF (přes Excel), ODS |
| **Prezentace** (pptx, ppt, odp) | PDF, PNG (každý snímek), PPTX – přes PowerPoint |
| **E-knihy** (epub, xps, fb2, mobi, cbz) | PDF, TXT, HTML, PNG |
| **Složka** | ZIP |
| **Archiv** (zip, tar, tar.gz, …) | rozbalit |

Převody přes Word, Excel a PowerPoint používají nainstalovaný Microsoft Office. Pokud Office není,
tyto možnosti se v kruhu nezobrazí. DOCX → PDF pak funguje i bez Wordu, jen jednodušeji.

## Klávesové zkratky

| Klávesa | Akce |
|---|---|
| Enter / dvojklik | otevřít |
| Backspace, Alt+↑ | o složku výš |
| Alt+← / Alt+→ | zpět / vpřed |
| F2 | přejmenovat |
| Delete | přesunout do koše |
| Ctrl+C / Ctrl+X / Ctrl+V | kopírovat / vyjmout / vložit |
| Ctrl+A | vybrat vše |
| Ctrl+Shift+N | nová složka |
| Ctrl+L | napsat cestu |
| Ctrl+F | hledat ve složce |
| F5 | obnovit |
| Shift+F10 / klávesa Menu | kruh s převody pro vybraný soubor |

## Jak je to postavené

- `main.py` – spustí lokální server a otevře okno aplikace.
- `core/` – Python backend:
  - `server.py` – HTTP server jen na `127.0.0.1`, chráněný náhodným tokenem,
  - `registry.py` – který formát jde převést na který,
  - `images.py`, `media.py` (ffmpeg), `docs.py`, `data.py`, `office.py`, `archive.py` – samotné převody,
  - `jobs.py` – fronta převodů na pozadí, `files.py` – práce se soubory a náhledy.
- `web/` – rozhraní (HTML, CSS, JavaScript bez frameworku); kruhové menu je v `web/radial.js`.

Užitečné:

- `python main.py --no-window` spustí jen server a vypíše adresu.
- Log a mezipaměť náhledů: `%LOCALAPPDATA%\FormatsApp\`.
- Smazané soubory jdou do Koše, odkud je můžeš obnovit.
