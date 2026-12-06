"""Rule 23: the real model's adapter, with a made-up client and no connection."""

import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import httpx2
import pytest
from openai import AsyncOpenAI, AuthenticationError

from hitl_workflow.openai_decision_model import OpenAIDecisionModel
from hitl_workflow.request_types import ModelDecision, ModelRoute
from hitl_workflow.run_worker import build_decision_model
from hitl_workflow.settings import load_settings
from hitl_workflow.swap_points import ModelNotSetUp, UseCase
from tests.workflow_harness import MadeUpAction


class MadeUpCompletions:
    """Answers each call with the given text, or raises, and keeps what it was sent."""

    def __init__(self, answer_text: str = "", error: Exception | None = None) -> None:
        self.answer_text = answer_text
        self.error = error
        self.sent: list[dict[str, Any]] = []

    async def create(self, **arguments: Any) -> SimpleNamespace:
        self.sent.append(arguments)
        if self.error is not None:
            raise self.error
        message = SimpleNamespace(content=self.answer_text)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def _model(completions: MadeUpCompletions) -> OpenAIDecisionModel:
    client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    return OpenAIDecisionModel(cast(AsyncOpenAI, client), "a-model")


def _decide(model: OpenAIDecisionModel) -> ModelDecision:
    return asyncio.run(
        model.decide(
            request_id="r-1", request_text="The parcel never came.", policy_text="P1."
        )
    )


def test_a_usable_answer_becomes_the_decision_and_the_call_holds_text_and_policy() -> (
    None
):
    completions = MadeUpCompletions('{"route": "accept", "reason": "Rule 2."}')

    decision = _decide(_model(completions))

    [sent] = completions.sent
    assert decision == ModelDecision(ModelRoute.ACCEPT, "Rule 2.")
    assert sent["model"] == "a-model"
    assert "P1." in sent["messages"][0]["content"]
    assert "The parcel never came." in sent["messages"][1]["content"]


def test_an_answer_not_one_of_the_three_routes_asks_a_person() -> None:
    completions = MadeUpCompletions('{"route": "refund", "reason": "Fine."}')

    decision = _decide(_model(completions))

    assert decision.route is ModelRoute.ASK_PERSON
    assert "did not give one of" in decision.reason


def test_a_key_the_server_refuses_raises_model_not_set_up() -> None:
    response = httpx2.Response(401, request=httpx2.Request("POST", "http://test"))
    refused = AuthenticationError("Incorrect API key.", response=response, body=None)

    with pytest.raises(ModelNotSetUp):
        _decide(_model(MadeUpCompletions(error=refused)))


@pytest.mark.parametrize(
    "environ",
    [
        {"HITL_MODEL": "openai", "HITL_OPENAI_MODEL": "a-model"},
        {"HITL_MODEL": "openai", "OPENAI_API_KEY": "a-key"},
    ],
)
def test_a_missing_key_or_model_name_raises_model_not_set_up(
    environ: dict[str, str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_ADMIN_KEY", raising=False)
    for name, value in environ.items():
        monkeypatch.setenv(name, value)
    use_case = UseCase("P1.", {}, MadeUpAction())

    with pytest.raises(ModelNotSetUp):
        build_decision_model(load_settings(environ), use_case)


def test_the_built_client_makes_no_retries_of_its_own_and_ends_a_call_at_110_seconds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    environ = {"HITL_MODEL": "openai", "HITL_OPENAI_MODEL": "a-model"}
    monkeypatch.setenv("OPENAI_API_KEY", "a-made-up-key")
    use_case = UseCase("P1.", {}, MadeUpAction())

    model = build_decision_model(load_settings(environ), use_case)

    assert isinstance(model, OpenAIDecisionModel)
    client = model._client
    assert (client.max_retries, client.timeout) == (0, 110)
    asyncio.run(client.close())
