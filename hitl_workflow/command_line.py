"""The commands `worker`, `start`, `decide` and `status`, given a use case."""

import argparse
import asyncio
import json
import os
import sys
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from temporalio.client import WorkflowUpdateFailedError
from temporalio.exceptions import WorkflowAlreadyStartedError
from temporalio.service import RPCError

from hitl_workflow.request_types import (
    PersonDecision,
    PersonVerdict,
    Request,
    RunInput,
    RunView,
)
from hitl_workflow.run_client import connect, start_run, submit_person_decision, view_run
from hitl_workflow.run_worker import run_worker
from hitl_workflow.settings import Settings, load_settings
from hitl_workflow.swap_points import UseCase


def run_command(arguments: Sequence[str], use_case: UseCase) -> int:
    """Run one command; 0 when it worked, 1 when the server was not reached or refused."""
    parsed = _parser().parse_args(arguments)
    settings = load_settings(os.environ)
    try:
        if parsed.command == "worker":
            asyncio.run(run_worker(settings, use_case))
            return 0
        output = asyncio.run(_run_client_command(parsed, settings, use_case))
    except (
        ConnectionError,
        WorkflowAlreadyStartedError,
        WorkflowUpdateFailedError,
        RPCError,
    ) as error:
        print(f"Error: {_error_message(error)}", file=sys.stderr)
        return 1
    print(output)
    return 0


async def _run_client_command(
    parsed: argparse.Namespace, settings: Settings, use_case: UseCase
) -> str:
    """Start a run, send a decision or read a run, and give what to print."""
    client = await connect(settings)
    if parsed.command == "start":
        request = read_request_file(parsed.request_file)
        run_input = RunInput(
            request, use_case.policy_text, settings.person_time_limit_seconds
        )
        return f"Started the run {await start_run(client, settings, run_input)}."
    if parsed.command == "decide":
        decision = PersonDecision(PersonVerdict(parsed.verdict), decided_by=parsed.by)
        view = await submit_person_decision(client, parsed.request_id, decision)
    else:
        view = await view_run(client, parsed.request_id)
    return _view_text(view)


def read_request_file(path: Path) -> Request:
    """Read a request from a JSON file with request_id, text and action_payload."""
    data = json.loads(path.read_text())
    return Request(
        request_id=data["request_id"],
        text=data["text"],
        action_payload=data["action_payload"],
    )


def _view_text(view: RunView) -> str:
    return json.dumps(asdict(view), indent=2)


def _error_message(error: Exception) -> str:
    """The validator's message for a refused decision, else the error's own."""
    if isinstance(error, WorkflowUpdateFailedError) and error.cause is not None:
        return str(error.cause)
    return str(error)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("worker", help="run the worker until stopped")
    start = commands.add_parser("start", help="start a run from a request file")
    start.add_argument("request_file", type=Path)
    decide = commands.add_parser("decide", help="send a person's decision to a run")
    decide.add_argument("request_id")
    decide.add_argument("verdict", choices=[verdict.value for verdict in PersonVerdict])
    decide.add_argument("--by", required=True, help="the name of the person deciding")
    status = commands.add_parser("status", help="show a run's view")
    status.add_argument("request_id")
    return parser
