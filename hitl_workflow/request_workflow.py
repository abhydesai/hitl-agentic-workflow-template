"""The workflow: the model's decision, the wait for a person, and the action."""

from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    from hitl_workflow.request_types import (
        ActionReceipt,
        ModelDecision,
        ModelRoute,
        Outcome,
        PersonDecision,
        PersonVerdict,
        RunInput,
        RunView,
        Stage,
    )

DECIDE_TIME_LIMIT = timedelta(seconds=120)
DECIDE_RETRY = RetryPolicy(
    maximum_attempts=3, non_retryable_error_types=["ModelNotSetUp"]
)
ACTION_TIME_LIMIT = timedelta(seconds=30)
ACTION_RETRY = RetryPolicy(non_retryable_error_types=["ActionRefused"])


@workflow.defn
class RequestWorkflow:
    """One run per request: decide, maybe wait for a person, maybe act."""

    def __init__(self) -> None:
        self._request_id = ""
        self._stage = Stage.DECIDING
        self._model_decision: ModelDecision | None = None
        self._person_decision: PersonDecision | None = None
        self._outcome: Outcome | None = None
        self._receipt: ActionReceipt | None = None

    @workflow.run
    async def run(self, run_input: RunInput) -> RunView:
        """Take the request through to its outcome."""
        self._request_id = run_input.request.request_id
        decision: ModelDecision = await workflow.execute_activity(
            "decide_on_request",
            run_input,
            result_type=ModelDecision,
            start_to_close_timeout=DECIDE_TIME_LIMIT,
            retry_policy=DECIDE_RETRY,
        )
        self._model_decision = decision
        if decision.route is ModelRoute.REJECT:
            return self._close(Outcome.REJECTED)
        if decision.route is ModelRoute.ASK_PERSON:
            outcome = await self._wait_for_person(run_input.person_time_limit_seconds)
            if outcome is not None:
                return self._close(outcome)
        self._stage = Stage.ACTING
        self._receipt = await workflow.execute_activity(
            "perform_action",
            run_input.request,
            result_type=ActionReceipt,
            start_to_close_timeout=ACTION_TIME_LIMIT,
            retry_policy=ACTION_RETRY,
        )
        return self._close(Outcome.ACTION_DONE)

    async def _wait_for_person(self, time_limit_seconds: int) -> Outcome | None:
        """Wait for an accept, which returns None, or close as declined or expired."""
        self._stage = Stage.WAITING_FOR_PERSON
        try:
            await workflow.wait_condition(
                lambda: self._person_decision is not None, timeout=time_limit_seconds
            )
        except TimeoutError:
            return Outcome.EXPIRED
        assert self._person_decision is not None
        if self._person_decision.verdict is PersonVerdict.DECLINE:
            return Outcome.DECLINED
        return None

    @workflow.update
    def submit_person_decision(self, decision: PersonDecision) -> RunView:
        """Record a person's decision; the validator refuses it unless the run waits."""
        self._person_decision = decision
        return self.view()

    @submit_person_decision.validator
    def validate_person_decision(self, decision: PersonDecision) -> None:
        """Refuse a decision before the model has answered, or once one is taken."""
        if self._stage is not Stage.WAITING_FOR_PERSON or self._person_decision:
            raise ValueError(
                f"The run is not waiting for a person's decision. Its stage is "
                f"{self._stage.value}."
            )

    @workflow.query
    def view(self) -> RunView:
        """The run's stage, both decisions, the outcome and the receipt."""
        return RunView(
            request_id=self._request_id,
            stage=self._stage,
            model_decision=self._model_decision,
            person_decision=self._person_decision,
            outcome=self._outcome,
            action_receipt=self._receipt,
        )

    def _close(self, outcome: Outcome) -> RunView:
        self._stage = Stage.CLOSED
        self._outcome = outcome
        return self.view()
