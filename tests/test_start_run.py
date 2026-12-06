"""Rules 16 and 17: one run per request id, and what a run keeps from its start."""

from datetime import timedelta

import pytest
from temporalio.exceptions import WorkflowAlreadyStartedError
from temporalio.testing import WorkflowEnvironment

from hitl_workflow.request_types import Outcome, RunInput, Stage
from hitl_workflow.run_client import start_run
from hitl_workflow.settings import load_settings
from tests.workflow_harness import (
    MadeUpAction,
    MadeUpModel,
    answer,
    handle_for,
    new_run_input,
    running_worker,
    wait_for_stage,
)

pytestmark = pytest.mark.asyncio


async def test_a_second_start_of_a_waiting_run_is_refused_without_the_model(
    environment: WorkflowEnvironment,
) -> None:
    model = MadeUpModel(answer("ask_person"))
    run_input = new_run_input()
    async with running_worker(environment, model, MadeUpAction()) as settings:
        await start_run(environment.client, settings, run_input)
        await wait_for_stage(
            environment.client, run_input.request.request_id, Stage.WAITING_FOR_PERSON
        )
        with pytest.raises(WorkflowAlreadyStartedError):
            await start_run(environment.client, settings, run_input)

    assert model.calls == 1


async def test_a_second_start_of_a_closed_run_is_refused_without_the_model(
    environment: WorkflowEnvironment,
) -> None:
    model = MadeUpModel(answer("reject"))
    run_input = new_run_input()
    async with running_worker(environment, model, MadeUpAction()) as settings:
        await start_run(environment.client, settings, run_input)
        await handle_for(environment.client, run_input).result()
        with pytest.raises(WorkflowAlreadyStartedError):
            await start_run(environment.client, settings, run_input)

    assert model.calls == 1


async def test_a_run_keeps_its_policy_and_time_limit_after_both_change(
    environment: WorkflowEnvironment,
) -> None:
    policy_file = {"text": "The policy at the start."}
    environ = {"HITL_PERSON_TIME_LIMIT_SECONDS": "60"}
    started = new_run_input()
    run_input = RunInput(
        request=started.request,
        policy_text=policy_file["text"],
        person_time_limit_seconds=load_settings(environ).person_time_limit_seconds,
    )
    model = MadeUpModel(answer("ask_person"), errors=[RuntimeError("down")])
    request_id = run_input.request.request_id
    async with running_worker(environment, model, MadeUpAction()) as settings:
        await start_run(environment.client, settings, run_input)
        policy_file["text"] = "A new policy."
        environ["HITL_PERSON_TIME_LIMIT_SECONDS"] = "259200"
        await wait_for_stage(environment.client, request_id, Stage.WAITING_FOR_PERSON)
        await environment.sleep(timedelta(minutes=5))
        view = await wait_for_stage(environment.client, request_id, Stage.CLOSED)

    assert model.policies_seen == ["The policy at the start."] * 2
    assert view.outcome is Outcome.EXPIRED
