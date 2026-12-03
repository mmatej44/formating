"""Local HTTP server: serves the UI and a small JSON API. Only reachable from this computer."""
from __future__ import annotations

import hmac
import json
import logging
import os
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import files, registry
from .common import ConvertError
from .files import ApiError
from .jobs import JobManager

log = logging.getLogger("formats")
STATIC_TYPES = {
    ".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml; charset=utf-8",
    ".png": "image/png", ".ico": "image/x-icon", ".woff2": "font/woff2",
}
WEB_DIR =os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")


class App:
    def __init__(self):
        self.token = secrets.token_urlsafe(24)
        self.jobs = JobManager(workers=3)
        self.last_ping = time.time()
        self.bye_at = 0.0

    # Each handler gets the parsed JSON body and returns a JSON-able result.
    def api_places(self, body):
        return files.places()

    def api_list(self, body):
        return files.list_dir(body.get("path") or "", bool(body.get("hidden")))

    def api_targets(self, body):
        paths = [p for p in body.get("paths", []) if os.path.exists(p)]
        return {"targets": registry.targets_for(paths)}

    def api_convert(self, body):
        paths = [p for p in body.get("paths", []) if os.path.exists(p)]
        target = registry.TARGETS.get(body.get("target", ""))
        if not paths or not target:
            raise ApiError("Neplatný požadavek.")
        allowed = {t["id"] for t in registry.targets_for(paths)}
        if target.id not in allowed:
            raise ApiError("Tento převod není pro vybrané soubory dostupný.")
        ids = []
        if target.multi:
            n = len(paths)
            title = f"{n} soubory" if 2 <= n <= 4 else f"{n} souborů"
            job = self.jobs.submit(title, target.label, target.cat, lambda ctx, t=target: t.fn(paths, ctx), paths[0])
            ids.append(job.id)
        else:
            for p in paths:
                name = os.path.basename(p.rstrip("\\/"))
                job = self.jobs.submit(name, target.label, target.cat, lambda ctx, t=target, p=p: t.fn(p, ctx), p)
                ids.append(job.id)
        return {"jobs": ids}

    def api_jobs(self, body):
        return {"jobs": self.jobs.list()}

    def api_jobs_cancel(self, body):
        self.jobs.cancel(int(body.get("id", 0)))
        return {}

    def api_jobs_dismiss(self, body):
        self.jobs.dismiss(int(body.get("id", 0)))
        return {}

    def api_jobs_clear(self, body):
        self.jobs.clear()
        return {}

    def api_open(self, body):
        files.open_path(body["path"])
        return {}

    def api_reveal(self, body):
        files.reveal(body["path"])
        return {}

    def api_explore(self, body):
        files.explore(body["path"])
        return {}

    def api_mkdir(self, body):
        return {"path": files.mkdir(body["path"], body.get("name", ""))}

    def api_rename(self, body):
        return {"path": files.rename(body["path"], body.get("name", ""))}

    def api_delete(self, body):
        files.recycle(body.get("paths", []))
        return {}

    def api_paste(self, body):
        paths = [p for p in body.get("paths", []) if os.path.exists(p)]
        dest, mode = body.get("dest", ""), body.get("mode", "copy")
        if not paths or not os.path.isdir(dest):
            raise ApiError("Není co vložit.")
        label = "Přesun" if mode == "move" else "Kopie"
        n = len(paths)
        title = os.path.basename(paths[0].rstrip("\\/")) if n == 1 else (f"{n} položky" if n <= 4 else f"{n} položek")
        job = self.jobs.submit(title, label, "action", lambda ctx: files.paste(paths, dest, mode, ctx), dest)
        return {"jobs": [job.id]}

    def api_ping(self, body):
        self.last_ping = time.time()
        self.bye_at = 0.0
        return {}

    def api_bye(self, body):
        self.bye_at = time.time()
        return {}


class Handler(BaseHTTPRequestHandler):
    server_version = "Formats/1.0"
    app: App  # set on the class by make_server

    def log_message(self, fmt, *args):
        pass

    # --- helpers ---
    def _host_ok(self) -> bool:
        return self.headers.get("Host", "") in self.server.allowed_hosts  # type: ignore[attr-defined]

    def _token_ok(self, query: dict) -> bool:
        tok = self.headers.get("X-Token") or (query.get("t") or [""])[0]
        return hmac.compare_digest(tok, self.app.token)

    def _send(self, code: int, data: bytes, ctype: str, extra: dict | None = None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _json(self, code: int, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8",
                   {"Cache-Control": "no-store"})

    # --- GET ---
    def do_GET(self):
        if not self._host_ok():
            return self._json(403, {"error": "forbidden"})
        url = urlparse(self.path)
        q = parse_qs(url.query)
        if url.path in ("/", "/index.html"):
            with open(os.path.join(WEB_DIR, "index.html"), "rb") as f:
                html = f.read().replace(b"__TOKEN__", self.app.token.encode())
            return self._send(200, html, "text/html; charset=utf-8",
                              {"Cache-Control": "no-store", "X-Frame-Options": "DENY"})
        if url.path.startswith("/static/"):
            return self._static(url.path[len("/static/"):])
        if not self._token_ok(q):
            return self._json(403, {"error": "forbidden"})
        if url.path == "/api/thumb":
            path = (q.get("p") or [""])[0]
            size = min(512, max(32, int((q.get("s") or ["256"])[0])))
            res = files.thumbnail(path, size) if path else None
            if not res:
                return self._send(404, b"", "text/plain")
            data, mime = res
            return self._send(200, data, mime, {"Cache-Control": "private, max-age=86400"})
        if url.path == "/api/jobs":
            return self._json(200, self.app.api_jobs({}))
        if url.path == "/api/places":
            return self._json(200, self.app.api_places({}))
        return self._json(404, {"error": "not found"})

    def _static(self, rel: str):
        full = os.path.realpath(os.path.join(WEB_DIR, rel))
        if os.path.commonpath([full, os.path.realpath(WEB_DIR)]) != os.path.realpath(WEB_DIR) or not os.path.isfile(full):
            return self._json(404, {"error": "not found"})
        # Fixed table: on Windows, mimetypes reads the registry, which can say .js is text/plain.
        ctype = STATIC_TYPES.get(os.path.splitext(full)[1].lower(), "application/octet-stream")
        with open(full, "rb") as f:
            self._send(200, f.read(), ctype, {"Cache-Control": "no-cache"})

    # --- POST ---
    def do_POST(self):
        url = urlparse(self.path)
        if not self._host_ok() or not self._token_ok(parse_qs(url.query)):
            return self._json(403, {"error": "forbidden"})
        length = int(self.headers.get("Content-Length") or 0)
        if length > 2_000_000:
            return self._json(413, {"error": "too large"})
        raw = self.rfile.read(length) if length else b""
        try:
            body = json.loads(raw or b"{}")
        except json.JSONDecodeError:
            body = {}
        name = "api_" + url.path.removeprefix("/api/").replace("/", "_")
        fn = getattr(self.app, name, None) if url.path.startswith("/api/") else None
        if not fn:
            return self._json(404, {"error": "not found"})
        try:
            self._json(200, fn(body) or {})
        except (ApiError, ConvertError) as e:
            self._json(400, {"error": str(e)})
        except (KeyError, ValueError, TypeError) as e:
            self._json(400, {"error": f"Neplatný požadavek ({e})"})
        except PermissionError:
            self._json(400, {"error": "Přístup odepřen."})
        except OSError as e:
            self._json(400, {"error": e.strerror or str(e)})
        except Exception as e:
            log.exception("API %s failed", url.path)
            self._json(500, {"error": f"{type(e).__name__}: {e}"})


def make_server(port: int = 0) -> tuple[ThreadingHTTPServer, App]:
    app = App()
    handler = type("BoundHandler", (Handler,), {"app": app})
    httpd = ThreadingHTTPServer(("127.0.0.1", port), handler)
    httpd.daemon_threads = True
    real_port = httpd.server_address[1]
    httpd.allowed_hosts = {f"127.0.0.1:{real_port}", f"localhost:{real_port}"}  # type: ignore[attr-defined]
    return httpd, app


def serve_in_thread(httpd: ThreadingHTTPServer) -> threading.Thread:
    t = threading.Thread(target=httpd.serve_forever, name="http", daemon=True)
    t.start()
    return t
