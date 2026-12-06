"""Rule 12, with a made-up model and a made-up action."""

import asyncio
from dataclasses import dataclass, field, replace
from typing import Any

from temporalio.testing import ActivityEnvironment

from hitl_workflow.request_activities import RequestActivities
from hitl_workflow.request_types import (
    ActionReceipt,
    ModelDecision,
    ModelRoute,
    Request,
    RunInput,
)

REQUEST = Request(request_id="r-1", text="Please pay me back.", action_payload={"n": 1})


@dataclass
class MadeUpModel:
    calls: list[dict[str, str]] = field(default_factory=list)

    async def decide(
        self, *, request_id: str, request_text: str, policy_text: str
    ) -> ModelDecision:
        self.calls.append(
            {"request_id": request_id, "text": request_text, "policy": policy_text}
        )
        return ModelDecision(ModelRoute.ACCEPT, "fine")


@dataclass
class MadeUpAction:
    keys: list[str] = field(default_factory=list)

    async def perform(
        self, *, request_id: str, idempotency_key: str, payload: dict[str, Any]
    ) -> ActionReceipt:
        self.keys.append(idempotency_key)
        return ActionReceipt(reference=f"done-{len(self.keys)}", idempotency_key="")


def _run_try(activities: RequestActivities, request: Request, attempt: int) -> None:
    environment = ActivityEnvironment()
    environment.info = replace(environment.info, attempt=attempt)
    asyncio.run(environment.run(activities.perform_action, request))


def test_every_try_of_the_action_passes_the_key_built_from_the_request_id() -> None:
    action = MadeUpAction()
    activities = RequestActivities(MadeUpModel(), action)

    for attempt in (1, 2, 3):
        _run_try(activities, REQUEST, attempt)
    _run_try(activities, replace(REQUEST, request_id="r-2"), 1)

    assert action.keys == ["action-r-1"] * 3 + ["action-r-2"]


def test_the_model_gets_the_id_the_text_and_the_policy_and_its_answer_is_kept() -> None:
    model = MadeUpModel()
    activities = RequestActivities(model, MadeUpAction())
    run_input = RunInput(
        request=REQUEST, policy_text="The policy.", person_time_limit_seconds=60
    )

    decision = asyncio.run(
        ActivityEnvironment().run(activities.decide_on_request, run_input)
    )

    assert decision == ModelDecision(ModelRoute.ACCEPT, "fine")
    assert model.calls == [
        {"request_id": "r-1", "text": "Please pay me back.", "policy": "The policy."}
    ]
