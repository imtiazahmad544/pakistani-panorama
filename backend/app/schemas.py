"""Pydantic request/response schemas and canonical API error exception."""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class APIError(Exception):
    """Domain error serialized as {'error': {'code': ..., 'message': ...}}."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        self.headers = headers or {}
        super().__init__(message)


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorEnvelope(BaseModel):
    error: ErrorBody


class HealthResponse(BaseModel):
    ok: bool
    dataset_version: int
    bundled_count: int
    total_count: int
    gemini_configured: bool
    groq_configured: bool
    # Auto-detected API key pool sizes (counts only, never values)
    gemini_keys: int = 0
    groq_keys: int = 0
    maps_keys: int = 0


class InstallRequest(BaseModel):
    install_uuid: str = Field(min_length=8, max_length=128)


class InstallLimits(BaseModel):
    recognize_per_day: int
    chat_per_day: int


class InstallResponse(BaseModel):
    token: str
    limits: InstallLimits


class MapsConfigResponse(BaseModel):
    maps_js_api_key: str
    map_id: str | None = None


class RecognitionResponse(BaseModel):
    name: str
    city: str = ""
    province: str = ""
    confidence: Literal["high", "medium", "low"]
    history: str
    built_in: str = ""
    famous_for: str = ""
    place_id: str | None = None
    catalogued: bool = False
    alternatives: list[dict[str, str]] = Field(default_factory=list)


class RecognizedContext(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    city: str = Field(default="", max_length=120)
    province: str = Field(default="", max_length=120)
    confidence: Literal["high", "medium", "low"] = "medium"
    history: str = Field(default="", max_length=1000)
    built_in: str = Field(default="", max_length=160)
    famous_for: str = Field(default="", max_length=400)


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    text: str = Field(min_length=1, max_length=6000)


class ChatRequest(BaseModel):
    place_id: str | None = Field(default=None, max_length=120)
    recognized: RecognizedContext | None = None
    language: Literal["en", "ur"] = "en"
    question: str = Field(min_length=1, max_length=400)
    history: list[ChatTurn] = Field(default_factory=list, max_length=12)


class ChatResponse(BaseModel):
    answer: str
    source: Literal["local_qa", "cache", "groq"]
    place_id: str | None = None


class PackResponse(BaseModel):
    pack: dict[str, Any]
    places: list[dict[str, Any]]
