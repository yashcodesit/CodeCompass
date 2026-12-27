"""Exercise routing and both HTTP adapters with fake responses for offline pytest runs."""

import json
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest

from core.config import Settings, load_settings
from query.llm import generate
from query.prompt import SYSTEM
from query.providers import gemini, nvidia

REPLY = '{"claims":[{"text":"Hello","citations":["README:1-1"]}]}'


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return replace(
        load_settings(tmp_path / ".env"), gemini_key="fake-primary", nvidia_key="fake-backup",
        primary_provider="gemini", primary_model="gemini-3.8-flash", fallback_provider="nvidia",
        fallback_model="nvidia/nemotron-3-ultra-550b-a55b", llm_timeout_seconds=13,
    )


@pytest.mark.parametrize("reply", [REPLY, '{"claims":[]}'])
def test_primary(settings: Settings, reply: str) -> None:
    with patch.object(gemini, "generate", return_value=reply) as first, patch.object(
        nvidia, "generate"
    ) as second:
        response, model = generate(settings, "prompt")
        assert model == settings.primary_model
        assert response.model_dump() == json.loads(reply)
        first.assert_called_once_with("fake-primary", model, "prompt", 13)
        second.assert_not_called()


@pytest.mark.parametrize("failure", [
    httpx.ReadTimeout("timeout"), httpx.ConnectError("offline"), TimeoutError(),
    None, "", "   ", "not JSON", "{}", '{"claims":[{"text":"","citations":[]}]}',
])
def test_fallback(settings: Settings, failure: Exception | str | None) -> None:
    with (
        patch.object(gemini, "generate", side_effect=[failure]) as first,
        patch.object(nvidia, "generate", return_value=REPLY) as second,
    ):
        response, model = generate(settings, "same question")
        assert model == settings.fallback_model
        assert response.claims[0].text == "Hello"
        first.assert_called_once_with("fake-primary", settings.primary_model, "same question", 13)
        second.assert_called_once_with("fake-backup", model, "same question", 13)


@pytest.mark.parametrize("status", [400, 401, 403, 404, 410, 429, 500, 502, 503, 504])
def test_http_fallback(settings: Settings, status: int) -> None:
    requests: list[httpx.Request] = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if len(requests) == 1:
            return httpx.Response(status, json={"error": "fake-primary"})
        choice = {"message": {"content": REPLY}, "finish_reason": "stop"}
        return httpx.Response(200, json={"choices": [choice]})

    with patch("httpx.HTTPTransport", side_effect=lambda **kw: httpx.MockTransport(respond)) as ctor:
        assert generate(settings, "question")[1] == settings.fallback_model
        assert all(call.kwargs["retries"] == 0 for call in ctor.call_args_list)
    assert [str(r.url) for r in requests] == [gemini.URL, nvidia.URL]
    for request, key, model in zip(requests, ["fake-primary", "fake-backup"],
                                   [settings.primary_model, settings.fallback_model]):
        assert request.headers["Authorization"] == f"Bearer {key}"
        assert request.extensions["timeout"]["read"] == 13
        body = json.loads(request.content)
        assert body["model"] == model
        assert body["messages"] == [{"role": "system", "content": SYSTEM},
                                    {"role": "user", "content": "question"}]


def test_missing_primary_key(settings: Settings) -> None:
    with patch.object(gemini, "generate") as first, patch.object(
        nvidia, "generate", return_value=REPLY
    ) as second:
        assert generate(replace(settings, gemini_key=""), "hi")[1] == settings.fallback_model
        first.assert_not_called()
        second.assert_called_once()


def test_no_duplicate_attempt(settings: Settings) -> None:
    duplicate = replace(settings, fallback_model=settings.primary_model, fallback_provider="gemini")
    with patch.object(gemini, "generate", return_value="") as first:
        with pytest.raises(RuntimeError, match="Neither"):
            generate(duplicate, "question")
        first.assert_called_once()


def test_both_fail(settings: Settings, caplog: pytest.LogCaptureFixture) -> None:
    with (
        patch.object(gemini, "generate", side_effect=httpx.ConnectError("fake-primary")) as first,
        patch.object(nvidia, "generate", side_effect=httpx.ReadTimeout("fake-backup")) as second,
        pytest.raises(RuntimeError, match="Neither") as error,
    ):
        generate(settings, "hi")
    first.assert_called_once()
    second.assert_called_once()
    assert "fake-" not in str(error.value) + caplog.text
    assert "gemini: network connection failed" in str(error.value)
    assert "nvidia: timed out after 13s" in str(error.value)
    assert error.value.__context__ is None


def test_outage_and_missing_function(settings: Settings) -> None:
    def respond(request: httpx.Request) -> httpx.Response:
        if str(request.url) == gemini.URL:
            return httpx.Response(503, text="fake-primary")
        return httpx.Response(404, json={"detail": "Function not found for account fake-backup"})

    with (
        patch("httpx.HTTPTransport", side_effect=lambda **kw: httpx.MockTransport(respond)),
        pytest.raises(RuntimeError) as error,
    ):
        generate(settings, "question")
    message = str(error.value)
    assert "gemini: HTTP 503 (provider unavailable" in message
    assert "nvidia: HTTP 404 (model unavailable for this account" in message
    assert "fake-" not in message


def test_truncated(settings: Settings) -> None:
    choice = {"message": {"content": REPLY}, "finish_reason": "length"}
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json={"choices": [choice]}))
    with patch("httpx.HTTPTransport", return_value=transport), pytest.raises(RuntimeError):
        generate(settings, "hi")
