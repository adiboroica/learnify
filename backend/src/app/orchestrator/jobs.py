"""In-memory job store for long-running SSE generations.

Detaches the running summarizer/quiz_generator task from the HTTP request
that started it. Without this, refreshing or navigating away cancels the
request task → cancels the generator → kills the work. With it, the task
keeps running and any subscriber (the original request, a reconnect, or
both) reads from a per-job event broadcast.

Process-local. Not durable — jobs are lost on backend restart. Persistent
batch mode is explicitly deferred (see TODO.md).
"""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import AsyncGenerator, Optional

from app.schemas.common import ProgressUpdate

logger = logging.getLogger(__name__)

TERMINAL_STATUSES = frozenset({"complete", "cancelled", "error"})

DEFAULT_JOB_TTL_SECONDS = 60 * 60         # drop finished jobs older than 1 h
DEFAULT_SWEEP_INTERVAL_SECONDS = 5 * 60   # check every 5 min


@dataclass
class Job:
    id: str
    kind: str  # "summary" | "quizzes"
    status: str = "running"
    events: list[ProgressUpdate] = field(default_factory=list)
    subscribers: set[asyncio.Queue] = field(default_factory=set)
    task: Optional[asyncio.Task] = None
    created_at: float = field(default_factory=time.time)
    finished_at: Optional[float] = None


class JobStore:
    def __init__(self, ttl_seconds: float = DEFAULT_JOB_TTL_SECONDS):
        self._jobs: dict[str, Job] = {}
        self._ttl_seconds = ttl_seconds
        self._sweep_task: Optional[asyncio.Task] = None

    # ------------------------------------------------------------------
    # Lifecycle

    def create(
        self,
        kind: str,
        generator: AsyncGenerator[ProgressUpdate, None],
    ) -> Job:
        """Register a new job and start its runner task.

        Must be called from inside an event loop — `asyncio.create_task`
        binds to the running loop.
        """
        job_id = str(uuid.uuid4())
        job = Job(id=job_id, kind=kind)
        self._jobs[job_id] = job
        job.task = asyncio.create_task(self._run(job, generator))
        return job

    def get(self, job_id: str) -> Optional[Job]:
        return self._jobs.get(job_id)

    def cancel(self, job_id: str) -> bool:
        """Request cancellation. Returns False if the job is unknown or
        already terminal."""
        job = self._jobs.get(job_id)
        if job is None or job.task is None:
            return False
        if job.status in TERMINAL_STATUSES:
            return False
        job.task.cancel()
        return True

    # ------------------------------------------------------------------
    # Subscription

    def subscribe(self, job: Job) -> asyncio.Queue:
        """Open a fresh subscriber queue. Buffered events are replayed
        synchronously so a late subscriber catches up before the live
        feed kicks in."""
        q: asyncio.Queue = asyncio.Queue()
        for event in job.events:
            q.put_nowait(event)
        job.subscribers.add(q)
        return q

    def unsubscribe(self, job: Job, queue: asyncio.Queue) -> None:
        job.subscribers.discard(queue)

    # ------------------------------------------------------------------
    # Internal — runner + broadcast

    def _add_event(self, job: Job, event: ProgressUpdate) -> None:
        job.events.append(event)
        for q in list(job.subscribers):
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                # Unbounded queues by default — this is defensive in case
                # a future change introduces a bound. Dropping is safer
                # than blocking the runner on a slow subscriber.
                logger.warning("Subscriber queue full for job %s", job.id)

    async def _run(
        self,
        job: Job,
        generator: AsyncGenerator[ProgressUpdate, None],
    ) -> None:
        """Drive the generator and broadcast its events.

        The very first event is stamped with `job.id` so any subscriber —
        including one that only reads the replay buffer — has the job id
        available. Subsequent events leave it `None` to keep the wire
        format minimal.
        """
        first = True
        try:
            async for event in generator:
                if first:
                    event = event.model_copy(update={"job_id": job.id})
                    first = False
                self._add_event(job, event)
                if event.status in TERMINAL_STATUSES:
                    job.status = event.status
                    break
        except asyncio.CancelledError:
            # The service-level generator catches CancelledError and
            # yields a `cancelled` event before re-raising, so it should
            # already be in the buffer. Synthesize one only as a safety
            # net (e.g. cancel before any await).
            if not job.events or job.events[-1].status not in TERMINAL_STATUSES:
                self._add_event(
                    job,
                    ProgressUpdate(
                        status="cancelled",
                        message="Cancelled before any progress",
                    ),
                )
            job.status = "cancelled"
            raise
        except Exception as exc:
            logger.exception("Job %s failed", job.id)
            self._add_event(
                job,
                ProgressUpdate(
                    status="error",
                    message=f"{type(exc).__name__}: {exc}",
                ),
            )
            job.status = "error"
        finally:
            job.finished_at = time.time()
            # On the normal-completion path the async-for `break`'d out
            # while the generator was still suspended — its finally
            # blocks (e.g. tempfile cleanup in `summarize_document`)
            # only run when the generator is closed. On the cancelled
            # path the generator already exited via re-raise, so its
            # finally has already run; aclose would just be a no-op.
            if job.status != "cancelled":
                try:
                    await generator.aclose()
                except Exception:
                    logger.exception("aclose failed for job %s", job.id)

    # ------------------------------------------------------------------
    # TTL eviction

    async def start_ttl_sweeper(
        self,
        interval_seconds: float = DEFAULT_SWEEP_INTERVAL_SECONDS,
    ) -> None:
        if self._sweep_task is not None and not self._sweep_task.done():
            return
        self._sweep_task = asyncio.create_task(self._sweep_loop(interval_seconds))

    async def stop_ttl_sweeper(self) -> None:
        if self._sweep_task is None:
            return
        self._sweep_task.cancel()
        try:
            await self._sweep_task
        except (asyncio.CancelledError, Exception):
            pass
        self._sweep_task = None

    async def _sweep_loop(self, interval_seconds: float) -> None:
        while True:
            try:
                await asyncio.sleep(interval_seconds)
                self._sweep_once()
            except asyncio.CancelledError:
                return
            except Exception:
                logger.exception("Job-store sweep error")

    def _sweep_once(self) -> None:
        now = time.time()
        for job_id in list(self._jobs):
            job = self._jobs[job_id]
            if (
                job.finished_at is not None
                and not job.subscribers
                and now - job.finished_at > self._ttl_seconds
            ):
                del self._jobs[job_id]


# Process-wide singleton. Routes import this directly.
job_store = JobStore()
