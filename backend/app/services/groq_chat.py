"""Groq AI Heritage Guide service (Groq = chatbot ONLY).

Contains the canonical verbatim system instruction as a server-side constant,
grounded context builders, streaming and non-streaming completion, timeouts, and retries.
"""

from __future__ import annotations

import json
import time
from typing import Iterator

from groq import Groq

from ..config import settings
from ..models import Place
from ..schemas import APIError, ChatTurn, RecognizedContext

GROQ_SYSTEM_INSTRUCTION = """You are an AI Heritage Guide for historical places of Pakistan.
- Answer only about Pakistani historical places, their history, timings, tickets and how to reach them.
- Reply in the same language as the user: Urdu (Roman) or English.
- Keep answers short and interesting, like a friendly tour guide.
- If the user asks something unrelated, politely bring them back to heritage places.
- Never invent facts. If unsure, say you are not sure."""


def build_place_context_from_place(place: Place) -> str:
    facts = json.loads(place.facts_en_json)
    return (
        f"Name: {place.name_en} ({place.name_ur})\n"
        f"Location: {place.city_en}, {place.province}\n"
        f"Era: {place.era_en} | Built: {place.built_period}\n"
        f"Builder: {place.builder_en}\n"
        f"Architecture: {place.architecture_style_en} | Materials: {place.material_en}\n"
        f"UNESCO: {'Yes' if place.unesco else 'No'}\n"
        f"Summary: {place.summary_en}\n"
        f"Key facts: {'; '.join(facts)}\n"
        f"Timings: {place.timings_en}\n"
        f"Ticket: {place.ticket_en}\n"
        f"How to reach: {place.how_to_reach_en}\n"
        f"Visiting info last verified: {place.visiting_last_verified}"
    )


def build_place_context_from_recognized(recognized: RecognizedContext) -> str:
    return (
        "Unverified visual recognition context (do not invent timings or ticket prices):\n"
        f"Name: {recognized.name}\n"
        f"Location: {recognized.city}, {recognized.province}\n"
        f"Built in: {recognized.built_in or 'Unknown'}\n"
        f"Famous for: {recognized.famous_for or 'Unknown'}\n"
        f"Summary: {recognized.history or 'Not provided'}"
    )


def build_messages(
    place_context: str,
    history: list[ChatTurn],
    question: str,
    language: str = "en",
    catalog_context: str = "",
) -> list[dict[str, str]]:
    context_block = (
        "Verified facts for this place. Use only these for timings/tickets; "
        "if unsure, say you are not sure.\n" + place_context
        if place_context
        else (
            "General Pakistan heritage mode. No specific monument selected.\n"
            "VERIFIED CATALOGUE (the ONLY places you may name or recommend):\n"
            + catalog_context
            + "\nRules: Never name, recommend, or describe any place that is not in the "
            "verified catalogue above. If the user asks about a city or place with no "
            "catalogue entry, clearly say it is not in the app catalogue and you cannot "
            "verify places there; suggest the nearest catalogue places instead. "
            "Never invent forts, mosques, timings, tickets, or histories."
        )
    )
    if language == "ur":
        context_block += "\nUser interface language is Urdu; reply clearly in Urdu or Roman Urdu matching the user's message."

    msgs: list[dict[str, str]] = [
        {"role": "system", "content": GROQ_SYSTEM_INSTRUCTION},
        {"role": "system", "content": context_block},
    ]
    for turn in history[-6:]:
        msgs.append({"role": turn.role, "content": turn.text[:600]})
    msgs.append({"role": "user", "content": question.strip()[:400]})
    return msgs


def _get_groq_client(key: str) -> Groq:
    return Groq(
        api_key=key,
        timeout=settings.provider_timeout_seconds,
        max_retries=1,
    )


def _resolve_pool(pool):
    pool = pool if pool is not None else settings.groq_key_pool
    if not pool.configured:
        raise APIError(
            503,
            "chat_unavailable",
            "AI Heritage Guide is not configured on this server (missing GROQ_API_KEY).",
        )
    candidates = pool.candidates()
    if not candidates:
        raise APIError(
            429,
            "rate_limited",
            "All AI Heritage Guide keys are temporarily resting (rate limits). "
            "Try the suggested Q&A questions.",
        )
    return pool, candidates


def _map_groq_error(exc: Exception, *, all_keys: bool = False) -> APIError:
    from .key_pool import classify_key_error

    kind = classify_key_error(exc)
    if kind == "quota":
        suffix = " on all configured keys" if all_keys else ""
        return APIError(
            429,
            "rate_limited",
            f"The AI Heritage Guide is resting due to rate limits{suffix}. "
            "Try the suggested Q&A questions.",
        )
    if kind == "auth":
        suffix = " on all configured keys" if all_keys else ""
        return APIError(
            503,
            "chat_unavailable",
            f"AI Heritage Guide credentials are invalid or unavailable{suffix}.",
        )
    return APIError(502, "provider_error", f"AI Heritage Guide failed: {exc}")


def complete_groq_answer(messages: list[dict[str, str]], pool=None) -> str:
    """Groq completion with key-pool rotation.

    Keys auto-detected from GROQ_API_KEY, GROQ_API_KEY_1, _2, ...
    Round-robin per request; quota/auth errors park that key and fail
    over to the next within the same request.
    """
    from .key_pool import classify_key_error

    pool, candidates = _resolve_pool(pool)
    last_exc: Exception | None = None
    last_kind: str | None = None
    for index, key in candidates:
        client = _get_groq_client(key)
        for attempt in range(2):
            try:
                resp = client.chat.completions.create(
                    model=settings.groq_model,
                    messages=messages,
                    temperature=0.2,
                    max_completion_tokens=1600,
                    extra_body={"reasoning_effort": "low"},
                    stream=False,
                )
                text = (resp.choices[0].message.content or "").strip()
                if not text:
                    return "I am not sure about that right now. Please try asking about a Pakistani heritage site."
                return text
            except APIError:
                raise
            except Exception as exc:
                last_exc = exc
                last_kind = classify_key_error(exc)
                if last_kind is not None:
                    pool.park(index, last_kind)
                    break  # fail over to next key
                if attempt == 0:
                    time.sleep(0.6)
    raise _map_groq_error(
        last_exc or RuntimeError("Unknown Groq error"),
        all_keys=last_kind is not None,
    )


def stream_groq_answer(messages: list[dict[str, str]], pool=None) -> Iterator[str]:
    """Streaming Groq answer; failover only before the first chunk."""
    from .key_pool import classify_key_error

    pool, candidates = _resolve_pool(pool)
    last_exc: Exception | None = None
    last_kind: str | None = None
    for index, key in candidates:
        client = _get_groq_client(key)
        yielded = False
        try:
            stream = client.chat.completions.create(
                model=settings.groq_model,
                messages=messages,
                temperature=0.2,
                max_completion_tokens=1600,
                extra_body={"reasoning_effort": "low"},
                stream=True,
            )
            for chunk in stream:
                delta = chunk.choices[0].delta.content if chunk.choices else None
                if delta:
                    yielded = True
                    yield delta
            return
        except APIError:
            raise
        except Exception as exc:
            last_exc = exc
            last_kind = classify_key_error(exc)
            if last_kind is not None:
                pool.park(index, last_kind)
                if yielded:
                    raise _map_groq_error(exc) from exc
                continue  # fail over to next key
            raise _map_groq_error(exc) from exc
    raise _map_groq_error(
        last_exc or RuntimeError("Unknown Groq error"),
        all_keys=last_kind is not None,
    )
