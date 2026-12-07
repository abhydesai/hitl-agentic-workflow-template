"""The demo passes on the real server, reads tries from the history, fails what is off."""

from pathlib import Path

import pytest
from temporalio.testing import WorkflowEnvironment

from hitl_workflow.run_client import start_run
from refund_example.demonstration import (
    Claim,
    claim_lines,
    run_demonstration,
    tries_by_step,
)
from tests.workflow_harness import (
    MadeUpAction,
    MadeUpModel,
    handle_for,
    new_run_input,
    running_worker,
)


@pytest.mark.asyncio
async def test_tries_by_step_reads_a_retried_action_as_two_tries_and_the_model_as_one(
    environment: WorkflowEnvironment,
) -> None:
    action = MadeUpAction(errors=[RuntimeError("The outside system is down.")])
    run_input = new_run_input()
    async with running_worker(environment, MadeUpModel(), action) as settings:
        await start_run(environment.client, settings, run_input)
        await handle_for(environment.client, run_input).result()
        tries = await tries_by_step(environment.client, run_input.request.request_id)

    assert tries == {"decide_on_request": 1, "perform_action": 2}


def test_the_demo_starts_its_own_server_and_worker_and_every_claim_passes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("HITL_LOCAL_FOLDER", str(tmp_path))

    returned = run_demonstration()

    printed = capsys.readouterr().out
    assert returned == 0, printed
    assert printed.count("PASS") == 5


def test_a_claim_whose_count_is_off_is_printed_as_a_fail() -> None:
    lines = claim_lines([Claim("payments", 1, 1), Claim("tries", 2, 1)])

    assert lines[1].endswith("PASS")
    assert lines[2].endswith("FAIL")
