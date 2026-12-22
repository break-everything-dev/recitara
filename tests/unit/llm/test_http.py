"""Retrying what can be retried and explaining the rest."""

from datetime import UTC, datetime, timedelta
from email.utils import format_datetime

import httpx
import pytest
import respx

from recitara.llm.http import RejectedRequestError, Service
from recitara.ports import LanguageModelError

URL = "https://models.example"
KEY = "sk-very-secret-123"


@pytest.fixture
def waits() -> list[float]:
    return []


@pytest.fixture
def service(waits: list[float]) -> Service:
    return Service(
        "Example",
        URL,
        headers={"Authorization": f"Bearer {KEY}"},
        secret=KEY,
        start_hint="Start it with `example serve`.",
        sleep=waits.append,
    )


@respx.mock
def test_waits_as_long_as_the_service_asks(service: Service, waits: list[float]) -> None:
    in_a_minute = format_datetime(datetime.now(UTC) + timedelta(seconds=60), usegmt=True)
    respx.post(f"{URL}/chat").side_effect = [
        httpx.Response(429, headers={"retry-after": "7"}),
        httpx.Response(529, headers={"retry-after": in_a_minute}),
        httpx.Response(200, json={"ok": True}),
    ]
    assert service.post("/chat", {}) == {"ok": True}
    assert waits[0] == 7
    assert 50 < waits[1] <= 60


@respx.mock
def test_backs_off_further_each_time_when_nobody_says_how_long(
    service: Service, waits: list[float]
) -> None:
    respx.post(f"{URL}/chat").side_effect = [
        httpx.ReadTimeout("slow"),
        httpx.Response(503),
        httpx.Response(500),
        httpx.Response(200, json={"ok": True}),
    ]
    service.post("/chat", {})
    assert waits == sorted(waits)
    assert len(waits) == 3


@respx.mock
def test_does_not_insist_when_told_not_to(service: Service, waits: list[float]) -> None:
    respx.post(f"{URL}/chat").respond(500, headers={"x-should-retry": "false"})
    with pytest.raises(LanguageModelError, match="problem of its own"):
        service.post("/chat", {})
    assert waits == []


@respx.mock
@pytest.mark.parametrize(
    ("status", "message"),
    [
        (401, "refused the key"),
        (402, "cannot be charged"),
        (400, "rejected the request"),
        (429, "slow down"),
        (503, "Try again later"),
    ],
)
def test_explains_failures_without_revealing_the_key(
    service: Service, status: int, message: str
) -> None:
    body = {"error": {"message": f"Trouble with key {KEY} here"}}
    respx.post(f"{URL}/chat").respond(status, json=body)
    with pytest.raises(LanguageModelError, match=message) as caught:
        service.post("/chat", {})
    assert "Trouble with key [key] here" in str(caught.value)
    assert KEY not in repr(caught.value)
    assert caught.value.__cause__ is None


@respx.mock
def test_says_how_to_start_a_service_that_is_not_running(service: Service) -> None:
    respx.post(f"{URL}/chat").mock(side_effect=httpx.ConnectError("refused"))
    with pytest.raises(LanguageModelError, match=r"Example is not running at .*`example serve`"):
        service.post("/chat", {})


@respx.mock
def test_a_web_page_instead_of_json_points_at_the_address(service: Service) -> None:
    respx.get(f"{URL}/models").respond(200, html="<h1>Router login</h1>")
    with pytest.raises(LanguageModelError, match="Is the address right"):
        service.get("/models")


@respx.mock
def test_rejections_carry_the_detail_providers_need(service: Service) -> None:
    respx.post(f"{URL}/chat").respond(422, json={"detail": "unknown field response_format"})
    with pytest.raises(RejectedRequestError) as caught:
        service.post("/chat", {})
    assert caught.value.status == 422


def test_an_address_that_is_no_address_is_explained() -> None:
    with pytest.raises(LanguageModelError, match="not a usable address"):
        Service("Example", "localhost:1234").get("/models")
