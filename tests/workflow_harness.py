"""A made-up model and action that count their calls, and a worker to run them."""

import asyncio
import json
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from typing import Any
from uuid import uuid4

from temporalio.client import Client, WorkflowHandle
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Worker

from hitl_workflow.read_model_answer import read_model_answer
from hitl_workflow.request_activities import RequestActivities
from hitl_workflow.request_types import (
    ActionReceipt,
    ModelDecision,
    Request,
    RunInput,
    RunView,
    Stage,
)
from hitl_workflow.request_workflow import RequestWorkflow
from hitl_workflow.run_client import view_run, workflow_id_for
from hitl_workflow.settings import Settings, load_settings
from hitl_workflow.swap_points import ActionRefused, DecisionModel, OutsideAction

SEVENTY_TWO_HOURS = 72 * 60 * 60


def answer(route: str, reason: str = "As the policy says.") -> str:
    """A model's answer text in the form `read_model_answer` reads."""
    return json.dumps({"route": route, "reason": reason})


@dataclass
class MadeUpModel:
    """Answers with fixed text, read as a real model's answer, or raises."""

    answer_text: str = field(default_factory=lambda: answer("accept"))
    errors: list[Exception] = field(default_factory=list)  # raised first, in order
    hold: asyncio.Event | None = None  # when given, each call waits for it
    calls: int = 0
    policies_seen: list[str] = field(default_factory=list)

    async def decide(
        self, *, request_id: str, request_text: str, policy_text: str
    ) -> ModelDecision:
        self.calls += 1
        self.policies_seen.append(policy_text)
        if self.hold is not None:
            await self.hold.wait()
        if self.errors:
            raise self.errors.pop(0)
        return read_model_answer(self.answer_text)


@dataclass
class MadeUpAction:
    """Counts its calls and keeps one effect per key, as an outside system must.

    A key used again with another payload raises `ActionRefused`.
    """

    hold: asyncio.Event | None = None
    errors: list[Exception] = field(default_factory=list)  # raised before the effect
    errors_after_effect: list[Exception] = field(default_factory=list)
    calls: int = 0
    effects: dict[str, ActionReceipt] = field(default_factory=dict)
    payloads: dict[str, dict[str, Any]] = field(default_factory=dict)

    async def perform(
        self, *, request_id: str, idempotency_key: str, payload: dict[str, Any]
    ) -> ActionReceipt:
        self.calls += 1
        if self.hold is not None:
            await self.hold.wait()
        if self.errors:
            raise self.errors.pop(0)
        if self.payloads.setdefault(idempotency_key, payload) != payload:
            raise ActionRefused(
                f"The key {idempotency_key} was used with another payload"
            )
        receipt = self.effects.setdefault(
            idempotency_key,
            ActionReceipt(
                reference=f"receipt-{len(self.effects) + 1}",
                idempotency_key=idempotency_key,
            ),
        )
        if self.errors_after_effect:
            raise self.errors_after_effect.pop(0)
        return receipt


def new_run_input(time_limit_seconds: int = SEVENTY_TWO_HOURS) -> RunInput:
    """A run input with a request id no other test uses."""
    request = Request(
        request_id=f"r-{uuid4()}", text="Please do the thing.", action_payload={"n": 1}
    )
    return RunInput(
        request=request,
        policy_text="The policy.",
        person_time_limit_seconds=time_limit_seconds,
    )


@asynccontextmanager
async def running_worker(
    environment: WorkflowEnvironment,
    model: DecisionModel,
    action: OutsideAction,
    settings: Settings | None = None,
    max_cached_workflows: int = 1000,
) -> AsyncGenerator[Settings]:
    """Run a worker, on a new task queue unless settings are given, and give them.

    A worker that a test stops and replaces keeps no runs in its cache
    (`max_cached_workflows=0`); otherwise the server holds a run for it.
    """
    if settings is None:
        settings = load_settings({"HITL_TASK_QUEUE": f"q-{uuid4()}"})
    steps = RequestActivities(model, action)
    async with Worker(
        environment.client,
        task_queue=settings.task_queue,
        workflows=[RequestWorkflow],
        activities=[steps.decide_on_request, steps.perform_action],
        max_cached_workflows=max_cached_workflows,
    ):
        yield settings


async def wait_for_stage(client: Client, request_id: str, stage: Stage) -> RunView:
    """Read the run's view until it reaches the stage, for at most 5 seconds."""
    for _ in range(50):
        view = await view_run(client, request_id)
        if view.stage is stage:
            return view
        await asyncio.sleep(0.1)
    raise AssertionError(f"the run stayed at {view.stage}, not {stage}")


def handle_for(
    client: Client, run_input: RunInput
) -> WorkflowHandle[RequestWorkflow, RunView]:
    """The handle of the request's run, whose result is a `RunView`."""
    return client.get_workflow_handle_for(
        RequestWorkflow.run, workflow_id_for(run_input.request.request_id)
    )
