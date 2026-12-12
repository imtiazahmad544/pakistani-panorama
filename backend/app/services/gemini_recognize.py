"""Gemini image recognition service (Gemini = image recognition ONLY).

Contains the canonical verbatim system instruction as a server-side constant,
strict JSON parsing, closed-set catalogue reconciliation, timeouts, and retries.
"""

from __future__ import annotations

import json
import re
import time
from typing import Any

from google import genai
from google.genai import types
from sqlmodel import Session, select

from ..config import settings
from ..models import Place
from ..schemas import APIError, RecognitionResponse
from .qa_matcher import normalize_query

GEMINI_SYSTEM_INSTRUCTION = """You are an expert on historical places of Pakistan. Analyze the image and identify the place.
Reply ONLY in this JSON format:
{"name": "", "city": "", "province": "", "confidence": "high/medium/low", "history": "3-4 lines", "built_in": "", "famous_for": ""}
If the image is not a historical place of Pakistan, reply:
{"name": "Unknown", "confidence": "low", "history": "This does not appear to be a historical place of Pakistan."}
Never guess. If unsure, set confidence to low."""

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "name": {"type": "string"},
        "city": {"type": "string"},
        "province": {"type": "string"},
        "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
        "history": {"type": "string"},
        "built_in": {"type": "string"},
        "famous_for": {"type": "string"},
    },
    "required": ["name", "confidence", "history"],
}

UNKNOWN_HISTORY = "This does not appear to be a historical place of Pakistan."


def unknown_recognition(history: str = UNKNOWN_HISTORY) -> dict[str, Any]:
    return {
        "name": "Unknown",
        "city": "",
        "province": "",
        "confidence": "low",
        "history": history,
        "built_in": "",
        "famous_for": "",
        "place_id": None,
        "catalogued": False,
        "alternatives": [],
    }


def parse_recognition_json(raw_text: str) -> dict[str, Any]:
    """Parse Gemini output strictly; unparseable or invalid outputs degrade to Unknown/low."""
    if not raw_text or not raw_text.strip():
        return unknown_recognition()

    text = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    if fence_match:
        text = fence_match.group(1)
    elif not text.startswith("{"):
        brace_match = re.search(r"(\{.*\})", text, flags=re.DOTALL)
        if brace_match:
            text = brace_match.group(1)

    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return unknown_recognition()

    if not isinstance(data, dict):
        return unknown_recognition()

    name = str(data.get("name", "")).strip() or "Unknown"
    confidence = str(data.get("confidence", "low")).strip().lower()
    if confidence not in {"high", "medium", "low"}:
        confidence = "low"

    history = str(data.get("history", "")).strip()
    if name.lower() == "unknown":
        return unknown_recognition(history or UNKNOWN_HISTORY)

    if not history:
        history = "Identified as a historical place in Pakistan."

    return {
        "name": name,
        "city": str(data.get("city", "")).strip(),
        "province": str(data.get("province", "")).strip(),
        "confidence": confidence,
        "history": history,
        "built_in": str(data.get("built_in", "")).strip(),
        "famous_for": str(data.get("famous_for", "")).strip(),
    }


def _name_variants(place: Place) -> list[str]:
    base = normalize_query(place.name_en)
    short = normalize_query(place.name_en.split("(")[0])
    aliases = [normalize_query(a) for a in json.loads(place.aliases_json)]
    variants = [v for v in [base, short, *aliases] if v]
    return list(dict.fromkeys(variants))


def reconcile_recognition(raw: dict[str, Any], session: Session) -> RecognitionResponse:
    """Reconcile Gemini output against the closed-set catalogue (§9.3)."""
    parsed = parse_recognition_json(json.dumps(raw, ensure_ascii=False))
    if parsed["name"].lower() == "unknown" or parsed["confidence"] == "low":
        return RecognitionResponse(**unknown_recognition(parsed.get("history", UNKNOWN_HISTORY)))

    q_name = normalize_query(parsed["name"])
    q_short = normalize_query(parsed["name"].split("(")[0])
    q_city = normalize_query(parsed.get("city", ""))
    q_tokens = set(q_name.split())

    places = session.exec(select(Place)).all()
    scored: list[tuple[float, Place]] = []

    for place in places:
        variants = _name_variants(place)
        best = 0.0
        for v in variants:
            if q_name == v or q_short == v:
                best = 1.0
                break
            if q_name and (q_name in v or v in q_name):
                best = max(best, 0.85)
            v_tokens = set(v.split())
            if q_tokens and v_tokens:
                overlap = len(q_tokens & v_tokens) / len(q_tokens | v_tokens)
                best = max(best, overlap)

        if best > 0 and q_city and q_city in normalize_query(place.city_en):
            best = min(1.0, best + 0.08)

        if best >= 0.4:
            scored.append((best, place))

    scored.sort(key=lambda item: item[0], reverse=True)

    matched_place_id: str | None = None
    catalogued = False
    if scored and scored[0][0] >= 0.72:
        matched_place_id = scored[0][1].id
        catalogued = True

    alternatives: list[dict[str, str]] = []
    if parsed["confidence"] == "medium" or not catalogued:
        for _, p in scored[:3]:
            alternatives.append({"place_id": p.id, "name_en": p.name_en, "city_en": p.city_en})

    return RecognitionResponse(
        name=parsed["name"],
        city=parsed["city"],
        province=parsed["province"],
        confidence=parsed["confidence"],
        history=parsed["history"],
        built_in=parsed["built_in"],
        famous_for=parsed["famous_for"],
        place_id=matched_place_id,
        catalogued=catalogued,
        alternatives=alternatives,
    )


def call_gemini_recognize(image_bytes: bytes, mime_type: str, pool=None) -> dict[str, Any]:
    """Call Gemini with key-pool rotation.

    Keys auto-detected from GEMINI_API_KEY, GEMINI_API_KEY_1, _2, ...
    Round-robin per request; on quota/auth error that key is parked and
    the next key is tried within the same request. Only when every key
    is exhausted does the caller see an honest error.
    """
    from .key_pool import classify_key_error

    pool = pool if pool is not None else settings.gemini_key_pool
    if not pool.configured:
        raise APIError(
            503,
            "recognition_unavailable",
            "Image recognition is not configured on this server (missing GEMINI_API_KEY).",
        )

    candidates = pool.candidates()
    if not candidates:
        raise APIError(
            429,
            "rate_limited",
            "All Gemini recognition keys are temporarily resting (quota). "
            "Please try again later or search manually.",
        )

    last_exc: Exception | None = None
    last_kind: str | None = None
    for index, key in candidates:
        client = genai.Client(
            api_key=key,
            http_options=types.HttpOptions(
                timeout=int(settings.provider_timeout_seconds * 1000)
            ),
        )
        for attempt in range(2):
            try:
                resp = client.models.generate_content(
                    model=settings.gemini_model,
                    contents=[types.Part.from_bytes(data=image_bytes, mime_type=mime_type)],
                    config=types.GenerateContentConfig(
                        system_instruction=GEMINI_SYSTEM_INSTRUCTION,
                        temperature=0.1,
                        response_mime_type="application/json",
                        response_schema=RESPONSE_SCHEMA,
                    ),
                )
                return parse_recognition_json(resp.text or "")
            except APIError:
                raise
            except Exception as exc:
                last_exc = exc
                last_kind = classify_key_error(exc)
                if last_kind is not None:
                    pool.park(index, last_kind)
                    break  # fail over to next key
                if attempt == 0:
                    time.sleep(0.8)
                # transient error after retry: try next key if any

    if last_kind == "quota":
        raise APIError(
            429,
            "rate_limited",
            "Gemini recognition quota reached on all configured keys. "
            "Please try again later or search manually.",
        )
    if last_kind == "auth":
        raise APIError(
            503,
            "recognition_unavailable",
            "Image recognition service credentials are invalid or restricted "
            "on all configured keys.",
        )
    raise APIError(
        502,
        "provider_error",
        f"Image recognition provider failed: {last_exc or 'unexpected error'}.",
    )
