"""OpenAI, and the many servers that speak its chat completions dialect.

Local servers differ in what they understand, so optional features are tried once and
dropped for good when the server objects.
"""

import json
from typing import Any

from recitara.llm.http import RejectedRequestError, Service
from recitara.llm.structured import ChatModel, Message
from recitara.ports import UnusableAnswerError

OPENAI_URL = "https://api.openai.com/v1"
_REASONING_TOKENS = 8192
"""Hidden reasoning counts towards OpenAI's output limit, so it gets room of its own."""


class ChatCompletionsModel(ChatModel):
    """A model behind ``/chat/completions``."""

    def __init__(
        self, service: Service, model: str, context_tokens: int, *, provider: str, hosted: bool
    ) -> None:
        super().__init__(f"{provider}:{model}", context_tokens)
        self._service = service
        self._model = model
        self._hosted = hosted
        self._answer_modes = ["json_schema", "json_object", "text"]
        self._knows_effort = hosted

    @staticmethod
    def headers(api_key: str) -> dict[str, str]:
        """Bearer authentication; nothing at all for a local server without a key."""
        return {"Authorization": f"Bearer {api_key}"} if api_key else {}

    def _ask(
        self,
        system: str,
        conversation: list[Message],
        shape: dict[str, Any],
        max_output_tokens: int,
    ) -> str:
        while True:
            mode = self._answer_modes[0]
            payload = self._payload(mode, system, conversation, shape, max_output_tokens)
            try:
                response = self._service.post("/chat/completions", payload)
                break
            except RejectedRequestError as rejected:
                if not self._simplify(rejected):
                    raise
        choice = (response.get("choices") or [{}])[0]
        reason = choice.get("finish_reason")
        if reason == "length":
            raise UnusableAnswerError(f"The answer of {self.name} was cut off: it was too long.")
        message = choice.get("message") or {}
        if reason == "content_filter" or message.get("refusal"):
            raise UnusableAnswerError(f"{self.name} declined to read this passage.")
        return message.get("content") or ""

    def _payload(
        self,
        mode: str,
        system: str,
        conversation: list[Message],
        shape: dict[str, Any],
        max_output_tokens: int,
    ) -> dict[str, Any]:
        if mode != "json_schema":
            system += (
                "\n\nAnswer with one JSON object and nothing else. It must follow this JSON "
                f"schema:\n{json.dumps(shape)}"
            )
        payload: dict[str, Any] = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system},
                *({"role": m.role, "content": m.text} for m in conversation),
            ],
        }
        if mode == "json_schema":
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "answer", "strict": True, "schema": shape},
            }
        elif mode == "json_object":
            payload["response_format"] = {"type": "json_object"}
        if self._hosted:
            payload["max_completion_tokens"] = max_output_tokens + _REASONING_TOKENS
        else:
            payload["max_tokens"] = max_output_tokens
            payload["temperature"] = 0
        if self._knows_effort:
            payload["reasoning_effort"] = "low"
        return payload

    def _simplify(self, rejected: RejectedRequestError) -> bool:
        """Give up one optional feature. Returns whether there was one left to give up."""
        if rejected.status in (404, 413):
            return False
        if self._knows_effort and "reasoning_effort" in rejected.detail:
            self._knows_effort = False
            return True
        if len(self._answer_modes) > 1 and not _is_too_long(rejected.detail):
            self._answer_modes.pop(0)
            return True
        return False


def _is_too_long(detail: str) -> bool:
    # Dropping the schema would not help, and the user must see the real reason.
    return "context" in detail.lower() and any(
        word in detail.lower() for word in ("length", "exceed", "window", "too long", "size")
    )
