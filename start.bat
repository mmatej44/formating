@echo off
setlocal
rem Formats - launch the application.
rem On first launch, find or offer to install Python and download the required libraries.
cd /d "%~dp0"
set "VPY=.venv\Scripts\python.exe"

if exist "%VPY%" goto :deps

rem ---- find Python 3.10 or later ----
set "BASEPY="
call :try py -3.13
if not defined BASEPY call :try py -3
if not defined BASEPY call :try python
if not defined BASEPY call :try "%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
if not defined BASEPY goto :nopython

:mkvenv
echo [Formats] First launch - setting up the environment...
%BASEPY% -m venv .venv || goto :fail

:deps
if exist ".venv\.installed" goto :run
echo [Formats] Installing libraries (Pillow, PyMuPDF, ffmpeg...). About 70 MB will be downloaded; this may take a few minutes.
"%VPY%" -m pip install --disable-pip-version-check -r requirements.txt || goto :fail
"%VPY%" -c "import core.server" || goto :fail
echo ok> ".venv\.installed"
echo [Formats] Done. Launching the application.

:run
start "" ".venv\Scripts\pythonw.exe" main.py
exit /b 0


rem ---- helper routines ----
:try
%* -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if not errorlevel 1 set "BASEPY=%*"
exit /b 0

:nopython
echo.
echo [Formats] Python 3.10 or later is not installed on this computer.
where winget >nul 2>nul || goto :manual
set "ANS="
set /p "ANS=Install it now using winget (about 30 MB)? [Y/N]: "
if /i not "%ANS%"=="Y" goto :manual
winget install -e --id Python.Python.3.13 --scope user --accept-package-agreements --accept-source-agreements
set "BASEPY="
call :try "%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
if not defined BASEPY call :try py -3.13
if defined BASEPY goto :mkvenv
echo Python installation failed.

:manual
echo.
echo Download Python from https://www.python.org/downloads/
echo (select "Add python.exe to PATH" during installation), then run start.bat again.
pause
exit /b 1

:fail
echo.
echo [Formats] Something went wrong. Check your internet connection and run start.bat again.
echo If that does not help, delete the .venv folder and try again.
pause
exit /b 1
