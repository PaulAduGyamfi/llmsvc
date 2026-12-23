import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
from llmkit import LLMClient, ProviderError

from llmsvc.main import app
from llmsvc.provider import FakeProvider

BODY: dict[str, Any] = {"model": "fake-1", "messages": [{"role": "user", "content": "Hi"}]}
HEADERS = {"X-Request-ID": "req-1"}
STREAM = "/v1/completions/stream"
USAGE = {"input_tokens": 3, "output_tokens": 5}


async def read_events(lines: AsyncIterator[str]) -> AsyncIterator[tuple[str, Any]]:
    name = ""
    async for line in lines:
        if line.startswith("event: "):
            name = line.removeprefix("event: ")
        elif line.startswith("data: "):
            yield name, json.loads(line.removeprefix("data: "))


async def all_events(response: httpx.Response) -> list[tuple[str, Any]]:
    return [event async for event in read_events(response.aiter_lines())]


async def test_completion(client: httpx.AsyncClient, fake: FakeProvider) -> None:
    response = await client.post("/v1/completions", json=BODY)
    assert response.status_code == 200
    assert response.json() == {
        "text": "Hello from the fake provider.",
        "model": "fake-1",
        "finish_reason": "stop",
        "usage": USAGE,
    }
    assert fake.calls == 1


async def test_streams_end_to_end(live_client: httpx.AsyncClient, fake: FakeProvider) -> None:
    fake.gate = asyncio.Event()
    async with live_client.stream("POST", STREAM, json=BODY, headers=HEADERS) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        assert response.headers["X-Request-ID"] == "req-1"
        events = read_events(response.aiter_lines())

        # The fake is still waiting, so this can only arrive if nothing is buffered.
        assert await anext(events) == ("delta", {"text": "Hello"})
        assert not fake.stream_closed.is_set()

        fake.gate.set()
        rest = [event async for event in events]

    assert rest == [
        ("delta", {"text": " from"}),
        ("delta", {"text": " the"}),
        ("delta", {"text": " fake"}),
        ("delta", {"text": " provider."}),
        ("done", {"finish_reason": "stop", "usage": USAGE}),
    ]
    assert fake.calls == 1


async def test_disconnect_closes_provider_stream(
    live_client: httpx.AsyncClient, fake: FakeProvider
) -> None:
    fake.gate = asyncio.Event()  # never set, so only the disconnect can end the stream
    async with live_client.stream("POST", STREAM, json=BODY) as response:
        await anext(read_events(response.aiter_lines()))
    async with asyncio.timeout(2):
        await fake.stream_closed.wait()


@pytest.mark.parametrize("path", ["/v1/completions", STREAM])
@pytest.mark.parametrize(
    ("provider_status", "status", "code"),
    [
        (429, 429, "rate_limited"),
        (400, 400, "provider_rejected"),
        (404, 400, "provider_rejected"),
        (422, 400, "provider_rejected"),
        (401, 502, "provider_error"),
        (503, 502, "provider_error"),
        (None, 502, "provider_error"),
    ],
)
async def test_provider_error_before_first_event(
    client: httpx.AsyncClient,
    fake: FakeProvider,
    path: str,
    provider_status: int | None,
    status: int,
    code: str,
) -> None:
    fake.error = ProviderError("boom", status_code=provider_status, body="secret detail")
    response = await client.post(path, json=BODY, headers=HEADERS)
    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    assert response.json()["error"]["request_id"] == "req-1"
    assert "secret detail" not in response.text


@pytest.mark.parametrize(
    ("error", "code"),
    [
        (ProviderError("boom", status_code=429, body="secret detail"), "rate_limited"),
        (RuntimeError("secret detail"), "internal_error"),
    ],
)
async def test_error_mid_stream_is_an_event(
    client: httpx.AsyncClient, fake: FakeProvider, error: Exception, code: str
) -> None:
    fake.error = error
    fake.fail_after = 2
    response = await client.post(STREAM, json=BODY, headers=HEADERS)
    assert response.status_code == 200
    events = await all_events(response)
    assert [name for name, _ in events] == ["delta", "delta", "error"]
    assert events[-1][1]["error"]["code"] == code
    assert events[-1][1]["error"]["request_id"] == "req-1"
    assert "secret detail" not in response.text


@pytest.mark.parametrize("path", ["/v1/completions", STREAM])
@pytest.mark.parametrize(
    "extra", [{"extra_body": {"n": 9}}, {"tools": []}, {"messages": []}, {"max_tokens": 0}]
)
async def test_rejects_invalid_requests(
    client: httpx.AsyncClient, fake: FakeProvider, path: str, extra: dict[str, Any]
) -> None:
    response = await client.post(path, json={**BODY, **extra})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert fake.calls == 0


async def test_lifespan_opens_llm_client(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLMKIT_PROVIDER_API_KEY", "test-key")
    monkeypatch.setenv("LLMKIT_BASE_URL", "http://test")
    async with app.router.lifespan_context(app):
        assert isinstance(app.state.provider, LLMClient)
