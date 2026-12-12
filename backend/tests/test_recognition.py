"""Unit tests for Gemini recognition JSON parsing, verbatim prompt, and catalogue reconciliation."""

from __future__ import annotations

from sqlmodel import Session, SQLModel, create_engine

from backend.app.db import init_db_and_seed
from backend.app.services.gemini_recognize import (
    GEMINI_SYSTEM_INSTRUCTION,
    parse_recognition_json,
    reconcile_recognition,
)

EXPECTED_GEMINI_PROMPT = """You are an expert on historical places of Pakistan. Analyze the image and identify the place.
Reply ONLY in this JSON format:
{"name": "", "city": "", "province": "", "confidence": "high/medium/low", "history": "3-4 lines", "built_in": "", "famous_for": ""}
If the image is not a historical place of Pakistan, reply:
{"name": "Unknown", "confidence": "low", "history": "This does not appear to be a historical place of Pakistan."}
Never guess. If unsure, set confidence to low."""


def test_gemini_system_instruction_is_exact_verbatim():
    assert GEMINI_SYSTEM_INSTRUCTION == EXPECTED_GEMINI_PROMPT


def test_parse_recognition_json_variants():
    # Clean JSON
    parsed = parse_recognition_json(
        '{"name": "Badshahi Mosque", "city": "Lahore", "province": "Punjab", '
        '"confidence": "high", "history": "Built in 1673.", "built_in": "1671-1673", "famous_for": "Mughal dome"}'
    )
    assert parsed["name"] == "Badshahi Mosque"
    assert parsed["confidence"] == "high"

    # Markdown-fenced JSON
    fenced = parse_recognition_json(
        '```json\n{"name": "Rohtas Fort", "city": "Jhelum", "province": "Punjab", '
        '"confidence": "medium", "history": "Suri fort."}\n```'
    )
    assert fenced["name"] == "Rohtas Fort"
    assert fenced["confidence"] == "medium"

    # Unparseable garbage degrades safely to Unknown / low
    garbage = parse_recognition_json("Not valid JSON at all!")
    assert garbage["name"] == "Unknown"
    assert garbage["confidence"] == "low"

    # Unknown payload
    unk = parse_recognition_json(
        '{"name": "Unknown", "confidence": "low", "history": "This does not appear to be a historical place of Pakistan."}'
    )
    assert unk["name"] == "Unknown"
    assert unk["confidence"] == "low"


def test_reconcile_recognition_catalogued_uncatalogued_and_unknown(tmp_path):
    db_file = tmp_path / "rec_test.db"
    test_engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    SQLModel.metadata.create_all(test_engine)

    # Seed using backend.app.db helper on temporary engine
    import backend.app.db as db_mod

    orig_engine = db_mod.engine
    db_mod.engine = test_engine
    try:
        init_db_and_seed()
        with Session(test_engine) as session:
            # 1. Exact catalogued match
            r1 = reconcile_recognition(
                {
                    "name": "Badshahi Mosque",
                    "city": "Lahore",
                    "province": "Punjab",
                    "confidence": "high",
                    "history": "Built by Aurangzeb in Lahore.",
                    "built_in": "1671-1673",
                    "famous_for": "Red sandstone courtyard",
                },
                session,
            )
            assert r1.catalogued is True
            assert r1.place_id == "badshahi-mosque"

            # 2. Alias match
            r2 = reconcile_recognition(
                {
                    "name": "Shahi Qila",
                    "city": "Lahore",
                    "province": "Punjab",
                    "confidence": "medium",
                    "history": "Citadel in Lahore.",
                },
                session,
            )
            assert r2.catalogued is True
            assert r2.place_id == "lahore-fort"

            # 3. Uncatalogued high-confidence site
            r3 = reconcile_recognition(
                {
                    "name": "Tomb of Rukn-ud-Din Unlisted Pavilion",
                    "city": "Somewhere",
                    "province": "Punjab",
                    "confidence": "high",
                    "history": "Historic pavilion.",
                },
                session,
            )
            assert r3.catalogued is False
            assert r3.place_id is None

            # 4. Unknown / low confidence never sets place_id
            r4 = reconcile_recognition(
                {
                    "name": "Badshahi Mosque",
                    "city": "Lahore",
                    "province": "Punjab",
                    "confidence": "low",
                    "history": "Uncertain.",
                },
                session,
            )
            assert r4.name == "Unknown"
            assert r4.confidence == "low"
            assert r4.catalogued is False
            assert r4.place_id is None
    finally:
        db_mod.engine = orig_engine
