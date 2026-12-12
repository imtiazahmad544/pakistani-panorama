"""Places lookup & search endpoints (for dynamic exploration and web deep links)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, select

from ..db import get_session, place_to_dict
from ..deps import require_install_token
from ..models import Place
from ..schemas import APIError
from ..services.qa_matcher import normalize_query

router = APIRouter(prefix="/places", tags=["places"])


@router.get("")
def list_or_search_places(
    q: str | None = Query(default=None, max_length=120),
    province: str | None = Query(default=None, max_length=80),
    include_pack_places: bool = Query(default=True),
    _: str = Depends(require_install_token),
    session: Session = Depends(get_session),
) -> dict:
    places = session.exec(select(Place)).all()
    results = []
    q_norm = normalize_query(q) if q else ""

    for place in places:
        if not include_pack_places and not place.bundled:
            continue
        if province and place.province.lower() != province.strip().lower():
            continue
        if q_norm:
            haystack = normalize_query(
                f"{place.name_en} {place.name_ur} {place.city_en} {place.city_ur} "
                f"{place.province} {place.aliases_json} {place.categories_json}"
            )
            if q_norm not in haystack:
                continue
        results.append(place_to_dict(place, session))

    return {"count": len(results), "places": results}


@router.get("/{place_id}")
def get_place(
    place_id: str,
    _: str = Depends(require_install_token),
    session: Session = Depends(get_session),
) -> dict:
    place = session.get(Place, place_id)
    if place is None:
        raise APIError(404, "place_not_found", f"Place '{place_id}' was not found.")
    return place_to_dict(place, session)
