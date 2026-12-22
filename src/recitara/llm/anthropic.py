"""Claude, through Anthropic's Messages API.

Field names and limits follow the documentation of December 2026, API version 2026-10-21:
https://platform.claude.com/docs/en/build-with-claude/structured-outputs
"""

from typing import Any

from recitara.llm.http import RejectedRequestError, Service
from recitara.llm.structured import ChatModel, Message
from recitara.ports import UnusableAnswerError

BASE_URL = "https://api.anthropic.com"
_API_VERSION = "2026-10-21"
_THINKING_TOKENS = 8192
"""Claude's thinking counts towards ``max_tokens``, so it gets room on top of the answer."""


class AnthropicModel(ChatModel):
    """A Claude model."""

    def __init__(self, service: Service, model: str, context_tokens: int) -> None:
        super().__init__(f"anthropic:{model}", context_tokens)
        self._service = service
        self._model = model
        self._knows_effort = True

    @staticmethod
    def headers(api_key: str) -> dict[str, str]:
        """Headers that identify the user and the API version."""
        return {"Authorization": f"Bearer {api_key}", "anthropic-version": _API_VERSION}

    def _ask(
        self,
        system: str,
        conversation: list[Message],
        shape: dict[str, Any],
        max_output_tokens: int,
    ) -> str:
        payload = {
            "model": self._model,
            "max_tokens": max_output_tokens + _THINKING_TOKENS,
            # The instructions and the cast repeat with every request of a pass. Marked
            # like this they are billed at a tenth of the price from the second time on.
            "system": [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            "messages": [{"role": m.role, "content": m.text} for m in conversation],
        }
        response = self._send(payload, {"type": "json_schema", "schema": shape})
        reason = response.get("stop_reason")
        if reason == "max_tokens":
            raise UnusableAnswerError(f"The answer of {self.name} was cut off: it was too long.")
        if reason == "refusal":
            raise UnusableAnswerError(f"{self.name} declined to read this passage.")
        # "schema_enforcement_failed" may leave nothing or half an object. The caller finds
        # that out when it parses the text, and asks again.
        texts = [b.get("text", "") for b in response.get("content", []) if b.get("type") == "text"]
        return texts[-1] if texts else ""

    def _send(self, payload: dict[str, Any], answer_format: dict[str, Any]) -> dict[str, Any]:
        if self._knows_effort:
            # Labelling needs reading, not deliberation, and thinking is billed as output.
            config = {"format": answer_format, "effort": "low"}
            try:
                return self._service.post("/v1/messages", {**payload, "output_config": config})
            except RejectedRequestError as rejected:
                if "effort" not in rejected.detail:
                    raise
                self._knows_effort = False  # Claude 4.5 and older
        return self._service.post(
            "/v1/messages", {**payload, "output_config": {"format": answer_format}}
        )
