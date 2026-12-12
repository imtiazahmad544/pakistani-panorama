"""Health endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from ..config import settings
from ..db import get_session
from ..models import Place
from ..schemas import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def get_health(session: Session = Depends(get_session)) -> HealthResponse:
    places = session.exec(select(Place)).all()
    bundled_count = sum(1 for p in places if p.bundled)
    dataset_version = max((p.dataset_version for p in places), default=1)
    return HealthResponse(
        ok=True,
        dataset_version=dataset_version,
        bundled_count=bundled_count,
        total_count=len(places),
        gemini_configured=settings.gemini_key_pool.configured,
        groq_configured=settings.groq_key_pool.configured,
        gemini_keys=settings.gemini_key_pool.count,
        groq_keys=settings.groq_key_pool.count,
        maps_keys=settings.maps_key_pool.count,
    )
