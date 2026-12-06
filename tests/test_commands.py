"""The commands drive a run of the refund example, and a refused command returns 1."""

import asyncio
import json
import os
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import pytest
from temporalio.testing import WorkflowEnvironment

from hitl_workflow.command_line import run_command
from hitl_workflow.fixed_answer_model import FixedAnswerModel
from hitl_workflow.settings import load_settings
from refund_example.local_payment_ledger import LocalPaymentLedger
from refund_example.use_case import SAMPLE_REQUESTS_FOLDER, build_use_case
from tests.workflow_harness import running_worker

GOES_TO_A_PERSON = SAMPLE_REQUESTS_FOLDER / "large_amount_changed_mind.json"
LEDGER_FILE_NAME = "payment_ledger.sqlite"


@pytest.mark.asyncio
async def test_start_decide_and_status_take_a_request_through_a_persons_accept(
    environment: WorkflowEnvironment,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    address = environment.client.service_client.config.target_host
    monkeypatch.setenv("HITL_TEMPORAL_ADDRESS", address)
    monkeypatch.setenv("HITL_LOCAL_FOLDER", str(tmp_path))
    use_case = build_use_case(load_settings({"HITL_LOCAL_FOLDER": str(tmp_path)}))
    model = FixedAnswerModel(use_case.fixed_answers, tmp_path / "calls.sqlite")
    request_id = json.loads(GOES_TO_A_PERSON.read_text())["request_id"]

    async def command(*arguments: str) -> int:
        return await asyncio.to_thread(run_command, arguments, use_case)

    async with running_worker(environment, model, use_case.outside_action) as queue:
        monkeypatch.setenv("HITL_TASK_QUEUE", queue.task_queue)
        started = await command("start", str(GOES_TO_A_PERSON))
        started_again = await command("start", str(GOES_TO_A_PERSON))
        await _wait_for_stage(command, request_id, "waiting_for_person", capsys)
        ledger_written_before_the_action = LEDGER_FILE_NAME in os.listdir(tmp_path)
        decided = await command("decide", request_id, "accept", "--by", "sam")
        closed = await _wait_for_stage(command, request_id, "closed", capsys)
        declined_late = await command("decide", request_id, "decline", "--by", "kim")

    ledger = use_case.outside_action
    assert isinstance(ledger, LocalPaymentLedger)
    assert (started, started_again, decided, declined_late) == (0, 1, 0, 1)
    assert not ledger_written_before_the_action
    assert closed["person_decision"] == {"verdict": "accept", "decided_by": "sam"}
    assert closed["outcome"] == "action_done"
    assert ledger.payments_for(f"action-{request_id}") == 1
    assert model.calls_for(request_id) == 1


async def _wait_for_stage(
    command: Callable[..., Awaitable[int]],
    request_id: str,
    stage: str,
    capsys: pytest.CaptureFixture[str],
) -> dict[str, Any]:
    """Run `status` until the run reaches the stage, for at most 5 seconds."""
    for _ in range(50):
        capsys.readouterr()
        await command("status", request_id)
        view = json.loads(capsys.readouterr().out)
        if view["stage"] == stage:
            return view
        await asyncio.sleep(0.1)
    raise AssertionError(f"the run did not reach {stage}")


def test_a_command_with_no_server_to_reach_prints_an_error_and_returns_1(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("HITL_TEMPORAL_ADDRESS", "127.0.0.1:1")
    use_case = build_use_case(load_settings({"HITL_LOCAL_FOLDER": str(tmp_path)}))

    returned = run_command(["status", "refund-1003"], use_case)

    assert returned == 1
    assert "Cannot reach the Temporal server" in capsys.readouterr().err
    assert not (tmp_path / LEDGER_FILE_NAME).exists()
