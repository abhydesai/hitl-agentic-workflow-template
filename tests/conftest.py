"""A Temporal test environment that skips time, one per workflow test.

A shared one stops skipping time once a closed test leaves a run whose timer fires with
no worker to take it.
"""

from collections.abc import AsyncIterator

import pytest
import pytest_asyncio
from temporalio.testing import WorkflowEnvironment


@pytest.fixture(autouse=True)
def no_stop_switch(monkeypatch: pytest.MonkeyPatch) -> None:
    """A switch exported for the demonstration would end the test run."""
    monkeypatch.delenv("HITL_STOP_AFTER_PAYMENT_FOR", raising=False)


@pytest_asyncio.fixture
async def environment() -> AsyncIterator[WorkflowEnvironment]:
    """Start a test server for one test."""
    started = await WorkflowEnvironment.start_time_skipping()
    yield started
    await started.shutdown()
