@echo off
setlocal
rem Formats - spusteni aplikace.
rem Pri prvnim spusteni najde (nebo nabidne nainstalovat) Python a stahne potrebne knihovny.
cd /d "%~dp0"
set "VPY=.venv\Scripts\python.exe"

if exist "%VPY%" goto :deps

rem ---- najdi Python 3.10 nebo novejsi ----
set "BASEPY="
call :try py -3.13
if not defined BASEPY call :try py -3
if not defined BASEPY call :try python
if not defined BASEPY call :try "%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
if not defined BASEPY goto :nopython

:mkvenv
echo [Formats] Prvni spusteni - pripravuji prostredi...
%BASEPY% -m venv .venv || goto :fail

:deps
if exist ".venv\.installed" goto :run
echo [Formats] Instaluji knihovny (Pillow, PyMuPDF, ffmpeg...). Stahuje se asi 70 MB, chvili to potrva.
"%VPY%" -m pip install --disable-pip-version-check -r requirements.txt || goto :fail
"%VPY%" -c "import core.server" || goto :fail
echo ok> ".venv\.installed"
echo [Formats] Hotovo, spoustim aplikaci.

:run
start "" ".venv\Scripts\pythonw.exe" main.py
exit /b 0


rem ---- pomocne casti ----
:try
%* -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if not errorlevel 1 set "BASEPY=%*"
exit /b 0

:nopython
echo.
echo [Formats] Na tomto pocitaci neni Python 3.10 nebo novejsi.
where winget >nul 2>nul || goto :manual
set "ANS="
set /p "ANS=Mam ho ted nainstalovat (pres winget, asi 30 MB)? [A/N]: "
if /i not "%ANS%"=="A" goto :manual
winget install -e --id Python.Python.3.13 --scope user --accept-package-agreements --accept-source-agreements
set "BASEPY="
call :try "%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
if not defined BASEPY call :try py -3.13
if defined BASEPY goto :mkvenv
echo Instalace Pythonu se nepovedla.

:manual
echo.
echo Stahni Python z https://www.python.org/downloads/
echo (pri instalaci zaskrtni "Add python.exe to PATH") a pak spust start.bat znovu.
pause
exit /b 1

:fail
echo.
echo [Formats] Neco se nepovedlo. Zkontroluj pripojeni k internetu a spust start.bat znovu.
echo Kdyz to nepomuze, smaz slozku .venv a zkus to jeste jednou.
pause
exit /b 1
