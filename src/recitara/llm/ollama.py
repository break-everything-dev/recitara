"""Models on the user's own computer, through Ollama's native interface.

The native one rather than its OpenAI imitation, because only here can the context window
be set. Ollama's default is small and it cuts longer prompts without saying so.
"""

from typing import Any

from recitara.internet import allow
from recitara.llm.http import RejectedRequestError, Service
from recitara.llm.structured import ChatModel, Message
from recitara.ports import LanguageModelError, UnusableAnswerError

OLLAMA_URL = "http://localhost:11434"
_CLOUD = "https://ollama.com"
START_HINT = (
    "Start it with `ollama serve` (or open the Ollama app). If you do not have it yet, get "
    "it from https://ollama.com/download."
)


class OllamaModel(ChatModel):
    """A model served by Ollama."""

    def __init__(self, service: Service, model: str, context_tokens: int) -> None:
        super().__init__(f"ollama:{model}", context_tokens)
        self._elsewhere = model.endswith(("-cloud", ":cloud"))
        self._service = service
        self._model = model

    def _ask(
        self,
        system: str,
        conversation: list[Message],
        shape: dict[str, Any],
        max_output_tokens: int,
    ) -> str:
        if self._elsewhere:  # Ollama is here, but this model is not.
            allow(_CLOUD, "have a cloud model of Ollama read the book")
        payload = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system},
                *({"role": m.role, "content": m.text} for m in conversation),
            ],
            "format": shape,
            # Small models that may think do so at great length, and the answer is no better.
            "think": False,
            "options": {
                "num_ctx": self.context_tokens,
                "num_predict": max_output_tokens,
                "temperature": 0,
            },
            # Refuse a prompt that does not fit instead of silently dropping its beginning.
            "truncate": False,
            "shift": False,
        }
        parts: list[str] = []
        reason = ""
        try:
            for piece in self._service.post_lines("/api/chat", payload):
                if problem := piece.get("error"):
                    raise LanguageModelError(_stopped(str(problem)))
                parts.append((piece.get("message") or {}).get("content") or "")
                reason = piece.get("done_reason") or reason
        except RejectedRequestError as rejected:
            raise self._explain(rejected) from None
        if reason == "length":
            raise UnusableAnswerError(f"The answer of {self.name} was cut off: it was too long.")
        return "".join(parts)

    def _explain(self, rejected: RejectedRequestError) -> LanguageModelError:
        if rejected.status == 404:
            return LanguageModelError(
                f"Ollama does not have the model {self._model!r} yet. "
                f"Get it with `ollama pull {self._model}`."
            )
        if "context" in rejected.detail or "too long" in rejected.detail:
            return UnusableAnswerError(
                f"The request does not fit into the {self.context_tokens} tokens of context "
                f"that {self.name} was given."
            )
        return rejected


def _stopped(problem: str) -> str:
    message = f"Ollama could not finish: {problem}."
    if "EOF" in problem or "terminated" in problem:
        # What it looks like from here when the system kills the model for want of memory.
        message += (
            " The model is probably too large for this computer's memory. Try a smaller model "
            "or a smaller context window, and close other programs."
        )
    return message


def installed_models(service: Service) -> list[str]:
    """Names of the models Ollama has on disk, most recently changed first."""
    models = service.get("/api/tags").get("models") or []
    newest_first = sorted(models, key=lambda m: str(m.get("modified_at", "")), reverse=True)
    return [str(m["name"]) for m in newest_first if m.get("name")]
