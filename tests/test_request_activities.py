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
    calls: list[tuple[str, str, dict[str, Any]]] = field(default_factory=list)

    async def perform(
        self, *, request_id: str, idempotency_key: str, payload: dict[str, Any]
    ) -> ActionReceipt:
        self.calls.append((request_id, idempotency_key, payload))
        return ActionReceipt(reference=f"done-{len(self.calls)}", idempotency_key="k")


def _run_try(
    activities: RequestActivities, request: Request, attempt: int
) -> ActionReceipt:
    environment = ActivityEnvironment()
    environment.info = replace(environment.info, attempt=attempt)
    return asyncio.run(environment.run(activities.perform_action, request))


def test_every_try_of_the_action_passes_the_key_built_from_the_request_id() -> None:
    action = MadeUpAction()
    activities = RequestActivities(MadeUpModel(), action)

    for attempt in (1, 2, 3):
        _run_try(activities, REQUEST, attempt)
    _run_try(activities, replace(REQUEST, request_id="r-2"), 1)

    assert [key for _, key, _ in action.calls] == ["action-r-1"] * 3 + ["action-r-2"]


def test_the_action_gets_the_request_id_and_payload_and_its_receipt_is_kept() -> None:
    action = MadeUpAction()
    activities = RequestActivities(MadeUpModel(), action)

    receipt = _run_try(activities, REQUEST, 1)

    assert action.calls == [("r-1", "action-r-1", {"n": 1})]
    assert receipt == ActionReceipt(reference="done-1", idempotency_key="k")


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
