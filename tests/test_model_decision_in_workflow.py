"""Rules 1 to 5, and rule 11 for the model's routes, through the workflow."""

import pytest
from temporalio.client import WorkflowFailureError
from temporalio.testing import WorkflowEnvironment

from hitl_workflow.request_types import (
    ActionReceipt,
    ModelDecision,
    ModelRoute,
    Outcome,
    RunView,
    Stage,
)
from hitl_workflow.run_client import start_run, view_run
from hitl_workflow.swap_points import ModelNotSetUp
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


async def test_a_reject_closes_the_run_as_rejected_without_the_action(
    environment: WorkflowEnvironment,
) -> None:
    model, action = MadeUpModel(answer("reject")), MadeUpAction()
    run_input = new_run_input()
    async with running_worker(environment, model, action) as settings:
        await start_run(environment.client, settings, run_input)
        handle = handle_for(environment.client, run_input)
        result = await handle.result()
        view = await view_run(environment.client, run_input.request.request_id)

    assert action.calls == 0
    assert result == view
    assert view.stage is Stage.CLOSED
    assert view.outcome is Outcome.REJECTED
    assert view.model_decision is not None
    assert view.model_decision.route is ModelRoute.REJECT
    assert view.person_decision is None
    assert view.action_receipt is None


async def test_an_accept_calls_the_action_once_and_closes_with_the_receipt(
    environment: WorkflowEnvironment,
) -> None:
    model, action = MadeUpModel(answer("accept")), MadeUpAction()
    run_input = new_run_input()
    request_id = run_input.request.request_id
    async with running_worker(environment, model, action) as settings:
        await start_run(environment.client, settings, run_input)
        view = await wait_for_stage(environment.client, request_id, Stage.CLOSED)

    assert action.calls == 1
    assert view == RunView(
        request_id=request_id,
        stage=Stage.CLOSED,
        model_decision=ModelDecision(ModelRoute.ACCEPT, "As the policy says."),
        person_decision=None,
        outcome=Outcome.ACTION_DONE,
        action_receipt=ActionReceipt(
            reference="receipt-1", idempotency_key=f"action-{request_id}"
        ),
    )


async def test_an_ask_a_person_waits_and_does_not_call_the_action(
    environment: WorkflowEnvironment,
) -> None:
    model, action = MadeUpModel(answer("ask_person", "Unclear.")), MadeUpAction()
    run_input = new_run_input()
    request_id = run_input.request.request_id
    async with running_worker(environment, model, action) as settings:
        await start_run(environment.client, settings, run_input)
        view = await wait_for_stage(
            environment.client, request_id, Stage.WAITING_FOR_PERSON
        )
        view_again = await view_run(environment.client, request_id)

    assert action.calls == 0
    assert view == view_again
    assert view.model_decision is not None
    assert view.model_decision.route is ModelRoute.ASK_PERSON
    assert view.outcome is None
    assert view.action_receipt is None


async def test_an_answer_not_one_of_the_three_waits_for_a_person_after_one_call(
    environment: WorkflowEnvironment,
) -> None:
    model, action = MadeUpModel("I would approve this."), MadeUpAction()
    run_input = new_run_input()
    request_id = run_input.request.request_id
    async with running_worker(environment, model, action) as settings:
        await start_run(environment.client, settings, run_input)
        view = await wait_for_stage(
            environment.client, request_id, Stage.WAITING_FOR_PERSON
        )

    assert model.calls == 1
    assert view.model_decision is not None
    assert "did not give one of" in view.model_decision.reason


async def test_a_failing_model_is_tried_three_times_then_the_run_fails(
    environment: WorkflowEnvironment,
) -> None:
    model = MadeUpModel(errors=[RuntimeError("down")] * 5)
    action = MadeUpAction()
    run_input = new_run_input()
    async with running_worker(environment, model, action) as settings:
        await start_run(environment.client, settings, run_input)
        handle = handle_for(environment.client, run_input)
        with pytest.raises(WorkflowFailureError):
            await handle.result()

    assert model.calls == 3
    assert action.calls == 0


async def test_a_model_that_is_not_set_up_is_tried_once_then_the_run_fails(
    environment: WorkflowEnvironment,
) -> None:
    model = MadeUpModel(errors=[ModelNotSetUp("no key")])
    action = MadeUpAction()
    run_input = new_run_input()
    async with running_worker(environment, model, action) as settings:
        await start_run(environment.client, settings, run_input)
        handle = handle_for(environment.client, run_input)
        with pytest.raises(WorkflowFailureError):
            await handle.result()

    assert model.calls == 1
    assert action.calls == 0


async def test_a_model_that_fails_twice_then_answers_leads_to_the_action(
    environment: WorkflowEnvironment,
) -> None:
    model = MadeUpModel(errors=[RuntimeError("down"), TimeoutError("slow")])
    action = MadeUpAction()
    run_input = new_run_input()
    async with running_worker(environment, model, action) as settings:
        await start_run(environment.client, settings, run_input)
        handle = handle_for(environment.client, run_input)
        await handle.result()

    assert model.calls == 3
    assert action.calls == 1
