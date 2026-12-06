"""The model, the action and the use case: the parts a template's user replaces."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol

from hitl_workflow.request_types import ActionReceipt, ModelDecision


class DecisionModel(Protocol):
    """Reads a request against the policy and returns one of the three routes, or raises.

    It never turns a failure into an accept.
    """

    async def decide(
        self, *, request_id: str, request_text: str, policy_text: str
    ) -> ModelDecision: ...


class OutsideAction(Protocol):
    """Does the action once per key.

    A repeat of a key with the same payload returns the first receipt and does nothing
    more. A key used again with another payload raises `ActionRefused`.
    """

    async def perform(
        self, *, request_id: str, idempotency_key: str, payload: dict[str, Any]
    ) -> ActionReceipt: ...


@dataclass(frozen=True)
class UseCase:
    policy_text: str
    fixed_answers: Mapping[str, ModelDecision]  # by request text
    outside_action: OutsideAction


class ModelNotSetUp(Exception):
    """The model cannot be called, for example with no key. Not tried again."""


class ActionRefused(Exception):
    """The outside system refused the action. The step is not tried again."""
