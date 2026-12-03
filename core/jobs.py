"""Background job queue for conversions and file copies."""
from __future__ import annotations

import itertools
import logging
import os
import queue
import threading
import time
import traceback
from typing import Callable

from .common import Cancelled, ConvertError, Ctx

log = logging.getLogger("formats")


class Job:
    def __init__(self, jid: int, title: str, label: str, cat: str, fn: Callable[[Ctx], list[str]], src: str):
        self.id = jid
        self.title = title  # e.g. "video.mp4"
        self.label = label  # e.g. "MP3"
        self.cat = cat
        self.src = src
        self.fn = fn
        self.status = "queued"  # queued | running | done | error | cancelled
        self.progress: float | None = None
        self.message = "Waiting in queue"
        self.outputs: list[str] = []
        self.error = ""
        self.created = time.time()
        self.finished = 0.0
        self.ctx = Ctx(self._on_progress)

    def _on_progress(self, frac, msg):
        self.progress = frac
        if msg:
            self.message = msg

    def to_dict(self) -> dict:
        return {
            "id": self.id, "title": self.title, "label": self.label, "cat": self.cat, "src": self.src,
            "status": self.status, "progress": self.progress, "message": self.message,
            "outputs": self.outputs, "error": self.error, "finished": self.finished,
        }


class JobManager:
    def __init__(self, workers: int = 3):
        self._jobs: dict[int, Job] = {}
        self._lock = threading.Lock()
        self._queue: queue.Queue[Job] = queue.Queue()
        self._ids = itertools.count(1)
        for i in range(workers):
            threading.Thread(target=self._worker, name=f"job-worker-{i}", daemon=True).start()

    def submit(self, title: str, label: str, cat: str, fn: Callable[[Ctx], list[str]], src: str = "") -> Job:
        job = Job(next(self._ids), title, label, cat, fn, src)
        with self._lock:
            self._jobs[job.id] = job
        self._queue.put(job)
        return job

    def list(self) -> list[dict]:
        with self._lock:
            return [j.to_dict() for j in self._jobs.values()]

    def active(self) -> bool:
        with self._lock:
            return any(j.status in ("queued", "running") for j in self._jobs.values())

    def cancel(self, jid: int):
        job = self._jobs.get(jid)
        if not job:
            return
        if job.status == "queued":
            job.status = "cancelled"
            job.message = "Cancelled"
            job.finished = time.time()
        elif job.status == "running":
            job.message = "Cancelling…"
            job.ctx.cancel()

    def dismiss(self, jid: int):
        with self._lock:
            job = self._jobs.get(jid)
            if job and job.status not in ("queued", "running"):
                del self._jobs[jid]

    def clear(self):
        with self._lock:
            for jid in [j.id for j in self._jobs.values() if j.status not in ("queued", "running")]:
                del self._jobs[jid]

    def _worker(self):
        while True:
            job = self._queue.get()
            if job.status != "queued":
                continue
            job.status = "running"
            job.message = "Starting…"
            try:
                outs = job.fn(job.ctx)
                job.ctx.check()
                job.outputs = [os.path.normpath(p) for p in outs]
                job.status = "done"
                job.progress = 1.0
                job.message = "Hotovo"
            except Cancelled:
                job.ctx.cleanup()
                job.status = "cancelled"
                job.message = "Cancelled"
            except ConvertError as e:
                job.ctx.cleanup()
                job.status = "error"
                job.error = str(e)
                job.message = "Error"
            except Exception as e:  # unexpected bug: keep details in the log
                log.error("Job %s failed:\n%s", job.id, traceback.format_exc())
                job.ctx.cleanup()
                job.status = "error"
                job.error = f"{type(e).__name__}: {e}"
                job.message = "Error"
            job.finished = time.time()
