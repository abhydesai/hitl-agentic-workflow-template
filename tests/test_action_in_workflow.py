"""The action's step through the workflow: what stops it, and what it repeats."""

import pytest
from temporalio.client import WorkflowFailureError
from temporalio.testing import WorkflowEnvironment

from hitl_workflow.run_client import start_run
from hitl_workflow.swap_points import ActionRefused
from tests.workflow_harness import (
    MadeUpAction,
    MadeUpModel,
    answer,
    handle_for,
    new_run_input,
    running_worker,
)

pytestmark = pytest.mark.asyncio


async def test_an_action_refused_is_tried_once_then_the_run_fails(
    environment: WorkflowEnvironment,
) -> None:
    action = MadeUpAction(errors=[ActionRefused("key used with another payload")])
    run_input = new_run_input()
    async with running_worker(environment, MadeUpModel(answer("accept")), action) as s:
        await start_run(environment.client, s, run_input)
        with pytest.raises(WorkflowFailureError):
            await handle_for(environment.client, run_input).result()

    assert action.calls == 1
    assert action.effects == {}
