"""`demo`: stop the processes in the middle of two runs and check what was done once.

It starts its own Temporal server and worker as child processes, on ports and in a
folder of its own, so a server the reader already runs and the runs in `.local/` are
left alone.
"""

import asyncio
import os
import shutil
import subprocess
import sys
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from temporalio.api.enums.v1 import EventType
from temporalio.client import Client, WorkflowQueryFailedError
from temporalio.service import RPCError

from hitl_workflow.command_line import read_request_file
from hitl_workflow.fixed_answer_model import FixedAnswerModel
from hitl_workflow.request_types import (
    PersonDecision,
    PersonVerdict,
    RunInput,
    RunView,
    Stage,
)
from hitl_workflow.run_client import (
    connect,
    start_run,
    submit_person_decision,
    view_run,
    workflow_id_for,
)
from hitl_workflow.settings import Settings, load_settings
from hitl_workflow.swap_points import UseCase
from refund_example.local_payment_ledger import STOPPED_EXIT_CODE, LocalPaymentLedger
from refund_example.use_case import SAMPLE_REQUESTS_FOLDER, build_use_case

SERVER_PORT = 7234
WEB_VIEW_PORT = 8234
WAITS_FOR_A_PERSON = SAMPLE_REQUESTS_FOLDER / "large_amount_changed_mind.json"
ACCEPTED_BY_THE_MODEL = SAMPLE_REQUESTS_FOLDER / "small_amount_item_damaged.json"
STOP_TIME_LIMIT_SECONDS = 10
READY_TIME_LIMIT_SECONDS = 30
CLOSE_TIME_LIMIT_SECONDS = 120


@dataclass(frozen=True)
class Claim:
    """A count the demo expects, and the count it found."""

    text: str
    expected: int
    actual: int

    @property
    def passed(self) -> bool:
        return self.actual == self.expected


def claim_lines(claims: Sequence[Claim]) -> list[str]:
    """One line per claim with its expected and actual count and PASS or FAIL."""
    width = max(len(claim.text) for claim in claims)
    lines = [f"{'Claim':<{width}}  Expected  Actual"]
    for claim in claims:
        verdict = "PASS" if claim.passed else "FAIL"
        lines.append(
            f"{claim.text:<{width}}  {claim.expected:>8}  {claim.actual:>6}  {verdict}"
        )
    return lines


async def tries_by_step(client: Client, request_id: str) -> dict[str, int]:
    """Each step's tries, read from the `attempt` of its last start in the history."""
    handle = client.get_workflow_handle(workflow_id_for(request_id))
    history = await handle.fetch_history()
    step_names: dict[int, str] = {}
    tries: dict[str, int] = {}
    for event in history.events:
        if event.event_type == EventType.EVENT_TYPE_ACTIVITY_TASK_SCHEDULED:
            scheduled = event.activity_task_scheduled_event_attributes
            step_names[event.event_id] = scheduled.activity_type.name
        elif event.event_type == EventType.EVENT_TYPE_ACTIVITY_TASK_STARTED:
            started = event.activity_task_started_event_attributes
            tries[step_names[started.scheduled_event_id]] = started.attempt
    return tries


class ChildProcesses:
    """The demo's Temporal server and worker, each started and stopped on its own."""

    def __init__(self, folder: Path, settings: Settings) -> None:
        self._folder = folder
        self._settings = settings
        self.server: subprocess.Popen[bytes] | None = None
        self.worker: subprocess.Popen[bytes] | None = None

    def start_server(self) -> None:
        command = ["temporal", "server", "start-dev"]
        command += ["--db-filename", str(self._folder / "temporal.db")]
        command += ["--port", str(SERVER_PORT), "--ui-port", str(WEB_VIEW_PORT)]
        self.server = self._start(command, "temporal.log", os.environ.copy())

    def start_worker(self, stop_after_payment_for: str | None = None) -> None:
        environment = os.environ | {
            "HITL_TEMPORAL_ADDRESS": self._settings.temporal_address,
            "HITL_TASK_QUEUE": self._settings.task_queue,
            "HITL_LOCAL_FOLDER": str(self._folder),
            "HITL_MODEL": "fixed",
        }
        environment.pop("HITL_STOP_AFTER_PAYMENT_FOR", None)
        if stop_after_payment_for is not None:
            environment["HITL_STOP_AFTER_PAYMENT_FOR"] = stop_after_payment_for
        command = [sys.executable, "-m", "refund_example", "worker"]
        self.worker = self._start(command, "worker.log", environment)

    def stop_worker(self) -> None:
        _stop(self.worker)

    def stop_server(self) -> None:
        _stop(self.server)

    def _start(
        self, command: list[str], log_name: str, environment: dict[str, str]
    ) -> subprocess.Popen[bytes]:
        """Start a child whose output goes to a log file in the demo's folder."""
        with (self._folder / log_name).open("ab") as log:
            return subprocess.Popen(
                command, stdout=log, stderr=subprocess.STDOUT, env=environment
            )


def _stop(process: subprocess.Popen[bytes] | None) -> None:
    """Stop a child with SIGTERM, or kill it when it does not stop in 10 seconds."""
    if process is None or process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(STOP_TIME_LIMIT_SECONDS)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


def run_demonstration() -> int:
    """Run both parts and print the claims; 0 when every claim passes, else 1."""
    if shutil.which("temporal") is None:
        print("Error: the demo needs Temporal's `temporal` tool; see the README.")
        return 1
    folder = load_settings(os.environ).local_folder / "demo"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    settings = load_settings(
        {
            "HITL_TEMPORAL_ADDRESS": f"localhost:{SERVER_PORT}",
            "HITL_LOCAL_FOLDER": str(folder),
        }
    )
    processes = ChildProcesses(folder, settings)
    try:
        claims = asyncio.run(_run_both_parts(processes, settings, folder))
    except (ConnectionError, RPCError, TimeoutError) as error:
        print(f"Error: {error} The processes' output is in {folder}.")
        return 1
    finally:
        processes.stop_worker()
        processes.stop_server()
    print()
    print("\n".join(claim_lines(claims)))
    return 0 if all(claim.passed for claim in claims) else 1


async def _run_both_parts(
    processes: ChildProcesses, settings: Settings, folder: Path
) -> list[Claim]:
    use_case = build_use_case(settings)
    waiting_id = await _stop_during_the_wait(processes, settings, use_case)
    client, paid_id = await _stop_around_the_payment(processes, settings, use_case)
    model = FixedAnswerModel(use_case.fixed_answers, folder / "model_calls.sqlite")
    ledger = LocalPaymentLedger(folder / "payment_ledger.sqlite")
    tries = await tries_by_step(client, paid_id)
    return [
        Claim(f"{waiting_id}: calls of the model", 1, model.calls_for(waiting_id)),
        Claim(f"{waiting_id}: payments", 1, ledger.payments_for(f"action-{waiting_id}")),
        Claim(f"{paid_id}: payments", 1, ledger.payments_for(f"action-{paid_id}")),
        Claim(f"{paid_id}: tries of the action step", 2, tries.get("perform_action", 0)),
        Claim(
            f"{paid_id}: tries of the model step", 1, tries.get("decide_on_request", 0)
        ),
    ]


async def _stop_during_the_wait(
    processes: ChildProcesses, settings: Settings, use_case: UseCase
) -> str:
    """Part 1: stop the worker and the server while a run waits for a person."""
    print("Part 1: a request waiting for a person survives the worker and the server")
    print("stopping. Its model is called once and its payment is made once.")
    processes.start_server()
    client = await _connect_when_ready(settings, processes)
    processes.start_worker()
    request_id = await _start(client, settings, use_case, WAITS_FOR_A_PERSON)
    await _wait_for_stage(client, request_id, Stage.WAITING_FOR_PERSON)
    print(f"  {request_id} waits for a person. Stopping the worker and the server.")
    processes.stop_worker()
    processes.stop_server()
    print("  Starting both again.")
    processes.start_server()
    client = await _connect_when_ready(settings, processes)
    processes.start_worker()
    await _wait_for_stage(client, request_id, Stage.WAITING_FOR_PERSON)
    print(f"  {request_id} still waits for a person. Sending an accept.")
    accept = PersonDecision(PersonVerdict.ACCEPT, decided_by="demo")
    await submit_person_decision(client, request_id, accept)
    view = await _wait_for_stage(client, request_id, Stage.CLOSED)
    print(f"  {request_id} closed as {view.outcome}.")
    return request_id


async def _stop_around_the_payment(
    processes: ChildProcesses, settings: Settings, use_case: UseCase
) -> tuple[Client, str]:
    """Part 2: the worker exits right after a payment, before the step returns."""
    print()
    print("Part 2: a stop right after a payment does not pay twice. The action step")
    print("runs again with the same key, and the ledger returns the first receipt.")
    client = await connect(settings)
    request_id = read_request_file(ACCEPTED_BY_THE_MODEL).request_id
    processes.stop_worker()
    processes.start_worker(stop_after_payment_for=request_id)
    await _start(client, settings, use_case, ACCEPTED_BY_THE_MODEL)
    worker = processes.worker
    assert worker is not None
    try:
        exit_code = await asyncio.to_thread(worker.wait, READY_TIME_LIMIT_SECONDS)
    except subprocess.TimeoutExpired:
        raise TimeoutError(
            f"The worker did not exit after paying {request_id} in time."
        ) from None
    if exit_code != STOPPED_EXIT_CODE:
        raise TimeoutError(f"The worker ended with {exit_code}, not after a payment.")
    print(f"  The worker paid {request_id} and exited before the step returned.")
    print("  Starting it again. Temporal runs the step again once its 30-second time")
    print("  limit has passed.")
    processes.start_worker()
    view = await _wait_for_stage(
        client, request_id, Stage.CLOSED, CLOSE_TIME_LIMIT_SECONDS
    )
    print(f"  {request_id} closed as {view.outcome}.")
    return client, request_id


async def _start(
    client: Client, settings: Settings, use_case: UseCase, request_file: Path
) -> str:
    request = read_request_file(request_file)
    run_input = RunInput(
        request, use_case.policy_text, settings.person_time_limit_seconds
    )
    await start_run(client, settings, run_input)
    return request.request_id


async def _connect_when_ready(settings: Settings, processes: ChildProcesses) -> Client:
    """Connect once the server answers, for at most 30 seconds.

    Left out on purpose: a server of someone else's already on the demo's port is not
    detected, and the demo would run on it.
    """
    deadline = time.monotonic() + READY_TIME_LIMIT_SECONDS
    while True:
        try:
            return await connect(settings)
        except ConnectionError:
            server = processes.server
            if server is not None and server.poll() is not None:
                raise ConnectionError(
                    f"The Temporal server stopped. Is port {SERVER_PORT} in use?"
                ) from None
            if time.monotonic() > deadline:
                raise
            await asyncio.sleep(0.5)


async def _wait_for_stage(
    client: Client,
    request_id: str,
    stage: Stage,
    time_limit_seconds: int = READY_TIME_LIMIT_SECONDS,
) -> RunView:
    """Read the run's view until it reaches the stage."""
    deadline = time.monotonic() + time_limit_seconds
    while time.monotonic() < deadline:
        try:
            view = await view_run(client, request_id)
        except (RPCError, WorkflowQueryFailedError):  # the worker is still starting
            view = None
        if view is not None and view.stage is stage:
            return view
        await asyncio.sleep(0.5)
    raise TimeoutError(f"The run {request_id} did not reach {stage} in time.")
