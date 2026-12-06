"""Build the decision model the settings name, and run the worker."""

from temporalio.worker import Worker

from hitl_workflow.fixed_answer_model import FixedAnswerModel
from hitl_workflow.request_activities import RequestActivities
from hitl_workflow.request_workflow import RequestWorkflow
from hitl_workflow.run_client import connect
from hitl_workflow.settings import ModelChoice, Settings
from hitl_workflow.swap_points import DecisionModel, UseCase


def build_decision_model(settings: Settings, use_case: UseCase) -> DecisionModel:
    """The stand-in with the use case's fixed answers, or the real model."""
    if settings.model is ModelChoice.FIXED:
        return FixedAnswerModel(
            use_case.fixed_answers, settings.local_folder / "model_calls.sqlite"
        )
    raise NotImplementedError("The openai model is added in build step 10.")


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
