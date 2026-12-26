"""Export jobs: a small store interface, an in-memory store, a background worker and synthetic ticket data.

A job belongs to the user who started it (`owner` is the token's `sub`). The store never decides who may
see a job; the server checks ownership on every call. Swap `InMemoryJobStore` for a database or a queue
service by implementing `JobStore`, and swap the ticket source for your helpdesk API.
"""
import csv
import dataclasses
import datetime
import hashlib
import io
import queue
import random
import re
import secrets
import threading
import time
from typing import Callable, Iterable, Protocol

STATUSES = ("queued", "running", "succeeded", "failed")
FINISHED = {"succeeded", "failed"}
JOB_ID = re.compile(r"^[A-Za-z0-9_-]{16,64}$")
MAX_ROWS = 50_000

TICKET_STATUSES = ("open", "pending", "solved", "closed")
PRIORITIES = ("low", "normal", "high", "urgent")
CHANNELS = ("email", "chat", "phone", "web")
FILTER_KEYS = {"status", "priority", "channel", "created_from", "created_to"}
COLUMNS = ("ticket_id", "created", "status", "priority", "channel", "product_area", "subject", "first_response_minutes")


@dataclasses.dataclass
class Job:
    id: str
    owner: str
    filters: dict
    status: str = "queued"
    progress: int = 0
    rows_done: int = 0
    rows_total: int | None = None
    error: str | None = None
    filename: str | None = None
    sha256: str | None = None
    result: bytes | None = dataclasses.field(default=None, repr=False)
    created_at: float = dataclasses.field(default_factory=time.time)
    updated_at: float = dataclasses.field(default_factory=time.time)


class JobStore(Protocol):
    """What the server and worker need from job storage. Implementations must be thread-safe."""

    def add(self, job: Job) -> None: ...
    def get(self, job_id: str) -> Job | None: ...
    def update(self, job_id: str, **changes) -> Job: ...
    def active_count(self, owner: str) -> int: ...


class InMemoryJobStore:
    """Jobs in a dict behind a lock. Returns copies so callers never share mutable state with the worker.

    Finished jobs older than `max_age_seconds` are dropped when a new job is added. Everything is lost on
    restart and is not shared between replicas: use a database or cache in production.
    """

    def __init__(self, max_age_seconds: float = 3600, clock: Callable[[], float] = time.time):
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()
        self._max_age = max_age_seconds
        self._clock = clock

    def add(self, job: Job) -> None:
        with self._lock:
            cutoff = self._clock() - self._max_age
            for jid in [j.id for j in self._jobs.values() if j.status in FINISHED and j.updated_at < cutoff]:
                del self._jobs[jid]
            self._jobs[job.id] = dataclasses.replace(job)

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            job = self._jobs.get(job_id)
            return dataclasses.replace(job) if job else None

    def update(self, job_id: str, **changes) -> Job:
        with self._lock:
            job = dataclasses.replace(self._jobs[job_id], **changes, updated_at=self._clock())
            self._jobs[job_id] = job
            return dataclasses.replace(job)

    def active_count(self, owner: str) -> int:
        with self._lock:
            return sum(1 for j in self._jobs.values() if j.owner == owner and j.status not in FINISHED)


def new_job(owner: str, filters: dict) -> Job:
    return Job(id=secrets.token_urlsafe(18), owner=owner, filters=filters)


# ----------------------------------------------------------------------- filters

class FilterError(ValueError):
    pass


def _choice_list(name: str, value, allowed: tuple) -> list:
    if not isinstance(value, list) or not value or len(value) > len(allowed):
        raise FilterError(f"{name} must be a non-empty list of {', '.join(allowed)}")
    bad = [v for v in value if v not in allowed]
    if bad:
        raise FilterError(f"unknown {name} value(s): {', '.join(map(str, bad))}")
    return sorted(set(value), key=allowed.index)


def _date(name: str, value) -> str:
    try:
        return datetime.date.fromisoformat(value).isoformat()
    except (TypeError, ValueError):
        raise FilterError(f"{name} must be a date like 2026-01-31") from None


def validate_filters(filters) -> dict:
    """Return a clean copy of the filters or raise FilterError. Unknown keys are refused, not ignored."""
    if filters is None:
        return {}
    if not isinstance(filters, dict):
        raise FilterError("filters must be an object")
    unknown = set(filters) - FILTER_KEYS
    if unknown:
        raise FilterError(f"unknown filter(s): {', '.join(sorted(unknown))}")
    clean = {}
    for name, allowed in (("status", TICKET_STATUSES), ("priority", PRIORITIES), ("channel", CHANNELS)):
        if name in filters:
            clean[name] = _choice_list(name, filters[name], allowed)
    for name in ("created_from", "created_to"):
        if name in filters:
            clean[name] = _date(name, filters[name])
    if clean.get("created_from", "") > clean.get("created_to", "9999"):
        raise FilterError("created_from is after created_to")
    return clean


def matches(ticket: dict, filters: dict) -> bool:
    return (all(ticket[k] in filters[k] for k in ("status", "priority", "channel") if k in filters)
            and ticket["created"] >= filters.get("created_from", "")
            and ticket["created"] <= filters.get("created_to", "9999"))


# --------------------------------------------------------------------- ticket data

def synthetic_tickets(count: int = 1200, seed: int = 7) -> list[dict]:
    """Deterministic made-up support tickets, so the template runs without a helpdesk."""
    rng = random.Random(seed)
    areas = ("billing", "login", "shipping", "api", "mobile app")
    subjects = ("Cannot sign in after password reset", "Invoice shows the wrong amount", "Order arrived damaged",
                "API returns 429 during nightly sync", "App crashes when uploading a photo",
                "Refund not received", "Two-factor code never arrives", "Tracking number not updating")
    start = datetime.date(2026, 1, 1)
    return [{
        "ticket_id": f"T-{10000 + i}",
        "created": (start + datetime.timedelta(days=rng.randrange(330))).isoformat(),
        "status": rng.choice(TICKET_STATUSES),
        "priority": rng.choices(PRIORITIES, weights=(3, 5, 2, 1))[0],
        "channel": rng.choice(CHANNELS),
        "product_area": rng.choice(areas),
        "subject": rng.choice(subjects),
        "first_response_minutes": rng.randrange(2, 600),
    } for i in range(count)]


def csv_safe(value) -> str:
    """Neutralize spreadsheet formulas: ticket text is user-written, and a cell like =HYPERLINK(...) would run."""
    text = str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


# ------------------------------------------------------------------------- worker

class ExportWorker:
    """Runs export jobs on background threads, writing progress to the store as it goes."""

    def __init__(self, store: JobStore, source: Callable[[], Iterable[dict]] = synthetic_tickets,
                 threads: int = 2, chunk_size: int = 100, step_delay: float = 0.0):
        self.store, self.source = store, source
        self.chunk_size, self.step_delay = chunk_size, step_delay
        self._queue: queue.Queue = queue.Queue()
        for _ in range(threads):
            threading.Thread(target=self._loop, daemon=True).start()

    def submit(self, job_id: str) -> None:
        self._queue.put(job_id)

    def join(self) -> None:
        """Block until every submitted job has finished (used by tests and graceful shutdown)."""
        self._queue.join()

    def _loop(self) -> None:
        while True:
            job_id = self._queue.get()
            try:
                self.run(job_id)
            finally:
                self._queue.task_done()

    def run(self, job_id: str) -> None:
        job = self.store.update(job_id, status="running")
        try:
            rows = [t for t in self.source() if matches(t, job.filters)]
            if len(rows) > MAX_ROWS:
                raise ValueError(f"more than {MAX_ROWS} rows match; narrow the filters")
            self.store.update(job_id, rows_total=len(rows))
            buffer = io.StringIO()
            writer = csv.writer(buffer)
            writer.writerow(COLUMNS)
            for start in range(0, len(rows), self.chunk_size):
                for row in rows[start:start + self.chunk_size]:
                    writer.writerow([csv_safe(row[c]) for c in COLUMNS])
                done = min(start + self.chunk_size, len(rows))
                self.store.update(job_id, rows_done=done, progress=min(99, done * 100 // max(len(rows), 1)))
                if self.step_delay:
                    time.sleep(self.step_delay)
            data = buffer.getvalue().encode("utf-8")
            self.store.update(job_id, status="succeeded", progress=100, rows_done=len(rows), result=data,
                              filename=f"support-tickets-{job_id[:8]}.csv", sha256=hashlib.sha256(data).hexdigest())
        except ValueError as exc:  # expected, user-fixable failures carry their message
            self.store.update(job_id, status="failed", error=str(exc))
        except Exception as exc:  # anything else: record the type only, never internals
            self.store.update(job_id, status="failed", error=f"export failed ({type(exc).__name__})")
