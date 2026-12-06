"""The types come back from Temporal's default converter as they went in."""

import asyncio

from temporalio.converter import DataConverter

from hitl_workflow.request_types import (
    ActionReceipt,
    ModelDecision,
    ModelRoute,
    Outcome,
    PersonDecision,
    PersonVerdict,
    Request,
    RunInput,
    RunView,
    Stage,
)


def _round_trip[T](value: T, value_type: type[T]) -> T:
    async def encode_then_decode() -> T:
        converter = DataConverter.default
        payloads = await converter.encode([value])
        [decoded] = await converter.decode(payloads, [value_type])
        return decoded

    return asyncio.run(encode_then_decode())


def test_a_run_input_with_a_nested_payload_comes_back_unchanged() -> None:
    run_input = RunInput(
        request=Request(
            request_id="r-1",
            text="Please send my money back.",
            action_payload={"amount": 1250, "lines": ["a", "b"], "note": None},
        ),
        policy_text="Accept small amounts.",
        person_time_limit_seconds=60,
    )

    assert _round_trip(run_input, RunInput) == run_input


def test_a_full_run_view_comes_back_with_its_enums_and_nested_dataclasses() -> None:
    view = RunView(
        request_id="r-1",
        stage=Stage.CLOSED,
        model_decision=ModelDecision(route=ModelRoute.ASK_PERSON, reason="unclear"),
        person_decision=PersonDecision(verdict=PersonVerdict.ACCEPT, decided_by="sam"),
        outcome=Outcome.ACTION_DONE,
        action_receipt=ActionReceipt(reference="p-9", idempotency_key="action-r-1"),
    )

    decoded = _round_trip(view, RunView)

    assert decoded == view
    assert type(decoded.stage) is Stage
    assert type(decoded.outcome) is Outcome
    assert decoded.model_decision is not None
    assert type(decoded.model_decision.route) is ModelRoute


def test_a_run_view_before_any_decision_keeps_its_empty_fields() -> None:
    view = RunView(
        request_id="r-1",
        stage=Stage.DECIDING,
        model_decision=None,
        person_decision=None,
        outcome=None,
        action_receipt=None,
    )

    assert _round_trip(view, RunView) == view
