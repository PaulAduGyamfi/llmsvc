from typing import Literal

from llmkit import CompletionRequest, Message, Usage
from pydantic import BaseModel, ConfigDict, Field


class ErrorDetail(BaseModel):
    code: str
    message: str
    request_id: str


class ErrorBody(BaseModel):
    error: ErrorDetail


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["system", "user", "assistant"]
    content: str


class CompletionIn(BaseModel):
    """What callers may set. llmkit's extra_body and tools are left out on purpose."""

    model_config = ConfigDict(extra="forbid")

    model: str
    messages: list[ChatMessage] = Field(min_length=1)
    max_tokens: int | None = Field(default=None, gt=0)
    temperature: float | None = None

    def to_llmkit(self) -> CompletionRequest:
        return CompletionRequest(
            model=self.model,
            messages=[Message(role=m.role, content=m.content) for m in self.messages],
            max_tokens=self.max_tokens,
            temperature=self.temperature,
        )


class CompletionOut(BaseModel):
    text: str
    model: str
    finish_reason: str | None
    usage: Usage | None


class StreamDelta(BaseModel):
    text: str


class StreamDone(BaseModel):
    finish_reason: str | None
    usage: Usage | None
