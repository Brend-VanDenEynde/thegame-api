from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

MAX_TEXT_CHARS = 20_000


class SummarizeRequest(BaseModel):
    text: str = Field(..., max_length=MAX_TEXT_CHARS, description="Text to summarize (max 20 000 characters).")
    max_sentences: int = Field(3, ge=1, le=10, description="Number of sentences to return (1-10).")

    @field_validator("text")
    @classmethod
    def text_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("text must not be empty")
        return value


class SummarizeResponse(BaseModel):
    summary: str
    input_chars: int
    method: str = "tfidf-extractive"


class HealthResponse(BaseModel):
    status: str = "ok"


class ErrorResponse(BaseModel):
    detail: str
