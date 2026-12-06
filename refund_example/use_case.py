"""The refund example's use case: its policy, its fixed answers and its ledger."""

import json
import os
from pathlib import Path

from hitl_workflow.request_types import ModelDecision, ModelRoute
from hitl_workflow.settings import Settings
from hitl_workflow.swap_points import UseCase
from refund_example.local_payment_ledger import LocalPaymentLedger

EXAMPLE_FOLDER = Path(__file__).parent
SAMPLE_REQUESTS_FOLDER = EXAMPLE_FOLDER / "sample_requests"


def build_use_case(settings: Settings) -> UseCase:
    """Put the policy, the fixed answers and the ledger together.

    The demonstration's switch is read here, not in the settings, so that the general
    code knows nothing of it.
    """
    answers = json.loads((EXAMPLE_FOLDER / "fixed_answers.json").read_text())
    return UseCase(
        policy_text=(EXAMPLE_FOLDER / "refund_policy.md").read_text(),
        fixed_answers={
            text: ModelDecision(ModelRoute(answer["route"]), answer["reason"])
            for text, answer in answers.items()
        },
        outside_action=LocalPaymentLedger(
            settings.local_folder / "payment_ledger.sqlite",
            stop_after_payment_for=os.environ.get("HITL_STOP_AFTER_PAYMENT_FOR") or None,
        ),
    )
