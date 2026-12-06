"""The two steps Temporal records, built from the two swap points."""

from temporalio import activity

from hitl_workflow.request_types import ActionReceipt, ModelDecision, Request, RunInput
from hitl_workflow.swap_points import DecisionModel, OutsideAction


def idempotency_key_for(request_id: str) -> str:
    """The key the outside system refuses to act on twice."""
    return f"action-{request_id}"


class RequestActivities:
    """The model's decision and the action, each a step the worker runs."""

    def __init__(self, model: DecisionModel, action: OutsideAction) -> None:
        self._model = model
        self._action = action

    @activity.defn(name="decide_on_request")
    async def decide_on_request(self, run_input: RunInput) -> ModelDecision:
        """Ask the model about the request's text and the policy, not the payload."""
        return await self._model.decide(
            request_id=run_input.request.request_id,
            request_text=run_input.request.text,
            policy_text=run_input.policy_text,
        )

    @activity.defn(name="perform_action")
    async def perform_action(self, request: Request) -> ActionReceipt:
        """Do the action with the request's key, the same on every try."""
        return await self._action.perform(
            request_id=request.request_id,
            idempotency_key=idempotency_key_for(request.request_id),
            payload=request.action_payload,
        )
