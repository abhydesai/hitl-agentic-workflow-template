"""Each sample request of the refund example reaches the outcome its policy row gives."""

import json
from pathlib import Path

import pytest
from temporalio.testing import WorkflowEnvironment

from hitl_workflow.fixed_answer_model import FixedAnswerModel
from hitl_workflow.request_types import Outcome, Request, RunInput, Stage
from hitl_workflow.run_client import start_run
from hitl_workflow.settings import load_settings
from refund_example.local_payment_ledger import LocalPaymentLedger
from refund_example.use_case import SAMPLE_REQUESTS_FOLDER, build_use_case
from tests.workflow_harness import running_worker, wait_for_stage

pytestmark = pytest.mark.asyncio


@pytest.mark.parametrize(
    ("sample_file", "stage", "outcome", "payments"),
    [
        ("order_older_than_90_days.json", Stage.CLOSED, Outcome.REJECTED, 0),
        ("small_amount_item_damaged.json", Stage.CLOSED, Outcome.ACTION_DONE, 1),
        ("large_amount_changed_mind.json", Stage.WAITING_FOR_PERSON, None, 0),
    ],
)
async def test_a_sample_request_reaches_the_outcome_of_its_policy_row(
    environment: WorkflowEnvironment,
    tmp_path: Path,
    sample_file: str,
    stage: Stage,
    outcome: Outcome | None,
    payments: int,
) -> None:
    settings = load_settings({"HITL_LOCAL_FOLDER": str(tmp_path)})
    use_case = build_use_case(settings)
    request = Request(**json.loads((SAMPLE_REQUESTS_FOLDER / sample_file).read_text()))
    model = FixedAnswerModel(use_case.fixed_answers, tmp_path / "calls.sqlite")
    run_input = RunInput(request, use_case.policy_text, 60)
    async with running_worker(environment, model, use_case.outside_action) as queue:
        await start_run(environment.client, queue, run_input)
        view = await wait_for_stage(environment.client, request.request_id, stage)

    ledger = use_case.outside_action
    assert isinstance(ledger, LocalPaymentLedger)
    assert view.model_decision == use_case.fixed_answers[request.text]
    assert view.outcome is outcome
    assert ledger.payments_for(f"action-{request.request_id}") == payments
