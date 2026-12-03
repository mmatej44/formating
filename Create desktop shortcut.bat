@echo off
rem Creates a "Formats" desktop shortcut that launches start.bat from this folder.
set "FMT_DIR=%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$d = $env:FMT_DIR; $lnk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Formats.lnk';" ^
  "$s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk);" ^
  "$s.TargetPath = Join-Path $d 'start.bat'; $s.WorkingDirectory = $d;" ^
  "$s.IconLocation = (Join-Path $d 'formats.ico') + ',0'; $s.Save()"
if errorlevel 1 (
  echo Could not create the shortcut.
) else (
  echo The Formats shortcut is on your desktop.
)
pause
