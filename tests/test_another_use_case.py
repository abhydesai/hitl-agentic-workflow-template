"""Rule 19: a use case built here, with another policy and action, runs unchanged."""

import asyncio
from contextlib import suppress
from pathlib import Path
from uuid import uuid4

import pytest
from temporalio.testing import WorkflowEnvironment

from hitl_workflow.request_types import (
    ModelDecision,
    ModelRoute,
    Outcome,
    Request,
    RunInput,
    Stage,
)
from hitl_workflow.run_client import start_run
from hitl_workflow.run_worker import run_worker
from hitl_workflow.settings import load_settings
from hitl_workflow.swap_points import UseCase
from tests.workflow_harness import MadeUpAction, wait_for_stage

pytestmark = pytest.mark.asyncio

ACCESS_REQUEST = "Please give Robin read access to the sales reports."


async def test_a_use_case_with_another_policy_and_action_runs_through_the_workflow(
    environment: WorkflowEnvironment, tmp_path: Path
) -> None:
    action = MadeUpAction()
    use_case = UseCase(
        policy_text="Grant read access to reports to anyone in the company.",
        fixed_answers={
            ACCESS_REQUEST: ModelDecision(ModelRoute.ACCEPT, "Read access to reports.")
        },
        outside_action=action,
    )
    settings = load_settings(
        {
            "HITL_TEMPORAL_ADDRESS": environment.client.service_client.config.target_host,
            "HITL_TASK_QUEUE": f"q-{uuid4()}",
            "HITL_LOCAL_FOLDER": str(tmp_path),
        }
    )
    request = Request("access-1", ACCESS_REQUEST, {"user": "robin", "level": "read"})
    worker = asyncio.create_task(run_worker(settings, use_case))
    try:
        await start_run(
            environment.client, settings, RunInput(request, use_case.policy_text, 60)
        )
        view = await wait_for_stage(environment.client, "access-1", Stage.CLOSED)
    finally:
        worker.cancel()
        with suppress(asyncio.CancelledError):
            await worker

    assert view.outcome is Outcome.ACTION_DONE
    assert view.model_decision == use_case.fixed_answers[ACCESS_REQUEST]
    assert action.calls == 1
