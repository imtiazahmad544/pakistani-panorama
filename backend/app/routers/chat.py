"""AI Heritage Guide chat endpoint (Q&A-first, then cache, then Groq ONLY)."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Iterator

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlmodel import Session, select

from ..db import get_session
from ..deps import check_and_increment_quota, require_install_token
from ..models import ChatLog, Place, QAItem
from ..schemas import APIError, ChatRequest, ChatResponse
from ..services.cache import get_cached, set_cached
from ..services.groq_chat import (
    build_messages,
    build_place_context_from_place,
    build_place_context_from_recognized,
    complete_groq_answer,
    stream_groq_answer,
)
from ..services.qa_matcher import match_local_qa, normalize_query

router = APIRouter(tags=["chat"])


def _load_qa_dicts(session: Session, place_id: str | None) -> list[dict]:
    if place_id:
        rows = session.exec(select(QAItem).where(QAItem.place_id == place_id)).all()
    else:
        rows = session.exec(select(QAItem).where(QAItem.place_id == "__general__")).all()
    return [
        {
            "id": q.id,
            "place_id": q.place_id,
            "intent": q.intent,
            "question_en": q.question_en,
            "question_ur": q.question_ur,
            "aliases": json.loads(q.aliases_json),
            "answer_en": q.answer_en,
            "answer_ur": q.answer_ur,
        }
        for q in rows
    ]


def _sse_single_response(resp: ChatResponse) -> StreamingResponse:
    def gen() -> Iterator[str]:
        yield f"data: {json.dumps({'delta': resp.answer}, ensure_ascii=False)}\n\n"
        yield f"data: {json.dumps({'done': True, 'source': resp.source, 'place_id': resp.place_id}, ensure_ascii=False)}\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream")


@router.post("/chat")
def chat_with_guide(
    req: ChatRequest,
    stream: bool = Query(default=False),
    install_id: str = Depends(require_install_token),
    session: Session = Depends(get_session),
):
    t0 = time.perf_counter()
    question = req.question.strip()
    if not question:
        raise APIError(400, "invalid_question", "Question cannot be empty.")

    # Guardrail: NEVER pass an Unknown or low-confidence guessed place to Groq
    if req.recognized is not None:
        if req.recognized.name.strip().lower() == "unknown" or req.recognized.confidence == "low":
            msg = (
                "تصویر واضح نہیں ہے یا جگہ کی تصدیق نہیں ہو سکی۔ براہِ کرم واضح تصویر اپ لوڈ کریں یا فہرست سے جگہ منتخب کریں۔"
                if req.language == "ur"
                else "I could not reliably identify that place from the photo. Please take a clearer photo of the monument or search the catalogue."
            )
            resp = ChatResponse(answer=msg, source="local_qa", place_id=None)
            return _sse_single_response(resp) if stream else resp

    place: Place | None = None
    if req.place_id:
        place = session.get(Place, req.place_id)
        if place is None:
            raise APIError(404, "place_not_found", f"Place '{req.place_id}' was not found.")

    # 1. Predefined Q&A dataset FIRST (zero Groq usage)
    qa_pool = _load_qa_dicts(session, place.id if place else None)
    qa_hit = match_local_qa(question, qa_pool)
    if qa_hit is not None:
        qa_obj = qa_hit["qa"]
        answer = qa_obj["answer_ur"] if req.language == "ur" else qa_obj["answer_en"]
        session.add(
            ChatLog(
                install_id=install_id,
                place_id=place.id if place else None,
                source="local_qa",
                latency_ms=int((time.perf_counter() - t0) * 1000),
            )
        )
        session.commit()
        resp = ChatResponse(answer=answer, source="local_qa", place_id=place.id if place else None)
        return _sse_single_response(resp) if stream else resp

    # 2. Server cache check (only when conversation history is empty/short to stay context-accurate)
    ctx_key = place.id if place else (f"rec:{normalize_query(req.recognized.name)}" if req.recognized else "general")
    q_norm = normalize_query(question)
    cache_key = f"chat:{ctx_key}:{req.language}:{hashlib.sha256(q_norm.encode('utf-8')).hexdigest()}"
    if not req.history:
        cached = get_cached(session, cache_key)
        if cached is not None:
            session.add(
                ChatLog(
                    install_id=install_id,
                    place_id=place.id if place else None,
                    source="cache",
                    latency_ms=int((time.perf_counter() - t0) * 1000),
                )
            )
            session.commit()
            resp = ChatResponse(
                answer=cached["answer"],
                source="cache",
                place_id=place.id if place else None,
            )
            return _sse_single_response(resp) if stream else resp

    # 3. Quota check + Groq call
    check_and_increment_quota(session, install_id, "chat")

    place_context = ""
    if place is not None:
        place_context = build_place_context_from_place(place)
    elif req.recognized is not None:
        place_context = build_place_context_from_recognized(req.recognized)

    catalog_context = ""
    if not place_context:
        rows = session.exec(select(Place)).all()
        catalog_context = "\n".join(f"- {r.name_en} ({r.city_en}, {r.province})" for r in rows)
    messages = build_messages(place_context, req.history, question, catalog_context=catalog_context, language=req.language)

    if stream:
        def sse_gen() -> Iterator[str]:
            parts: list[str] = []
            for delta in stream_groq_answer(messages):
                parts.append(delta)
                yield f"data: {json.dumps({'delta': delta}, ensure_ascii=False)}\n\n"
            full_answer = "".join(parts).strip()
            if full_answer and not req.history:
                set_cached(session, cache_key, "chat", {"answer": full_answer})
            session.add(
                ChatLog(
                    install_id=install_id,
                    place_id=place.id if place else None,
                    source="groq",
                    latency_ms=int((time.perf_counter() - t0) * 1000),
                )
            )
            session.commit()
            yield f"data: {json.dumps({'done': True, 'source': 'groq', 'place_id': place.id if place else None}, ensure_ascii=False)}\n\n"

        return StreamingResponse(sse_gen(), media_type="text/event-stream")

    answer = complete_groq_answer(messages)
    if not req.history:
        set_cached(session, cache_key, "chat", {"answer": answer})
    session.add(
        ChatLog(
            install_id=install_id,
            place_id=place.id if place else None,
            source="groq",
            latency_ms=int((time.perf_counter() - t0) * 1000),
        )
    )
    session.commit()
    return ChatResponse(answer=answer, source="groq", place_id=place.id if place else None)
