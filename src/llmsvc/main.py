import logging
import time
import uuid
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import aclosing, asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Request, Response
from fastapi.sse import EventSourceResponse, ServerSentEvent
from llmkit import LLMClient, StreamEvent, configure, get_settings, request_id

from llmsvc.errors import register_error_handlers, stream_error
from llmsvc.provider import Provider
from llmsvc.schemas import CompletionIn, CompletionOut, StreamDelta, StreamDone
from llmsvc.telemetry import export_logs

log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None]:
    configure()
    with export_logs():
        log.info("startup", extra={"ctx": {"service": "llmsvc"}})
        settings = get_settings()
        _app.state.settings = settings
        async with LLMClient(settings) as client:
            _app.state.provider = client
            yield


app = FastAPI(lifespan=lifespan)
register_error_handlers(app)


@app.middleware("http")
async def add_request_id(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    rid = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    request_id.set(rid)
    started = time.perf_counter()
    response = await call_next(request)
    log.info(
        "request",
        extra={
            "ctx": {
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "elapsed_ms": round((time.perf_counter() - started) * 1000, 1),
            }
        },
    )
    response.headers["X-Request-ID"] = rid
    return response


@app.get("/healthz")
def health() -> dict[str, str]:
    return {"status": "ok"}


def get_provider(request: Request) -> Provider:
    return request.app.state.provider


ProviderDep = Annotated[Provider, Depends(get_provider)]


async def open_stream(
    body: CompletionIn, provider: ProviderDep
) -> AsyncGenerator[AsyncGenerator[StreamEvent]]:
    """Wait for the first event, so that an early failure still gets an error status."""
    async with aclosing(provider.stream(body.to_llmkit())) as events:
        first = await anext(events)

        async def all_events() -> AsyncGenerator[StreamEvent]:
            yield first
            async for event in events:
                yield event

        yield all_events()


@app.post("/v1/completions")
async def create_completion(body: CompletionIn, provider: ProviderDep) -> CompletionOut:
    result = await provider.complete(body.to_llmkit())
    return CompletionOut(
        text=result.text,
        model=result.model,
        finish_reason=result.finish_reason,
        usage=result.usage,
    )


@app.post("/v1/completions/stream", response_class=EventSourceResponse)
async def stream_completion(
    events: Annotated[AsyncGenerator[StreamEvent], Depends(open_stream)],
) -> AsyncGenerator[ServerSentEvent]:
    """Send "delta" events, then one "done" or "error" event."""
    try:
        async for event in events:
            if event.message is None:
                yield ServerSentEvent(event="delta", data=StreamDelta(text=event.text))
            else:
                done = StreamDone(finish_reason=event.finish_reason, usage=event.usage)
                yield ServerSentEvent(event="done", data=done)
    except Exception as e:
        # The 200 status has already gone out, so the error has to be an event.
        yield ServerSentEvent(event="error", data=stream_error(e))
