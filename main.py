"""Formats – file manager with a radial "convert to..." menu.

Run:  python main.py            (opens the app window)
      python main.py --no-window (server only, prints the URL)
"""
from __future__ import annotations

import argparse
import logging
import os
import subprocess
import sys
import time
import winreg

from core.files import APP_DIR
from core.server import make_server, serve_in_thread

log = logging.getLogger("formats")


def find_browser() -> str | None:
    """Chrome / Edge / Brave – any Chromium browser can show the app in its own window."""
    for exe in ("chrome.exe", "msedge.exe", "brave.exe"):
        for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                with winreg.OpenKey(hive, rf"Software\Microsoft\Windows\CurrentVersion\App Paths\{exe}") as k:
                    path = winreg.QueryValue(k, None)
                if path and os.path.exists(path):
                    return path
            except OSError:
                pass
    pf, pf86, local = (os.environ.get(v, "") for v in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"))
    for path in (
        rf"{pf}\Google\Chrome\Application\chrome.exe", rf"{pf86}\Google\Chrome\Application\chrome.exe",
        rf"{local}\Google\Chrome\Application\chrome.exe", rf"{pf86}\Microsoft\Edge\Application\msedge.exe",
        rf"{pf}\Microsoft\Edge\Application\msedge.exe",
    ):
        if os.path.exists(path):
            return path
    return None


def open_window(url: str) -> subprocess.Popen | None:
    browser = find_browser()
    if not browser:
        import webbrowser

        webbrowser.open(url)
        return None
    profile = APP_DIR / "browser-profile"
    cmd = [browser, f"--app={url}", f"--user-data-dir={profile}", "--window-size=1340,880",
           "--no-first-run", "--no-default-browser-check", "--disable-sync",
           "--disable-features=Translate,TranslateUI,MediaRouter", "--hide-crash-restore-bubble"]
    return subprocess.Popen(cmd)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-window", action="store_true", help="only run the server")
    ap.add_argument("--port", type=int, default=0)
    args = ap.parse_args()

    APP_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.FileHandler(APP_DIR / "formats.log", encoding="utf-8")]
        + ([logging.StreamHandler()] if sys.stderr else []),
    )

    httpd, app = make_server(args.port)
    serve_in_thread(httpd)
    url = f"http://127.0.0.1:{httpd.server_address[1]}/"
    log.info("Formats running at %s", url)

    if args.no_window:
        print(url, flush=True)
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            pass
        return

    started = time.time()
    proc = open_window(url)
    # Own browser window: stop when it is closed. If the browser handed the window over to an
    # already running instance (proc ends at once), fall back to the page's heartbeat.
    while proc is not None:
        if proc.poll() is not None:
            if time.time() - started > 8:
                shutdown(httpd, app)
                return
            break
        time.sleep(0.5)

    while True:
        time.sleep(1)
        now = time.time()
        if app.bye_at and now - app.bye_at > 6:  # page closed and not reloaded
            break
        if now - app.last_ping > 180:
            break
    shutdown(httpd, app)


def shutdown(httpd, app):
    log.info("Shutting down")
    for job in app.jobs.list():
        if job["status"] in ("queued", "running"):
            app.jobs.cancel(job["id"])
    deadline = time.time() + 5
    while app.jobs.active() and time.time() < deadline:
        time.sleep(0.2)
    httpd.shutdown()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log.exception("Fatal error")
        raise
