"""Rule 22, and the stand-in model's record of its calls."""

import asyncio
from pathlib import Path

from hitl_workflow.fixed_answer_model import FixedAnswerModel
from hitl_workflow.request_types import ModelDecision, ModelRoute

KNOWN_TEXT = "The parcel never came."
KNOWN_ANSWER = ModelDecision(ModelRoute.ACCEPT, "Small amount, item did not arrive.")


def _decide(model: FixedAnswerModel, request_id: str, request_text: str) -> ModelDecision:
    return asyncio.run(
        model.decide(request_id=request_id, request_text=request_text, policy_text="p")
    )


def test_the_model_gives_the_fixed_answer_for_a_text_it_knows(tmp_path: Path) -> None:
    model = FixedAnswerModel({KNOWN_TEXT: KNOWN_ANSWER}, tmp_path / "calls.sqlite")

    assert _decide(model, "r-1", KNOWN_TEXT) == KNOWN_ANSWER


def test_the_model_asks_a_person_for_a_text_it_has_no_answer_for(tmp_path: Path) -> None:
    model = FixedAnswerModel({KNOWN_TEXT: KNOWN_ANSWER}, tmp_path / "calls.sqlite")

    decision = _decide(model, "r-1", "Something else entirely.")

    assert decision.route is ModelRoute.ASK_PERSON


def test_each_call_is_counted_per_request_and_seen_by_a_second_instance(
    tmp_path: Path,
) -> None:
    calls_file = tmp_path / "a" / "calls.sqlite"
    first = FixedAnswerModel({}, calls_file)
    _decide(first, "r-1", KNOWN_TEXT)
    _decide(first, "r-1", KNOWN_TEXT)
    _decide(first, "r-2", KNOWN_TEXT)

    second = FixedAnswerModel({}, calls_file)

    assert second.calls_for("r-1") == 2
    assert second.calls_for("r-2") == 1
    assert second.calls_for("r-3") == 0
