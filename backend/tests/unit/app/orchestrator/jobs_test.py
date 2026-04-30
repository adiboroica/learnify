"""Unit tests for the JobStore."""

import asyncio
import time
from typing import AsyncGenerator

import pytest

from app.orchestrator.jobs import (
    DEFAULT_JOB_TTL_SECONDS,
    JobStore,
    TERMINAL_STATUSES,
)
from app.schemas.common import ProgressUpdate


# ----------------------------------------------------------------------
# Test helpers


def _started(message: str = "started") -> ProgressUpdate:
    return ProgressUpdate(status="started", message=message)


def _processing(i: int, total: int) -> ProgressUpdate:
    return ProgressUpdate(
        status="processing", message=f"sec {i}/{total}", current=i, total=total
    )


def _complete(result: str = "ok") -> ProgressUpdate:
    return ProgressUpdate(status="complete", message="done", result=result)


async def _gen_three_then_complete() -> AsyncGenerator[ProgressUpdate, None]:
    """Tiny generator that emits three events then a complete."""
    yield _started()
    await asyncio.sleep(0)
    yield _processing(1, 1)
    await asyncio.sleep(0)
    yield _complete()


async def _gen_blocks_forever() -> AsyncGenerator[ProgressUpdate, None]:
    """Generator that emits a started event then blocks. Useful for
    cancel tests — we want the runner stuck on an `await` we control."""
    yield _started()
    try:
        await asyncio.Event().wait()  # never set
    except asyncio.CancelledError:
        yield ProgressUpdate(status="cancelled", message="cancelled in gen")
        raise


async def _gen_raises() -> AsyncGenerator[ProgressUpdate, None]:
    yield _started()
    raise RuntimeError("boom")


# ----------------------------------------------------------------------
# Subscribe / replay


class TestSubscribe:
    @pytest.mark.asyncio
    async def test_subscribe_replays_buffered_events(self):
        store = JobStore()
        job = store.create("summary", _gen_three_then_complete())
        await job.task  # let it run to completion

        # Subscribe AFTER the job is done — buffer is fully populated.
        q = store.subscribe(job)

        events = []
        while not q.empty():
            events.append(q.get_nowait())

        assert [e.status for e in events] == ["started", "processing", "complete"]
        # First event has the job id stamped
        assert events[0].job_id == job.id
        # Subsequent events do not
        assert events[1].job_id is None
        assert events[2].job_id is None

    @pytest.mark.asyncio
    async def test_multiple_subscribers_each_get_all_events(self):
        store = JobStore()
        job = store.create("summary", _gen_three_then_complete())
        await job.task

        q1 = store.subscribe(job)
        q2 = store.subscribe(job)

        a = [q1.get_nowait() for _ in range(q1.qsize())]
        b = [q2.get_nowait() for _ in range(q2.qsize())]

        assert [e.status for e in a] == ["started", "processing", "complete"]
        assert [e.status for e in b] == ["started", "processing", "complete"]

    @pytest.mark.asyncio
    async def test_unsubscribe_does_not_affect_other_subscribers(self):
        store = JobStore()
        job = store.create("summary", _gen_three_then_complete())
        q1 = store.subscribe(job)
        q2 = store.subscribe(job)

        store.unsubscribe(job, q1)
        await job.task

        # q2 should still receive the full sequence — unsubscribing q1
        # didn't kill the job or remove q2's queue.
        events = []
        while not q2.empty():
            events.append(q2.get_nowait())
        assert "complete" in [e.status for e in events]


# ----------------------------------------------------------------------
# Cancel


class TestCancel:
    @pytest.mark.asyncio
    async def test_cancel_unknown_job_returns_false(self):
        store = JobStore()
        assert store.cancel("does-not-exist") is False

    @pytest.mark.asyncio
    async def test_cancel_already_terminal_returns_false(self):
        store = JobStore()
        job = store.create("summary", _gen_three_then_complete())
        await job.task

        assert job.status == "complete"
        assert store.cancel(job.id) is False

    @pytest.mark.asyncio
    async def test_cancel_in_flight_marks_status_and_releases_subscribers(self):
        store = JobStore()
        job = store.create("summary", _gen_blocks_forever())

        q = store.subscribe(job)

        # Wait until the started event is in the buffer (runner has had a
        # chance to run at least one iteration).
        for _ in range(50):
            if job.events and job.events[-1].status == "started":
                break
            await asyncio.sleep(0.01)

        assert store.cancel(job.id) is True

        # The task finishes cleanly: the generator's except CancelledError
        # handler yielded a cancelled event, _run saw a terminal status
        # and broke out of the loop, no CancelledError propagates. The
        # bookkeeping (job.status == "cancelled") still happened.
        await job.task
        assert job.status == "cancelled"

        # Subscriber sees: started, then the cancelled event yielded by the
        # generator's except CancelledError handler.
        statuses = []
        while not q.empty():
            statuses.append(q.get_nowait().status)
        assert statuses[0] == "started"
        assert statuses[-1] == "cancelled"


# ----------------------------------------------------------------------
# Error path


class TestErrorPath:
    @pytest.mark.asyncio
    async def test_unhandled_exception_emits_error_event(self):
        store = JobStore()
        job = store.create("summary", _gen_raises())
        await job.task

        assert job.status == "error"
        statuses = [e.status for e in job.events]
        assert statuses[-1] == "error"
        # Error message includes the type name.
        assert "RuntimeError" in job.events[-1].message


# ----------------------------------------------------------------------
# TTL eviction


class TestTtl:
    @pytest.mark.asyncio
    async def test_terminal_jobs_evicted_after_ttl_when_no_subscribers(self):
        store = JobStore(ttl_seconds=0)  # immediate eligibility
        job = store.create("summary", _gen_three_then_complete())
        await job.task

        # No subscribers, terminal, ttl=0 → eligible.
        store._sweep_once()
        assert store.get(job.id) is None

    @pytest.mark.asyncio
    async def test_jobs_with_subscribers_are_not_evicted(self):
        store = JobStore(ttl_seconds=0)
        job = store.create("summary", _gen_three_then_complete())
        await job.task

        store.subscribe(job)
        store._sweep_once()

        # Subscriber present — keep it around.
        assert store.get(job.id) is not None

    @pytest.mark.asyncio
    async def test_running_jobs_are_not_evicted(self):
        store = JobStore(ttl_seconds=0)
        job = store.create("summary", _gen_blocks_forever())

        for _ in range(50):
            if job.events:
                break
            await asyncio.sleep(0.01)

        store._sweep_once()
        assert store.get(job.id) is not None

        # Cleanup — cancel and let the runner shut down cleanly.
        store.cancel(job.id)
        await job.task


# ----------------------------------------------------------------------
# Constants — pinned to keep wire-compat


def test_terminal_statuses_pinned():
    assert TERMINAL_STATUSES == {"complete", "cancelled", "error"}


def test_default_ttl_is_an_hour():
    assert DEFAULT_JOB_TTL_SECONDS == 3600
