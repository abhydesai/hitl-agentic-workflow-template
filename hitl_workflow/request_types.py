"""What Temporal carries: a request, the two decisions, the receipt and a run's view."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Any


class ModelRoute(StrEnum):
    REJECT = "reject"
    ACCEPT = "accept"
    ASK_PERSON = "ask_person"


class PersonVerdict(StrEnum):
    ACCEPT = "accept"
    DECLINE = "decline"


class Stage(StrEnum):
    DECIDING = "deciding"
    WAITING_FOR_PERSON = "waiting_for_person"
    ACTING = "acting"
    CLOSED = "closed"


class Outcome(StrEnum):
    REJECTED = "rejected"
    DECLINED = "declined"
    EXPIRED = "expired"
    ACTION_DONE = "action_done"


@dataclass(frozen=True)
class Request:
    request_id: str  # given by the caller, one per request
    text: str  # what the model reads
    action_payload: dict[str, Any]  # what the action reads; JSON values only


@dataclass(frozen=True)
class RunInput:
    request: Request
    policy_text: str
    person_time_limit_seconds: int


@dataclass(frozen=True)
class ModelDecision:
    route: ModelRoute
    reason: str


@dataclass(frozen=True)
class PersonDecision:
    verdict: PersonVerdict
    decided_by: str


@dataclass(frozen=True)
class ActionReceipt:
    reference: str
    idempotency_key: str


@dataclass(frozen=True)
class RunView:
    request_id: str
    stage: Stage
    model_decision: ModelDecision | None
    person_decision: PersonDecision | None
    outcome: Outcome | None
    action_receipt: ActionReceipt | None
