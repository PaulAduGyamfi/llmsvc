import asyncio
from collections.abc import AsyncGenerator
from typing import Protocol

from llmkit import CompletionRequest, CompletionResult, Message, StreamEvent, Usage


class Provider(Protocol):
    """The part of llmkit's LLMClient that the endpoints use."""

    async def complete(self, req: CompletionRequest) -> CompletionResult: ...

    def stream(self, req: CompletionRequest) -> AsyncGenerator[StreamEvent]: ...


class FakeProvider:
    """Replies with fixed words. For tests.

    If error is set, complete() raises it, and stream() raises it after fail_after words.
    If gate is set, stream() waits for it after the first word.
    """

    WORDS = ["Hello", " from", " the", " fake", " provider."]
    USAGE = Usage(input_tokens=3, output_tokens=5)

    def __init__(self) -> None:
        self.calls = 0
        self.error: Exception | None = None
        self.fail_after = 0
        self.gate: asyncio.Event | None = None
        self.stream_closed = asyncio.Event()

    async def complete(self, req: CompletionRequest) -> CompletionResult:
        self.calls += 1
        if self.error is not None:
            raise self.error
        return CompletionResult(
            text="".join(self.WORDS), model=req.model, finish_reason="stop", usage=self.USAGE
        )

    async def stream(self, req: CompletionRequest) -> AsyncGenerator[StreamEvent]:
        self.calls += 1
        try:
            for i, word in enumerate(self.WORDS):
                if self.error is not None and i == self.fail_after:
                    raise self.error
                if self.gate is not None and i == 1:
                    await self.gate.wait()
                yield StreamEvent(text=word)
            message = Message(role="assistant", content="".join(self.WORDS))
            yield StreamEvent(finish_reason="stop", usage=self.USAGE, message=message)
        finally:
            self.stream_closed.set()
