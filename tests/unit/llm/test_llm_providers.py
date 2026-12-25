"""Each provider's own dialect, spoken to a pretend server."""

import json
import os
import time
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from pydantic import BaseModel

from recitara.internet import OfflineError
from recitara.llm import (
    LanguageModelConfig,
    create_language_model,
    list_models,
    list_providers,
)
from recitara.llm.relay import RelayModel
from recitara.ports import (
    AnsweredByHand,
    CancelledByUserError,
    HandQuestion,
    LanguageModel,
    LanguageModelError,
    UnusableAnswerError,
)


class Answer(BaseModel):
    speaker: str


GOOD = '{"speaker": "virginia"}'


def model(provider: str, **settings: Any) -> LanguageModel:
    defaults = {"api_key": "sk-test", "model": "some-model"}
    return create_language_model(
        LanguageModelConfig.model_validate({"provider": provider, **defaults, **settings})
    )


def ask(client: LanguageModel, what: str = "Who?") -> str:
    answer = client.complete(system="Be brief.", prompt=what, schema=Answer, max_output_tokens=100)
    return answer.speaker


def sent(route: respx.Route, call: int = -1) -> dict[str, Any]:
    body: dict[str, Any] = json.loads(route.calls[call].request.content)
    return body


# --- Everybody ---------------------------------------------------------------------


def test_whoever_is_elsewhere_says_that_it_gets_the_text_of_the_book() -> None:
    known = {provider.id: provider for provider in list_providers()}
    elsewhere = {"anthropic", "openai", "openai-compatible"}
    assert elsewhere <= known.keys()
    for provider in known.values():
        assert ("text of the book is sent" in provider.note) == (provider.id in elsewhere)


def test_a_cloud_model_of_ollama_is_not_asked_offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ollama itself is on this computer, and passes the text on."""
    monkeypatch.setenv("RECITARA_OFFLINE", "1")
    with pytest.raises(OfflineError, match="have a cloud model of Ollama read the book"):
        ask(model("ollama", model="large:cloud"))


# --- Anthropic ---------------------------------------------------------------------


def claude_says(text: str, stop_reason: str = "end_turn") -> httpx.Response:
    content = [{"type": "thinking", "thinking": ""}, {"type": "text", "text": text}]
    return httpx.Response(200, json={"content": content, "stop_reason": stop_reason})


@respx.mock
def test_claude_gets_a_schema_a_cached_system_prompt_and_room_to_think() -> None:
    route = respx.post("https://api.anthropic.com/v1/messages").mock(return_value=claude_says(GOOD))
    assert ask(model("anthropic")) == "virginia"
    body = sent(route)
    assert body["output_config"]["format"]["type"] == "json_schema"
    assert body["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert body["max_tokens"] > 100
    assert "temperature" not in body  # refused since API version 2026-10-21
    assert route.calls[0].request.headers["authorization"] == "Bearer sk-test"


@respx.mock
def test_older_claude_models_are_asked_without_effort() -> None:
    route = respx.post("https://api.anthropic.com/v1/messages")
    route.side_effect = [
        httpx.Response(400, json={"error": {"message": "This model does not support effort."}}),
        claude_says(GOOD),
        claude_says(GOOD),
    ]
    client = model("anthropic")
    ask(client)
    ask(client)
    assert route.call_count == 3
    assert "effort" not in sent(route)["output_config"]


@respx.mock
def test_claude_is_asked_again_when_the_schema_could_not_be_enforced() -> None:
    respx.post("https://api.anthropic.com/v1/messages").side_effect = [
        claude_says('{"spea', "schema_enforcement_failed"),
        claude_says(GOOD),
    ]
    assert ask(model("anthropic")) == "virginia"


@respx.mock
@pytest.mark.parametrize(
    ("reason", "message"), [("max_tokens", "cut off"), ("refusal", "declined")]
)
def test_claude_is_not_asked_again_when_that_cannot_help(reason: str, message: str) -> None:
    route = respx.post("https://api.anthropic.com/v1/messages").mock(
        return_value=claude_says("", reason)
    )
    with pytest.raises(UnusableAnswerError, match=message):
        ask(model("anthropic"))
    assert route.call_count == 1


# --- OpenAI and relatives ------------------------------------------------------------


def chat_says(text: str, finish_reason: str = "stop") -> httpx.Response:
    choice = {"message": {"role": "assistant", "content": text}, "finish_reason": finish_reason}
    return httpx.Response(200, json={"choices": [choice]})


@respx.mock
def test_openai_gets_a_strict_schema() -> None:
    route = respx.post("https://api.openai.com/v1/chat/completions").mock(
        return_value=chat_says(GOOD)
    )
    assert ask(model("openai")) == "virginia"
    body = sent(route)
    assert body["response_format"]["json_schema"]["strict"] is True
    assert body["max_completion_tokens"] > 100


@respx.mock
def test_a_simple_server_is_asked_ever_more_simply_and_that_is_remembered() -> None:
    def simple_server(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        if "response_format" in body:
            return httpx.Response(400, json={"error": "'response_format' is not supported"})
        assert '"speaker"' in body["messages"][0]["content"]  # the schema, in words
        return chat_says(f"Sure! {GOOD}")

    route = respx.post("http://localhost:1234/v1/chat/completions")
    route.side_effect = simple_server
    client = model("openai-compatible", api_key="")
    assert ask(client) == "virginia"
    assert route.call_count == 3
    ask(client)
    assert route.call_count == 4
    assert "authorization" not in route.calls[-1].request.headers


@respx.mock
def test_a_prompt_that_is_too_long_is_not_mistaken_for_a_missing_feature() -> None:
    route = respx.post("http://localhost:1234/v1/chat/completions").respond(
        400, json={"error": {"message": "request exceeds the available context size"}}
    )
    with pytest.raises(LanguageModelError, match="context size"):
        ask(model("openai-compatible"))
    assert route.call_count == 1


# --- Ollama --------------------------------------------------------------------------


def ollama_says(*parts: str, done_reason: str = "stop") -> httpx.Response:
    lines = [{"message": {"content": part}, "done": False} for part in parts]
    lines.append({"message": {"content": ""}, "done": True, "done_reason": done_reason})
    return httpx.Response(200, text="\n".join(json.dumps(line) for line in lines))


@respx.mock
def test_ollama_is_told_the_window_and_not_to_cut_the_prompt() -> None:
    route = respx.post("http://localhost:11434/api/chat").mock(
        return_value=ollama_says('{"speaker": ', '"virginia"}')
    )
    assert ask(model("ollama", context_tokens=8192)) == "virginia"
    body = sent(route)
    assert body["options"]["num_ctx"] == 8192
    assert body["truncate"] is False
    assert body["format"]["properties"] == {"speaker": {"type": "string"}}


@respx.mock
def test_ollama_errors_say_what_to_type() -> None:
    route = respx.post("http://localhost:11434/api/chat")
    route.mock(side_effect=httpx.ConnectError("refused"))
    with pytest.raises(LanguageModelError, match="`ollama serve`"):
        ask(model("ollama"))
    route.side_effect = None
    route.respond(404, json={"error": "model 'some-model' not found"})
    with pytest.raises(LanguageModelError, match="`ollama pull some-model`"):
        ask(model("ollama"))


@respx.mock
def test_a_model_killed_for_want_of_memory_is_explained() -> None:
    lines = '{"message": {"content": "{"}}\n{"error": "unexpected EOF"}'
    respx.post("http://localhost:11434/api/chat").respond(text=lines)
    with pytest.raises(LanguageModelError, match="too large for this computer's memory"):
        ask(model("ollama"))


@respx.mock
def test_an_answer_that_ran_out_of_room_is_not_used() -> None:
    respx.post("http://localhost:11434/api/chat").mock(
        return_value=ollama_says('{"speaker": "virg', done_reason="length")
    )
    with pytest.raises(UnusableAnswerError, match="cut off"):
        ask(model("ollama"))


@respx.mock
def test_lists_the_models_that_are_installed_newest_first() -> None:
    respx.get("http://localhost:11434/api/tags").respond(
        json={
            "models": [
                {"name": "old:7b", "modified_at": "2025-01-01T00:00:00Z"},
                {"name": "new:9b", "modified_at": "2026-12-01T00:00:00Z"},
            ]
        }
    )
    assert list_models(LanguageModelConfig(provider="ollama")) == ["new:9b", "old:7b"]


# --- Relay ---------------------------------------------------------------------------


def test_relay_writes_a_page_and_picks_the_answer_up_later(tmp_path: Path) -> None:
    client = model("relay", base_url=str(tmp_path / "relay"), timeout_s=0)
    with pytest.raises(LanguageModelError, match="Paste"):
        ask(client)
    (page,) = (tmp_path / "relay").glob("*.prompt.md")
    text = page.read_text(encoding="utf-8")
    assert "Be brief." in text
    assert "Who?" in text
    assert '"speaker"' in text
    answer = page.with_name(page.name.replace(".prompt.md", ".answer.md"))
    answer.write_text(f"Here you go:\n```json\n{GOOD}\n```", encoding="utf-8")
    assert ask(client) == "virginia"
    assert len(list((tmp_path / "relay").glob("*.prompt.md"))) == 1


def test_relay_shows_a_page_only_when_it_is_complete(tmp_path: Path, monkeypatch) -> None:
    sync, seen = os.fsync, []

    def look_meanwhile(handle: int) -> None:
        seen.append(list(tmp_path.glob("*.prompt.md")))
        sync(handle)

    monkeypatch.setattr(os, "fsync", look_meanwhile)
    client = model("relay", base_url=str(tmp_path), timeout_s=0)
    with pytest.raises(LanguageModelError, match="Nobody has answered yet"):
        ask(client)
    assert seen == [[]], "written once, and nothing to be seen until then"
    (page,) = tmp_path.glob("*.prompt.md")
    os.utime(page, ns=(1, 1))
    with pytest.raises(LanguageModelError, match="Nobody has answered yet"):
        ask(client)
    assert page.stat().st_mtime_ns > 1, "asked again, it is the newest page"


def carried_by_hand(folder: Path, *answers: str) -> tuple[RelayModel, list[HandQuestion]]:
    """A person who gives one answer after the other, and notes what they were asked."""
    asked: list[HandQuestion] = []
    left = iter(answers)

    def person(question: HandQuestion) -> None:
        if not asked or question is not asked[-1]:
            asked.append(question)
            question.answer_file.write_text(next(left), encoding="utf-8")

    client = RelayModel(folder, "", 100_000, timeout_s=60, sleep=lambda _: None)
    client.while_waiting = person
    return client, asked


def test_relay_refuses_a_bad_answer_with_a_reason_and_asks_the_same_again(tmp_path: Path) -> None:
    client, asked = carried_by_hand(tmp_path, GOOD[:-2], '{"who": 1}', GOOD)
    assert ask(client) == "virginia"
    first, second, third = asked
    assert first.refused == ""
    assert "Copy the whole answer, from the first { to the last }" in second.refused
    assert "speaker: Field required" in third.refused
    assert {(q.number, q.text, q.answer_file) for q in asked} == {
        (1, first.text, first.answer_file)
    }
    assert len(list(tmp_path.glob("*.prompt.md"))) == 1


def test_relay_never_takes_an_answer_twice_that_it_has_refused(tmp_path: Path) -> None:
    client, asked = carried_by_hand(tmp_path, "no", "no idea")
    with pytest.raises(StopIteration):
        ask(client)
    kept = asked[0].answer_file
    assert kept.read_text() == "no idea", "it stays where it can be mended"
    kept.with_name(kept.name.replace(".json", ".txt")).write_text("no")
    again, asked = carried_by_hand(tmp_path, GOOD)
    assert ask(again) == "virginia"
    assert "It is not complete" in asked[0].refused, "also after a break"


def test_relay_goes_on_after_three_bad_answers_and_says_so(tmp_path: Path) -> None:
    client, asked = carried_by_hand(tmp_path, "no", "never", "nothing", GOOD)
    with pytest.raises(UnusableAnswerError, match="3 answers"):
        ask(client)
    assert ask(client, "Who else?") == "virginia"
    assert "None of 3 answers to the question before could be used" in asked[-1].note
    assert (asked[-1].number, asked[-1].refused) == (2, "")
    fresh, asked = carried_by_hand(tmp_path)
    with pytest.raises(UnusableAnswerError):
        ask(fresh)
    assert asked == [], "nobody is asked a fourth time when the reading goes on later"
    asked_first = next(tmp_path.glob("0001-*.prompt.md"))
    mended = asked_first.with_name(asked_first.name.replace(".prompt.md", ".answer.json"))
    mended.write_text(GOOD)
    assert ask(fresh) == "virginia"


def test_relay_says_at_once_what_it_waits_for_and_can_be_stopped(tmp_path: Path) -> None:
    client = model("relay", base_url=str(tmp_path))  # a person gets a day, not ten minutes
    assert isinstance(client, AnsweredByHand)
    seen: list[HandQuestion] = []

    def watch(question: HandQuestion) -> None:
        seen.append(question)
        assert question.prompt_file.read_text(encoding="utf-8") == question.text
        raise CancelledByUserError("stopped")

    client.while_waiting = watch
    started = time.monotonic()
    with pytest.raises(CancelledByUserError):
        ask(client)
    assert time.monotonic() - started < 1
    assert seen[0].number == 1
    seen[0].answer_file.write_text(GOOD, encoding="utf-8")
    assert ask(client) == "virginia"


def test_relay_picks_up_an_answer_that_arrives_while_it_waits(tmp_path: Path) -> None:
    asked = 0

    def person(question: HandQuestion) -> None:
        nonlocal asked
        asked += 1
        half = GOOD[:8] if asked == 2 else GOOD  # caught in the middle of saving
        if asked >= 2:
            question.answer_file.write_text(half, encoding="utf-8")

    client = RelayModel(tmp_path, "", 100_000, timeout_s=60, sleep=lambda _: None)
    client.while_waiting = person
    assert ask(client) == "virginia"
    assert asked == 4


# --- Choosing ------------------------------------------------------------------------


def test_every_listed_provider_can_be_created_with_its_defaults(tmp_path: Path) -> None:
    for info in list_providers():
        config = LanguageModelConfig(
            provider=info.id,
            model=info.default_model or "local-model",
            api_key="sk-test" if info.needs_key else "",
            base_url=info.base_url or str(tmp_path),
        )
        client = create_language_model(config)
        assert client.name.startswith(info.id)
        assert client.context_tokens >= 16_000


def test_missing_choices_are_explained_before_anything_is_sent() -> None:
    with pytest.raises(LanguageModelError, match="needs a key"):
        create_language_model(LanguageModelConfig(provider="anthropic"))
    with pytest.raises(LanguageModelError, match="Choose from anthropic"):
        create_language_model(LanguageModelConfig(provider="hal9000"))
    with pytest.raises(LanguageModelError, match="Which model"):
        create_language_model(LanguageModelConfig(provider="openai-compatible"))


def test_a_config_can_be_logged_without_leaking_the_key() -> None:
    assert "sk-secret" not in repr(LanguageModelConfig(provider="openai", api_key="sk-secret"))
