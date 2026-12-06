"""Rules 6 and 18: a worker replaced while the run waits does not repeat a step."""

import pytest
from temporalio.testing import WorkflowEnvironment

from hitl_workflow.request_types import (
    ModelDecision,
    ModelRoute,
    Outcome,
    PersonDecision,
    PersonVerdict,
    Stage,
)
from hitl_workflow.run_client import start_run, submit_person_decision, view_run
from tests.workflow_harness import (
    MadeUpAction,
    MadeUpModel,
    answer,
    new_run_input,
    running_worker,
    wait_for_stage,
)

pytestmark = pytest.mark.asyncio


async def test_a_worker_replaced_during_the_wait_calls_the_model_and_action_once(
    environment: WorkflowEnvironment,
) -> None:
    model, action = MadeUpModel(answer("ask_person", "Unclear.")), MadeUpAction()
    run_input = new_run_input()
    request_id = run_input.request.request_id
    async with running_worker(
        environment, model, action, max_cached_workflows=0
    ) as settings:
        await start_run(environment.client, settings, run_input)
        await wait_for_stage(environment.client, request_id, Stage.WAITING_FOR_PERSON)
    async with running_worker(environment, model, action, settings):
        waiting = await view_run(environment.client, request_id)
        accept = PersonDecision(PersonVerdict.ACCEPT, decided_by="sam")
        await submit_person_decision(environment.client, request_id, accept)
        view = await wait_for_stage(environment.client, request_id, Stage.CLOSED)

    assert waiting.stage is Stage.WAITING_FOR_PERSON
    assert waiting.model_decision == ModelDecision(ModelRoute.ASK_PERSON, "Unclear.")
    assert model.calls == 1
    assert action.calls == 1
    assert view.outcome is Outcome.ACTION_DONE
    assert view.person_decision == accept
