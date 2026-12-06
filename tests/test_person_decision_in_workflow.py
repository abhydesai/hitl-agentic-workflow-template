"""Rules 7 to 10, and rule 11 for the person's decision, through the workflow.

Time skips only through the handle `start_workflow` returns, and `start_run` returns
the id, so a test that waits out the time limit skips it with the environment's sleep.
"""

import asyncio

import pytest
from temporalio.client import WorkflowUpdateFailedError
from temporalio.service import RPCError, RPCStatusCode
from temporalio.testing import WorkflowEnvironment

from hitl_workflow.request_types import (
    ActionReceipt,
    Outcome,
    PersonDecision,
    PersonVerdict,
    Stage,
)
from hitl_workflow.run_client import start_run, submit_person_decision, view_run
from tests.workflow_harness import (
    SEVENTY_TWO_HOURS,
    MadeUpAction,
    MadeUpModel,
    answer,
    handle_for,
    new_run_input,
    running_worker,
    wait_for_stage,
)

pytestmark = pytest.mark.asyncio

ACCEPT = PersonDecision(PersonVerdict.ACCEPT, decided_by="sam")
DECLINE = PersonDecision(PersonVerdict.DECLINE, decided_by="sam")


def _asks_a_person() -> MadeUpModel:
    return MadeUpModel(answer("ask_person", "Unclear."))


async def test_a_persons_accept_is_recorded_and_calls_the_action_once(
    environment: WorkflowEnvironment,
) -> None:
    action = MadeUpAction()
    run_input = new_run_input()
    request_id = run_input.request.request_id
    async with running_worker(environment, _asks_a_person(), action) as settings:
        await start_run(environment.client, settings, run_input)
        await wait_for_stage(environment.client, request_id, Stage.WAITING_FOR_PERSON)
        returned = await submit_person_decision(environment.client, request_id, ACCEPT)
        view = await wait_for_stage(environment.client, request_id, Stage.CLOSED)

    assert returned.person_decision == ACCEPT
    assert returned.stage is Stage.ACTING
    assert action.calls == 1
    assert view.person_decision == ACCEPT
    assert view.outcome is Outcome.ACTION_DONE
    assert view.action_receipt == ActionReceipt(
        reference="receipt-1", idempotency_key=f"action-{request_id}"
    )


async def test_a_persons_decline_is_recorded_and_closes_without_the_action(
    environment: WorkflowEnvironment,
) -> None:
    action = MadeUpAction()
    run_input = new_run_input()
    request_id = run_input.request.request_id
    async with running_worker(environment, _asks_a_person(), action) as settings:
        await start_run(environment.client, settings, run_input)
        await wait_for_stage(environment.client, request_id, Stage.WAITING_FOR_PERSON)
        returned = await submit_person_decision(environment.client, request_id, DECLINE)
        view = await wait_for_stage(environment.client, request_id, Stage.CLOSED)

    assert returned == view
    assert action.calls == 0
    assert view.person_decision == DECLINE
    assert view.outcome is Outcome.DECLINED
    assert view.action_receipt is None


async def test_with_no_decision_in_72_hours_the_run_expires_without_the_action(
    environment: WorkflowEnvironment,
) -> None:
    action = MadeUpAction()
    run_input = new_run_input()
    async with running_worker(environment, _asks_a_person(), action) as settings:
        await start_run(environment.client, settings, run_input)
        await environment.sleep(SEVENTY_TWO_HOURS + 60)
        result = await handle_for(environment.client, run_input).result()
        view = await view_run(environment.client, run_input.request.request_id)

    assert action.calls == 0
    assert result == view
    assert view.outcome is Outcome.EXPIRED
    assert view.person_decision is None


async def test_a_decision_before_the_model_has_answered_is_refused(
    environment: WorkflowEnvironment,
) -> None:
    model = MadeUpModel(answer("ask_person"), hold=asyncio.Event())
    run_input = new_run_input()
    request_id = run_input.request.request_id
    async with running_worker(environment, model, MadeUpAction()) as settings:
        await start_run(environment.client, settings, run_input)
        while model.calls == 0:
            await asyncio.sleep(0.05)
        with pytest.raises(WorkflowUpdateFailedError):
            await submit_person_decision(environment.client, request_id, ACCEPT)
        view = await view_run(environment.client, request_id)
        assert model.hold is not None
        model.hold.set()
        later = await wait_for_stage(
            environment.client, request_id, Stage.WAITING_FOR_PERSON
        )

    assert view.stage is Stage.DECIDING
    assert view.person_decision is None
    assert later.person_decision is None


async def test_a_second_decision_while_the_action_runs_is_refused(
    environment: WorkflowEnvironment,
) -> None:
    action = MadeUpAction(hold=asyncio.Event())
    run_input = new_run_input()
    request_id = run_input.request.request_id
    async with running_worker(environment, _asks_a_person(), action) as settings:
        await start_run(environment.client, settings, run_input)
        await wait_for_stage(environment.client, request_id, Stage.WAITING_FOR_PERSON)
        await submit_person_decision(environment.client, request_id, ACCEPT)
        await wait_for_stage(environment.client, request_id, Stage.ACTING)
        with pytest.raises(WorkflowUpdateFailedError):
            await submit_person_decision(environment.client, request_id, DECLINE)
        assert action.hold is not None
        action.hold.set()
        view = await wait_for_stage(environment.client, request_id, Stage.CLOSED)

    assert view.person_decision == ACCEPT
    assert view.outcome is Outcome.ACTION_DONE
    assert action.calls == 1


async def test_a_decision_sent_after_the_time_limit_while_no_worker_ran_is_refused(
    environment: WorkflowEnvironment,
) -> None:
    action = MadeUpAction()
    run_input = new_run_input(time_limit_seconds=2)
    request_id = run_input.request.request_id
    async with running_worker(
        environment, _asks_a_person(), action, max_cached_workflows=0
    ) as settings:
        await start_run(environment.client, settings, run_input)
        await wait_for_stage(environment.client, request_id, Stage.WAITING_FOR_PERSON)
    await asyncio.sleep(3)
    late = asyncio.create_task(
        submit_person_decision(environment.client, request_id, ACCEPT)
    )
    async with running_worker(environment, _asks_a_person(), action, settings):
        with pytest.raises(WorkflowUpdateFailedError):
            await late
        view = await wait_for_stage(environment.client, request_id, Stage.CLOSED)

    assert view.outcome is Outcome.EXPIRED
    assert view.person_decision is None
    assert action.calls == 0


@pytest.mark.parametrize("model_answer", ["ask_person", "reject"])
async def test_a_decision_on_a_closed_run_is_refused_as_not_found(
    environment: WorkflowEnvironment, model_answer: str
) -> None:
    action = MadeUpAction()
    run_input = new_run_input()
    request_id = run_input.request.request_id
    model = MadeUpModel(answer(model_answer))
    async with running_worker(environment, model, action) as settings:
        await start_run(environment.client, settings, run_input)
        await environment.sleep(SEVENTY_TWO_HOURS + 60)
        closed = await handle_for(environment.client, run_input).result()
        with pytest.raises(RPCError) as refusal:
            await submit_person_decision(environment.client, request_id, ACCEPT)
        view = await view_run(environment.client, request_id)

    assert refusal.value.status is RPCStatusCode.NOT_FOUND
    assert view == closed
    assert action.calls == 0
