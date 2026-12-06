"""Rule 21, and the refusal of a setting with a bad value."""

from pathlib import Path

import pytest

from hitl_workflow.settings import ModelChoice, load_settings


def test_an_empty_environment_chooses_the_stand_in_model_and_needs_no_key() -> None:
    settings = load_settings({})

    assert settings.model is ModelChoice.FIXED
    assert settings.openai_model is None
    assert settings.temporal_address == "localhost:7233"
    assert settings.task_queue == "requests"
    assert settings.person_time_limit_seconds == 72 * 60 * 60
    assert settings.local_folder == Path(".local")
    assert settings.stop_after_payment_for is None


def test_the_environment_overrides_each_default() -> None:
    settings = load_settings(
        {
            "HITL_TEMPORAL_ADDRESS": "temporal.example:7233",
            "HITL_TASK_QUEUE": "other-queue",
            "HITL_PERSON_TIME_LIMIT_SECONDS": "60",
            "HITL_MODEL": "openai",
            "HITL_OPENAI_MODEL": "some-model",
            "HITL_LOCAL_FOLDER": "/tmp/somewhere",
            "HITL_STOP_AFTER_PAYMENT_FOR": "request-7",
        }
    )

    assert settings.temporal_address == "temporal.example:7233"
    assert settings.task_queue == "other-queue"
    assert settings.person_time_limit_seconds == 60
    assert settings.model is ModelChoice.OPENAI
    assert settings.openai_model == "some-model"
    assert settings.local_folder == Path("/tmp/somewhere")
    assert settings.stop_after_payment_for == "request-7"


@pytest.mark.parametrize("value", ["claude", "FIXED", " fixed"])
def test_a_model_choice_other_than_fixed_or_openai_is_refused(value: str) -> None:
    with pytest.raises(ValueError, match="HITL_MODEL"):
        load_settings({"HITL_MODEL": value})


@pytest.mark.parametrize("value", ["three days", "1.5", "0", "-60"])
def test_a_time_limit_that_is_not_a_whole_number_above_zero_is_refused(
    value: str,
) -> None:
    with pytest.raises(ValueError, match="HITL_PERSON_TIME_LIMIT_SECONDS"):
        load_settings({"HITL_PERSON_TIME_LIMIT_SECONDS": value})
