"""The environment, read into one frozen dataclass."""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


class ModelChoice(StrEnum):
    FIXED = "fixed"
    OPENAI = "openai"


@dataclass(frozen=True)
class Settings:
    temporal_address: str
    task_queue: str
    person_time_limit_seconds: int
    model: ModelChoice
    openai_model: str | None  # read only for the openai model
    local_folder: Path
    stop_after_payment_for: str | None  # a request id, for the demonstration only


def load_settings(environ: Mapping[str, str]) -> Settings:
    """Read the settings from an environment, with defaults, and refuse a bad value."""
    return Settings(
        temporal_address=environ.get("HITL_TEMPORAL_ADDRESS") or "localhost:7233",
        task_queue=environ.get("HITL_TASK_QUEUE") or "requests",
        person_time_limit_seconds=_read_time_limit(
            environ.get("HITL_PERSON_TIME_LIMIT_SECONDS") or "259200"
        ),
        model=_read_model_choice(environ.get("HITL_MODEL") or "fixed"),
        openai_model=environ.get("HITL_OPENAI_MODEL") or None,
        local_folder=Path(environ.get("HITL_LOCAL_FOLDER") or ".local"),
        stop_after_payment_for=environ.get("HITL_STOP_AFTER_PAYMENT_FOR") or None,
    )


def _read_time_limit(text: str) -> int:
    try:
        seconds = int(text)
    except ValueError:
        seconds = 0
    if seconds <= 0:
        raise ValueError(
            "HITL_PERSON_TIME_LIMIT_SECONDS must be a whole number of seconds above 0, "
            f"not {text!r}"
        )
    return seconds


def _read_model_choice(text: str) -> ModelChoice:
    try:
        return ModelChoice(text)
    except ValueError:
        choices = " or ".join(choice.value for choice in ModelChoice)
        raise ValueError(f"HITL_MODEL must be {choices}, not {text!r}") from None
