"""The adapter for a real model, on the OpenAI SDK."""

from openai import AsyncOpenAI, AuthenticationError, NotFoundError, PermissionDeniedError

from hitl_workflow.read_model_answer import read_model_answer
from hitl_workflow.request_types import ModelDecision
from hitl_workflow.swap_points import ModelNotSetUp

INSTRUCTIONS = """You decide what happens to a request, by the policy below.
Answer with a JSON object and nothing else: {"route": ..., "reason": ...}.
route is "reject", "accept" or "ask_person". reason says which rule of the policy
applies, in one sentence. Choose "ask_person" when the policy does not settle it.

The policy:
"""


class OpenAIDecisionModel:
    """A `DecisionModel` that asks a chat model for a JSON answer."""

    def __init__(self, client: AsyncOpenAI, model_name: str) -> None:
        self._client = client
        self._model_name = model_name

    async def decide(
        self, *, request_id: str, request_text: str, policy_text: str
    ) -> ModelDecision:
        """Send the policy and the request, and read the answer.

        A key or a model name the server refuses raises `ModelNotSetUp`. Any other
        failure is raised as it is, for the step to try again.
        """
        try:
            completion = await self._client.chat.completions.create(
                model=self._model_name,
                messages=[
                    {"role": "system", "content": INSTRUCTIONS + policy_text},
                    {"role": "user", "content": f"Request {request_id}:\n{request_text}"},
                ],
                response_format={"type": "json_object"},
            )
        except (AuthenticationError, PermissionDeniedError, NotFoundError) as error:
            raise ModelNotSetUp(f"The model server refused the call: {error}") from error
        return read_model_answer(completion.choices[0].message.content or "")
