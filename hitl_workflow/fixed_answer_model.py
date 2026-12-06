"""The stand-in model: fixed answers by request text, and a record of each call."""

import sqlite3
from collections.abc import Generator, Mapping
from contextlib import closing, contextmanager
from pathlib import Path

from hitl_workflow.request_types import ModelDecision, ModelRoute

NO_ANSWER_REASON = "The stand-in model has no fixed answer for this request's text."


class FixedAnswerModel:
    """A `DecisionModel` that needs no account and no key."""

    def __init__(self, answers: Mapping[str, ModelDecision], calls_file: Path) -> None:
        self._answers = answers
        self._calls_file = calls_file
        calls_file.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute("CREATE TABLE IF NOT EXISTS calls (request_id TEXT)")

    async def decide(
        self, *, request_id: str, request_text: str, policy_text: str
    ) -> ModelDecision:
        """Record the call, then give the fixed answer, or ask a person without one."""
        with self._connect() as connection:
            connection.execute("INSERT INTO calls VALUES (?)", (request_id,))
        fixed = self._answers.get(request_text)
        if fixed is None:
            return ModelDecision(route=ModelRoute.ASK_PERSON, reason=NO_ANSWER_REASON)
        return fixed

    def calls_for(self, request_id: str) -> int:
        """How many times the model was called for a request, by any instance."""
        with self._connect() as connection:
            [count] = connection.execute(
                "SELECT COUNT(*) FROM calls WHERE request_id = ?", (request_id,)
            ).fetchone()
        return count

    @contextmanager
    def _connect(self) -> Generator[sqlite3.Connection]:
        with closing(sqlite3.connect(self._calls_file)) as connection, connection:
            yield connection
