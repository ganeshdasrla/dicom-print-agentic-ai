"""Provider abstraction only; no model calls or adapters are implemented."""

from collections.abc import Sequence
from typing import Literal, Protocol

from pydantic import Field, JsonValue

from dicom_copilot.models.domain import Model, Text


class ChatMessage(Model):
    role: Literal["system", "user", "assistant"]
    content: Text


class ModelResponse(Model):
    content: Text
    model: Text
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)


class LLMProvider(Protocol):
    async def complete(
        self,
        messages: Sequence[ChatMessage],
        *,
        response_schema: dict[str, JsonValue] | None = None,
    ) -> ModelResponse:
        """Future OpenAI-compatible or local adapter contract."""
        ...
