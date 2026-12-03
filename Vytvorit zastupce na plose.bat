@echo off
rem Vytvori na plose zastupce "Formats", ktery spousti start.bat z teto slozky.
set "FMT_DIR=%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$d = $env:FMT_DIR; $lnk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Formats.lnk';" ^
  "$s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk);" ^
  "$s.TargetPath = Join-Path $d 'start.bat'; $s.WorkingDirectory = $d;" ^
  "$s.IconLocation = (Join-Path $d 'formats.ico') + ',0'; $s.Save()"
if errorlevel 1 (
  echo Zastupce se nepodarilo vytvorit.
) else (
  echo Zastupce Formats je na plose.
)
pause
