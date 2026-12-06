"""Turns the text a model returned into a `ModelDecision`."""

import json
from typing import Any

from hitl_workflow.request_types import ModelDecision, ModelRoute

_SHOWN_CHARACTERS = 200


def read_model_answer(answer_text: str) -> ModelDecision:
    """Read `{"route": ..., "reason": ...}`; anything else becomes an ask-a-person."""
    try:
        answer = json.loads(answer_text, object_pairs_hook=_refuse_repeated_keys)
        route = ModelRoute(answer["route"])
        reason = answer["reason"]
    except (ValueError, TypeError, KeyError):
        return _unusable(answer_text)
    if not isinstance(reason, str) or not reason.strip():
        return _unusable(answer_text)
    return ModelDecision(route=route, reason=reason)


def _refuse_repeated_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    keys = [key for key, _ in pairs]
    if len(keys) != len(set(keys)):
        raise ValueError("a key is given twice")
    return dict(pairs)


def _unusable(answer_text: str) -> ModelDecision:
    routes = ", ".join(route.value for route in ModelRoute)
    shown = answer_text[:_SHOWN_CHARACTERS]
    return ModelDecision(
        route=ModelRoute.ASK_PERSON,
        reason=(
            f"The model's answer did not give one of {routes} with a reason: {shown!r}"
        ),
    )
