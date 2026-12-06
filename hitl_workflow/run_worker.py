"""Build the decision model the settings name, and run the worker."""

from openai import AsyncOpenAI, OpenAIError
from temporalio.worker import Worker

from hitl_workflow.fixed_answer_model import FixedAnswerModel
from hitl_workflow.openai_decision_model import OpenAIDecisionModel
from hitl_workflow.request_activities import RequestActivities
from hitl_workflow.request_workflow import RequestWorkflow
from hitl_workflow.run_client import connect
from hitl_workflow.settings import ModelChoice, Settings
from hitl_workflow.swap_points import DecisionModel, ModelNotSetUp, UseCase


def build_decision_model(settings: Settings, use_case: UseCase) -> DecisionModel:
    """The stand-in with the use case's fixed answers, or the real model."""
    if settings.model is ModelChoice.FIXED:
        return FixedAnswerModel(
            use_case.fixed_answers, settings.local_folder / "model_calls.sqlite"
        )
    if settings.openai_model is None:
        raise ModelNotSetUp("HITL_OPENAI_MODEL must name a model for HITL_MODEL=openai.")
    try:
        # Each try is paid, so the step's three tries are the only ones: no retries
        # inside the SDK, and a call ends before the step's 120-second limit.
        # Left out on purpose: the SDK's timeout holds for each read, so a server
        # that keeps sending slowly can run a call past 110 seconds. The template
        # does not guard against such a server.
        client = AsyncOpenAI(max_retries=0, timeout=110)
    except OpenAIError as error:  # raised for a missing OPENAI_API_KEY
        raise ModelNotSetUp(str(error)) from error
    return OpenAIDecisionModel(client, settings.openai_model)


async def run_worker(settings: Settings, use_case: UseCase) -> None:
    """Run the workflow and its two steps until the process is stopped."""
    client = await connect(settings)
    steps = RequestActivities(
        build_decision_model(settings, use_case), use_case.outside_action
    )
    worker = Worker(
        client,
        task_queue=settings.task_queue,
        workflows=[RequestWorkflow],
        activities=[steps.decide_on_request, steps.perform_action],
    )
    await worker.run()
