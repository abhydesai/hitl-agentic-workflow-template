"""Start a run, send a person's decision, read a run."""

from datetime import timedelta

from temporalio.client import Client
from temporalio.common import WorkflowIDReusePolicy

from hitl_workflow.request_types import PersonDecision, RunInput, RunView
from hitl_workflow.request_workflow import RequestWorkflow
from hitl_workflow.settings import Settings

VIEW_TIME_LIMIT = timedelta(seconds=10)


def workflow_id_for(request_id: str) -> str:
    """The run's id, so that a request has one run."""
    return f"request-{request_id}"


async def connect(settings: Settings) -> Client:
    """Connect to the Temporal server the settings name, or raise `ConnectionError`."""
    try:
        return await Client.connect(settings.temporal_address)
    except RuntimeError as error:  # what temporalio 1.37.0 raises for no server
        raise ConnectionError(
            f"Cannot reach the Temporal server at {settings.temporal_address}."
        ) from error


async def start_run(client: Client, settings: Settings, run_input: RunInput) -> str:
    """Start the request's run; a request id that has a run is refused."""
    handle = await client.start_workflow(
        RequestWorkflow.run,
        run_input,
        id=workflow_id_for(run_input.request.request_id),
        task_queue=settings.task_queue,
        id_reuse_policy=WorkflowIDReusePolicy.REJECT_DUPLICATE,
    )
    return handle.id


async def submit_person_decision(
    client: Client, request_id: str, decision: PersonDecision
) -> RunView:
    """Send a person's decision to a waiting run."""
    handle = client.get_workflow_handle_for(
        RequestWorkflow.run, workflow_id_for(request_id)
    )
    return await handle.execute_update(
        "submit_person_decision", decision, result_type=RunView
    )


async def view_run(client: Client, request_id: str) -> RunView:
    """Read a run's view; it needs a running worker, and fails after 10 seconds."""
    handle = client.get_workflow_handle_for(
        RequestWorkflow.run, workflow_id_for(request_id)
    )
    return await handle.query(RequestWorkflow.view, rpc_timeout=VIEW_TIME_LIMIT)
