"""The commands drive a run of the refund example, and a refused command returns 1."""

import asyncio
import json
from collections.abc import Awaitable, Callable
from pathlib import Path

import pytest
from temporalio.testing import WorkflowEnvironment

from hitl_workflow.command_line import run_command
from hitl_workflow.fixed_answer_model import FixedAnswerModel
from hitl_workflow.settings import load_settings
from refund_example.use_case import SAMPLE_REQUESTS_FOLDER, build_use_case
from tests.workflow_harness import running_worker

pytestmark = pytest.mark.asyncio

GOES_TO_A_PERSON = SAMPLE_REQUESTS_FOLDER / "large_amount_changed_mind.json"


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
        await _wait_until_waiting(command, request_id, capsys)
        decided = await command("decide", request_id, "accept", "--by", "sam")
        declined_late = await command("decide", request_id, "decline", "--by", "kim")

    assert (started, started_again, decided, declined_late) == (0, 1, 0, 1)
    assert model.calls_for(request_id) == 1


async def _wait_until_waiting(
    command: Callable[..., Awaitable[int]],
    request_id: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Run `status` until the run waits for a person, for at most 5 seconds."""
    for _ in range(50):
        capsys.readouterr()
        await command("status", request_id)
        if '"stage": "waiting_for_person"' in capsys.readouterr().out:
            return
        await asyncio.sleep(0.1)
    raise AssertionError("the run did not reach waiting_for_person")
