"""Rule 4, the reading: an answer that is not one of the three goes to a person."""

import json

import pytest

from hitl_workflow.read_model_answer import read_model_answer
from hitl_workflow.request_types import ModelDecision, ModelRoute


@pytest.mark.parametrize("route", list(ModelRoute))
def test_an_answer_with_one_of_the_three_routes_and_a_reason_is_read_as_given(
    route: ModelRoute,
) -> None:
    answer = json.dumps({"route": route.value, "reason": "As the policy says."})

    assert read_model_answer(answer) == ModelDecision(route, "As the policy says.")


@pytest.mark.parametrize(
    "answer",
    [
        "Accept it.",
        "",
        '["accept", "fine"]',
        '{"route": "approve", "reason": "fine"}',
        '{"route": "ACCEPT", "reason": "fine"}',
        '{"route": "accept"}',
        '{"route": "accept", "reason": "  "}',
        '{"route": "accept", "reason": 7}',
        '{"route": null, "reason": "fine"}',
        '{"route": "reject", "route": "accept", "reason": "unclear"}',
    ],
)
def test_an_answer_that_is_not_one_of_the_three_with_a_reason_asks_a_person(
    answer: str,
) -> None:
    decision = read_model_answer(answer)

    assert decision.route is ModelRoute.ASK_PERSON
    assert "did not give one of reject, accept, ask_person" in decision.reason


def test_the_reason_for_an_unusable_answer_shows_its_first_200_characters() -> None:
    decision = read_model_answer("1" * 200 + "2" * 5000)

    assert "1" * 200 in decision.reason
    assert "2" not in decision.reason
