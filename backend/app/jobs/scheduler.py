import asyncio
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import get_settings
from app.jobs.ai_status import poll_ai_status
from app.jobs.allocation_release import release_allocations
from app.jobs.expiry import sweep_expired

logger = logging.getLogger(__name__)


async def _repeat(job: Callable[[], None], every_seconds: float) -> None:
    while True:
        try:
            await asyncio.to_thread(job)
        except Exception:
            logger.exception("Job %s failed. It runs again on schedule.", job.__name__)
        await asyncio.sleep(every_seconds)


@asynccontextmanager
async def run_jobs(_: FastAPI) -> AsyncIterator[None]:
    """Run the periodic jobs for as long as the API is up."""
    settings = get_settings()
    tasks = [
        asyncio.create_task(_repeat(poll_ai_status, settings.ai_poll_seconds)),
        asyncio.create_task(_repeat(sweep_expired, settings.sweep_seconds)),
        asyncio.create_task(_repeat(release_allocations, settings.sweep_seconds)),
    ]
    yield
    for task in tasks:
        task.cancel()
