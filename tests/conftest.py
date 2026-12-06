"""A Temporal test environment that skips time, one per workflow test.

A shared one stops skipping time once a closed test leaves a run whose timer fires with
no worker to take it.
"""

from collections.abc import AsyncIterator

import pytest_asyncio
from temporalio.testing import WorkflowEnvironment


@pytest_asyncio.fixture
async def environment() -> AsyncIterator[WorkflowEnvironment]:
    """Start a test server for one test."""
    started = await WorkflowEnvironment.start_time_skipping()
    yield started
    await started.shutdown()
