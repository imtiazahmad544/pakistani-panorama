"""SQLModel database models for Pakistani Panorama backend (§11.1)."""

from __future__ import annotations

from datetime import datetime, timezone
from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Place(SQLModel, table=True):
    __tablename__ = "places"

    id: str = Field(primary_key=True)
    slug: str = Field(index=True)
    pack_id: str | None = Field(default=None, index=True)
    bundled: bool = Field(default=True, index=True)
    unesco: bool = Field(default=False)

    name_en: str
    name_ur: str
    aliases_json: str = "[]"
    city_en: str
    city_ur: str
    province: str = Field(index=True)
    latitude: float
    longitude: float
    categories_json: str = "[]"

    era_en: str
    era_ur: str
    built_period: str
    builder_en: str
    builder_ur: str
    architecture_style_en: str
    architecture_style_ur: str
    material_en: str
    material_ur: str
    famous_for_en: str = ""
    famous_for_ur: str = ""
    summary_en: str
    summary_ur: str
    description_en: str
    description_ur: str
    facts_en_json: str = "[]"
    facts_ur_json: str = "[]"
    audio_script_en: str
    audio_script_ur: str
    timings_en: str = ""
    timings_ur: str = ""
    ticket_en: str = ""
    ticket_ur: str = ""
    how_to_reach_en: str = ""
    how_to_reach_ur: str = ""
    visiting_notes_en: str
    visiting_notes_ur: str
    visiting_last_verified: str
    dataset_version: int = 1
    updated_at: datetime = Field(default_factory=utcnow)


class PlaceImage(SQLModel, table=True):
    __tablename__ = "place_images"

    id: int | None = Field(default=None, primary_key=True)
    place_id: str = Field(foreign_key="places.id", index=True)
    kind: str = "hero"
    url_or_path: str | None = None
    motif: str = "monument"
    caption_en: str = ""
    caption_ur: str = ""
    credit: str = ""
    licence: str = ""
    sort_order: int = 0


class PlaceSource(SQLModel, table=True):
    __tablename__ = "place_sources"

    id: int | None = Field(default=None, primary_key=True)
    place_id: str = Field(foreign_key="places.id", index=True)
    title: str
    url: str
    accessed: str


class QAItem(SQLModel, table=True):
    __tablename__ = "qa_items"

    id: str = Field(primary_key=True)
    place_id: str = Field(index=True)
    intent: str
    question_en: str
    question_ur: str
    aliases_json: str = "[]"
    answer_en: str
    answer_ur: str
    origin: str = "generated"


class Pack(SQLModel, table=True):
    __tablename__ = "packs"

    id: str = Field(primary_key=True)
    title_en: str
    title_ur: str
    description_en: str
    description_ur: str
    province: str
    version: int = 1
    size_bytes: int = 0
    sha256: str = ""
    place_ids_json: str = "[]"


class ReferenceCity(SQLModel, table=True):
    __tablename__ = "reference_cities"

    id: str = Field(primary_key=True)
    name_en: str
    name_ur: str
    province: str
    latitude: float
    longitude: float


class Install(SQLModel, table=True):
    __tablename__ = "installs"

    token_hash: str = Field(primary_key=True)
    install_uuid_hash: str = Field(index=True)
    created_at: datetime = Field(default_factory=utcnow)
    last_seen: datetime = Field(default_factory=utcnow)


class UsageCounter(SQLModel, table=True):
    __tablename__ = "usage_counters"

    id: str = Field(primary_key=True)  # f"{install_id}:{day}"
    install_id: str = Field(index=True)
    day: str = Field(index=True)
    recognize_count: int = 0
    chat_count: int = 0


class ResponseCache(SQLModel, table=True):
    __tablename__ = "response_cache"

    cache_key: str = Field(primary_key=True)
    kind: str = Field(index=True)  # recognize | chat
    payload_json: str
    created_at: datetime = Field(default_factory=utcnow)
    expires_at: datetime = Field(index=True)


class RecognitionLog(SQLModel, table=True):
    __tablename__ = "recognition_logs"

    id: int | None = Field(default=None, primary_key=True)
    install_id: str = Field(index=True)
    image_sha256: str
    result_name: str
    confidence: str
    place_id: str | None = None
    latency_ms: int = 0
    created_at: datetime = Field(default_factory=utcnow)


class ChatLog(SQLModel, table=True):
    __tablename__ = "chat_logs"

    id: int | None = Field(default=None, primary_key=True)
    install_id: str = Field(index=True)
    place_id: str | None = None
    source: str  # local_qa | cache | groq
    latency_ms: int = 0
    created_at: datetime = Field(default_factory=utcnow)
